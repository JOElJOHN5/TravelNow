import json
from datetime import datetime
from typing import Dict, Callable, Optional

from client import OpenRouterClient
from agents import FlightAgent, HotelAgent, ActivityAgent, BudgetAgent


def _format_flight_for_prompt(f: Dict, index: int) -> str:
    """
    Render one flight dict as a readable text block for the LLM final prompt.
    Works whether the dict came from the real API parser or the LLM fallback.
    """
    lines = [
        f"  Option {index + 1}:",
        f"    Airline:        {f.get('operating_airlines', f.get('airline', 'N/A'))}",
        f"    Flight №:       {f.get('flight_numbers', 'N/A')}",
        f"    Route:          {f.get('origin', 'N/A')} ({f.get('origin_code', '')}) → "
        f"{f.get('destination', 'N/A')} ({f.get('destination_code', '')})",
        f"    Departure:      {f.get('departure_time', 'N/A')}",
        f"    Arrival:        {f.get('arrival_time', 'N/A')}",
        f"    Total duration: {f.get('total_duration', f.get('duration', 'N/A'))}",
        f"    Stops:          {f.get('stops_label', str(f.get('num_stops', 'N/A')))}",
        f"    Cabin:          {f.get('cabin_class', 'Economy')}",
        f"    Price:          ${f.get('price', 0):.2f} (round-trip)",
    ]

    legs = f.get("legs", [])
    if legs and len(legs) > 1:
        lines.append("    Legs:")
        for leg in legs:
            layover = leg.get("layover_after")
            leg_line = (
                f"      Leg {leg.get('leg_number')}: "
                f"{leg.get('flight_number', 'N/A')} ({leg.get('airline', 'N/A')})  "
                f"{leg.get('origin_code', '')} {leg.get('departure_time', '')} → "
                f"{leg.get('destination_code', '')} {leg.get('arrival_time', '')}  "
                f"[{leg.get('duration', 'N/A')}]"
            )
            if layover:
                leg_line += f"  ✦ Layover in {leg.get('destination_city', '')} ({layover})"
            lines.append(leg_line)

    return "\n".join(lines)


