import json
import requests
from typing import Dict, List, Optional
from client import OpenRouterClient


def _fmt_duration(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    return f"{h}h {m:02d}m" if m else f"{h}h"


def _hhmm(iso: str) -> str:
    if "T" in iso:
        return iso.split("T")[1][:5]
    return iso[:5] if iso else "N/A"


def _parse_date(iso: str) -> str:
    if "T" in iso:
        return iso.split("T")[0]
    return iso[:10] if iso else ""


class FlightAgent:
    def __init__(self, llm_client: OpenRouterClient, api_key: str = ""):
        self.llm = llm_client
        self.api_key = api_key
        self.last_api_response = None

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
        resp = self.llm.simple_completion(
            [{"role": "user", "content": f"Return only the IATA airport code for {city_name}. Example: 'Mumbai' -> 'BOM'. Only the 3-letter code."}],
            temperature=0.2,
        )
        return resp.strip().upper()[:3]

    def _search_one_way(self, origin: str, destination: str, date: str) -> List[Dict]:
        """Fetch one‑way flight options from origin to destination on given date."""
        try:
            dep_code  = self._get_airport_code(origin)
            dest_code = self._get_airport_code(destination)
            url = "https://booking-com15.p.rapidapi.com/api/v1/flights/searchFlights"
            headers = {
                "x-rapidapi-key":  self.api_key,
                "x-rapidapi-host": "booking-com15.p.rapidapi.com",
                "Content-Type": "application/json",
            }
            params = {
                "fromId": f"{dep_code}.AIRPORT",
                "toId": f"{dest_code}.AIRPORT",
                "departDate": date,
                "adults": "1",
                "children": "0",
                "sort": "BEST",
                "cabinClass": "ECONOMY",
                "currency_code": "USD",
                "pageNo": "1",
            }
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            data = resp.json()
            if not data.get("status"):
                return []
            offers = data.get("data", {}).get("flightOffers", [])
            flights = [self._parse_offer(o, origin, destination) for o in offers[:5]]
            return [f for f in flights if f]
        except Exception as e:
            print(f"[FlightAgent] {type(e).__name__}: {e}")


    def search(
        self,
        departure: str,
        destination: str,
        start_date: str,
        budget: float,
        end_date: Optional[str] = None,   # ← NEW parameter
        adults: int = 1,
    ) -> List[Dict]:
        # Try dual one‑way API calls
        if self.api_key and end_date:
            outbounds = self._search_one_way(departure, destination, start_date)
            inbounds  = self._search_one_way(destination, departure, end_date)
            if outbounds and inbounds:
                # Pair cheapest outbound with cheapest inbound
                out = sorted(outbounds, key=lambda x: x["price"])[0]
                inn = sorted(inbounds,  key=lambda x: x["price"])[0]
                # Merge into a round‑trip option
                round_trip = {
                    "airline":            out["airline"],
                    "flight_numbers":     f"{out['flight_numbers']} / {inn['flight_numbers']}",
                    "operating_airlines": " + ".join(sorted(set(
                        out["operating_airlines"].split(" + ") +
                        inn["operating_airlines"].split(" + ")
                    ))),
                    "origin":             departure,
                    "destination":        destination,
                    "origin_code":        out["origin_code"],
                    "destination_code":   out["destination_code"],
                    "price":              round(out["price"] + inn["price"], 2),
                    "cabin_class":        "Economy",
                    "outbound":           out["outbound"],
                    "return":             inn["outbound"],  # inbound's outbound segment becomes "return"
                    "departure_time":     out["departure_time"],
                    "arrival_time":       out["arrival_time"],
                    "total_duration":     out["total_duration"],
                    "num_stops":          out["num_stops"],
                    "stops_label":        out["stops_label"],
                    "legs":               out["legs"],
                }
                return [round_trip]  # You can return more combinations later
            else:
                # Fallback to LLM if one side fails
                return self._llm_fallback(departure, destination, start_date, budget)

        # No API key or no return date – use LLM fallback
        return self._llm_fallback(departure, destination, start_date, budget)

    def _parse_offer(self, offer: Dict, origin_city: str, dest_city: str) -> Optional[Dict]:
        segments = offer.get("segments", [])
        if not segments:
            return None
        pb    = offer.get("priceBreakdown", {})
        tp    = pb.get("total", {})
        price = round(tp.get("units", 0) + tp.get("nanos", 0) / 1e9, 2)

        outbound = self._parse_segment(segments[0], origin_city, dest_city)
        if not outbound:
            return None
        inbound = self._parse_segment(segments[1], dest_city, origin_city) if len(segments) > 1 else None

        all_airlines = set(outbound["airlines"])
        if inbound:
            all_airlines.update(inbound["airlines"])
        all_fns = outbound["fn_list"] + (inbound["fn_list"] if inbound else [])

        return {
            "airline":            outbound["primary_airline"],
            "flight_numbers":     " / ".join(all_fns) if all_fns else "N/A",
            "operating_airlines": " + ".join(sorted(all_airlines)),
            "origin":             origin_city,
            "destination":        dest_city,
            "origin_code":        outbound["legs"][0]["origin_code"] if outbound["legs"] else "",
            "destination_code":   outbound["legs"][-1]["destination_code"] if outbound["legs"] else "",
            "price":              price,
            "cabin_class":        "Economy",
            "outbound":           self._seg_to_dict(outbound),
            "return":             self._seg_to_dict(inbound) if inbound else None,
            # Convenience aliases
            "departure_time":  outbound["departure_time"],
            "arrival_time":    outbound["arrival_time"],
            "total_duration":  outbound["total_duration"],
            "num_stops":       outbound["num_stops"],
            "stops_label":     outbound["stops_label"],
            "legs":            outbound["legs"],
        }

    @staticmethod
    def _seg_to_dict(seg: Dict) -> Dict:
        return {
            "departure_time": seg["departure_time"], "departure_date": seg["departure_date"],
            "arrival_time":   seg["arrival_time"],   "arrival_date":   seg["arrival_date"],
            "total_duration": seg["total_duration"],
            "num_stops":      seg["num_stops"],       "stops_label":    seg["stops_label"],
            "legs":           seg["legs"],
        }

    def _parse_segment(self, seg: Dict, from_city: str, to_city: str) -> Optional[Dict]:
        legs_raw = seg.get("legs", [])
        if not legs_raw:
            return None
        total_secs = seg.get("totalTime", 0)
        parsed_legs = []
        fn_list = []
        airlines: set = set()

        for i, leg in enumerate(legs_raw):
            carriers    = leg.get("carriersData", [])
            leg_airline = carriers[0].get("name", "Unknown") if carriers else "Unknown"
            leg_code    = carriers[0].get("code", "") if carriers else ""
            airlines.add(leg_airline)

            fi     = leg.get("flightInfo", {})
            fn_num = str(fi.get("flightNumber", ""))
            full_fn = f"{leg_code}{fn_num}".strip() if fn_num else leg_code
            if full_fn:
                fn_list.append(full_fn)

            dep_raw = leg.get("departureTime", "")
            arr_raw = leg.get("arrivalTime", "")
            leg_sec = leg.get("totalTime", 0)

            dep_ap = leg.get("departureAirport", {})
            arr_ap = leg.get("arrivalAirport", {})

            layover_str: Optional[str] = None
            if i < len(legs_raw) - 1:
                next_dep_raw = legs_raw[i + 1].get("departureTime", "")
                if "T" in arr_raw and "T" in next_dep_raw:
                    from datetime import datetime as dt
                    try:
                        a = dt.strptime(arr_raw[:19], "%Y-%m-%dT%H:%M:%S")
                        b = dt.strptime(next_dep_raw[:19], "%Y-%m-%dT%H:%M:%S")
                        layover_str = _fmt_duration(max(int((b - a).total_seconds()), 0))
                    except Exception:
                        layover_str = "N/A"

            parsed_legs.append({
                "leg_number":       i + 1,
                "airline":          leg_airline,
                "flight_number":    full_fn,
                "departure_time":   _hhmm(dep_raw),
                "departure_date":   _parse_date(dep_raw),
                "arrival_time":     _hhmm(arr_raw),
                "arrival_date":     _parse_date(arr_raw),
                "duration":         _fmt_duration(leg_sec) if leg_sec else "N/A",
                "origin_code":      dep_ap.get("code", ""),
                "origin_city":      dep_ap.get("cityName", from_city if i == 0 else ""),
                "origin_name":      dep_ap.get("name", ""),
                "destination_code": arr_ap.get("code", ""),
                "destination_city": arr_ap.get("cityName", to_city if i == len(legs_raw) - 1 else ""),
                "destination_name": arr_ap.get("name", ""),
                "layover_after":    layover_str,
            })

        num_stops = len(legs_raw) - 1
        return {
            "primary_airline": parsed_legs[0]["airline"] if parsed_legs else "Unknown",
            "airlines":        airlines,
            "fn_list":         fn_list,
            "departure_time":  _hhmm(seg.get("departureTime", "")),
            "departure_date":  _parse_date(seg.get("departureTime", "")),
            "arrival_time":    _hhmm(seg.get("arrivalTime", "")),
            "arrival_date":    _parse_date(seg.get("arrivalTime", "")),
            "total_duration":  _fmt_duration(total_secs) if total_secs else "N/A",
            "num_stops":       num_stops,
            "stops_label":     "Non-stop" if num_stops == 0 else f"{num_stops} stop{'s' if num_stops > 1 else ''}",
            "legs":            parsed_legs,
        }

    def _llm_fallback(self, departure: str, destination: str, start_date: str, budget: float) -> List[Dict]:
        prompt = f"""
Generate 3 realistic ROUND-TRIP flight options from {departure} to {destination}, departing {start_date}.
Return ONLY a valid JSON array. Each element must have:
- "airline", "flight_numbers", "operating_airlines"
- "origin": "{departure}", "destination": "{destination}"
- "origin_code": IATA for {departure}, "destination_code": IATA for {destination}
- "price": round-trip USD (number, under ${budget})
- "cabin_class": "Economy"
- "outbound": object with "departure_time"(HH:MM), "departure_date"(YYYY-MM-DD), "arrival_time"(HH:MM), "arrival_date"(YYYY-MM-DD), "total_duration", "num_stops"(int), "stops_label", "legs"(array)
- "return": object with same keys for return journey
- "departure_time", "arrival_time", "total_duration", "num_stops", "stops_label", "legs": copy from outbound

Each leg: "leg_number", "airline", "flight_number", "departure_time"(HH:MM), "departure_date"(YYYY-MM-DD), "arrival_time"(HH:MM), "arrival_date"(YYYY-MM-DD), "duration", "origin_code", "origin_city", "origin_name", "destination_code", "destination_city", "destination_name", "layover_after"(string or null)

Mix: one non-stop and one 1-stop. Return ONLY the JSON array, no markdown.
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
            print(f"[FlightAgent] LLM fallback error: {e}")
            return [{
                "airline": "American Airlines", "flight_numbers": "AA 100 / AA 101",
                "operating_airlines": "American Airlines",
                "origin": departure, "destination": destination,
                "origin_code": "ORD", "destination_code": "CDG",
                "price": 750.0, "cabin_class": "Economy",
                "outbound": {
                    "departure_time": "09:00", "departure_date": start_date,
                    "arrival_time": "23:30", "arrival_date": start_date,
                    "total_duration": "9h 30m", "num_stops": 0, "stops_label": "Non-stop",
                    "legs": [{"leg_number": 1, "airline": "American Airlines", "flight_number": "AA 100",
                               "departure_time": "09:00", "departure_date": start_date,
                               "arrival_time": "23:30", "arrival_date": start_date,
                               "duration": "9h 30m", "origin_code": "ORD", "origin_city": departure,
                               "origin_name": "O'Hare Intl", "destination_code": "CDG",
                               "destination_city": destination, "destination_name": "Charles de Gaulle",
                               "layover_after": None}],
                },
                "return": {
                    "departure_time": "10:00", "departure_date": "TBD",
                    "arrival_time": "14:30", "arrival_date": "TBD",
                    "total_duration": "9h 30m", "num_stops": 0, "stops_label": "Non-stop",
                    "legs": [{"leg_number": 1, "airline": "American Airlines", "flight_number": "AA 101",
                               "departure_time": "10:00", "departure_date": "TBD",
                               "arrival_time": "14:30", "arrival_date": "TBD",
                               "duration": "9h 30m", "origin_code": "CDG", "origin_city": destination,
                               "origin_name": "Charles de Gaulle", "destination_code": "ORD",
                               "destination_city": departure, "destination_name": "O'Hare Intl",
                               "layover_after": None}],
                },
                "departure_time": "09:00", "arrival_time": "23:30",
                "total_duration": "9h 30m", "num_stops": 0, "stops_label": "Non-stop", "legs": [],
            }]