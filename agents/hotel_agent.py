import json
from typing import Dict, List
from client import OpenRouterClient


class HotelAgent:
    """Generates hotel options. Supports future external hotel API integration."""
    def __init__(self, llm_client: OpenRouterClient, api_key: str = ""):
        self.llm = llm_client
        self.api_key = api_key  # reserved for future real hotel API usage

    def search(self, destination: str, check_in: str, check_out: str, budget: float) -> List[Dict]:
        # Future path:
        # if self.api_key:
        #     return call_real_hotel_api(...)

        if self.api_key:
            import requests
            url = "https://api.yourhotelprovider.com/v1/hotels"
            params = {
                "city": destination,
                "checkin": check_in,
                "checkout": check_out,
                "price_max": budget,
                "api_key": self.api_key
            }
            response = requests.get(url, params=params)
            data = response.json()
            hotels = []
            for item in data.get("hotels", []):
                hotels.append({
                    "name": item["name"],
                    "price_per_night": item["price_per_night"],
                    "rating": item["rating"],
                    "distance_km": item["distance_center_km"]
                })
            return hotels


        else:
            prompt = f"""
            You are a hotel recommendation agent. Suggest 2-3 hotels in {destination} for a stay from {check_in} to {check_out}.
            Each hotel must include: name, price per night (USD), rating (1-5), distance to city center (km).
            Total stay cost should not exceed ${budget} for the entire stay.
            Return ONLY valid JSON:
            [
                {{"name": "Grand Plaza", "price_per_night": 120, "rating": 4.5, "distance_km": 1.2}},
                ...
            ]
            """
            messages = [{"role": "user", "content": prompt}]
            response = self.llm.simple_completion(messages, temperature=0.5)
            try:
                return json.loads(response)
            except Exception:
                return [
                    {"name": "Comfort Inn", "price_per_night": 90, "rating": 4.0, "distance_km": 2.0},
                    {"name": "Luxury Stay", "price_per_night": 150, "rating": 4.8, "distance_km": 0.8},
                ]