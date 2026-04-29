import json
import re
import requests
from typing import Dict, List, Optional, Tuple
from client import OpenRouterClient

_RAPIDAPI_HOST = "booking-com15.p.rapidapi.com"
_BASE          = f"https://{_RAPIDAPI_HOST}/api/v1/hotels"

# 1 INR ≈ 0.012 USD (rough fallback conversion)
_INR_TO_USD = 0.012


def _to_usd(value: float, currency: str) -> float:
    if currency == "INR":
        return round(value * _INR_TO_USD, 2)
    return round(value, 2)


def _extract_miles_or_km(label: str) -> str:
    """Pull the distance phrase from the accessibilityLabel string."""
    # Matches patterns like "11 miles from centre" or "1.2 km from centre"
    m = re.search(r"[\d.]+ (?:miles?|km) from (?:centre|center)", label, re.IGNORECASE)
    return m.group(0) if m else ""


def _extract_neighbourhood(label: str) -> str:
    """Pull the neighbourhood name (first bullet item)."""
    parts = label.split("‎")
    # Find the part right after a • separator
    for i, part in enumerate(parts):
        p = part.strip().strip("•").strip()
        if p and not any(c.isdigit() for c in p[:3]) and "miles" not in p and "km" not in p:
            if len(p) > 1:
                return p
    return ""


def _best_value_score(hotel: Dict) -> float:
    """
    Score = review_score^2 / price_per_night
    Higher is better: rewards high ratings heavily, penalises expensive options.
    Returns 0 if price is zero to avoid division errors.
    """
    price = hotel.get("price_per_night", 0)
    if price <= 0:
        return 0.0
    rating = hotel.get("review_score", 0) or 0
    return (rating ** 2) / price


