from typing import Dict, List, Tuple, Any

def upgrade_plan(plan: Dict, available: Dict, surplus: float) -> List[Tuple[str, Any]]:
    """
    Given a surplus (budget - total_cost), suggest upgrades.
    Returns list of (change_type, value) where change_type is 'hotel', 'flight', or 'activity'.
    """
    changes = []
    hotels = available.get('hotels', [])
    if hotels and surplus > 150:
        current_hotel = plan.get('selected_hotel', {})
        current_price = current_hotel.get('total_price', 0)
        # Find hotel with better review score and price increase less than surplus
        candidates = [h for h in hotels if h.get('total_price', 0) > current_price
                      and (h.get('total_price', 0) - current_price) <= surplus]
        if candidates:
            best = max(candidates, key=lambda h: h.get('review_score', 0))
            changes.append(('hotel', best))
    
    # Add a premium activity if surplus > 200
    if surplus > 200:
        changes.append(('activity', 'Add a premium tour or Michelin-star dinner experience'))
    
    return changes

def downgrade_plan(plan: Dict, available: Dict, shortfall: float) -> List[Tuple[str, Any]]:
    """
    Given a shortfall (total_cost - budget), suggest downgrades.
    Returns list of (change_type, value).
    """
    changes = []
    flights = available.get('flights', [])
    if len(flights) > 1:
        # Suggest second cheapest flight
        cheaper_flight = flights[1]
        changes.append(('flight', cheaper_flight))
    
    hotels_cheap = available.get('hotels_cheap', [])
    if len(hotels_cheap) > 1:
        cheaper_hotel = hotels_cheap[1]
        changes.append(('hotel', cheaper_hotel))
    return changes