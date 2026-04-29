"""
TripMate AI — Vibrant Streamlit Frontend
Run with:  streamlit run app.py
"""
import os
import re
import streamlit as st
from datetime import datetime, timedelta

# These are your project modules — keep them next to this file.
from config import AppConfig
from client import OpenRouterClient
from graph_orchestrator import OrchestratorAgent


st.set_page_config(
    page_title="TripMate AI — Travel Planner",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ============================================================================
# VIBRANT NEON STYLING (DARK MODE LEAK FIXED FOR SIDEBAR & EXPANDER)
# ============================================================================
st.markdown(
    """
<style>
    /* App background — warm, soft and comfy */
    .stApp {
        background:
            radial-gradient(800px 400px at 10% 10%, rgba(255,210,180,0.35), transparent 40%),
            linear-gradient(135deg, #fff7ee 0%, #ffe8d6 50%, #f7efe6 100%);
        color: #2f2a26;
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial;
    }

    /* Hero carousel — soft warm border */
    .hero-carousel {
        position: relative;
        height: 280px;
        border-radius: 18px;
        overflow: hidden;
        margin-bottom: 24px;
        box-shadow: 0 8px 32px rgba(0,0,0,0.08);
        border: 2px solid #ffd7b5;
        background-color: #fff7f0;
    }
    .carousel-slide {
        position: absolute; inset: 0;
        background-size: cover; background-position: center;
        opacity: 0;
        animation: slideshow 40s infinite;
        filter: saturate(1.05) contrast(1.02);
    }
    .carousel-slide:nth-child(1) { animation-delay: 0s;  background-image: url('https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=1600&q=60'); }
    .carousel-slide:nth-child(2) { animation-delay: 5s;  background-image: url('https://images.unsplash.com/photo-1549144611-11a3b54e08c1?w=1600&q=60'); }
    .carousel-slide:nth-child(3) { animation-delay: 10s; background-image: url('https://images.unsplash.com/photo-1512453693378-9f42edbc53d5?w=1600&q=60'); }
    .carousel-slide:nth-child(4) { animation-delay: 15s; background-image: url('https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=1600&q=60'); }
    .carousel-slide:nth-child(5) { animation-delay: 20s; background-image: url('https://images.unsplash.com/photo-1583422409516-2895a77f3df8?w=1600&q=60'); }
    .carousel-slide:nth-child(6) { animation-delay: 25s; background-image: url('https://images.unsplash.com/photo-1552832860-3f4eaf304cc0?w=1600&q=60'); }
    .carousel-slide:nth-child(7) { animation-delay: 30s; background-image: url('https://images.unsplash.com/photo-1515635348456-d42e5c4e5dc8?w=1600&q=60'); }
    .carousel-slide:nth-child(8) { animation-delay: 35s; background-image: url('https://images.unsplash.com/photo-1506973404872-a4c40aaf538b?w=1600&q=60'); }
    @keyframes slideshow {
        0% { opacity: 0; } 5% { opacity: 1; } 20% { opacity: 1; }
        25% { opacity: 0; } 100% { opacity: 0; }
    }
    .carousel-overlay {
        position: absolute; inset: 0;
        background: linear-gradient(135deg, rgba(255,245,235,0.12), rgba(255,235,210,0.12));
        z-index: 1;
    }
    .carousel-content {
        position: absolute; inset: 0;
        display: flex; flex-direction: column;
        justify-content: center; align-items: center; text-align: center;
        z-index: 2; padding: 24px;
    }
    .hero-title {
        font-size: 44px; font-weight: 800; margin: 0;
        color: #8b4d3e; /* warm terracotta */
        text-shadow: 0 2px 8px rgba(139,77,62,0.08), 1px 1px 2px rgba(255,255,255,0.6);
        letter-spacing: 0.3px;
    }
    .hero-subtitle {
        font-size: 18px; margin-top: 10px; font-weight: 600;
        color: #b87a3a; /* mellow gold */
        text-shadow: 0 1px 4px rgba(255,255,255,0.6);
    }

    /* Form — warm and readable */
    .stForm {
        background: linear-gradient(135deg, rgba(255,250,245,0.9), rgba(255,245,238,0.9));
        padding: 22px;
        border-radius: 14px;
        border: 1px solid #f0d7bf;
        box-shadow: 0 6px 18px rgba(50,40,30,0.06);
    }
    .stTextInput label, .stDateInput label, .stNumberInput label, .stTextArea label {
        color: #8b4d3e !important; font-weight: 700 !important; font-size: 14px !important;
    }
    .stTextInput input, .stDateInput input, .stNumberInput input, .stTextArea textarea {
        background-color: #fffdf8 !important;
        border: 1px solid #e6c9ad !important;
        border-radius: 8px !important;
        color: #3b2f2f !important;
    }
    .stTextInput input:focus, .stDateInput input:focus,
    .stNumberInput input:focus, .stTextArea textarea:focus {
        border-color: #d2a85a !important;
        box-shadow: 0 6px 18px rgba(210,168,90,0.18) !important;
    }
    .stNumberInput button {
        background-color: #ff7f50 !important; color: #fff !important;
        border: none !important; border-radius: 6px !important; font-weight: 700 !important;
        box-shadow: 0 4px 12px rgba(255,127,80,0.12) !important;
    }
    .stNumberInput button:hover { background-color: #d86b3f !important; }

    /* Buttons */
    .stButton > button, .stFormSubmitButton > button {
        background: linear-gradient(135deg, #ff8a65 0%, #ffd27f 100%) !important;
        color: #3b2f2f !important;
        font-weight: 800 !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 8px 18px !important;
        box-shadow: 0 6px 18px rgba(210,160,100,0.12) !important;
        transition: transform 0.12s ease, box-shadow 0.12s ease !important;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 10px 28px rgba(210,160,100,0.18) !important;
    }

    /* Result containers */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(255,250,247,0.9) !important;
        border: 1px solid rgba(230,200,170,0.6) !important;
        border-radius: 14px !important;
        box-shadow: 0 6px 18px rgba(50,40,30,0.04) !important;
    }

    /* Tags / pills - warm variants */
    .pill { display: inline-block; padding: 6px 12px; border-radius: 999px; font-weight: 700; font-size: 12px; }
    .pill-recommend { background: linear-gradient(135deg,#ffd27f,#ff8a65); color:#3b2f2f; }
    .pill-best     { background: linear-gradient(135deg,#ffd89a,#ffd27f); color:#3b2f2f; }
    .pill-deal     { background: linear-gradient(135deg,#ffb3c1,#ff8a65); color:#3b2f2f; }
    .pill-stop-0   { background: rgba(210,168,90,0.12); color:#d2a85a; border:1px solid #d2a85a; }
    .pill-stop-1   { background: rgba(230,140,80,0.12); color:#d86b3f; border:1px solid #d86b3f; }
    .pill-stop-2   { background: rgba(220,80,80,0.12); color:#c44b4b; border:1px solid #c44b4b; }

    .price-big { font-size: 26px; font-weight: 800; color:#c44b4b; margin:0; }
    .price-sub { font-size: 12px; color:#6b4f3f; margin:0; }
    .leg-time  { font-size: 17px; font-weight: 700; color:#8b4d3e; margin:0; }
    .airline   { font-size: 16px; font-weight: 700; color:#3b2f2f; margin:0; }

    .vacation-image { border-radius: 12px; object-fit: cover; box-shadow: 0 6px 18px rgba(60,40,30,0.06); border: 1px solid #f0d7bf; width:100%; }
    .destination-banner { width:100%; height:200px; object-fit:cover; border-radius:14px; margin-bottom:18px; border:1px solid #f0d7bf; box-shadow:0 8px 24px rgba(60,40,30,0.06); }

    /* Budget cards */
    .budget-card { padding: 18px; border-radius: 14px; text-align: center; background: linear-gradient(135deg, rgba(255,235,215,0.6), rgba(255,245,235,0.6)); border: 1px solid rgba(230,200,170,0.6); box-shadow:0 6px 18px rgba(60,40,30,0.04); }
    .budget-card .v { font-size: 26px; font-weight: 800; color:#c44b4b; margin:0; }
    .budget-card .l { font-size: 13px; color:#6b4f3f; margin-top:4px; }

    /* ========== SIDEBAR FIXES (DARK MODE LEAK BLOCK) ========== */
    /* 1. Sidebar base – force light gradient background */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #fff6ef 0%, #fff0e4 100%) !important;
        border-right: 1px solid #f0d7bf !important;
    }
    /* Remove any dark overlay or pseudo-elements */
    section[data-testid="stSidebar"]::before,
    section[data-testid="stSidebar"]::after {
        background: transparent !important;
        box-shadow: none !important;
    }
    /* All inner containers transparent */
    section[data-testid="stSidebar"] > div,
    section[data-testid="stSidebar"] > div > div,
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        background: transparent !important;
    }
    /* Force all text inside sidebar to dark */
    section[data-testid="stSidebar"] * {
        color: #3b2f2f !important;
    }
    /* But keep header labels in warm terracotta */
    section[data-testid="stSidebar"] .stTextInput label, 
    section[data-testid="stSidebar"] .stExpander label {
        color: #8b4d3e !important;
    }

    /* 2. Expander – always light, no dark bleed */
    section[data-testid="stSidebar"] .stExpander {
        background: transparent !important;
        border: none !important;
    }
    section[data-testid="stSidebar"] .stExpander details {
        background: transparent !important;
    }
    section[data-testid="stSidebar"] .stExpander .stExpanderHeader {
        color: #8b4d3e !important;
        background: rgba(255, 250, 245, 0.8) !important;
        border-radius: 8px;
    }
    section[data-testid="stSidebar"] .stExpander .streamlit-expanderContent {
        background: rgba(255, 250, 245, 0.95) !important;
        border-radius: 10px;
        padding: 8px 12px;
        border: 1px solid #f0d7bf;
    }
    /* No dark on hover/focus */
    section[data-testid="stSidebar"] .stExpander:hover .streamlit-expanderContent,
    section[data-testid="stSidebar"] .stExpander:focus-within .streamlit-expanderContent {
        background: rgba(255, 250, 245, 0.95) !important;
    }

    /* 3. Password input and “eye” button */
    section[data-testid="stSidebar"] .stTextInput input[type="password"] {
        background-color: #fffdf8 !important;
        color: #3b2f2f !important;
        border-color: #e6c9ad !important;
    }
    /* The “eye” button (reveal) – target the parent button inside the password field */
    section[data-testid="stSidebar"] .stTextInput button[data-testid="stBaseButton"] {
        background-color: #f0e4d8 !important;
        border-radius: 6px !important;
        border: 1px solid #e6c9ad !important;
    }
    section[data-testid="stSidebar"] .stTextInput button[data-testid="stBaseButton"] svg {
        stroke: #8b4d3e !important;
        fill: #8b4d3e !important;
    }
    /* 4. Filter controls – dark text for labels and values */
    section[data-testid="stSidebar"] .stRadio label,
    section[data-testid="stSidebar"] .stMultiSelect label,
    section[data-testid="stSidebar"] .stSlider label,
    section[data-testid="stSidebar"] .stCheckbox label,
    section[data-testid="stSidebar"] .stSelectbox label,
    section[data-testid="stSidebar"] .stNumberInput label,
    section[data-testid="stSidebar"] .stTextInput label,
    section[data-testid="stSidebar"] .stDateInput label,
    section[data-testid="stSidebar"] .stTextArea label,
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] p,
    section[data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] span,
    section[data-testid="stSidebar"] .stSlider [data-testid="stMarkdown"] p {
        color: #3b2f2f !important;
    }
    /* Radio options text */
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] label span {
        color: #3b2f2f !important;
    }
    /* Multiselect tags */
    section[data-testid="stSidebar"] .stMultiSelect span[data-baseweb="tag"] span {
        color: #3b2f2f !important;
    }
    /* Slider value (numeric) */
    section[data-testid="stSidebar"] .stSlider [data-testid="stMarkdown"] p {
        color: #3b2f2f !important;
    }
    /* Override any leftover white text from global rules */
    section[data-testid="stSidebar"] *[style*="color: #fff"],
    section[data-testid="stSidebar"] *[style*="color:#fff"],
    section[data-testid="stSidebar"] *[style*="color: white"],
    section[data-testid="stSidebar"] *[style*="color:white"],
    section[data-testid="stSidebar"] *[style*="#ffffff"],
    section[data-testid="stSidebar"] *[style*="#fff"] {
        color: #3b2f2f !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

# ============================================================================
# HERO
# ============================================================================
st.markdown(
    """
<div class="hero-carousel">
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-slide"></div>
    <div class="carousel-overlay"></div>
    <div class="carousel-content">
        <h1 class="hero-title">✈️ TripMate AI</h1>
        <p class="hero-subtitle">Your Personalized Travel Adventure Awaits!</p>
    </div>
</div>
""",
    unsafe_allow_html=True,
)

cfg = AppConfig.from_env()

# Session state
st.session_state.setdefault("search_submitted", False)
st.session_state.setdefault("search_results", None)
st.session_state.setdefault("user_request", None)

# ── Sidebar API config ───────────────────────────────────────────────
with st.sidebar:
    with st.expander("⚙️ API Configuration", expanded=False):
        openrouter_key = st.text_input("OpenRouter API Key", type="password", value=cfg.openrouter_api_key)
        secondary_key = st.text_input(
            "Secondary OpenRouter Key", type="password",
            value=cfg.secondary_openrouter_api_key,
            help="Optional second key for reviewers",
        )
        flight_key = st.text_input("Flight API Key (optional)", type="password", value=cfg.flight_api_key)
        hotel_key = st.text_input("Hotel API Key (optional)", type="password", value=cfg.hotel_api_key)
        st.caption(f"Model: `{cfg.model}`")

if openrouter_key: os.environ["OPENROUTER_API_KEY"] = openrouter_key
if flight_key:     os.environ["FLIGHT_API_KEY"]     = flight_key
if hotel_key:      os.environ["HOTEL_API_KEY"]      = hotel_key

# ============================================================================
# DESTINATION IMAGES
# ============================================================================
DESTINATION_IMAGES = {
    "paris":     "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=900&q=80",
    "tokyo":     "https://images.unsplash.com/photo-1549144611-11a3b54e08c1?w=900&q=80",
    "london":    "https://images.unsplash.com/photo-1513635269975-59663e0ac1ad?w=900&q=80",
    "dubai":     "https://images.unsplash.com/photo-1512453693378-9f42edbc53d5?w=900&q=80",
    "new york":  "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=900&q=80",
    "barcelona": "https://images.unsplash.com/photo-1583422409516-2895a77f3df8?w=900&q=80",
    "amsterdam": "https://images.unsplash.com/photo-1520034475321-cbe63696469a?w=900&q=80",
    "rome":      "https://images.unsplash.com/photo-1552832860-3f4eaf304cc0?w=900&q=80",
    "bangkok":   "https://images.unsplash.com/photo-1515635348456-d42e5c4e5dc8?w=900&q=80",
    "singapore": "https://images.unsplash.com/photo-1517457373614-b7152f800fd1?w=900&q=80",
    "sydney":    "https://images.unsplash.com/photo-1506973404872-a4c40aaf538b?w=900&q=80",
    "miami":     "https://images.unsplash.com/photo-1511632765486-a01980e01a18?w=900&q=80",
}

def get_destination_image(destination: str) -> str:
    return DESTINATION_IMAGES.get(
        (destination or "").lower().strip(),
        "https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=900&q=80",
    )

# ============================================================================
# SEARCH FORM
# ============================================================================
st.markdown("### 🌍 Where would you like to go?")
st.caption("Discover amazing destinations with AI-powered recommendations")

with st.form("travel_form"):
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.2, 1, 1, 1])
    with f1: departure   = st.text_input("From", "Chicago", key="dep")
    with f2: destination = st.text_input("To",   "Paris",   key="dest")
    with f3: start_date  = st.date_input("Depart", datetime.now() + timedelta(days=14), key="start")
    with f4: end_date    = st.date_input("Return", datetime.now() + timedelta(days=21), key="end")
    with f5: budget      = st.number_input("Budget (USD)", min_value=200, max_value=50_000,
                                           value=2_500, step=100, key="budget")

    interests = st.text_area(
        "Your interests (e.g., history, local cuisine, art)",
        "history, local cuisine, art", height=70, key="interests",
    )

    cb1, cb2 = st.columns([0.18, 0.82])
    with cb1:
        submitted = st.form_submit_button("🔍 Search", use_container_width=True)
    with cb2:
        st.caption("✨ Our AI agents will search flights, hotels, and activities for you")

# ============================================================================
# CARD RENDERERS
# ============================================================================
def render_flight_result_card(flight: dict, is_recommended: bool = False) -> None:
    outbound = flight.get("outbound", {}) or {}
    inbound  = flight.get("return", {}) or {}

    with st.container(border=True):
        c1, c2, c3, c4, c5 = st.columns([1.3, 2, 2, 1.2, 1])

        with c1:
            airline = flight.get("operating_airlines", flight.get("airline", "N/A"))
            st.markdown(f'<p class="airline">{airline}</p>', unsafe_allow_html=True)
            st.caption(f"Flight {flight.get('flight_numbers', 'N/A')}")
            if is_recommended:
                st.markdown('<span class="pill pill-recommend">✅ RECOMMENDED</span>', unsafe_allow_html=True)

        with c2:
            st.markdown(
                f'<p class="leg-time">{outbound.get("departure_time","N/A")} → {outbound.get("arrival_time","N/A")}</p>',
                unsafe_allow_html=True,
            )
            st.caption(f"⏱️ {outbound.get('total_duration','N/A')}")
            st.caption(f"📅 {outbound.get('departure_date','N/A')} → {outbound.get('arrival_date','N/A')}")

        with c3:
            if inbound:
                st.markdown(
                    f'<p class="leg-time">{inbound.get("departure_time","N/A")} → {inbound.get("arrival_time","N/A")}</p>',
                    unsafe_allow_html=True,
                )
                st.caption(f"⏱️ {inbound.get('total_duration','N/A')}")
                st.caption(f"📅 {inbound.get('departure_date','N/A')} → {inbound.get('arrival_date','N/A')}")
            else:
                st.caption("One-way flight")

        with c4:
            n_stops = outbound.get("num_stops", 0)
            label = outbound.get("stops_label", "N/A")
            cls = "pill-stop-0" if n_stops == 0 else ("pill-stop-1" if n_stops == 1 else "pill-stop-2")
            icon = "🟢" if n_stops == 0 else ("🟠" if n_stops == 1 else "🔴")
            st.markdown(f'<span class="pill {cls}">{icon} {label}</span>', unsafe_allow_html=True)

        with c5:
            price = flight.get("price", 0)
            st.markdown(
                f'<p class="price-big">${price:,.0f}</p><p class="price-sub">per person</p>',
                unsafe_allow_html=True,
            )
            if st.button("Select", key=f"flight_{flight.get('flight_numbers','N/A')}", use_container_width=True):
                st.session_state.selected_flight = flight


def render_hotel_result_card(hotel: dict, destination: str, is_recommended: bool = False) -> None:
    with st.container(border=True):
        img_col, info_col = st.columns([0.35, 0.65])

        with img_col:
            img_url = hotel.get("photo_url") or get_destination_image(destination)
            st.markdown(f'<img src="{img_url}" class="vacation-image" />', unsafe_allow_html=True)
            if is_recommended:
                st.markdown('<span class="pill pill-best">🏆 BEST VALUE</span>', unsafe_allow_html=True)

        with info_col:
            stars = int(hotel.get("stars", 0) or 0)
            st.markdown(f"### {'⭐' * stars if stars > 0 else '🏨'} {hotel.get('name','N/A')}")
            st.caption(f"📍 {hotel.get('neighbourhood','N/A')} · {hotel.get('distance_from_centre','N/A')}")

            score = hotel.get("review_score", 0)
            label = hotel.get("review_label", "")
            count = hotel.get("review_count", 0)
            color = "green" if score >= 8.5 else ("orange" if score >= 7.0 else "red")
            st.markdown(f"**:{color}[{score} — {label}]** ({count:,} reviews)")

            ca, cb = st.columns(2)
            with ca:
                if hotel.get("free_cancellation"):
                    st.markdown('✅ Free Cancellation')
            with cb:
                if hotel.get("is_preferred"):
                    st.markdown('⭐ Preferred')

            st.markdown("---")
            pn   = hotel.get("price_per_night", 0)
            tp   = hotel.get("total_price", 0)
            orig = hotel.get("original_price")

            p1, p2, p3 = st.columns([1, 1, 0.8])
            with p1:
                st.markdown(
                    f'<p class="price-big">${pn:,.0f}</p><p class="price-sub">per night</p>',
                    unsafe_allow_html=True,
                )
            with p2:
                st.markdown(f'<p class="price-sub">Total: <b>${tp:,.0f}</b></p>', unsafe_allow_html=True)
                if orig and orig > tp:
                    discount = round((1 - tp / orig) * 100)
                    st.markdown(f'<span class="pill pill-deal">💰 {discount}% OFF</span>', unsafe_allow_html=True)
            with p3:
                if st.button("Select", key=f"hotel_{hotel.get('id', hotel.get('name','N/A'))}", use_container_width=True):
                    st.session_state.selected_hotel = hotel


# ============================================================================
# RUN SEARCH
# ============================================================================
if submitted:
    if not openrouter_key:
        st.error("Please provide your OpenRouter API key in the sidebar.")
        st.stop()

    user_req = {
        "departure":  departure,
        "destination": destination,
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date":   end_date.strftime("%Y-%m-%d"),
        "budget":     float(budget),
        "interests":  interests,
    }

    llm_primary   = OpenRouterClient(api_key=openrouter_key)
    llm_secondary = OpenRouterClient(api_key=secondary_key if secondary_key else openrouter_key)
    planner = OrchestratorAgent(llm_primary, llm_secondary,
                                flight_api_key=flight_key, hotel_api_key=hotel_key)
    status = st.empty()

    try:
        result = planner.create_itinerary(user_req, progress_cb=lambda m: status.info(m))
        st.session_state.search_submitted = True
        st.session_state.user_request = user_req
        st.session_state.search_results = result
        status.empty()
    except Exception as e:
        st.error(f"An error occurred: {e}")
        st.info("The free model may be rate-limited. Please wait a moment and try again.")
        st.stop()

# ============================================================================
# RESULTS
# ============================================================================
if st.session_state.search_submitted and st.session_state.search_results:
    result   = st.session_state.search_results
    user_req = st.session_state.user_request
    st.success("✅ Your personalized travel plan is ready!")

    sidebar_col, main_col = st.columns([0.22, 0.78])

    with sidebar_col:
        st.markdown("### 🔍 Filters")
        st.markdown("---")
        result_type = st.radio("View Results",
                               ["✈️ Flights", "🏨 Hotels", "📍 Itinerary", "💰 Budget"])
        st.markdown("---")

        price_filter  = None
        stops_filter  = None
        rating_filter = None
        free_cancel   = False

        if result_type == "✈️ Flights":
            st.subheader("Flight Options")
            all_flights = result.get("all_flights", [])
            if all_flights:
                prices = [f.get("price", 0) for f in all_flights]
                max_price = max(prices) if prices else 5000
                price_filter = st.slider("Max Price ($)", 0, int(max_price) + 500,
                                         int(max_price) + 500, step=100)
                st.subheader("Stops")
                stops_filter = st.multiselect("Number of stops",
                                              ["Non-stop", "1 stop", "2+ stops"],
                                              default=["Non-stop", "1 stop", "2+ stops"])

        elif result_type == "🏨 Hotels":
            st.subheader("Hotel Options")
            all_hotels = result.get("all_hotels", [])
            if all_hotels:
                prices = [h.get("price_per_night", 0) for h in all_hotels]
                max_price = max(prices) if prices else 500
                price_filter = st.slider("Max Price/Night ($)", 0, int(max_price) + 100,
                                         int(max_price) + 100, step=10)
                st.subheader("Rating")
                rating_filter = st.slider("Min Rating", 0.0, 10.0, 6.0, step=0.5)
                st.subheader("Amenities")
                free_cancel = st.checkbox("Free Cancellation", value=False)

    with main_col:
        if result_type == "✈️ Flights":
            st.markdown("### ✈️ Flight Options")
            st.markdown(
                f"**{result.get('departure','')} ({result.get('origin_code','')}) → "
                f"{result.get('destination','')} ({result.get('destination_code','')})**"
            )
            st.caption(f"Searching flights for {user_req['start_date']} to {user_req['end_date']}")
            st.markdown("---")

            all_flights = result.get("all_flights", [])
            selected_flight = result.get("selected_flight", {}) or {}
            sel_fn = selected_flight.get("flight_numbers", "")

            def keep_flight(f):
                if price_filter is not None and f.get("price", 0) > price_filter:
                    return False
                if stops_filter:
                    n = (f.get("outbound", {}) or {}).get("num_stops", 0)
                    bucket = "Non-stop" if n == 0 else ("1 stop" if n == 1 else "2+ stops")
                    if bucket not in stops_filter:
                        return False
                return True

            flights = [f for f in all_flights if keep_flight(f)]
            if not flights:
                st.warning("No flights match your filters.")
            else:
                for flight in flights:
                    is_rec = flight.get("flight_numbers", "") == sel_fn
                    render_flight_result_card(flight, is_recommended=is_rec)

        elif result_type == "🏨 Hotels":
            dest_img = get_destination_image(user_req["destination"])
            st.markdown(f'<img src="{dest_img}" class="destination-banner" />', unsafe_allow_html=True)

            st.markdown("### 🏨 Hotel Options")
            st.markdown(f"**{user_req['destination']}**")
            st.caption(f"Searching hotels for {user_req['start_date']} to {user_req['end_date']}")
            st.markdown("---")

            all_hotels = result.get("all_hotels", [])
            selected_hotel = result.get("selected_hotel", {}) or {}
            sel_hid = selected_hotel.get("id", selected_hotel.get("name", ""))

            def keep_hotel(h):
                if price_filter is not None and h.get("price_per_night", 0) > price_filter:
                    return False
                if rating_filter is not None and h.get("review_score", 0) < rating_filter:
                    return False
                if free_cancel and not h.get("free_cancellation"):
                    return False
                return True

            hotels = [h for h in all_hotels if keep_hotel(h)]
            if not hotels:
                st.warning("No hotels match your filters.")
            else:
                for hotel in hotels:
                    hid = hotel.get("id", hotel.get("name", ""))
                    render_hotel_result_card(hotel, user_req["destination"], is_recommended=(hid == sel_hid))

        elif result_type == "📍 Itinerary":
            dest_img = get_destination_image(user_req["destination"])
            st.markdown(f'<img src="{dest_img}" class="destination-banner" />', unsafe_allow_html=True)

            st.markdown("### 📍 Your Travel Itinerary")
            st.markdown(f"**📍 {user_req['destination']}** · {user_req['start_date']} to {user_req['end_date']}")
            st.markdown("---")
            text = result.get("itinerary_text", "")
            text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
            text = re.sub(r"<[^>]+>", "", text)
            st.markdown(text)

        elif result_type == "💰 Budget":
            st.markdown("### 💰 Trip Summary & Budget")
            st.markdown("---")
            cb = result.get("cost_summary", {}) or {}

            b1, b2, b3, b4 = st.columns(4)
            for col, val, lbl in [
                (b1, cb.get("flight_cost", 0),   "✈️ Flights"),
                (b2, cb.get("hotel_cost", 0),    "🏨 Hotels"),
                (b3, cb.get("activity_cost", 0), "🗺️ Activities"),
                (b4, cb.get("total_cost", 0),    "💰 Total"),
            ]:
                with col:
                    st.markdown(
                        f'<div class="budget-card"><p class="v">${val:,.0f}</p>'
                        f'<p class="l">{lbl}</p></div>',
                        unsafe_allow_html=True,
                    )

            st.markdown("---")
            remaining = user_req["budget"] - cb.get("total_cost", 0)
            if cb.get("within_budget", False):
                st.success(f"✅ **Within Budget** — ${remaining:,.0f} remaining from your ${user_req['budget']:,.0f} budget")
            else:
                st.error(f"❌ **Over Budget** — ${abs(remaining):,.0f} over your ${user_req['budget']:,.0f} budget")

            pct = min(cb.get("total_cost", 0) / max(user_req["budget"], 1), 1.0)
            st.progress(pct, text=f"{pct*100:.1f}% of budget used")

            st.markdown("---")
            st.markdown("### Detailed Breakdown")
            d1, d2, d3 = st.columns(3)
            with d1:
                st.markdown("**✈️ Flight Details**")
                flight = result.get("selected_flight", {}) or {}
                st.text(f"Airline: {flight.get('airline', 'N/A')}")
                st.text(f"Price: ${flight.get('price', 0):,.0f}")
            with d2:
                st.markdown("**🏨 Hotel Details**")
                hotel = result.get("selected_hotel", {}) or {}
                st.text(f"Hotel: {hotel.get('name', 'N/A')}")
                st.text(f"${hotel.get('price_per_night', 0):,.0f}/night")
            with d3:
                st.markdown("**📅 Trip Duration**")
                st.text(f"Check-in:  {user_req['start_date']}")
                st.text(f"Check-out: {user_req['end_date']}")