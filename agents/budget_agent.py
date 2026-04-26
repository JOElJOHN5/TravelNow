from typing import Dict, List, Any


class BudgetAgent:
    """Validates total cost and returns all flights ranked, not just the cheapest."""

    @staticmethod
    def validate(
        flights: List[Dict],
        hotels: List[Dict],
        activities: List[Dict],
        total_budget: float,
        num_nights: int,
    ) -> Dict[str, Any]:
        if not flights:
            raise ValueError("No flight options available.")
        if not hotels:
            raise ValueError("No hotel options available.")

        # Sort all options cheapest-first so callers can iterate them
        sorted_flights = sorted(flights, key=lambda x: x.get("price", float("inf")))
        sorted_hotels  = sorted(hotels,  key=lambda x: x.get("price_per_night", float("inf")))

        selected_flight = sorted_flights[0]
        selected_hotel  = sorted_hotels[0]

        flight_cost   = selected_flight.get("price", 0)
        hotel_cost    = selected_hotel.get("price_per_night", 0) * num_nights
        activity_cost = 50 * num_nights   # rough daily estimate; refine if ActivityAgent returns costs
        total         = round(flight_cost + hotel_cost + activity_cost, 2)

        within_budget = total <= total_budget
        shortfall     = round(max(0.0, total - total_budget), 2)

        return {
            "total_cost":      total,
            "within_budget":   within_budget,
            "shortfall":       shortfall,
            "suggestions":     (
                "Consider a 1-stop flight or a lower-rated hotel." if not within_budget else "Budget OK"
            ),
            # Selected (cheapest viable) options
            "selected_flight": selected_flight,
            "selected_hotel":  selected_hotel,
            # ---- NEW: full ranked lists so planner & UI can show all options ----
            "all_flights":     sorted_flights,
            "all_hotels":      sorted_hotels,
            # Cost breakdown
            "flight_cost":     round(flight_cost, 2),
            "hotel_cost":      round(hotel_cost, 2),
            "activity_cost":   round(activity_cost, 2),
        }