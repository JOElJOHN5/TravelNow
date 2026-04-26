import json
from typing import Dict, List
from client import OpenRouterClient


class FlightAgent:
    """Generates flight options. Supports future external flight API integration."""
    def __init__(self, llm_client: OpenRouterClient, api_key: str = ""):
        self.llm = llm_client
        self.api_key = api_key  # reserved for future real flight API usage

    def search(self, departure: str, destination: str, start_date: str, budget: float) -> List[Dict]:
        # Future path:
        # if self.api_key:
        #     return call_real_flight_api(...)
        prompt = f"""
        You are a flight search agent. Generate 2-3 realistic flight options from {departure} to {destination} on {start_date}.
        Each option must include: airline, departure time, arrival time, duration (hours), price (in USD).
        The total price should be reasonable and ideally not exceed ${budget} for a round trip (unless impossible).
        Return ONLY valid JSON in the following format:
        [
            {{"airline": "Delta", "departure": "08:00", "arrival": "11:30", "duration": 3.5, "price": 350}},
            ...
        ]
        """
        messages = [{"role": "user", "content": prompt}]
        response = self.llm.simple_completion(messages, temperature=0.5)
        try:
            return json.loads(response)
        except Exception:
            return [
                {"airline": "Mock Airlines", "departure": "09:00", "arrival": "12:00", "duration": 3.0, "price": 400},
                {"airline": "SkyHigh", "departure": "14:00", "arrival": "17:30", "duration": 3.5, "price": 320},
            ]