# ✈️ TripMate AI — Multi-Agent Travel Planning System

TripMate AI is an intelligent multi-agent travel planning system that uses multiple AI agents working together to generate personalized travel itineraries, recommend flights and hotels, optimize budgets, and review travel plans collaboratively.

The system demonstrates an Agentic AI architecture where multiple specialized agents coordinate through a graph-based orchestration workflow using LangGraph.

---

# 👥 Team Members

- Ritesh Goud Annela
- Joel Noble John
- Pruthvi Biradar
- Gnana Sai Teja Reddy Gangalapudi

---

# 📌 Project Description

TripMate AI is designed to simulate a real-world travel planning assistant powered by multiple collaborating AI agents.

The project includes:

- ✈️ Flight Search Agent
- 🏨 Hotel Search Agent
- 📍 Activity Planning Agent
- 💰 Budget Validation Agent
- 🧠 Reviewer / Reflection Agents
- 🔄 Consensus & Optimization Workflow
- 🌐 Interactive Frontend UI
- ⚡ LangGraph-based Multi-Agent Orchestration

The system allows users to:

- Search for flights and hotels
- Generate personalized itineraries
- Stay within a travel budget
- Receive AI-reviewed recommendations
- Compare comfort vs budget optimized plans
- View results in a modern frontend interface

The project demonstrates:
- Multi-agent collaboration
- Parallel agent execution
- Consensus-based reasoning
- Reflection/reviewer agents
- Tool usage and orchestration
- Agentic AI workflows using LangGraph

---

# 🧠 System Architecture

The system contains several specialized agents:

## 1. Flight Agent
Searches for flights using:
- Booking.com RapidAPI
- LLM fallback generation when APIs are unavailable

Features:
- IATA airport code resolution
- Flight parsing
- Budget-aware recommendations
- Round-trip flight planning

---

## 2. Hotel Agent
Searches for hotels using:
- Booking.com hotel APIs
- LLM fallback hotel generation

Features:
- Hotel scoring
- Review-based ranking
- Distance extraction
- Price normalization
- Best-value recommendations

---

## 3. Activity Agent
Generates daily travel itineraries using LLM reasoning.

Features:
- Day-by-day planning
- Interest-based activities
- JSON itinerary generation
- Automatic fallback handling

---

## 4. Budget Agent
Validates and optimizes:
- Flight costs
- Hotel costs
- Total travel budget

Features:
- Cost calculation
- Budget validation
- Upgrade suggestions
- Downgrade suggestions
- Best-value hotel selection

---

## 5. Reviewer Agents
Two independent reviewer agents critique the generated plan in parallel.

### Reviewer A
Focuses on:
- Budget optimization
- Cost efficiency
- Better value alternatives

### Reviewer B
Focuses on:
- Comfort
- Hotel quality
- Flight convenience
- Amenities

Both reviewers operate independently and their outputs are merged through a consensus node.

---

## 6. Orchestrator Agent
Built using LangGraph.

Responsibilities:
- Managing agent workflow
- Parallel execution
- Consensus routing
- State management
- Error handling
- Final itinerary generation

---

# 🖥️ Frontend

The project includes:

## 🌐 Flask Frontend
Modern HTML/CSS/JavaScript travel planner UI.

Features:
- Animated hero carousel
- Flight filters
- Hotel filters
- Budget dashboards
- Interactive itinerary display
- Responsive design

---

## 🎨 Streamlit Frontend
Alternative vibrant Streamlit interface.

Features:
- Neon styling
- Interactive widgets
- AI-powered travel planning UI
- Dynamic results rendering

---

# ⚙️ Technologies Used

## Backend
- Python 3.10+
- Flask
- LangGraph
- OpenAI SDK
- Requests

## Frontend
- HTML5
- CSS3
- JavaScript
- Streamlit

## APIs
- OpenRouter API
- Booking.com RapidAPI

---

# 📂 Project Structure

```bash
project/
│
├── agents/
│   ├── flight_agent.py
│   ├── hotel_agent.py
│   ├── activity_agent.py
│   ├── budget_agent.py
│   └── __init__.py
│
├── templates/
│   └── index.html
│
├── static/
│   ├── style.css
│   └── script.js
│
├── graph_orchestrator.py
├── reflection_agent.py
├── optimization.py
├── config.py
├── client.py
├── app.py
├── flask_app.py
├── requirements.txt
└── README.md
```

---

# 🚀 Environment Requirements

Before running the project, install:

- Python 3.10 or higher
- pip
- Git

Optional:
- OpenRouter API key
- Booking.com RapidAPI keys

---

# 🔑 API Requirements

