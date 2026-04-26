import streamlit as st
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any
import json
from openai import OpenAI

# -------------------------------
#  Agent definitions
# -------------------------------

class OpenRouterClient:
    """Wrapper for OpenRouter API (frees you from repeating config)."""
    def __init__(self, api_key: str):
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
        )
        self.model = "openai/gpt-oss-120b:free"

    def simple_completion(self, messages: List[Dict], temperature: float = 0.7) -> str:
        """Standard chat completion without reasoning."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return response.choices[0].message.content

    def reasoning_completion(self, messages: List[Dict]) -> str:
        """Chat completion with reasoning enabled (for the planning agent)."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            extra_body={"reasoning": {"enabled": True}}
        )
        return response.choices[0].message.content


class FlightAgent:
    """Generates mock flight options using LLM (no real API needed)."""
    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    def search(self, departure: str, destination: str, start_date: str, budget: float) -> List[Dict]:
        prompt = f"""
        You are a flight search agent. Generate 2-3 realistic flight options from {departure} to {destination} on {start_date}.
        Each option must include: airline, departure time, arrival time, duration (hours), price (in USD).
        The total price should be reasonable and ideally not exceed ${budget} for a round trip (unless impossible).
        Return ONLY valid JSON in the following format:
        [
            {{"airline": "Delta", "departure": "08:00", "arrival": "11:30", "duration": 3.5, "price": 350}},
            ...
        ]
        """
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.5)
        try:
            flights = json.loads(response)
            return flights
        except:
            # Fallback mock data
            return [
                {"airline": "Mock Airlines", "departure": "09:00", "arrival": "12:00", "duration": 3.0, "price": 400},
                {"airline": "SkyHigh", "departure": "14:00", "arrival": "17:30", "duration": 3.5, "price": 320}
            ]


class HotelAgent:
    """Generates mock hotel options."""
    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    def search(self, destination: str, check_in: str, check_out: str, budget: float) -> List[Dict]:
        prompt = f"""
        You are a hotel recommendation agent. Suggest 2-3 hotels in {destination} for a stay from {check_in} to {check_out}.
        Each hotel must include: name, price per night (USD), rating (1-5), distance to city center (km).
        Total stay cost should not exceed ${budget} for the entire stay.
        Return ONLY valid JSON:
        [
            {{"name": "Grand Plaza", "price_per_night": 120, "rating": 4.5, "distance_km": 1.2}},
            ...
        ]
        """
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.5)
        try:
            hotels = json.loads(response)
            return hotels
        except:
            return [
                {"name": "Comfort Inn", "price_per_night": 90, "rating": 4.0, "distance_km": 2.0},
                {"name": "Luxury Stay", "price_per_night": 150, "rating": 4.8, "distance_km": 0.8}
            ]


class ActivityAgent:
    """Generates daily activity plans (with RAG simulation using LLM)."""
    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    def plan(self, destination: str, interests: str, start_date: str, end_date: str) -> List[Dict]:
        prompt = f"""
        You are an activity planning agent. Create a daily itinerary for {destination} from {start_date} to {end_date}.
        User interests: {interests}.
        For each day, recommend 3 activities (sightseeing, restaurants, etc.) with brief descriptions.
        Return JSON array where each object has: "day" (integer), "activities" (list of strings).
        Example:
        [
            {{"day": 1, "activities": ["Visit Eiffel Tower", "Lunch at Cafe Paris", "Seine River cruise"]}},
            ...
        ]
        """
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.7)
        try:
            activities = json.loads(response)
            return activities
        except:
            return [
                {"day": 1, "activities": ["Explore downtown", "Local food tour", "Museum visit"]},
                {"day": 2, "activities": ["Nature park", "Shopping district", "Dinner show"]}
            ]


class BudgetAgent:
    """Checks total cost and suggests alternatives if over budget."""
    @staticmethod
    def validate(flights: List[Dict], hotels: List[Dict], activities: List[Dict],
                 total_budget: float, num_nights: int) -> Dict[str, Any]:
        # Choose cheapest flight and hotel for initial check
        cheapest_flight = min(flights, key=lambda x: x['price'])
        cheapest_hotel = min(hotels, key=lambda x: x['price_per_night'])
        flight_cost = cheapest_flight['price']
        hotel_cost = cheapest_hotel['price_per_night'] * num_nights
        # Activities are considered free in this mock, but we add a small buffer
        activity_cost = 100  # symbolic cost for attraction tickets / meals
        total = flight_cost + hotel_cost + activity_cost

        within_budget = total <= total_budget
        return {
            "total_cost": total,
            "within_budget": within_budget,
            "selected_flight": cheapest_flight,
            "selected_hotel": cheapest_hotel,
            "shortfall": max(0, total - total_budget) if not within_budget else 0,
            "suggestions": "Consider cheaper hotel category or fewer days" if not within_budget else "Budget OK"
        }


