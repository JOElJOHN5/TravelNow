import os
import re
import streamlit as st
from datetime import datetime, timedelta

import streamlit as st

from config import AppConfig
from client import OpenRouterClient
from graph_orchestrator import OrchestratorAgent


st.set_page_config(page_title="AI Travel Planner", page_icon="✈️", layout="wide")
st.title("🧳 Multi-Agent AI Travel Planner")
st.markdown("Five specialized AI agents collaborate to build your perfect trip.")

cfg = AppConfig.from_env()

# ── Sidebar ─────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔑 Configuration")
    openrouter_key = st.text_input("OpenRouter API Key",         type="password", value=cfg.openrouter_api_key)
    secondary_key = st.text_input("Secondary OpenRouter Key",    type="password", value=cfg.secondary_openrouter_api_key,help="Optional second key for reviewers & final planner (falls back to primary if empty)")
    flight_key     = st.text_input("Flight API Key (optional)",  type="password", value=cfg.flight_api_key)
    hotel_key      = st.text_input("Hotel API Key (optional)",   type="password", value=cfg.hotel_api_key)
    st.caption(f"Model: `{cfg.model}`")
    st.caption("Both flight & hotel keys are RapidAPI keys for booking-com15.p.rapidapi.com")

if openrouter_key: os.environ["OPENROUTER_API_KEY"] = openrouter_key
if flight_key:     os.environ["FLIGHT_API_KEY"]     = flight_key
if hotel_key:      os.environ["HOTEL_API_KEY"]      = hotel_key

# ── Input form ───────────────────────────────────────────────────────
with st.form("travel_form"):
    col1, col2, col3 = st.columns([1.2, 1.0, 0.8])

    with col1:
        departure   = st.text_input("Departure city",   "Chicago")
        destination = st.text_input("Destination city", "Paris")
        start_date  = st.date_input("Start date",  datetime.now() + timedelta(days=14))
    with col2:
        end_date  = st.date_input("End date",        datetime.now() + timedelta(days=21))
        budget    = st.number_input("Total budget (USD)", min_value=200, max_value=50_000, value=2_500, step=100)
        interests = st.text_area("Your interests", "history, local cuisine, art")
    submitted = st.form_submit_button("✨ Plan my trip")


# ═══════════════════════════════════════════════════════════════════════
# RENDER HELPERS
# ═══════════════════════════════════════════════════════════════════════

def _stops_badge(num_stops: int, stops_label: str) -> str:
    color = "green" if num_stops == 0 else "orange" if num_stops == 1 else "red"
    return f":{color}[{stops_label}]"


def _render_legs(legs: list) -> None:
    """Render per-leg table rows inside an expanded flight card."""
    if not legs:
        return
    for leg in legs:
        with st.container(border=False):
            cols = st.columns([0.5, 2.5, 2.5, 1.5, 2])
            with cols[0]:
                st.caption(f"Leg {leg.get('leg_number', '?')}")
                st.markdown(f"`{leg.get('flight_number', 'N/A')}`")
            with cols[1]:
                st.caption("From")
                st.markdown(
                    f"**{leg.get('origin_code', '')}** {leg.get('origin_city', '')}  \n"
                    f"*{leg.get('origin_name', '')}*  \n"
                    f"🛫 **{leg.get('departure_time', '')}** · {leg.get('departure_date', '')}"
                )
            with cols[2]:
                st.caption("To")
                st.markdown(
                    f"**{leg.get('destination_code', '')}** {leg.get('destination_city', '')}  \n"
                    f"*{leg.get('destination_name', '')}*  \n"
                    f"🛬 **{leg.get('arrival_time', '')}** · {leg.get('arrival_date', '')}"
                )
            with cols[3]:
                st.caption("Flight time")
                st.markdown(f"⏱ {leg.get('duration', 'N/A')}")
            with cols[4]:
                st.caption("Airline")
                st.markdown(leg.get("airline", "N/A"))

        layover = leg.get("layover_after")
        if layover:
            st.info(
                f"⏳ **Layover · {layover}** at "
                f"{leg.get('destination_name', '')} "
                f"({leg.get('destination_code', '')}) — {leg.get('destination_city', '')}"
            )


