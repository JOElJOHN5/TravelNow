from typing import Dict, List, Any


def _best_value_score(hotel: Dict) -> float:
    price  = hotel.get("price_per_night") or hotel.get("total_price", 0)
    if price <= 0:
        return 0.0
    rating = hotel.get("review_score", 0) or hotel.get("rating", 0) or 0
    return (rating ** 2) / price


class BudgetAgent:
    """Validates total cost. Selects best-value hotel (rating² / price)."""

    @staticmethod
    def validate(
        flights:      List[Dict],
        hotels:       List[Dict],
        activities:   List[Dict],
        total_budget: float,
        num_nights:   int,
    ) -> Dict[str, Any]:
        if not flights:
            raise ValueError("No flight options available.")
        if not hotels:
            raise ValueError("No hotel options available.")

        sorted_flights      = sorted(flights, key=lambda x: x.get("price", float("inf")))
        sorted_hotels_best  = sorted(hotels, key=_best_value_score, reverse=True)
        sorted_hotels_cheap = sorted(hotels, key=lambda x: (
            x.get("total_price") or x.get("price_per_night", float("inf"))
        ))

        selected_flight = sorted_flights[0]
        selected_hotel  = sorted_hotels_best[0]

        flight_cost   = selected_flight.get("price", 0)
        hotel_cost    = (
            selected_hotel.get("total_price") or
            selected_hotel.get("price_per_night", 0) * num_nights
        )
        activity_cost = 50 * num_nights
        total         = round(flight_cost + hotel_cost + activity_cost, 2)
        within_budget = total <= total_budget
        shortfall     = round(max(0.0, total - total_budget), 2)

        return {
            "total_cost":        total,
            "within_budget":     within_budget,
            "shortfall":         shortfall,
            "suggestions":       (
                "Consider a 1-stop flight or a lower-tier hotel." if not within_budget else "Budget OK"
            ),
            "selected_flight":   selected_flight,
            "selected_hotel":    selected_hotel,
            "all_flights":       sorted_flights,
            "all_hotels":        sorted_hotels_best,
            "all_hotels_cheap":  sorted_hotels_cheap,
            "flight_cost":       round(flight_cost, 2),
            "hotel_cost":        round(hotel_cost, 2),
            "activity_cost":     round(activity_cost, 2),
        }