class PlanningAgent:
    """Manager agent — orchestrates worker agents."""

    def __init__(self, llm_client: OpenRouterClient, flight_api_key: str = "", hotel_api_key: str = ""):
        self.llm = llm_client
        self.flight_agent  = FlightAgent(llm_client,  api_key=flight_api_key)
        self.hotel_agent   = HotelAgent(llm_client,   api_key=hotel_api_key)
        self.activity_agent = ActivityAgent(llm_client)

    def create_itinerary(
        self,
        user_input: Dict,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> Dict:
        def progress(msg: str) -> None:
            if progress_cb:
                progress_cb(msg)

        # ---------- Decompose task ----------
        decomposition_prompt = f"""
        You are the travel planning supervisor. Given user request:
        - Destination: {user_input['destination']}
        - Departure city: {user_input['departure']}
        - Start date: {user_input['start_date']}
        - End date: {user_input['end_date']}
        - Budget (USD): {user_input['budget']}
        - Interests: {user_input['interests']}

        Think step by step, then output a short JSON with keys:
        "flight_needed", "hotel_needed", "activity_needed", "num_nights".
        """
        self.llm.reasoning_completion([{"role": "user", "content": decomposition_prompt}])

        start = datetime.strptime(user_input["start_date"], "%Y-%m-%d")
        end   = datetime.strptime(user_input["end_date"],   "%Y-%m-%d")
        num_nights = (end - start).days

        # ---------- Worker agents ----------
        progress("✈️  Searching flights...")
        flights = self.flight_agent.search(
            user_input["departure"],
            user_input["destination"],
            user_input["start_date"],
            user_input["budget"] * 0.5,
        )

        progress("🏨  Finding hotels...")
        hotels = self.hotel_agent.search(
            user_input["destination"],
            user_input["start_date"],
            user_input["end_date"],
            user_input["budget"] * 0.4,
        )

        progress("🗺️  Planning daily activities...")
        activities = self.activity_agent.plan(
            user_input["destination"],
            user_input["interests"],
            user_input["start_date"],
            user_input["end_date"],
        )

        # ---------- Budget check + optimisation loop ----------
        budget_check   = BudgetAgent.validate(flights, hotels, activities, user_input["budget"], num_nights)
        iteration_count = 0

        while not budget_check["within_budget"] and iteration_count < 2:
            remaining_flights = budget_check["all_flights"]
            remaining_hotels  = budget_check["all_hotels"]
            if len(remaining_flights) > 1:
                remaining_flights = remaining_flights[1:]
            if len(remaining_hotels) > 1:
                remaining_hotels = remaining_hotels[1:]
            budget_check = BudgetAgent.validate(
                remaining_flights, remaining_hotels, activities,
                user_input["budget"], num_nights,
            )
            iteration_count += 1

        # ---------- Build all-flights text for LLM ----------
        all_flights      = budget_check.get("all_flights", flights)
        selected_flight  = budget_check["selected_flight"]
        selected_hotel   = budget_check["selected_hotel"]

        all_flights_text = "\n".join(
            _format_flight_for_prompt(f, i) for i, f in enumerate(all_flights)
        )
        selected_flight_text = _format_flight_for_prompt(selected_flight, 0).replace("  Option 1:", "  ✅ RECOMMENDED")

        # ---------- Final itinerary prompt ----------
        final_prompt = f"""
You are an expert travel planner. Write a friendly, detailed travel itinerary.

══════════════════════════════════════════════
ALL AVAILABLE FLIGHT OPTIONS (cheapest-first)
══════════════════════════════════════════════
{all_flights_text}

══════════════════════════════════════════════
SELECTED / RECOMMENDED FLIGHT
══════════════════════════════════════════════
{selected_flight_text}

══════════════════════════════════════════════
HOTEL
══════════════════════════════════════════════
  Name:            {selected_hotel.get('name', 'N/A')}
  Price per night: ${selected_hotel.get('price_per_night', 0):.2f}
  Rating:          {selected_hotel.get('rating', 'N/A')} / 5
  Distance:        {selected_hotel.get('distance_km', 'N/A')} km from city centre
  Stay:            {num_nights} nights  →  ${selected_hotel.get('price_per_night', 0) * num_nights:.2f} total

══════════════════════════════════════════════
DAILY ACTIVITIES
══════════════════════════════════════════════
{json.dumps(activities, indent=2)}

══════════════════════════════════════════════
BUDGET SUMMARY
══════════════════════════════════════════════
  Flights:     ${budget_check['flight_cost']:.2f}
  Hotel:       ${budget_check['hotel_cost']:.2f}
  Activities:  ${budget_check['activity_cost']:.2f}
  ─────────────────────
  TOTAL:       ${budget_check['total_cost']:.2f}
  User budget: ${user_input['budget']:.2f}
  Status:      {'✅ Within budget' if budget_check['within_budget'] else f"❌ Over by ${budget_check['shortfall']:.2f}"}

══════════════════════════════════════════════
INSTRUCTIONS
══════════════════════════════════════════════
1. Start with a "✈️ All Available Flights" section listing EVERY option above
   with its full details (airline, flight numbers, departure, arrival, duration,
   stops, layover airports & durations if any, price).
2. Clearly mark the RECOMMENDED flight.
3. Show the hotel section.
4. Show the day-by-day itinerary.
5. End with the full cost breakdown.
If over budget, suggest actionable alternatives.
"""
        final_text = self.llm.simple_completion(
            [{"role": "user", "content": final_prompt}], temperature=0.5
        )

        return {
            "itinerary_text": final_text,
            "cost_summary":   budget_check,
            "activities":     activities,
            # Pass through so main.py can render the table itself
            "all_flights":    all_flights,
            "selected_flight": selected_flight,
        }