## Required
### OpenRouter API Key
Used for:
- LLM completions
- Reasoning agents
- Itinerary generation
- Reflection agents

Get your API key from:

```bash
https://openrouter.ai/
```

---

## Optional APIs

### Booking.com Flight API
Used for real flight search.

### Booking.com Hotel API
Used for real hotel search.

Without these APIs, the system automatically falls back to AI-generated results.

---

# 📦 Installation

## 1. Clone the Repository

```bash
git clone https://github.com/<your-team>/<your-project>.git
```

---

## 2. Navigate into the Project

```bash
cd <your-project>
```

---

## 3. Create a Virtual Environment

### Windows

```bash
python -m venv venv
venv\Scripts\activate
```

### macOS/Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 4. Install Dependencies

```bash
pip install -r requirements.txt
```

---

# 🔧 Environment Variables

Create a `.env` file in the root directory:

```env
OPENROUTER_API_KEY=your_openrouter_key
SECONDARY_OPENROUTER_API_KEY=your_secondary_key

FLIGHT_API_KEY=your_booking_flight_api_key
HOTEL_API_KEY=your_booking_hotel_api_key
```

---

# ▶️ Running the Project

# Option 1 — Run Flask Frontend

```bash
python flask_app.py
```

Then open:

```bash
http://127.0.0.1:5000
```

---

# Option 2 — Run Streamlit Frontend

```bash
streamlit run app.py
```

---

# 🧪 Example Input

```text
Departure: Chicago
Destination: Paris
Start Date: 2026-06-10
End Date: 2026-06-17
Budget: $2500
Interests:
- History
- Art
- Local Cuisine
```

---

# 📤 Example Output

The system generates:

- Recommended flights
- Recommended hotels
- Day-by-day itinerary
- Budget analysis
- AI reviewer feedback
- Optimized travel plan

Example:

```text
Flight:
United Airlines
Chicago → Paris
1 Stop
$820

Hotel:
Hotel Lumiere Paris
4.5 Rating
$145/night

Activities:
Day 1:
- Eiffel Tower visit
- Seine River Cruise
- French cuisine dinner

Total Cost:
$2240

Budget Status:
Within Budget ✅
```

---

# 🔄 Multi-Agent Workflow

```text
User Request
      ↓
Dispatch Node
      ↓
Parallel Execution
 ┌──────────────┬──────────────┬──────────────┐
 │ Flight Agent │ Hotel Agent  │ Activity     │
 │              │              │ Agent        │
 └──────────────┴──────────────┴──────────────┘
      ↓
Initial Selection
      ↓
Parallel Reviewers
 ┌──────────────┬──────────────┐
 │ Reviewer A   │ Reviewer B   │
 └──────────────┴──────────────┘
      ↓
Consensus Node
      ↓
Budget Optimization
      ↓
Final Planner
      ↓
Final Itinerary
```

---

# ✨ Features

- Multi-agent orchestration
- Parallel reviewer agents
- Reflection-based critiques
- Consensus routing
- Budget optimization
- Dynamic itinerary generation
- Real API integration
- LLM fallback system
- Interactive frontend UI
- Responsive design
- Error handling and fail-safe execution

---

# 📚 Key Concepts Demonstrated

This project demonstrates several Agentic AI concepts:

- Multi-Agent Systems (MAS)
- LangGraph orchestration
- Parallel agent execution
- Reflection agents
- Consensus reasoning
- State graphs
- AI planning systems
- Tool usage
- Autonomous workflows

---

# 🛠️ Future Improvements

Potential future enhancements:

- Real-time booking integration
- Multi-city travel planning
- Voice assistant support
- Persistent user profiles
- Weather-aware itinerary planning
- Collaborative trip planning
- Mobile app deployment
- Recommendation learning system

---

# 📖 References

- LangGraph Documentation
- OpenRouter API
- OpenAI SDK
- Flask Documentation
- Streamlit Documentation
- RapidAPI Booking APIs

---

# 📜 License

This project was developed for educational purposes as part of the CS494 Agentic AI Group Project.

---

# 📸 Project Components Included

- Flask Backend Server :contentReference[oaicite:0]{index=0}
- LangGraph Multi-Agent Orchestrator :contentReference[oaicite:1]{index=1}
- Streamlit Frontend UI :contentReference[oaicite:2]{index=2}
- HTML Frontend Template :contentReference[oaicite:3]{index=3}
- Frontend JavaScript Logic :contentReference[oaicite:4]{index=4}
- Frontend Styling System :contentReference[oaicite:5]{index=5}
- Flight Search Agent :contentReference[oaicite:6]{index=6}
- Hotel Search Agent :contentReference[oaicite:7]{index=7}
```
