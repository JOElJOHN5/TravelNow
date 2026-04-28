import json
import re
from datetime import datetime
from typing import Annotated, Dict, List, Any, TypedDict, Optional
import operator
import traceback

from langgraph.graph import StateGraph, END
from client import OpenRouterClient

from agents import FlightAgent, HotelAgent, ActivityAgent, BudgetAgent
from reflection_agent import ReviewerAgent


# ── Helpers ───────────────────────────────────────────────────────
def _clean(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_json(text: str) -> Any:
    """Extract first JSON object or array from LLM response."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.rsplit("```", 1)[0].strip()
    m = re.search(r"(\[.*?\]|\{.*?\})", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group())
        except Exception:
            pass
    return None


# ── Shared State ──────────────────────────────────────────────────
class TravelPlanState(TypedDict):
    user_input: Dict[str, Any]
    flights:    Annotated[List[Dict], operator.add]
    hotels:     Annotated[List[Dict], operator.add]
    activities: Annotated[List[Dict], operator.add]
    selected_flight: Dict
    selected_hotel:  Dict
    budget_state:    Dict
    review_a: List[Dict]
    review_b: List[Dict]
    consensus_action: str
    consensus_detail: Dict
    consensus_reasoning: str
    itinerary_text:  str
    iteration_count: int


# ── Orchestrator ──────────────────────────────────────────────────
class OrchestratorAgent:
    def __init__(
        self,
        primary_llm: OpenRouterClient,
        secondary_llm: OpenRouterClient,
        flight_api_key: str = "",
        hotel_api_key: str = "",
    ):
        self.primary_llm = primary_llm
        self.secondary_llm = secondary_llm

        self.flight_agent   = FlightAgent(primary_llm,  api_key=flight_api_key)
        self.hotel_agent    = HotelAgent(primary_llm,   api_key=hotel_api_key)
        self.activity_agent = ActivityAgent(primary_llm)

        self.reviewer_a = ReviewerAgent(
            secondary_llm,
            persona=(
                "You are a budget-conscious travel reviewer. "
                "Flag only concrete cost problems: overpaying vs available alternatives, "
                "budget overruns, or poor value. Ignore comfort/quality concerns. "
                "Return a JSON array of {\"issue\", \"suggestion\", \"priority\": \"high\"|\"low\"} objects. "
                "If nothing is wrong, return []."
            ),
            name="ReviewerA",
        )
        self.reviewer_b = ReviewerAgent(
            secondary_llm,
            persona=(
                "You are a comfort and quality travel reviewer. "
                "Flag only concrete quality problems: low review scores, poor location, "
                "long stopovers, or amenity gaps vs the traveller's stated interests. "
                "Return a JSON array of {\"issue\", \"suggestion\", \"priority\": \"high\"|\"low\"} objects. "
                "If nothing is wrong, return []."
            ),
            name="ReviewerB",
        )

        self.graph = self._build_graph()

    # ── Graph construction ──────────────────────────────────────
    def _build_graph(self) -> StateGraph:
        g = StateGraph(TravelPlanState)

        g.add_node("dispatch",          self._safe(self._dispatch_node))
        g.add_node("flight_search",     self._safe(self._flight_search_node))
        g.add_node("hotel_search",      self._safe(self._hotel_search_node))
        g.add_node("activity_plan",     self._safe(self._activity_plan_node))
        g.add_node("initial_selection", self._safe(self._initial_selection_node))
        g.add_node("reviewer_a",        self._safe(self._reviewer_a_node))
        g.add_node("reviewer_b",        self._safe(self._reviewer_b_node))
        g.add_node("consensus",         self._safe(self._consensus_node))
        g.add_node("budget_opt",        self._safe(self._budget_opt_node))
        g.add_node("final_planner",     self._safe(self._final_planner_node))

        g.set_entry_point("dispatch")

        g.add_edge("dispatch",      "flight_search")
        g.add_edge("dispatch",      "hotel_search")
        g.add_edge("dispatch",      "activity_plan")

        g.add_edge("flight_search", "initial_selection")
        g.add_edge("hotel_search",  "initial_selection")
        g.add_edge("activity_plan", "initial_selection")


        g.add_edge("initial_selection", "reviewer_a")
        g.add_edge("initial_selection", "reviewer_b")

        g.add_edge("reviewer_a", "consensus")
        g.add_edge("reviewer_b", "consensus")

        g.add_conditional_edges(
            "consensus",
            self._route_after_consensus,
            {"budget_opt": "budget_opt", "final_planner": "final_planner"},
        )

        g.add_edge("budget_opt", "reviewer_a")
        g.add_edge("budget_opt", "reviewer_b")

        g.add_edge("final_planner", END)

        return g.compile()

    # ── Wrapper to never return None ────────────────────────────
    def _safe(self, func):
        """Decorator that catches exceptions, logs them, and returns a safe empty dict."""
        def wrapper(state):
            try:
                return func(state)
            except Exception as e:
                print(f"❌ Node {func.__name__} failed: {e}")
                traceback.print_exc()
                return {}  # empty dict – state stays unchanged
        return wrapper

    # ── Node implementations ────────────────────────────────────

    def _dispatch_node(self, state: TravelPlanState) -> Dict:
        return {
            "flights": [], "hotels": [], "activities": [],
            "review_a": [], "review_b": [],
            "consensus_action": "none", "consensus_detail": {},
            "consensus_reasoning": "", "iteration_count": 0,
            "itinerary_text": "",
        }

    def _flight_search_node(self, state: TravelPlanState) -> Dict:
        u = state["user_input"]
        results = self.flight_agent.search(
            u["departure"], u["destination"],
            u["start_date"], u["budget"] * 0.5,
        )
        return {"flights": results}

    def _hotel_search_node(self, state: TravelPlanState) -> Dict:
        u = state["user_input"]
        results = self.hotel_agent.search(
            u["destination"],
            u["start_date"], u["end_date"],
            u["budget"] * 0.4,
        )
        return {"hotels": results}

    def _activity_plan_node(self, state: TravelPlanState) -> Dict:
        u = state["user_input"]
        results = self.activity_agent.plan(
            u["destination"], u["interests"],
            u["start_date"], u["end_date"],
        )
        return {"activities": results}

    def _join_node(self, state: TravelPlanState) -> Dict:
        return {}

    def _initial_selection_node(self, state: TravelPlanState) -> Dict:
        u = state["user_input"]
        num_nights = (
            datetime.strptime(u["end_date"],   "%Y-%m-%d") -
            datetime.strptime(u["start_date"], "%Y-%m-%d")
        ).days

        budget_state = BudgetAgent.validate(
            state["flights"], state["hotels"],
            state["activities"], u["budget"], num_nights,
        )
        return {
            "selected_flight": budget_state["selected_flight"],
            "selected_hotel":  budget_state["selected_hotel"],
            "budget_state":    budget_state,
        }

    def _reviewer_a_node(self, state: TravelPlanState) -> Dict:
        critiques = self.reviewer_a.critique(
            plan={
                "selected_flight": state["selected_flight"],
                "selected_hotel":  state["selected_hotel"],
                "activities":      state["activities"],
                "total_cost":      state["budget_state"].get("total_cost", 0),
                "within_budget":   state["budget_state"].get("within_budget", True),
            },
            user_input=state["user_input"],
            available_options={
                "flights": state["flights"],
                "hotels":  state["hotels"],
            },
        )
        return {"review_a": critiques}

    def _reviewer_b_node(self, state: TravelPlanState) -> Dict:
        critiques = self.reviewer_b.critique(
            plan={
                "selected_flight": state["selected_flight"],
                "selected_hotel":  state["selected_hotel"],
                "activities":      state["activities"],
                "total_cost":      state["budget_state"].get("total_cost", 0),
                "within_budget":   state["budget_state"].get("within_budget", True),
            },
            user_input=state["user_input"],
            available_options={
                "flights": state["flights"],
                "hotels":  state["hotels"],
            },
        )
        return {"review_b": critiques}

    def _consensus_node(self, state: TravelPlanState) -> Dict:
        review_a = state.get("review_a", [])
        review_b = state.get("review_b", [])

        if not review_a and not review_b:
            return {
                "consensus_action": "none",
                "consensus_detail": {},
                "consensus_reasoning": "Both reviewers had no critiques.",
            }

        prompt = f"""You are a consensus moderator. Two independent travel reviewers analysed the same plan — decide if a change is warranted.

REVIEWER A (budget): {json.dumps(review_a)}
REVIEWER B (comfort): {json.dumps(review_b)}

Current selection:
- Flight: {state['selected_flight'].get('airline','?')} ${state['selected_flight'].get('price',0):.0f} ({len(state['flights'])} alternatives, indices 0–{len(state['flights'])-1})
- Hotel: {state['selected_hotel'].get('name','?')} ${state['selected_hotel'].get('price_per_night',0):.0f}/night score={state['selected_hotel'].get('review_score',0)} ({len(state['hotels'])} alternatives, indices 0–{len(state['hotels'])-1})

Rules:
1. Only act if BOTH reviewers flagged the same type of problem (flight or hotel).
2. Choose the single highest-impact change. Do not chain changes.
3. If reviewers disagree or one has no concerns, set action to "none".

Return ONLY valid JSON — no markdown, no explanation outside the object:
{{"action": "change_flight"|"change_hotel"|"none", "detail": {{"flight_index": N}} | {{"hotel_index": N}} | {{}}, "reasoning": "<one sentence>"}}"""
        resp   = self.secondary_llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.4)
        parsed = _parse_json(resp)

        if not parsed or not isinstance(parsed, dict):
            parsed = {"action": "none", "detail": {}, "reasoning": "Could not parse consensus."}

        return {
            "consensus_action":    parsed.get("action", "none"),
            "consensus_detail":    parsed.get("detail", {}),
            "consensus_reasoning": parsed.get("reasoning", ""),
            "iteration_count":     state.get("iteration_count", 0) + 1,
        }

    def _budget_opt_node(self, state: TravelPlanState) -> Dict:
        action = state.get("consensus_action", "none")
        detail = state.get("consensus_detail", {})
        flights = state["flights"]
        hotels  = state["hotels"]

        selected_flight = state["selected_flight"]
        selected_hotel  = state["selected_hotel"]

        if not selected_flight or not selected_hotel:
            # Something went wrong – abort optimisation
            return {}

        if action == "change_flight":
            idx = detail.get("flight_index", 0)
            if 0 <= idx < len(flights):
                selected_flight = flights[idx]

        elif action == "change_hotel":
            idx = detail.get("hotel_index", 0)
            if 0 <= idx < len(hotels):
                selected_hotel = hotels[idx]

        u = state["user_input"]
        num_nights = (
            datetime.strptime(u["end_date"],   "%Y-%m-%d") -
            datetime.strptime(u["start_date"], "%Y-%m-%d")
        ).days

        budget_state = BudgetAgent.validate(
            [selected_flight], [selected_hotel],
            state["activities"], u["budget"], num_nights,
        )
        return {
            "selected_flight": selected_flight,
            "selected_hotel":  selected_hotel,
            "budget_state":    budget_state,
            "review_a": [],
            "review_b": [],
        }

    def _final_planner_node(self, state: TravelPlanState) -> Dict:
        u = state["user_input"]
        h = state["selected_hotel"]
        f = state["selected_flight"]
        b = state["budget_state"]

        # Safety: if critical data missing, abort
        if not h or not f or not b:
            return {"itinerary_text": "❌ Unable to generate itinerary due to missing data."}

        outbound = f.get("outbound") or {}
        ret      = f.get("return") or {}

        prompt = f"""Write a travel itinerary in clean Markdown. No HTML. No preamble — start with ## Flight.

TRIP DATA (reproduce exactly — do not invent values):

Flight: {f.get('operating_airlines', f.get('airline','?'))} | {f.get('flight_numbers','?')} | {f.get('cabin_class','Economy')} | ${f.get('price',0):,.2f} round-trip
  Outbound: {outbound.get('departure_date','?')} {outbound.get('departure_time','?')}→{outbound.get('arrival_time','?')} ({outbound.get('total_duration','?')}, {outbound.get('stops_label','?')})
  Return:   {ret.get('departure_date','?')} {ret.get('departure_time','?')}→{ret.get('arrival_time','?')} ({ret.get('total_duration','?')}, {ret.get('stops_label','?')})
  Airport code: {f.get('origin_code','')}

Hotel: {h.get('name','?')} {'★' * int(h.get('stars',0))} | Score {h.get('review_score',0)}/10 ({h.get('review_label','')} — {h.get('review_count',0):,} reviews)
  ${h.get('price_per_night',0):.2f}/night × {b.get('num_nights',1)} nights = ${h.get('total_price',0):.2f}
  {h.get('neighbourhood','')} | {h.get('distance_from_centre','')} | Check-in {h.get('checkin_from','14:00')}, out {h.get('checkout_until','12:00')} | Free cancellation: {'Yes' if h.get('free_cancellation') else 'No'}

AI Review: A (budget) {len(state.get('review_a',[]))} concern(s), B (comfort) {len(state.get('review_b',[]))} concern(s). Consensus: {state.get('consensus_action','none')} — {state.get('consensus_reasoning','')}

Activities: {json.dumps(state['activities'])}

Budget: flights ${b.get('flight_cost',0):,.2f} | hotel ${b.get('hotel_cost',0):,.2f} | activities ${b.get('activity_cost',0):,.2f} | total ${b.get('total_cost',0):,.2f} of ${u['budget']:,.2f} | {'Within budget ✅' if b.get('within_budget') else f"Over by ${b.get('shortfall',0):,.2f} ❌"}

OUTPUT — use these exact headings in order:
## Flight            ← full flight details
## Hotel             ← full hotel details  
## AI Review Summary ← one short paragraph
## Day 1 … ## Day N  ← one heading per day; each activity gets a one-line transport note (e.g. "Metro line 1 to X — 10 min")
## Travel Tips       ← (1) airport {f.get('origin_code','')} → {h.get('name','?')} transfer: mode + estimated cost; (2) recommended transit pass for {u['destination']}; (3) 3–4 concise tips on currency, safety, language, local customs
## Budget Summary    ← Markdown table: Category | Cost; bold the Total row
"""
        raw = self.secondary_llm.simple_completion([{"role": "user", "content": prompt}], temperature=0.5)
        return {"itinerary_text": _clean(raw)}

    def _route_after_consensus(self, state: TravelPlanState) -> str:
        if state.get("iteration_count", 0) >= 2:
            return "final_planner"
        if state.get("consensus_action", "none") != "none":
            return "budget_opt"
        return "final_planner"

    # ── Public interface ────────────────────────────────────────

    def create_itinerary(self, user_input: Dict, progress_cb=None) -> Dict:
        initial_state: TravelPlanState = {
            "user_input":          user_input,
            "flights":             [],
            "hotels":              [],
            "activities":          [],
            "selected_flight":     {},
            "selected_hotel":      {},
            "budget_state":        {},
            "review_a":            [],
            "review_b":            [],
            "consensus_action":    "none",
            "consensus_detail":    {},
            "consensus_reasoning": "",
            "itinerary_text":      "",
            "iteration_count":     0,
        }

        final_state = dict(initial_state)
        for event in self.graph.stream(initial_state):
            for node_name, state_update in event.items():
                if progress_cb:
                    progress_cb(f"✅ Node completed: **{node_name}**")
                if state_update is None:
                    print(f"⚠️  Node {node_name} returned None – skipping")
                    continue

                for k, v in state_update.items():
                    if isinstance(v, list) and isinstance(final_state.get(k), list):
                        final_state[k] = final_state[k] + v
                    else:
                        final_state[k] = v

        # Ensure critical keys are never None
        result = {
            "itinerary_text":      final_state.get("itinerary_text", ""),
            "cost_summary":        final_state.get("budget_state", {}),
            "activities":          final_state.get("activities", []),
            "all_flights":         final_state.get("flights", []),
            "all_hotels":          final_state.get("hotels", []),
            "selected_flight":     final_state.get("selected_flight", {}),
            "selected_hotel":      final_state.get("selected_hotel", {}),
            "review_a":            final_state.get("review_a", []),
            "review_b":            final_state.get("review_b", []),
            "consensus_action":    final_state.get("consensus_action", "none"),
            "consensus_reasoning": final_state.get("consensus_reasoning", ""),
            "iteration_count":     final_state.get("iteration_count", 0),
        }
        return result