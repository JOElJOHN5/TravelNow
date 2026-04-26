import os
import streamlit as st
from datetime import datetime, timedelta

from config import AppConfig
from client import OpenRouterClient
from planner import PlanningAgent


st.set_page_config(page_title="AI Travel Planner", page_icon="✈️", layout="wide")
st.title("🧳 Multi-Agent AI Travel Planner")
st.markdown("Your AI supervisor coordinates flight, hotel, activity, and budget agents.")

cfg = AppConfig.from_env()

with st.sidebar:
    st.header("🔑 Configuration")
    openrouter_key = st.text_input("OpenRouter API Key", type="password", value=cfg.openrouter_api_key)
    flight_key = st.text_input("Flight API Key (optional for now)", type="password", value=cfg.flight_api_key)
    hotel_key = st.text_input("Hotel API Key (optional for now)", type="password", value=cfg.hotel_api_key)
    st.caption("Model: `openai/gpt-oss-120b:free`")

if openrouter_key:
    os.environ["OPENROUTER_API_KEY"] = openrouter_key
if flight_key:
    os.environ["FLIGHT_API_KEY"] = flight_key
if hotel_key:
    os.environ["HOTEL_API_KEY"] = hotel_key

with st.form("travel_form"):
    col1, col2 = st.columns(2)
    with col1:
        departure = st.text_input("Departure city", "Chicago")
        destination = st.text_input("Destination city", "Paris")
        start_date = st.date_input("Start date", datetime.now() + timedelta(days=7))
    with col2:
        end_date = st.date_input("End date", datetime.now() + timedelta(days=10))
        budget = st.number_input("Total budget (USD)", min_value=200, max_value=10000, value=1500, step=100)
        interests = st.text_area("Your interests", "history and local cuisine")

    submitted = st.form_submit_button("✨ Plan my trip")

if submitted:
    if not openrouter_key:
        st.error("Please provide your OpenRouter API key in the sidebar.")
        st.stop()

    user_req = {
        "departure": departure,
        "destination": destination,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "budget": float(budget),
        "interests": interests,
    }

    llm = OpenRouterClient(api_key=openrouter_key, model=cfg.model)
    planner = PlanningAgent(llm, flight_api_key=flight_key, hotel_api_key=hotel_key)

    status = st.empty()
    try:
        result = planner.create_itinerary(user_req, progress_cb=lambda m: status.info(m))
        status.empty()

        st.success("✅ Your personalized travel plan is ready!")
        st.markdown("## 🗺️ Final Itinerary")
        st.markdown(result["itinerary_text"])

        with st.expander("📊 Cost Breakdown"):
            cb = result["cost_summary"]
            st.metric("Total estimated cost", f"${cb['total_cost']:.2f}")
            st.metric("Within budget?", "✅ Yes" if cb["within_budget"] else "❌ No")
            if not cb["within_budget"]:
                st.warning(f"Over budget by ${cb['shortfall']:.2f}. {cb['suggestions']}")

        with st.expander("📅 Daily Activities (Raw)"):
            st.json(result["activities"])
    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        st.info("The free model may be rate-limited. Please wait and try again.")