def _render_direction(seg: dict, direction_label: str, arrow: str) -> None:
    """Render one direction (outbound or return) header + leg table."""
    if not seg:
        st.caption(f"{direction_label}: data not available")
        return

    col_a, col_b, col_c, col_d = st.columns([2, 3, 2, 1.5])
    with col_a:
        st.markdown(f"**{direction_label}**")
        st.caption(seg.get("departure_date", ""))
    with col_b:
        st.markdown(
            f"🛫 **{seg.get('departure_time', 'N/A')}** &nbsp;{arrow}&nbsp; "
            f"🛬 **{seg.get('arrival_time', 'N/A')}**"
        )
        if seg.get("arrival_date", "") != seg.get("departure_date", ""):
            st.caption(f"Arrives {seg.get('arrival_date', '')}")
    with col_c:
        st.markdown(f"⏱ **{seg.get('total_duration', 'N/A')}**")
    with col_d:
        st.markdown(_stops_badge(seg.get("num_stops", 0), seg.get("stops_label", "N/A")))

    legs = seg.get("legs", [])
    if legs:
        with st.expander(f"Show {direction_label.lower()} leg detail ({len(legs)} leg{'s' if len(legs) > 1 else ''})", expanded=len(legs) > 1):
            _render_legs(legs)


def render_flight_card(flight: dict, is_recommended: bool = False) -> None:
    """Full flight card with outbound AND return breakdowns."""
    with st.container(border=True):
        # ── Top header row ──
        hcols = st.columns([3, 2, 1.5])
        with hcols[0]:
            if is_recommended:
                st.success("✅ RECOMMENDED")
            st.markdown(f"### {flight.get('operating_airlines', flight.get('airline', 'N/A'))}")
            st.caption(
                f"Flight(s): `{flight.get('flight_numbers', 'N/A')}`  ·  "
                f"{flight.get('cabin_class', 'Economy')}  ·  "
                f"{flight.get('origin', '')} ({flight.get('origin_code', '')}) "
                f"↔ {flight.get('destination', '')} ({flight.get('destination_code', '')})"
            )
        with hcols[1]:
            st.metric("Round-trip price", f"${flight.get('price', 0):,.2f}")
        with hcols[2]:
            # Quick non-stop/stops indicator for outbound
            out = flight.get("outbound") or {}
            if out:
                st.markdown(_stops_badge(out.get("num_stops", 0), out.get("stops_label", "")))

        st.markdown("---")

        # ── Outbound ──
        outbound = flight.get("outbound")
        # Fallback: build outbound from top-level fields for older dicts
        if not outbound:
            outbound = {
                "departure_time":  flight.get("departure_time", "N/A"),
                "arrival_time":    flight.get("arrival_time", "N/A"),
                "departure_date":  "N/A",
                "arrival_date":    "N/A",
                "total_duration":  flight.get("total_duration", flight.get("duration", "N/A")),
                "num_stops":       flight.get("num_stops", 0),
                "stops_label":     flight.get("stops_label", "N/A"),
                "legs":            flight.get("legs", []),
            }
        _render_direction(outbound, "✈️ Outbound", "→")

        # ── Return ──
        inbound = flight.get("return")
        if inbound:
            st.markdown("---")
            _render_direction(inbound, "🔄 Return", "→")
        else:
            st.markdown("---")
            st.caption("ℹ️ Return segment data not available for this option.")


def render_hotel_card(hotel: dict, is_recommended: bool = False, rank_label: str = "") -> None:
    """Detailed hotel card with all fields from the new schema."""
    with st.container(border=True):
        hcols = st.columns([3, 2, 1.5])
        with hcols[0]:
            if is_recommended:
                st.success(f"🏆 BEST VALUE PICK{' · ' + rank_label if rank_label else ''}")
            stars = hotel.get("stars", 0)
            star_str = "★" * int(stars) + "☆" * (5 - int(stars)) if stars else "N/A"
            st.markdown(f"### {hotel.get('name', 'N/A')}")
            st.caption(f"{star_str}  ·  {hotel.get('neighbourhood', '')}  ·  {hotel.get('distance_from_centre', '')}")
        with hcols[1]:
            score   = hotel.get("review_score", 0)
            label   = hotel.get("review_label", "")
            count   = hotel.get("review_count", 0)
            color   = "green" if score >= 8.5 else "orange" if score >= 7.0 else "red"
            st.markdown(f"**Score:** :{color}[{score} — {label}]")
            st.caption(f"{count:,} reviews")
        with hcols[2]:
            pn = hotel.get("price_per_night", 0)
            tp = hotel.get("total_price", 0)
            st.metric("Per night", f"${pn:,.2f}")
            st.caption(f"Total: **${tp:,.2f}** ({hotel.get('num_nights', 0)} nights)")

        # Details row
        st.markdown("---")
        dcols = st.columns(4)
        with dcols[0]:
            st.caption("Check-in")
            st.markdown(f"From **{hotel.get('checkin_from', 'N/A')}** (until {hotel.get('checkin_until', 'N/A')})")
        with dcols[1]:
            st.caption("Check-out")
            st.markdown(f"Until **{hotel.get('checkout_until', 'N/A')}** (from {hotel.get('checkout_from', 'N/A')})")
        with dcols[2]:
            st.caption("Free cancellation")
            fc = hotel.get("free_cancellation", False)
            st.markdown(":green[✔ Yes]" if fc else ":red[✘ No]")
        with dcols[3]:
            orig = hotel.get("original_price")
            if orig and orig > hotel.get("total_price", 0):
                discount = round((1 - hotel["total_price"] / orig) * 100)
                st.caption("Discount")
                st.markdown(f":green[{discount}% off]  ~~${orig:,.2f}~~")
            elif hotel.get("is_preferred"):
                st.caption("Badge")
                st.markdown(":blue[⭐ Preferred]")


