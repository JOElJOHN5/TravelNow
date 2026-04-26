import os
import streamlit as st
from datetime import datetime, timedelta

from config import AppConfig
from client import OpenRouterClient
from planner import PlanningAgent


# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="AI Travel Planner", page_icon="✈️", layout="wide")
st.title("🧳 Multi-Agent AI Travel Planner")
st.markdown("Your AI supervisor coordinates flight, hotel, activity, and budget agents.")

cfg = AppConfig.from_env()

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔑 Configuration")
    openrouter_key = st.text_input("OpenRouter API Key", type="password", value=cfg.openrouter_api_key)
    flight_key     = st.text_input("Flight API Key (optional)", type="password", value=cfg.flight_api_key)
    hotel_key      = st.text_input("Hotel API Key (optional)",  type="password", value=cfg.hotel_api_key)
    st.caption(f"Model: `{cfg.model}`")

if openrouter_key:
    os.environ["OPENROUTER_API_KEY"] = openrouter_key
if flight_key:
    os.environ["FLIGHT_API_KEY"] = flight_key
if hotel_key:
    os.environ["HOTEL_API_KEY"] = hotel_key

# ── Input form ─────────────────────────────────────────────────────────────────
with st.form("travel_form"):
    col1, col2 = st.columns(2)
    with col1:
        departure   = st.text_input("Departure city",   "Chicago")
        destination = st.text_input("Destination city", "Paris")
        start_date  = st.date_input("Start date",  datetime.now() + timedelta(days=7))
    with col2:
        end_date  = st.date_input("End date",    datetime.now() + timedelta(days=10))
        budget    = st.number_input("Total budget (USD)", min_value=200, max_value=50_000, value=1_500, step=100)
        interests = st.text_area("Your interests", "history and local cuisine")

    submitted = st.form_submit_button("✨ Plan my trip")


# ── Helper: render one flight as a Streamlit card ─────────────────────────────
def render_flight_card(flight: dict, is_recommended: bool = False) -> None:
    """Display a single flight with every available detail."""
    border_color = "#2ea44f" if is_recommended else "#444"
    label        = "✅ **RECOMMENDED**" if is_recommended else ""

    with st.container(border=True):
        # Header row
        header_cols = st.columns([3, 2, 2, 1])
        with header_cols[0]:
            if label:
                st.success(label)
            st.markdown(f"**{flight.get('operating_airlines', flight.get('airline', 'N/A'))}**")
            st.caption(f"Flight(s): `{flight.get('flight_numbers', 'N/A')}`  |  {flight.get('cabin_class', 'Economy')}")
        with header_cols[1]:
            st.markdown("**Departure → Arrival**")
            st.markdown(
                f"🛫 **{flight.get('departure_time', 'N/A')}** &nbsp;→&nbsp; "
                f"🛬 **{flight.get('arrival_time', 'N/A')}**"
            )
            st.caption(
                f"{flight.get('origin', '')} ({flight.get('origin_code', '')}) → "
                f"{flight.get('destination', '')} ({flight.get('destination_code', '')})"
            )
        with header_cols[2]:
            st.markdown("**Duration &nbsp;|&nbsp; Stops**")
            st.markdown(f"⏱ {flight.get('total_duration', flight.get('duration', 'N/A'))}")
            stops_label = flight.get("stops_label", str(flight.get("num_stops", "N/A")))
            stops_color = "green" if flight.get("num_stops", 1) == 0 else "orange"
            st.markdown(f":{stops_color}[{stops_label}]")
        with header_cols[3]:
            st.markdown("**Price**")
            st.markdown(f"### ${flight.get('price', 0):,.2f}")
            st.caption("round-trip")

        # Per-leg breakdown (only if more than one leg or explicitly provided)
        legs = flight.get("legs", [])
        if legs:
            st.markdown("---")
            st.markdown("**Leg-by-leg breakdown:**")
            for leg in legs:
                layover = leg.get("layover_after")
                leg_cols = st.columns([1, 3, 3, 2, 2])
                with leg_cols[0]:
                    st.caption(f"Leg {leg.get('leg_number', '?')}")
                    st.markdown(f"`{leg.get('flight_number', 'N/A')}`")
                with leg_cols[1]:
                    st.caption("From")
                    st.markdown(
                        f"**{leg.get('origin_code', '')}** — {leg.get('origin_city', '')}  \n"
                        f"*{leg.get('origin_name', '')}*"
                    )
                    st.markdown(f"🛫 **{leg.get('departure_time', 'N/A')}**")
                with leg_cols[2]:
                    st.caption("To")
                    st.markdown(
                        f"**{leg.get('destination_code', '')}** — {leg.get('destination_city', '')}  \n"
                        f"*{leg.get('destination_name', '')}*"
                    )
                    st.markdown(f"🛬 **{leg.get('arrival_time', 'N/A')}**")
                with leg_cols[3]:
                    st.caption("Flight time")
                    st.markdown(f"⏱ {leg.get('duration', 'N/A')}")
                with leg_cols[4]:
                    st.caption("Airline")
                    st.markdown(leg.get("airline", "N/A"))

                if layover:
                    st.info(
                        f"⏳ **Layover in {leg.get('destination_city', 'connecting city')}: "
                        f"{layover}** — connection at {leg.get('destination_name', '')} "
                        f"({leg.get('destination_code', '')})"
                    )


