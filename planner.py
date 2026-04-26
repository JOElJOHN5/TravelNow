import json
from datetime import datetime
from typing import Dict, Callable, Optional

from client import OpenRouterClient
from agents import FlightAgent, HotelAgent, ActivityAgent, BudgetAgent


class PlanningAgent:
    """Manager agent – orchestrates worker agents."""
    def __init__(self, llm_client: OpenRouterClient, flight_api_key: str = "", hotel_api_key: str = ""):
        self.llm = llm_client
        self.flight_agent = FlightAgent(llm_client, api_key=flight_api_key)
        self.hotel_agent = HotelAgent(llm_client, api_key=hotel_api_key)
        self.activity_agent = ActivityAgent(llm_client)

    def create_itinerary(self, user_input: Dict, progress_cb: Optional[Callable[[str], None]] = None) -> Dict:
        def progress(msg: str) -> None:
            if progress_cb:
                progress_cb(msg)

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
        _ = self.llm.reasoning_completion([{"role": "user", "content": decomposition_prompt}])

        start = datetime.strptime(user_input["start_date"], "%Y-%m-%d")
        end = datetime.strptime(user_input["end_date"], "%Y-%m-%d")
        num_nights = (end - start).days

        progress("✈️ Searching flights...")
        flights = self.flight_agent.search(
            user_input["departure"],
            user_input["destination"],
            user_input["start_date"],
            user_input["budget"] * 0.5,
        )

        progress("🏨 Finding hotels...")
        hotels = self.hotel_agent.search(
            user_input["destination"],
            user_input["start_date"],
            user_input["end_date"],
            user_input["budget"] * 0.4,
        )

        progress("🗺️ Planning daily activities...")
        activities = self.activity_agent.plan(
            user_input["destination"],
            user_input["interests"],
            user_input["start_date"],
            user_input["end_date"],
        )

        budget_check = BudgetAgent.validate(flights, hotels, activities, user_input["budget"], num_nights)

        iteration_count = 0
        while not budget_check["within_budget"] and iteration_count < 2:
            if len(flights) > 1:
                flights = flights[1:]
            if len(hotels) > 1:
                hotels = hotels[1:]
            budget_check = BudgetAgent.validate(flights, hotels, activities, user_input["budget"], num_nights)
            iteration_count += 1

        final_prompt = f"""
        You are an expert travel planner. Based on these selections:
        - Flight: {json.dumps(budget_check['selected_flight'])}
        - Hotel: {json.dumps(budget_check['selected_hotel'])} for {num_nights} nights
        - Daily activities: {json.dumps(activities)}
        - Total cost: ${budget_check['total_cost']} (within budget? {budget_check['within_budget']})

        Write a friendly, detailed travel itinerary. Include day-by-day schedule, flight details, hotel name,
        and a clear total cost summary. If near budget limit, mention suggestions.
        """
        final_text = self.llm.simple_completion([{"role": "user", "content": final_prompt}], temperature=0.5)

        return {
            "itinerary_text": final_text,
            "cost_summary": budget_check,
            "activities": activities,
        }