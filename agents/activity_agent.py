import json
from datetime import datetime
from typing import Dict, List
from client import OpenRouterClient


class ActivityAgent:
    """Generates daily activity plans – one entry per day of the trip."""

    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    def plan(self, destination: str, interests: str, start_date: str, end_date: str) -> List[Dict]:
        # 1. Calculate the exact number of days
        try:
            d1 = datetime.strptime(start_date, "%Y-%m-%d")
            d2 = datetime.strptime(end_date, "%Y-%m-%d")
            num_days = max((d2 - d1).days + 1, 1)   # inclusive
        except Exception:
            num_days = 3  # fallback if dates are malformed

        prompt = f"""
You are an activity planning agent. Create a daily itinerary for {destination} from {start_date} to {end_date}.
The trip is exactly {num_days} days long. User interests: {interests}.

For EACH day from day 1 to day {num_days}, recommend 3 activities (sightseeing, restaurants, etc.) with brief descriptions.
Return a JSON array of {num_days} objects, each with:
  "day": integer (starting from 1),
  "activities": list of exactly 3 strings.

Do NOT skip any day. The array must have {num_days} items.
Return ONLY the JSON array, no markdown, no extra text.
"""
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.7)

        # Try to parse the LLM response
        try:
            text = response.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.rsplit("```", 1)[0].strip()
            plan = json.loads(text)

            if isinstance(plan, list) and len(plan) == num_days:
                return plan
            else:
                # LLM returned wrong number of days – fill missing days
                return self._fill_missing_days(plan, num_days)
        except Exception:
            # If parsing fails completely, build default plan for all days
            return self._default_plan(num_days)

    def _fill_missing_days(self, partial: List[Dict], num_days: int) -> List[Dict]:
        """Pad the plan to exactly num_days by adding generic activities."""
        existing_days = {item["day"] for item in partial if "day" in item}
        full = []
        for d in range(1, num_days + 1):
            if d in existing_days:
                # Keep the original entry if it exists
                for item in partial:
                    if item.get("day") == d:
                        full.append(item)
                        break
            else:
                # Add a fallback entry
                full.append({
                    "day": d,
                    "activities": [
                        f"Explore local sights (day {d})",
                        "Try a highly-rated restaurant",
                        "Relax at a nearby park or café"
                    ]
                })
        return full

    def _default_plan(self, num_days: int) -> List[Dict]:
        """Return a simple fallback plan when LLM fails completely."""
        return [
            {
                "day": d,
                "activities": [
                    f"Morning sightseeing (day {d})",
                    "Lunch at a local eatery",
                    "Evening cultural activity"
                ]
            }
            for d in range(1, num_days + 1)
        ]