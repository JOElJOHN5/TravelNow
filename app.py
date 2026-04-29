"""
TripMate AI — Flask Backend Server
Replaces Streamlit with pure HTML/CSS to avoid dark mode leaks
"""
import os
import sys
import json
from pathlib import Path

# Add current directory to Python path for local imports
sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from datetime import datetime, timedelta
from config import AppConfig
from openrouter_client import OpenRouterClient
from graph_orchestrator import OrchestratorAgent

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = os.environ.get("SECRET_KEY", "your-secret-key-change-in-production")
CORS(app)

# ============================================================================
# DESTINATION IMAGES (same as Streamlit version)
# ============================================================================
DESTINATION_IMAGES = {
    "paris":     "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=900&q=80",
    "tokyo":     "https://images.unsplash.com/photo-1549144611-11a3b54e08c1?w=900&q=80",
    "london":    "https://images.unsplash.com/photo-1513635269975-59663e0ac1ad?w=900&q=80",
    "dubai":     "https://images.unsplash.com/photo-1512453693378-9f42edbc53d5?w=900&q=80",
    "new york":  "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=900&q=80",
    "barcelona": "https://images.unsplash.com/photo-1583422409516-2895a77f3df8?w=900&q=80",
    "amsterdam": "https://images.unsplash.com/photo-1520034475321-cbe63696469a?w=900&q=80",
    "rome":      "https://images.unsplash.com/photo-1552832860-3f4eaf304cc0?w=900&q=80",
    "bangkok":   "https://images.unsplash.com/photo-1515635348456-d42e5c4e5dc8?w=900&q=80",
    "singapore": "https://images.unsplash.com/photo-1517457373614-b7152f800fd1?w=900&q=80",
    "sydney":    "https://images.unsplash.com/photo-1506973404872-a4c40aaf538b?w=900&q=80",
    "miami":     "https://images.unsplash.com/photo-1511632765486-a01980e01a18?w=900&q=80",
}

CAROUSEL_IMAGES = [
    "https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=1600&q=60",
    "https://images.unsplash.com/photo-1549144611-11a3b54e08c1?w=1600&q=60",
    "https://images.unsplash.com/photo-1512453693378-9f42edbc53d5?w=1600&q=60",
    "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=1600&q=60",
    "https://images.unsplash.com/photo-1583422409516-2895a77f3df8?w=1600&q=60",
    "https://images.unsplash.com/photo-1552832860-3f4eaf304cc0?w=1600&q=60",
    "https://images.unsplash.com/photo-1515635348456-d42e5c4e5dc8?w=1600&q=60",
    "https://images.unsplash.com/photo-1506973404872-a4c40aaf538b?w=1600&q=60",
]

def get_destination_image(destination: str) -> str:
    return DESTINATION_IMAGES.get(
        (destination or "").lower().strip(),
        "https://images.unsplash.com/photo-1488646953014-85cb44e25828?w=900&q=80",
    )

# ============================================================================
# ROUTES
# ============================================================================

@app.route("/")
def index():
    """Serve main page"""
    cfg = AppConfig.from_env()
    return render_template("index.html", carousel_images=CAROUSEL_IMAGES, default_model=cfg.model)

@app.route("/api/search", methods=["POST"])
def api_search():
    """Execute travel search"""
    try:
        data = request.json
        
        # Validate required fields
        if not all(k in data for k in ["departure", "destination", "start_date", "end_date", "budget", "interests", "openrouter_key"]):
            return jsonify({"error": "Missing required fields"}), 400
        
        # Extract API keys
        openrouter_key = data.get("openrouter_key", "").strip()
        secondary_key = data.get("secondary_key", "").strip() or openrouter_key
        flight_key = data.get("flight_key", "").strip()
        hotel_key = data.get("hotel_key", "").strip()
        
        if not openrouter_key:
            return jsonify({"error": "OpenRouter API key is required"}), 400
        
        # Set environment variables
        os.environ["OPENROUTER_API_KEY"] = openrouter_key
        if flight_key:
            os.environ["FLIGHT_API_KEY"] = flight_key
        if hotel_key:
            os.environ["HOTEL_API_KEY"] = hotel_key
        
        # Build user request
        user_req = {
            "departure": data["departure"],
            "destination": data["destination"],
            "start_date": data["start_date"],
            "end_date": data["end_date"],
            "budget": float(data["budget"]),
            "interests": data["interests"],
        }
        
        # Create LLM clients and planner
        llm_primary = OpenRouterClient(api_key=openrouter_key)
        llm_secondary = OpenRouterClient(api_key=secondary_key)
        planner = OrchestratorAgent(llm_primary, llm_secondary,
                                   flight_api_key=flight_key, hotel_api_key=hotel_key)
        
        # Execute search
        result = planner.create_itinerary(user_req)
        
        # Store in session
        session["search_submitted"] = True
        session["user_request"] = user_req
        session["search_results"] = result
        session.modified = True
        
        return jsonify({
            "status": "success",
            "result": result
        }), 200
    
    except Exception as e:
        print(f"Search error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Search failed: {str(e)}"}), 500

@app.route("/api/destination-image", methods=["GET"])
def api_destination_image():
    """Get image URL for destination"""
    destination = request.args.get("destination", "")
    url = get_destination_image(destination)
    return jsonify({"url": url})

@app.route("/api/results", methods=["GET"])
def api_results():
    """Get stored results"""
    if not session.get("search_submitted"):
        return jsonify({"error": "No search results available"}), 404
    
    return jsonify({
        "user_request": session.get("user_request"),
        "search_results": session.get("search_results"),
    })

@app.route("/api/select-flight", methods=["POST"])
def api_select_flight():
    """Store selected flight"""
    data = request.json
    if "search_results" in session:
        session["search_results"]["selected_flight"] = data.get("flight", {})
        session.modified = True
    return jsonify({"status": "ok"})

@app.route("/api/select-hotel", methods=["POST"])
def api_select_hotel():
    """Store selected hotel"""
    data = request.json
    if "search_results" in session:
        session["search_results"]["selected_hotel"] = data.get("hotel", {})
        session.modified = True
    return jsonify({"status": "ok"})

@app.route("/health", methods=["GET"])
def health():
    """Health check"""
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