class PlanningAgent:
    """Manager agent – uses reasoning to orchestrate the workflow."""
    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client
        self.flight_agent = FlightAgent(llm_client)
        self.hotel_agent = HotelAgent(llm_client)
        self.activity_agent = ActivityAgent(llm_client)

    def create_itinerary(self, user_input: Dict) -> Dict:
        # 1. Decompose request using reasoning
        decomposition_prompt = f"""
        You are the travel planning supervisor. Given user request:
        - Destination: {user_input['destination']}
        - Departure city: {user_input['departure']}
        - Start date: {user_input['start_date']}
        - End date: {user_input['end_date']}
        - Budget (USD): {user_input['budget']}
        - Interests: {user_input['interests']}

        Think step by step (reasoning) and then output a short JSON plan with keys:
        "flight_needed", "hotel_needed", "activity_needed", "num_nights".
        """
        messages = [{"role": "user", "content": decomposition_prompt}]
        reasoning_output = self.llm.reasoning_completion(messages)

        # Extract number of nights from dates
        start = datetime.strptime(user_input['start_date'], "%Y-%m-%d")
        end = datetime.strptime(user_input['end_date'], "%Y-%m-%d")
        num_nights = (end - start).days

        # 2. Call worker agents
        with st.spinner("✈️ Searching flights..."):
            flights = self.flight_agent.search(
                user_input['departure'], user_input['destination'],
                user_input['start_date'], user_input['budget'] * 0.5  # allocate ~50% to flight
            )
        with st.spinner("🏨 Finding hotels..."):
            hotels = self.hotel_agent.search(
                user_input['destination'], user_input['start_date'],
                user_input['end_date'], user_input['budget'] * 0.4
            )
        with st.spinner("🗺️ Planning daily activities..."):
            activities = self.activity_agent.plan(
                user_input['destination'], user_input['interests'],
                user_input['start_date'], user_input['end_date']
            )

        # 3. Budget validation & iteration
        budget_check = BudgetAgent.validate(flights, hotels, activities,
                                            user_input['budget'], num_nights)
        iteration_count = 0
        while not budget_check['within_budget'] and iteration_count < 2:
            # Try cheaper alternatives (simulate: choose next cheapest)
            if len(flights) > 1:
                flights = flights[1:]  # remove most expensive
            if len(hotels) > 1:
                hotels = hotels[1:]
            budget_check = BudgetAgent.validate(flights, hotels, activities,
                                                user_input['budget'], num_nights)
            iteration_count += 1

        # 4. Compile final itinerary using LLM for natural language presentation
        final_prompt = f"""
        You are an expert travel planner. Based on these selections:
        - Flight: {json.dumps(budget_check['selected_flight'])}
        - Hotel: {json.dumps(budget_check['selected_hotel'])} for {num_nights} nights
        - Daily activities: {json.dumps(activities)}
        - Total cost: ${budget_check['total_cost']} (within budget? {budget_check['within_budget']})

        Write a friendly, detailed travel itinerary. Include day‑by‑day schedule, flight details, hotel name, and a
        clear total cost summary. If near budget limit, mention suggestions.
        """
        messages = [{"role": "user", "content": final_prompt}]
        final_itinerary_text = self.llm.simple_completion(messages, temperature=0.5)

        return {
            "itinerary_text": final_itinerary_text,
            "cost_summary": budget_check,
            "activities": activities
        }


# -------------------------------
#  Streamlit App
# -------------------------------

st.set_page_config(page_title="AI Travel Planner", page_icon="✈️", layout="wide")
st.title("🧳 Multi‑Agent AI Travel Planner")
st.markdown("Your personal AI supervisor coordinates flight, hotel, activity, and budget agents.")

# Sidebar for API key
with st.sidebar:
    st.header("🔑 Configuration")
    api_key = st.text_input("OpenRouter API Key", type="password",
                            help="Get your key from https://openrouter.ai/keys")
    if api_key:
        os.environ["OPENROUTER_API_KEY"] = api_key
    st.markdown("---")
    st.caption("Using free model: `openai/gpt-oss-120b:free`")

# Main input form
with st.form("travel_form"):
    col1, col2 = st.columns(2)
    with col1:
        departure = st.text_input("Departure city", "Chicago")
        destination = st.text_input("Destination city", "Paris")
        start_date = st.date_input("Start date", datetime.now() + timedelta(days=7))
    with col2:
        end_date = st.date_input("End date", datetime.now() + timedelta(days=10))
        budget = st.number_input("Total budget (USD)", min_value=200, max_value=10000, value=1500, step=100)
        interests = st.text_area("Your interests (e.g., museums, nature, food)", "history and local cuisine")

    submitted = st.form_submit_button("✨ Plan my trip")

if submitted:
    if not api_key:
        st.error("Please provide your OpenRouter API key in the sidebar.")
        st.stop()

    # Prepare user input dict
    user_req = {
        "departure": departure,
        "destination": destination,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "budget": float(budget),
        "interests": interests
    }

    # Instantiate the planning agent with the LLM client
    llm = OpenRouterClient(api_key)
    planner = PlanningAgent(llm)

    try:
        result = planner.create_itinerary(user_req)

        st.success("✅ Your personalized travel plan is ready!")
        st.markdown("## 🗺️ Final Itinerary")
        st.markdown(result["itinerary_text"])

        with st.expander("📊 Cost Breakdown"):
            cb = result["cost_summary"]
            st.metric("Total estimated cost", f"${cb['total_cost']:.2f}")
            st.metric("Within budget?", "✅ Yes" if cb['within_budget'] else "❌ No")
            if not cb['within_budget']:
                st.warning(f"Over budget by ${cb['shortfall']:.2f}. {cb['suggestions']}")

        with st.expander("📅 Daily Activities (Raw)"):
            st.json(result["activities"])

    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        st.info("The free model may be rate‑limited. Please wait a moment and try again.")