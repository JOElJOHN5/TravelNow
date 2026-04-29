import os
import re
from fastapi import FastAPI, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from client import OpenRouterClient
from config import AppConfig
from graph_orchestrator import OrchestratorAgent

from dotenv import load_dotenv
load_dotenv()

app = FastAPI()

# Allow requests from your frontend (any origin during development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

cfg = AppConfig.from_env()

@app.post("/plan")
async def plan_trip(
    departure: str = Form(...),
    destination: str = Form(...),
    start_date: str = Form(...),
    end_date: str = Form(...),
    budget: float = Form(...),
    interests: str = Form(...),
):
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "")
    secondary_key = os.getenv("SECONDARY_OPENROUTER_API_KEY", "")
    flight_key = os.getenv("FLIGHT_API_KEY", "")
    hotel_key = os.getenv("HOTEL_API_KEY", "")

    if not openrouter_key:
        return JSONResponse({"error": "Missing OpenRouter API key"}, status_code=400)

    user_req = {
        "departure": departure,
        "destination": destination,
        "start_date": start_date,
        "end_date": end_date,
        "budget": budget,
        "interests": interests,
    }

    llm_primary = OpenRouterClient(api_key=openrouter_key, model=cfg.model)
    llm_secondary = OpenRouterClient(
        api_key=secondary_key if secondary_key else openrouter_key,
        model=cfg.secondary_model if secondary_key else cfg.model,
    )
    planner = OrchestratorAgent(
        llm_primary, llm_secondary,
        flight_api_key=flight_key, hotel_api_key=hotel_key
    )

    try:
        result = planner.create_itinerary(user_req, progress_cb=None)
        # Clean HTML tags from itinerary text
        if "itinerary_text" in result:
            result["itinerary_text"] = re.sub(r"<[^>]+>", "", result["itinerary_text"])
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)