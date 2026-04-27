import os
from datetime import datetime, timedelta

import streamlit as st

from config import AppConfig
from client import OpenRouterClient
from planner import PlanningAgent


st.set_page_config(page_title="AI Travel Planner", page_icon="✈️", layout="wide")
cfg = AppConfig.from_env()

with st.sidebar:
    st.header("🔑 Configuration")
    openrouter_key = st.text_input("OpenRouter API Key", type="password", value=cfg.openrouter_api_key)
    flight_key = st.text_input("Flight API Key (optional)", type="password", value=cfg.flight_api_key)
    hotel_key = st.text_input("Hotel API Key (optional)", type="password", value=cfg.hotel_api_key)
    st.caption(f"Model: `{cfg.model}`")

if openrouter_key:
    os.environ["OPENROUTER_API_KEY"] = openrouter_key
if flight_key:
    os.environ["FLIGHT_API_KEY"] = flight_key
if hotel_key:
    os.environ["HOTEL_API_KEY"] = hotel_key

st.markdown(
    """
    <style>
    .stApp { background: #f5f7fb; }

    .top-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.4rem 0 0.8rem 0;
        margin-bottom: 0.6rem;
    }

    .brand {
        font-size: 2rem;
        font-weight: 900;
        color: #153b7a;
        letter-spacing: -0.03em;
    }
    .brand span { color: #e11d48; }

    .nav-links {
        display: flex;
        gap: 0.8rem;
        flex-wrap: wrap;
        color: #334155;
        font-weight: 600;
        font-size: 0.95rem;
    }

    .hero {
        position: relative;
        min-height: 360px;
        border-radius: 24px;
        padding: 3rem 2rem 5.5rem 2rem;
        overflow: hidden;
        box-shadow: 0 16px 40px rgba(15, 23, 42, 0.18);
        color: white;
    }

    /* Slider background */
    .hero-slides {
        position: absolute;
        inset: 0;
        z-index: 0;
    }
    .hero-slide {
        position: absolute;
        inset: 0;
        background-size: cover;
        background-position: center;
        opacity: 0;
        transform: scale(1.03);
        animation: heroFade 15s infinite; /* revert from 30s */
    }
    .hero-slide::after {
        content: "";
        position: absolute;
        inset: 0;
        background: linear-gradient(90deg, rgba(8,47,73,.62), rgba(37,99,235,.28));
    }
    .hero-slide.slide1 {
        background-image: url("https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1800&q=80");
        animation-delay: 0s;
    }
    .hero-slide.slide2 {
        background-image: url("https://images.unsplash.com/photo-1519046904884-53103b34b206?auto=format&fit=crop&w=1800&q=80");
        animation-delay: 5s;
    }
    .hero-slide.slide3 {
        background-image: url("https://images.unsplash.com/photo-1473116763249-2faaef81ccda?auto=format&fit=crop&w=1800&q=80");
        animation-delay: 10s;
    }
    @keyframes heroFade {
        0% { opacity: 0; }
        8% { opacity: 1; }
        33% { opacity: 1; }
        41% { opacity: 0; }
        100% { opacity: 0; }
    }

    .hero-content { position: relative; z-index: 1; }
    .hero h1 {
        font-size: clamp(2rem, 4vw, 4rem);
        line-height: 1.05;
        margin: 0;
        font-weight: 900;
        text-shadow: 0 2px 12px rgba(0,0,0,.28);
    }
    .hero p {
        margin-top: 0.8rem;
        font-size: 1.05rem;
        max-width: 760px;
        color: rgba(255,255,255,.94);
    }

    .pill-row {
        display: flex;
        gap: 0.55rem;
        flex-wrap: wrap;
        margin-top: 1.4rem;
    }
    .pill {
        background: rgba(255,255,255,.18);
        border: 1px solid rgba(255,255,255,.25);
        color: white;
        border-radius: 999px;
        padding: 0.4rem 0.75rem;
        font-size: 0.88rem;
        font-weight: 700;
        backdrop-filter: blur(8px);
    }

    .section-title {
        font-size: 1.35rem;
        font-weight: 900;
        color: #0f172a;
        margin: 1rem 0 0.7rem 0;
    }
    .subtle { color: #64748b; font-size: 0.95rem; }

    .chip {
        display: inline-block;
        padding: 0.45rem 0.8rem;
        border-radius: 999px;
        background: #eaf2ff;
        color: #1d4ed8;
        font-weight: 700;
        margin-right: 0.45rem;
        margin-bottom: 0.45rem;
        border: 1px solid #cfe0ff;
    }

    .promo-strip {
        background: linear-gradient(90deg, #dbeafe, #eff6ff);
        border: 1px solid #cfe0ff;
        color: #1e3a8a;
        padding: 0.8rem 1rem;
        border-radius: 16px;
        margin: 1rem 0 1.25rem 0;
        font-weight: 600;
    }

    .section-card {
        background: white;
        border: 1px solid #e5eaf2;
        border-radius: 18px;
        padding: 1rem;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }

    .flight-card {
        border: 1px solid #dbe5f0;
        border-radius: 18px;
        background: white;
        padding: 0.95rem 1rem;
        margin-bottom: 1rem;
        box-shadow: 0 6px 18px rgba(15, 23, 42, 0.05);
    }
    .flight-price {
        font-size: 1.7rem;
        font-weight: 900;
        color: #0f766e;
    }
    .rec-badge {
        display: inline-block;
        background: #dcfce7;
        color: #166534;
        border: 1px solid #86efac;
        padding: 0.25rem 0.6rem;
        border-radius: 999px;
        font-size: 0.82rem;
        font-weight: 800;
        margin-bottom: 0.55rem;
    }

    .stButton > button,
    .stFormSubmitButton > button {
        background: linear-gradient(90deg, #2563eb, #06b6d4);
        color: white;
        border: none;
        border-radius: 14px;
        font-weight: 800;
        padding: 0.65rem 1rem;
    }
    .stButton > button:hover,
    .stFormSubmitButton > button:hover {
        filter: brightness(1.03);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="top-bar">
        <div class="brand"><span>Tr</span>avelAI</div>
        <div class="nav-links">
            <div>Stays</div>
            <div>Flights</div>
            <div>Cars</div>
            <div>Packages</div>
            <div>Things to do</div>
        </div>
    </div>

    <div class="hero">
        <div class="hero-slides">
            <div class="hero-slide slide1"></div>
            <div class="hero-slide slide2"></div>
            <div class="hero-slide slide3"></div>
        </div>
        <div class="hero-content">
            <h1>The one place to plan your next trip</h1>
            <p>
                Search a destination, choose your dates, and let your AI travel agents build an itinerary
                with flights, hotels, activities, and budget estimates.
            </p>
            <div class="pill-row">
                <span class="pill">🌴 Beaches</span>
                <span class="pill">🏙️ City breaks</span>
                <span class="pill">🍽️ Food trips</span>
                <span class="pill">🧭 Adventure</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.form("travel_form"):
    col1, col2, col3 = st.columns([1.2, 1.0, 0.8])

    with col1:
        departure = st.text_input("From", "Chicago")
        destination = st.text_input("Where to?", "Paris")

    with col2:
        start_date = st.date_input("Check-in / Start date", datetime.now() + timedelta(days=7))
        end_date = st.date_input("Check-out / End date", datetime.now() + timedelta(days=10))

    with col3:
        budget = st.number_input("Budget (USD)", min_value=200, max_value=50_000, value=1_500, step=100)
        interests = st.text_input("Interests", "beaches, history, and local food")

    submitted = st.form_submit_button("🔎 Search")

st.markdown('<div class="promo-strip">Book early and save — plan ahead to get better options and stay within budget.</div>', unsafe_allow_html=True)

st.markdown("### 🌴 Vacation Inspiration")
st.markdown('<div class="subtle">A few bright destinations to match the Expedia/Trivago-style look.</div>', unsafe_allow_html=True)

img1, img2, img3 = st.columns(3)
with img1:
    st.image(
        "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&q=80",
        caption="Tropical beach escape",
        use_container_width=True,
    )
with img2:
    st.image(
        "https://images.unsplash.com/photo-1519046904884-53103b34b206?auto=format&fit=crop&w=1200&q=80",
        caption="Oceanfront resort",
        use_container_width=True,
    )
with img3:
    st.image(
        "https://images.unsplash.com/photo-1473116763249-2faaef81ccda?auto=format&fit=crop&w=1200&q=80",
        caption="Sunset island getaway",
        use_container_width=True,
    )

def render_flight_card(flight: dict, is_recommended: bool = False) -> None:
    with st.container():
        st.markdown('<div class="flight-card">', unsafe_allow_html=True)
        if is_recommended:
            st.markdown('<div class="rec-badge">RECOMMENDED</div>', unsafe_allow_html=True)

        c1, c2, c3, c4 = st.columns([2.2, 2.3, 1.7, 1])
        with c1:
            st.markdown(f"**{flight.get('operating_airlines', flight.get('airline', 'N/A'))}**")
            st.caption(f"Flight(s): {flight.get('flight_numbers', 'N/A')} · {flight.get('cabin_class', 'Economy')}")
        with c2:
            st.markdown("**Departure → Arrival**")
            st.write(f"🛫 {flight.get('departure_time', 'N/A')} → 🛬 {flight.get('arrival_time', 'N/A')}")
            st.caption(
                f"{flight.get('origin', '')} ({flight.get('origin_code', '')}) → "
                f"{flight.get('destination', '')} ({flight.get('destination_code', '')})"
            )
        with c3:
            st.markdown("**Duration / Stops**")
            st.write(f"⏱ {flight.get('total_duration', flight.get('duration', 'N/A'))}")
            stops_label = flight.get("stops_label", str(flight.get("num_stops", "N/A")))
            st.write(stops_label)
        with c4:
            st.markdown("**Price**")
            st.markdown(f'<div class="flight-price">${flight.get("price", 0):,.2f}</div>', unsafe_allow_html=True)
            st.caption("round-trip")

        legs = flight.get("legs", [])
        if legs:
            st.markdown("---")
            st.markdown("**Leg-by-leg breakdown**")
            for leg in legs:
                layover = leg.get("layover_after")
                l1, l2, l3, l4, l5 = st.columns([1, 3, 3, 1.5, 1.5])
                with l1:
                    st.caption(f"Leg {leg.get('leg_number', '?')}")
                    st.write(leg.get("flight_number", "N/A"))
                with l2:
                    st.caption("From")
                    st.write(f"**{leg.get('origin_code', '')}** — {leg.get('origin_city', '')}")
                    st.caption(leg.get("origin_name", ""))
                    st.write(f"🛫 {leg.get('departure_time', 'N/A')}")
                with l3:
                    st.caption("To")
                    st.write(f"**{leg.get('destination_code', '')}** — {leg.get('destination_city', '')}")
                    st.caption(leg.get("destination_name", ""))
                    st.write(f"🛬 {leg.get('arrival_time', 'N/A')}")
                with l4:
                    st.caption("Flight time")
                    st.write(leg.get("duration", "N/A"))
                with l5:
                    st.caption("Airline")
                    st.write(leg.get("airline", "N/A"))

                if layover:
                    st.info(
                        f"⏳ Layover in {leg.get('destination_city', 'connecting city')}: {layover}"
                    )

        st.markdown("</div>", unsafe_allow_html=True)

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

    # Keeps Streamlit's built-in loading animation.
    status = st.empty()
    try:
        result = planner.create_itinerary(user_req, progress_cb=lambda m: status.info(m))
        status.empty()

        st.success("✅ Your personalized travel plan is ready!")

        st.markdown("## ✈️ Flight Options")
        st.caption("Cheapest options first. The recommended option is highlighted.")

        all_flights = result.get("all_flights", [])
        selected_flight = result.get("selected_flight", {})
        selected_fn = selected_flight.get("flight_numbers", "")

        for flight in all_flights:
            is_rec = flight.get("flight_numbers", "") == selected_fn
            render_flight_card(flight, is_recommended=is_rec)

        st.markdown("## 🗺️ Full Itinerary")
        st.markdown(result["itinerary_text"])

        with st.expander("📊 Cost Breakdown", expanded=True):
            cb = result["cost_summary"]
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Flights", f"${cb.get('flight_cost', 0):.2f}")
            c2.metric("Hotel", f"${cb.get('hotel_cost', 0):.2f}")
            c3.metric("Activities", f"${cb.get('activity_cost', 0):.2f}")
            c4.metric("Total", f"${cb.get('total_cost', 0):.2f}")

            if cb.get("within_budget"):
                st.success(f"✅ Within budget (${user_req['budget']:.2f})")
            else:
                st.warning(
                    f"❌ Over budget by ${cb.get('shortfall', 0):.2f}. "
                    f"{cb.get('suggestions', '')}"
                )

        with st.expander("📅 Daily Activities (raw JSON)"):
            st.json(result["activities"])

    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.info("The free model may be rate-limited. Please wait a moment and try again.")