import json
from typing import Dict, List
from client import OpenRouterClient


class ActivityAgent:
    """Generates daily activity plans."""
    def __init__(self, llm_client: OpenRouterClient):
        self.llm = llm_client

    def plan(self, destination: str, interests: str, start_date: str, end_date: str) -> List[Dict]:
        prompt = f"""
        You are an activity planning agent. Create a daily itinerary for {destination} from {start_date} to {end_date}.
        User interests: {interests}.
        For each day, recommend 3 activities (sightseeing, restaurants, etc.) with brief descriptions.
        Return JSON array where each object has: "day" (integer), "activities" (list of strings).
        """
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.7)
        try:
            return json.loads(response)
        except Exception:
            return [
                {"day": 1, "activities": ["Explore downtown", "Local food tour", "Museum visit"]},
                {"day": 2, "activities": ["Nature park", "Shopping district", "Dinner show"]},
            ]