class HotelAgent:
    """
    Fetches real hotels via booking-com15.p.rapidapi.com.
    Falls back to LLM-generated data when no API key is provided.
    """

    def __init__(self, llm_client: OpenRouterClient, api_key: str = ""):
        self.llm     = llm_client
        self.api_key = api_key

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def search(
        self,
        destination: str,
        check_in: str,
        check_out: str,
        budget: float,
        adults: int = 1,
        room_qty: int = 1,
        currency_code: str = "USD",
    ) -> List[Dict]:
        if not self.api_key:
            return self._llm_fallback(destination, check_in, check_out, budget)

        try:
            dest_id, search_type = self._get_destination_id(destination)
            print(f"[HotelAgent] {destination} → dest_id={dest_id}, type={search_type}")

            raw_hotels = self._search_hotels(
                dest_id, search_type, check_in, check_out, adults, room_qty, currency_code
            )
            if not raw_hotels:
                print("[HotelAgent] No hotels returned, falling back to LLM")
                return self._llm_fallback(destination, check_in, check_out, budget)

            hotels = [self._parse_hotel(h, check_in, check_out) for h in raw_hotels]
            hotels = [h for h in hotels if h is not None]

            if not hotels:
                return self._llm_fallback(destination, check_in, check_out, budget)

            print(f"[HotelAgent] Parsed {len(hotels)} hotels")
            return hotels

        except Exception as e:
            print(f"[HotelAgent] {type(e).__name__}: {e}")
            import traceback; traceback.print_exc()
            return self._llm_fallback(destination, check_in, check_out, budget)

    # ------------------------------------------------------------------
    # Step 1 – resolve destination
    # ------------------------------------------------------------------
    def _get_destination_id(self, city_name: str) -> Tuple[str, str]:
        url = f"{_BASE}/searchDestination"
        headers = {
            "x-rapidapi-key":  self.api_key,
            "x-rapidapi-host": _RAPIDAPI_HOST,
            "Content-Type":    "application/json",
        }
        resp = requests.get(url, headers=headers, params={"query": city_name, "languagecode": "en-us"}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("data", [])
        if not results:
            raise ValueError(f"No destination found for '{city_name}'")
        # Prefer CITY result
        for r in results:
            if r.get("search_type", "").upper() == "CITY":
                return str(r["dest_id"]), r["search_type"]
        r = results[0]
        return str(r["dest_id"]), r.get("search_type", "CITY")

    # ------------------------------------------------------------------
    # Step 2 – search hotels
    # ------------------------------------------------------------------
    def _search_hotels(
        self,
        dest_id: str,
        search_type: str,
        arrival_date: str,
        departure_date: str,
        adults: int,
        room_qty: int,
        currency_code: str,
    ) -> List[Dict]:
        url = f"{_BASE}/searchHotels"
        headers = {
            "x-rapidapi-key":  self.api_key,
            "x-rapidapi-host": _RAPIDAPI_HOST,
            "Content-Type":    "application/json",
        }
        params = {
            "dest_id":          dest_id,
            "search_type":      search_type,
            "arrival_date":     arrival_date,
            "departure_date":   departure_date,
            "adults":           str(adults),
            "room_qty":         str(room_qty),
            "page_number":      "1",
            "units":            "metric",
            "temperature_unit": "c",
            "languagecode":     "en-us",
            "currency_code":    currency_code,
        }
        resp = requests.get(url, headers=headers, params=params, timeout=20)
        data = resp.json()
        if not data.get("status"):
            print(f"[HotelAgent] searchHotels error: {data.get('message')}")
            return []
        return data.get("data", {}).get("hotels", [])

    # ------------------------------------------------------------------
    # Step 3 – parse one raw hotel entry
    # ------------------------------------------------------------------
    def _parse_hotel(self, raw: Dict, check_in: str, check_out: str) -> Optional[Dict]:
        """
        Normalise a raw hotel dict into a clean, consistent schema.

        Key fields returned:
          id, name, stars, review_score, review_label, review_count,
          price_per_night (USD), total_price (USD), original_price (USD or None),
          num_nights, currency,
          checkin_from, checkin_until, checkout_from, checkout_until,
          latitude, longitude,
          neighbourhood, distance_from_centre,
          photo_url, is_preferred, free_cancellation
        """
        prop = raw.get("property", {})
        if not prop:
            return None

        label        = raw.get("accessibilityLabel", "")
        name         = prop.get("name", "Unknown Hotel")
        hotel_id     = prop.get("id", 0)
        stars        = prop.get("accuratePropertyClass", prop.get("propertyClass", 0))
        review_score = prop.get("reviewScore", 0.0) or 0.0
        rev_label    = prop.get("reviewScoreWord", "")
        rev_count    = prop.get("reviewCount", 0)
        latitude     = prop.get("latitude", 0.0)
        longitude    = prop.get("longitude", 0.0)
        photo_url    = (prop.get("photoUrls") or [""])[0]
        is_pref      = prop.get("isPreferred", False)
        currency     = prop.get("currency", "USD")

        checkin_info  = prop.get("checkin",  {})
        checkout_info = prop.get("checkout", {})

        # ---- Price: located at property.priceBreakdown, NOT hotel root ----
        price_bd    = prop.get("priceBreakdown", {})
        gross_obj   = price_bd.get("grossPrice", {})
        gross_val   = gross_obj.get("value", 0.0)
        gross_curr  = gross_obj.get("currency", currency)
        total_price = _to_usd(gross_val, gross_curr)

        strike_obj  = price_bd.get("strikethroughPrice", {})
        original_price: Optional[float] = None
        if strike_obj:
            original_price = _to_usd(
                strike_obj.get("value", 0.0),
                strike_obj.get("currency", gross_curr),
            )

        # Derive per-night price
        from datetime import datetime
        try:
            ci         = datetime.strptime(check_in,  "%Y-%m-%d")
            co         = datetime.strptime(check_out, "%Y-%m-%d")
            num_nights = max((co - ci).days, 1)
        except Exception:
            num_nights = 1

        price_per_night = round(total_price / num_nights, 2)

        # ---- Location from accessibilityLabel ----
        distance_from_centre = _extract_miles_or_km(label)
        neighbourhood        = _extract_neighbourhood(label)
        free_cancellation    = "Free cancellation" in label

        return {
            "id":                   hotel_id,
            "name":                 name,
            "stars":                stars,
            "review_score":         review_score,
            "review_label":         rev_label,
            "review_count":         rev_count,
            "price_per_night":      price_per_night,
            "total_price":          total_price,
            "original_price":       original_price,
            "currency":             "USD",
            "num_nights":           num_nights,
            "checkin_from":         checkin_info.get("fromTime", "14:00"),
            "checkin_until":        checkin_info.get("untilTime", "00:00"),
            "checkout_from":        checkout_info.get("fromTime", "00:00"),
            "checkout_until":       checkout_info.get("untilTime", "12:00"),
            "latitude":             latitude,
            "longitude":            longitude,
            "neighbourhood":        neighbourhood,
            "distance_from_centre": distance_from_centre,
            "photo_url":            photo_url,
            "is_preferred":         is_pref,
            "free_cancellation":    free_cancellation,
        }

    # ------------------------------------------------------------------
    # LLM fallback — same schema
    # ------------------------------------------------------------------
    def _llm_fallback(self, destination: str, check_in: str, check_out: str, budget: float) -> List[Dict]:
        from datetime import datetime
        try:
            num_nights = max((
                datetime.strptime(check_out, "%Y-%m-%d") -
                datetime.strptime(check_in,  "%Y-%m-%d")
            ).days, 1)
        except Exception:
            num_nights = 1

        prompt = f"""
Generate 5 realistic hotel options in {destination} for {check_in} to {check_out} ({num_nights} nights).
Total accommodation budget: ${budget:.0f} USD.

Return ONLY a valid JSON array. Each element must have:
- "id": unique integer
- "name": hotel name
- "stars": integer 3-5
- "review_score": float 6.0-9.8
- "review_label": "Pleasant"|"Good"|"Very good"|"Fabulous"|"Superb"|"Exceptional"
- "review_count": integer
- "price_per_night": USD (number)
- "total_price": price_per_night * {num_nights} (number)
- "original_price": null or discounted original price (number or null)
- "currency": "USD"
- "num_nights": {num_nights}
- "checkin_from": "14:00", "checkin_until": "00:00"
- "checkout_from": "00:00", "checkout_until": "12:00"
- "latitude": realistic float, "longitude": realistic float
- "neighbourhood": neighbourhood name
- "distance_from_centre": e.g. "0.5 miles from centre"
- "photo_url": ""
- "is_preferred": boolean
- "free_cancellation": boolean

Include a mix: budget (~$60-80/night), mid-range (~$120-180/night), luxury (~$250+/night).
Ensure some have high review scores (8.5+). Return ONLY the JSON array.
"""
        resp = self.llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.5)
        try:
            text = resp.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.rsplit("```", 1)[0].strip()
            return json.loads(text)
        except Exception as e:
            print(f"[HotelAgent] LLM fallback error: {e}")
            return [
                {"id": 1, "name": "City Grand Hotel", "stars": 4, "review_score": 8.6, "review_label": "Fabulous",
                 "review_count": 2100, "price_per_night": 140.0, "total_price": round(140.0 * num_nights, 2),
                 "original_price": None, "currency": "USD", "num_nights": num_nights,
                 "checkin_from": "14:00", "checkin_until": "00:00", "checkout_from": "00:00", "checkout_until": "12:00",
                 "latitude": 0.0, "longitude": 0.0, "neighbourhood": "City Centre",
                 "distance_from_centre": "0.4 miles from centre", "photo_url": "", "is_preferred": True, "free_cancellation": True},
                {"id": 2, "name": "Budget Express Inn", "stars": 3, "review_score": 7.4, "review_label": "Good",
                 "review_count": 530, "price_per_night": 65.0, "total_price": round(65.0 * num_nights, 2),
                 "original_price": None, "currency": "USD", "num_nights": num_nights,
                 "checkin_from": "13:00", "checkin_until": "00:00", "checkout_from": "00:00", "checkout_until": "11:00",
                 "latitude": 0.0, "longitude": 0.0, "neighbourhood": "Suburbs",
                 "distance_from_centre": "2.0 miles from centre", "photo_url": "", "is_preferred": False, "free_cancellation": True},
                {"id": 3, "name": "The Luxury Palace", "stars": 5, "review_score": 9.3, "review_label": "Exceptional",
                 "review_count": 3200, "price_per_night": 310.0, "total_price": round(310.0 * num_nights, 2),
                 "original_price": None, "currency": "USD", "num_nights": num_nights,
                 "checkin_from": "15:00", "checkin_until": "00:00", "checkout_from": "00:00", "checkout_until": "12:00",
                 "latitude": 0.0, "longitude": 0.0, "neighbourhood": "City Centre",
                 "distance_from_centre": "0.1 miles from centre", "photo_url": "", "is_preferred": True, "free_cancellation": False},
            ]