"""
reflection_agent.py
===================
Provides ReviewerAgent — a stateless critic with a configurable persona.

Two instances are created in graph_orchestrator.py:
  - reviewer_a  (budget-conscious persona)
  - reviewer_b  (quality/comfort persona)

They are called in PARALLEL by LangGraph with identical state snapshots,
so they never influence each other. The consensus node compares outputs.
"""
import json
from typing import Dict, List
from client import OpenRouterClient


class ReviewerAgent:
    """
    Stateless travel plan critic.

    Parameters
    ----------
    llm_client : OpenRouterClient
    persona    : System-level instruction that shapes the critic's priorities.
    name       : Label used in logs and traces.
    """

    def __init__(self, llm_client: OpenRouterClient, persona: str, name: str = "Reviewer"):
        self.llm     = llm_client
        self.persona = persona
        self.name    = name

    def critique(
        self,
        plan:              Dict,
        user_input:        Dict,
        available_options: Dict,
    ) -> List[Dict]:
        """
        Returns a list of critique dicts:
          {
            "type":        "flight" | "hotel" | "activities" | "budget",
            "description": str,
            "priority":    "high" | "medium" | "low",
            "suggestion":  {"action": "change_flight|change_hotel|none",
                            "index": int | None}
          }
        Returns [] if no concerns.
        """
        flights = available_options.get("flights", [])
        hotels  = available_options.get("hotels",  [])

        # Compact alternative listings for the prompt
        flight_summary = [
            {
                "index":    i,
                "airline":  f.get("airline", "?"),
                "price":    f.get("price", 0),
                "stops":    f.get("num_stops", "?"),
                "duration": f.get("total_duration", "?"),
            }
            for i, f in enumerate(flights)
        ]
        hotel_summary = [
            {
                "index":          i,
                "name":           h.get("name", "?"),
                "price_per_night": h.get("price_per_night", 0),
                "review_score":   h.get("review_score", 0),
                "distance":       h.get("distance_from_centre", "?"),
            }
            for i, h in enumerate(hotels)
        ]

        prompt = f"""
{self.persona}

You are reviewing a travel plan. Be specific and actionable.
Your name is {self.name} — your feedback will be compared with another independent reviewer.

USER REQUEST:
- From:      {user_input.get('departure', '?')}
- To:        {user_input.get('destination', '?')}
- Dates:     {user_input.get('start_date', '?')} → {user_input.get('end_date', '?')}
- Interests: {user_input.get('interests', '?')}
- Budget:    ${user_input.get('budget', 0):,.2f}

CURRENT PLAN:
- Flight: {plan.get('selected_flight', {}).get('airline','?')} | ${plan.get('selected_flight',{}).get('price',0):.2f} | {plan.get('selected_flight',{}).get('stops_label','?')}
- Hotel:  {plan.get('selected_hotel',  {}).get('name','?')} | ${plan.get('selected_hotel',{}).get('price_per_night',0):.2f}/night | score {plan.get('selected_hotel',{}).get('review_score',0)}
- Total cost: ${plan.get('total_cost', 0):,.2f} | Within budget: {plan.get('within_budget', True)}

ALL AVAILABLE FLIGHTS:
{json.dumps(flight_summary, indent=2)}

ALL AVAILABLE HOTELS:
{json.dumps(hotel_summary, indent=2)}

Return ONLY a JSON array of your concerns (max 3). Each element:
{{
  "type":        "flight" | "hotel" | "activities" | "budget",
  "description": "specific, actionable concern",
  "priority":    "high" | "medium" | "low",
  "suggestion":  {{
    "action": "change_flight" | "change_hotel" | "none",
    "index":  <integer index from the lists above, or null>
  }}
}}
If you have no concerns, return [].
Return ONLY the JSON array, no markdown, no extra text.
"""
        resp = self.llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.6)
        try:
            text = resp.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.rsplit("```", 1)[0].strip()
            result = json.loads(text)
            if isinstance(result, list):
                return result
            return []
        except Exception as e:
            print(f"[{self.name}] Parse error: {e}  raw: {resp[:200]}")
            return []