# ── Main logic ─────────────────────────────────────────────────────────────────
if submitted:
    if not openrouter_key:
        st.error("Please provide your OpenRouter API key in the sidebar.")
        st.stop()

    user_req = {
        "departure":   departure,
        "destination": destination,
        "start_date":  start_date.strftime("%Y-%m-%d"),
        "end_date":    end_date.strftime("%Y-%m-%d"),
        "budget":      float(budget),
        "interests":   interests,
    }

    llm     = OpenRouterClient(api_key=openrouter_key, model=cfg.model)
    planner = PlanningAgent(llm, flight_api_key=flight_key, hotel_api_key=hotel_key)

    status = st.empty()
    try:
        result = planner.create_itinerary(user_req, progress_cb=lambda m: status.info(m))
        status.empty()

        st.success("✅ Your personalised travel plan is ready!")

        # ── Section 1: All flights ─────────────────────────────────────────────
        st.markdown("## ✈️ All Available Flights")
        st.caption("Sorted cheapest-first. The recommended option is highlighted.")

        all_flights     = result.get("all_flights", [])
        selected_flight = result.get("selected_flight", {})
        selected_fn     = selected_flight.get("flight_numbers", "")

        for flight in all_flights:
            is_rec = flight.get("flight_numbers", "") == selected_fn
            render_flight_card(flight, is_recommended=is_rec)

        # ── Section 2: Full itinerary text ─────────────────────────────────────
        st.markdown("---")
        st.markdown("## 🗺️ Full Itinerary")
        st.markdown(result["itinerary_text"])

        # ── Section 3: Cost breakdown ──────────────────────────────────────────
        with st.expander("📊 Cost Breakdown", expanded=True):
            cb = result["cost_summary"]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Flights",    f"${cb.get('flight_cost', 0):.2f}")
            c2.metric("Hotel",      f"${cb.get('hotel_cost', 0):.2f}")
            c3.metric("Activities", f"${cb.get('activity_cost', 0):.2f}")
            c4.metric("Total",      f"${cb['total_cost']:.2f}")

            if cb["within_budget"]:
                st.success(f"✅ Within budget (${user_req['budget']:.2f})")
            else:
                st.warning(
                    f"❌ Over budget by ${cb['shortfall']:.2f}. "
                    f"{cb.get('suggestions', '')}"
                )

        # ── Section 4: Raw activity data ───────────────────────────────────────
        with st.expander("📅 Daily Activities (raw JSON)"):
            st.json(result["activities"])

    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.info("The free model may be rate-limited. Please wait a moment and try again.")