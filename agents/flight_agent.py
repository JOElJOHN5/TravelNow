import json
import requests
from typing import Dict, List, Optional
from client import OpenRouterClient


def _fmt_duration(seconds: int) -> str:
    """Convert seconds → '7h 30m'."""
    h = seconds // 3600
    m = (seconds % 3600) // 60
    return f"{h}h {m:02d}m" if m else f"{h}h"


def _hhmm(iso: str) -> str:
    """Extract HH:MM from an ISO datetime string."""
    if "T" in iso:
        return iso.split("T")[1][:5]
    return iso[:5] if iso else "00:00"


class FlightAgent:
    def __init__(self, llm_client: OpenRouterClient, api_key: str = ""):
        self.llm = llm_client
        self.api_key = api_key
        self.last_api_response = None

    # ------------------------------------------------------------------
    # Airport code lookup
    # ------------------------------------------------------------------
    def _get_airport_code(self, city_name: str) -> str:
        iata_map = {
            "mumbai": "BOM", "delhi": "DEL", "bangalore": "BLR", "chennai": "MAA",
            "kolkata": "CCU", "hyderabad": "HYD", "pune": "PNQ", "ahmedabad": "AMD",
            "goa": "GOI", "jaipur": "JAI", "chicago": "ORD", "new york": "JFK",
            "los angeles": "LAX", "san francisco": "SFO", "london": "LHR", "paris": "CDG",
            "tokyo": "HND", "dubai": "DXB", "singapore": "SIN", "hong kong": "HKG",
            "sydney": "SYD", "toronto": "YYZ", "amsterdam": "AMS", "frankfurt": "FRA",
            "madrid": "MAD", "rome": "FCO", "barcelona": "BCN", "bangkok": "BKK",
            "seoul": "ICN", "beijing": "PEK", "shanghai": "PVG", "istanbul": "IST",
            "moscow": "SVO", "cairo": "CAI", "johannesburg": "JNB", "mexico city": "MEX",
            "sao paulo": "GRU", "buenos aires": "EZE", "miami": "MIA", "boston": "BOS",
            "seattle": "SEA", "dallas": "DFW", "denver": "DEN", "atlanta": "ATL",
            "phoenix": "PHX", "houston": "IAH", "washington": "IAD", "minneapolis": "MSP",
        }
        city_lower = city_name.strip().lower()
        if city_lower in iata_map:
            return iata_map[city_lower]
        prompt = (
            f"Return only the IATA airport code for {city_name}. "
            "Example: 'Mumbai' -> 'BOM'. Only the 3-letter code, nothing else."
        )
        response = self.llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.2)
        return response.strip().upper()[:3]

    # ------------------------------------------------------------------
    # Main search entry point
    # ------------------------------------------------------------------
    def search(self, departure: str, destination: str, start_date: str, budget: float) -> List[Dict]:
        if not self.api_key:
            return self._llm_fallback(departure, destination, start_date, budget)

        try:
            dep_code = self._get_airport_code(departure)
            dest_code = self._get_airport_code(destination)

            url = "https://booking-com15.p.rapidapi.com/api/v1/flights/searchFlights"
            querystring = {
                "fromId": f"{dep_code}.AIRPORT",
                "toId": f"{dest_code}.AIRPORT",
                "departDate": start_date,
                "adults": "1",
                "children": "0",
                "sort": "BEST",
                "cabinClass": "ECONOMY",
                "currency_code": "USD",
                "pageNo": "1",
            }
            headers = {
                "x-rapidapi-key": self.api_key,
                "x-rapidapi-host": "booking-com15.p.rapidapi.com",
                "Content-Type": "application/json",
            }

            resp = requests.get(url, headers=headers, params=querystring, timeout=15)
            data = resp.json()
            self.last_api_response = data

            if not data.get("status", False):
                print(f"[FlightAgent] API error: {data.get('message')}")
                return self._llm_fallback(departure, destination, start_date, budget)

            flight_offers = data.get("data", {}).get("flightOffers", [])
            if not flight_offers:
                print("[FlightAgent] No flightOffers found, falling back to LLM")
                return self._llm_fallback(departure, destination, start_date, budget)

            flights = []
            for offer in flight_offers[:5]:
                parsed = self._parse_offer(offer, departure, destination)
                if parsed:
                    flights.append(parsed)

            if flights:
                return flights

            print("[FlightAgent] All offers failed to parse, falling back to LLM")
            return self._llm_fallback(departure, destination, start_date, budget)

        except Exception as e:
            print(f"[FlightAgent] Exception: {type(e).__name__}: {e}")
            import traceback; traceback.print_exc()
            return self._llm_fallback(departure, destination, start_date, budget)

    # ------------------------------------------------------------------
    # Parse a single flight offer — iterates EVERY leg
    # ------------------------------------------------------------------
    def _parse_offer(self, offer: Dict, origin_city: str, dest_city: str) -> Optional[Dict]:
        """
        Returns a fully-populated flight dict with per-leg breakdown and layover info.
        Fields:
          airline, flight_numbers, operating_airlines,
          origin, destination, origin_code, destination_code,
          departure_time, arrival_time, total_duration,
          num_stops, stops_label, price, cabin_class,
          legs: [ { leg_number, airline, flight_number,
                    departure_time, arrival_time, duration,
                    origin_code, origin_city, origin_name,
                    destination_code, destination_city, destination_name,
                    layover_after } ]
        """
        segments = offer.get("segments", [])
        if not segments:
            return None

        seg = segments[0]          # outbound segment
        legs = seg.get("legs", [])
        if not legs:
            return None

        # Segment-level overall times
        seg_dep = _hhmm(seg.get("departureTime", ""))
        seg_arr = _hhmm(seg.get("arrivalTime", ""))
        total_seconds = seg.get("totalTime", 0)

        # Price
        pb = offer.get("priceBreakdown", {})
        tp = pb.get("total", {})
        price = round(tp.get("units", 0) + tp.get("nanos", 0) / 1e9, 2)

        # ---- iterate every leg ----------------------------------------
        parsed_legs = []
        all_flight_numbers = []
        all_airlines: set = set()

        for i, leg in enumerate(legs):
            carriers = leg.get("carriersData", [])
            leg_airline = carriers[0].get("name", "Unknown") if carriers else "Unknown"
            leg_airline_code = carriers[0].get("code", "") if carriers else ""
            all_airlines.add(leg_airline)

            flight_info = leg.get("flightInfo", {})
            fn_num = str(flight_info.get("flightNumber", ""))
            full_fn = f"{leg_airline_code}{fn_num}".strip() if fn_num else leg_airline_code
            if full_fn:
                all_flight_numbers.append(full_fn)

            leg_dep_raw = leg.get("departureTime", "")
            leg_arr_raw = leg.get("arrivalTime", "")
            leg_dep = _hhmm(leg_dep_raw)
            leg_arr = _hhmm(leg_arr_raw)
            leg_seconds = leg.get("totalTime", 0)

            dep_airport = leg.get("departureAirport", {})
            arr_airport = leg.get("arrivalAirport", {})

            dep_iata  = dep_airport.get("code", "")
            dep_name  = dep_airport.get("name", "")
            dep_city  = dep_airport.get("cityName", origin_city if i == 0 else "")
            arr_iata  = arr_airport.get("code", "")
            arr_name  = arr_airport.get("name", "")
            arr_city  = arr_airport.get("cityName", dest_city if i == len(legs) - 1 else "")

            # Layover between this leg and the next
            layover_str: Optional[str] = None
            if i < len(legs) - 1:
                next_leg = legs[i + 1]
                next_dep_raw = next_leg.get("departureTime", "")
                if "T" in leg_arr_raw and "T" in next_dep_raw:
                    from datetime import datetime
                    try:
                        arr_dt      = datetime.strptime(leg_arr_raw[:19],  "%Y-%m-%dT%H:%M:%S")
                        next_dep_dt = datetime.strptime(next_dep_raw[:19], "%Y-%m-%dT%H:%M:%S")
                        layover_secs = int((next_dep_dt - arr_dt).total_seconds())
                        layover_str = _fmt_duration(max(layover_secs, 0))
                    except Exception:
                        layover_str = "N/A"

            parsed_legs.append({
                "leg_number":        i + 1,
                "airline":           leg_airline,
                "flight_number":     full_fn,
                "departure_time":    leg_dep,
                "arrival_time":      leg_arr,
                "duration":          _fmt_duration(leg_seconds) if leg_seconds else "N/A",
                "origin_code":       dep_iata,
                "origin_city":       dep_city,
                "origin_name":       dep_name or dep_city,
                "destination_code":  arr_iata,
                "destination_city":  arr_city,
                "destination_name":  arr_name or arr_city,
                "layover_after":     layover_str,
            })

        num_stops = len(legs) - 1

        return {
            # --- Summary (used by BudgetAgent & final prompt) ---
            "airline":            parsed_legs[0]["airline"] if parsed_legs else "Unknown",
            "flight_numbers":     " / ".join(all_flight_numbers) if all_flight_numbers else "N/A",
            "operating_airlines": " + ".join(sorted(all_airlines)),
            "origin":             origin_city,
            "destination":        dest_city,
            "origin_code":        parsed_legs[0]["origin_code"] if parsed_legs else "",
            "destination_code":   parsed_legs[-1]["destination_code"] if parsed_legs else "",
            "departure_time":     seg_dep,
            "arrival_time":       seg_arr,
            "total_duration":     _fmt_duration(total_seconds) if total_seconds else "N/A",
            "num_stops":          num_stops,
            "stops_label":        "Non-stop" if num_stops == 0 else f"{num_stops} stop{'s' if num_stops > 1 else ''}",
            "price":              price,
            "cabin_class":        "Economy",
            # --- Per-leg detail ---
            "legs":               parsed_legs,
        }

    # ------------------------------------------------------------------
    # LLM fallback — same rich schema as real API
    # ------------------------------------------------------------------
    def _llm_fallback(self, departure: str, destination: str, start_date: str, budget: float) -> List[Dict]:
        prompt = f"""
You are a flight search agent. Generate 3 realistic flight options from {departure} to {destination} on {start_date}.

Return ONLY a valid JSON array. Each element must have EXACTLY these keys:
- "airline": main airline name string
- "flight_numbers": e.g. "AA 100" or "UA 202 / LH 405" for connections
- "operating_airlines": all airlines, e.g. "American Airlines" or "United Airlines + Lufthansa"
- "origin": "{departure}"
- "destination": "{destination}"
- "origin_code": IATA code for {departure}
- "destination_code": IATA code for {destination}
- "departure_time": "HH:MM"
- "arrival_time": "HH:MM"
- "total_duration": e.g. "9h 15m"
- "num_stops": 0, 1, or 2 (integer)
- "stops_label": "Non-stop", "1 stop", or "2 stops"
- "price": round-trip USD price under ${budget} (number)
- "cabin_class": "Economy"
- "legs": array of leg objects. Non-stop = 1 leg, 1-stop = 2 legs. Each leg:
    - "leg_number": 1-based integer
    - "airline": airline for this leg
    - "flight_number": e.g. "AA 100"
    - "departure_time": "HH:MM"
    - "arrival_time": "HH:MM"
    - "duration": e.g. "5h 30m"
    - "origin_code": IATA
    - "origin_city": city name
    - "origin_name": full airport name
    - "destination_code": IATA
    - "destination_city": city name
    - "destination_name": full airport name
    - "layover_after": layover duration like "1h 45m" for intermediate legs, null for the final leg

Include a mix: one non-stop and one or two 1-stop options. Vary airlines and times realistically.
Return ONLY the JSON array, no explanation, no markdown fences.
"""
        response = self.llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.5)
        try:
            text = response.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.rsplit("```", 1)[0].strip()
            return json.loads(text)
        except Exception as e:
            print(f"[FlightAgent] LLM fallback parse error: {e}\nRaw:\n{response[:300]}")
            # Hard-coded safe fallback preserving the full schema
            return [
                {
                    "airline": "American Airlines",
                    "flight_numbers": "AA 100",
                    "operating_airlines": "American Airlines",
                    "origin": departure, "destination": destination,
                    "origin_code": "ORD", "destination_code": "CDG",
                    "departure_time": "09:00", "arrival_time": "23:30",
                    "total_duration": "9h 30m", "num_stops": 0,
                    "stops_label": "Non-stop", "price": 750.0, "cabin_class": "Economy",
                    "legs": [{
                        "leg_number": 1, "airline": "American Airlines", "flight_number": "AA 100",
                        "departure_time": "09:00", "arrival_time": "23:30", "duration": "9h 30m",
                        "origin_code": "ORD", "origin_city": departure, "origin_name": "O'Hare Intl Airport",
                        "destination_code": "CDG", "destination_city": destination,
                        "destination_name": "Charles de Gaulle Airport", "layover_after": None,
                    }],
                },
                {
                    "airline": "United Airlines",
                    "flight_numbers": "UA 930 / LH 1234",
                    "operating_airlines": "United Airlines + Lufthansa",
                    "origin": departure, "destination": destination,
                    "origin_code": "ORD", "destination_code": "CDG",
                    "departure_time": "07:15", "arrival_time": "22:45",
                    "total_duration": "13h 30m", "num_stops": 1,
                    "stops_label": "1 stop", "price": 560.0, "cabin_class": "Economy",
                    "legs": [
                        {
                            "leg_number": 1, "airline": "United Airlines", "flight_number": "UA 930",
                            "departure_time": "07:15", "arrival_time": "14:30", "duration": "8h 15m",
                            "origin_code": "ORD", "origin_city": departure, "origin_name": "O'Hare Intl Airport",
                            "destination_code": "FRA", "destination_city": "Frankfurt",
                            "destination_name": "Frankfurt Airport", "layover_after": "2h 15m",
                        },
                        {
                            "leg_number": 2, "airline": "Lufthansa", "flight_number": "LH 1234",
                            "departure_time": "16:45", "arrival_time": "18:10", "duration": "1h 25m",
                            "origin_code": "FRA", "origin_city": "Frankfurt", "origin_name": "Frankfurt Airport",
                            "destination_code": "CDG", "destination_city": destination,
                            "destination_name": "Charles de Gaulle Airport", "layover_after": None,
                        },
                    ],
                },
            ]