# ═══════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════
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

    llm_primary   = OpenRouterClient(api_key=openrouter_key, model=cfg.model)
    llm_secondary = OpenRouterClient(api_key=secondary_key, model=cfg.secondary_model if secondary_key else cfg.model )
    planner = OrchestratorAgent(llm_primary, llm_secondary, flight_api_key=flight_key, hotel_api_key=hotel_key)
    status  = st.empty()

    try:
        result = planner.create_itinerary(user_req, progress_cb=lambda m: status.info(m))
        status.empty()
        st.success("✅ Your personalised travel plan is ready!")

        # ── TAB LAYOUT ──────────────────────────────────────────────
        tab_flights, tab_hotels, tab_itinerary, tab_budget, tab_raw = st.tabs([
            "✈️ Flights", "🏨 Hotels", "🗺️ Itinerary", "📊 Budget", "📋 Raw Data"
        ])

        # ─── FLIGHTS TAB ─────────────────────────────────────────────
        with tab_flights:
            st.markdown("### All Available Flights")
            st.caption("Sorted cheapest-first · Both outbound and return legs shown · Recommended option highlighted")

            all_flights     = result.get("all_flights", [])
            selected_flight = result.get("selected_flight", {})
            sel_fn          = selected_flight.get("flight_numbers", "")

            if not all_flights:
                st.warning("No flight data available.")
            else:
                for flight in all_flights:
                    is_rec = flight.get("flight_numbers", "") == sel_fn
                    render_flight_card(flight, is_recommended=is_rec)

        # ─── HOTELS TAB ──────────────────────────────────────────────
        with tab_hotels:
            st.markdown("### All Available Hotels")
            st.caption("Sorted by best-value score (rating² ÷ price) · Best-value pick highlighted")

            all_hotels     = result.get("all_hotels", [])
            selected_hotel = result.get("selected_hotel", {})
            sel_hid        = selected_hotel.get("id", selected_hotel.get("name", ""))

            if not all_hotels:
                st.warning("No hotel data available.")
            else:
                for i, hotel in enumerate(all_hotels):
                    hid    = hotel.get("id", hotel.get("name", ""))
                    is_rec = (hid == sel_hid)
                    rank   = f"#{i + 1} best value" if i == 0 else ""
                    render_hotel_card(hotel, is_recommended=is_rec, rank_label=rank)

        # ─── ITINERARY TAB ───────────────────────────────────────────
        with tab_itinerary:
            st.markdown("### Full Travel Itinerary")
            text = result.get("itinerary_text", "")
            # Extra safety: strip any leftover HTML tags
            text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
            text = re.sub(r"<[^>]+>", "", text)
            st.markdown(text)

        # ─── BUDGET TAB ──────────────────────────────────────────────
        with tab_budget:
            cb = result["cost_summary"]
            st.markdown("### Cost Breakdown")
            mc = st.columns(4)
            mc[0].metric("✈️ Flights",    f"${cb.get('flight_cost',   0):,.2f}")
            mc[1].metric("🏨 Hotel",      f"${cb.get('hotel_cost',    0):,.2f}")
            mc[2].metric("🗺️ Activities", f"${cb.get('activity_cost', 0):,.2f}")
            mc[3].metric("💰 Total",      f"${cb['total_cost']:,.2f}")

            remaining = user_req["budget"] - cb["total_cost"]
            if cb["within_budget"]:
                st.success(f"✅ Within budget · ${remaining:,.2f} remaining from your ${user_req['budget']:,.2f} budget")
            else:
                st.error(f"❌ Over budget by ${cb['shortfall']:,.2f} · {cb.get('suggestions', '')}")

            # Visual bar
            pct = min(cb["total_cost"] / user_req["budget"], 1.0)
            st.progress(pct, text=f"{pct*100:.1f}% of budget used")

        # ─── RAW DATA TAB ────────────────────────────────────────────
        with tab_raw:
            with st.expander("📅 Daily Activities (JSON)"):
                st.json(result["activities"])
            with st.expander("✈️ All Flights (JSON)"):
                st.json(result.get("all_flights", []))
            with st.expander("🏨 All Hotels (JSON)"):
                st.json(result.get("all_hotels", []))

    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.info("The free model may be rate-limited. Please wait a moment and try again.")