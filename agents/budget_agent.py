from typing import Dict, List, Any


class BudgetAgent:
    """Checks total cost and suggests alternatives if over budget."""
    @staticmethod
    def validate(
        flights: List[Dict],
        hotels: List[Dict],
        activities: List[Dict],
        total_budget: float,
        num_nights: int
    ) -> Dict[str, Any]:
        cheapest_flight = min(flights, key=lambda x: x["price"])
        cheapest_hotel = min(hotels, key=lambda x: x["price_per_night"])
        flight_cost = cheapest_flight["price"]
        hotel_cost = cheapest_hotel["price_per_night"] * num_nights
        activity_cost = 100
        total = flight_cost + hotel_cost + activity_cost

        within_budget = total <= total_budget
        return {
            "total_cost": total,
            "within_budget": within_budget,
            "selected_flight": cheapest_flight,
            "selected_hotel": cheapest_hotel,
            "shortfall": max(0, total - total_budget) if not within_budget else 0,
            "suggestions": "Consider cheaper hotel category or fewer days" if not within_budget else "Budget OK",
        }