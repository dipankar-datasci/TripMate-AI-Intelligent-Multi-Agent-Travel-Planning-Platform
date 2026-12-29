# TripMate AI — Intelligent Multi-Agent Travel Planning Platform

TripMate AI is an AI-powered travel planning application that uses LangGraph and the Model Context Protocol (MCP) to generate personalized travel plans, combining flight research, hotel recommendations, weather information, itineraries and estimated budgets.

**Live Demo:** [TripMate AI](https://tripmate-ai-intelligent-multi-agent.onrender.com/)

## Architecture

```mermaid
flowchart TD
    U[User Request] --> A[FastAPI]
    A --> F[Flight Agent]
    F --> H[Hotel Agent]
    H --> W[Weather Agent]
    W --> I[Itinerary Agent]
    I --> R[Final Response Agent]
    R --> O[Travel Plan]

    F -.-> AV[AviationStack MCP]
    H -.-> T[Tavily MCP]
    W -.-> OW[Custom Weather MCP]
```

- **Orchestration:** LangGraph coordinates the five agents.
- **MCP integration:** Tavily uses remote Streamable HTTP, while AviationStack and the custom OpenWeather server use local stdio.
- **LLM inference:** GPT-OSS 120B through Groq.
- **Persistence:** PostgreSQL stores conversation checkpoints.

## Tech Stack

Python, LangGraph, LangChain, MCP, Groq, FastAPI, PostgreSQL, Tavily, AviationStack, OpenWeather, HTML/CSS/JavaScript, Docker and Render.

## Project Structure

```text
├── app.py                       # FastAPI application
├── backend.py                   # Multi-agent workflow
├── mcp_client.py                # MCP client and tool integrations
├── custom_weather_mcp_server.py # Weather MCP server
├── tools/                       # Direct API integrations
├── static/                      # Frontend assets
├── templates/                   # HTML templates
├── requirements.txt
├── Dockerfile
└── README.md
```

## Getting Started

### 1. Installation

```bash
git clone https://github.com/dipankar-datasci/TripMate-AI-Intelligent-Multi-Agent-Travel-Planning-Platform.git
cd TripMate-AI-Intelligent-Multi-Agent-Travel-Planning-Platform

conda create -n travel python=3.12 -y
conda activate travel
python -m pip install -r requirements.txt
```

The AviationStack MCP server requires `uvx`. If it is unavailable, install it with `python -m pip install uv`.

### 2. Environment Variables

Create a `.env` file in the project root:

```dotenv
DATABASE_URL=postgresql://user:password@host:5432/travel_db?sslmode=require
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
OPENWEATHER_API_KEY=your_openweather_api_key
```

Use your own PostgreSQL connection URL and API keys. Do not commit the `.env` file.

### 3. Run the Application

```bash
python app.py
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

**Example request:**

> Plan a 7-day trip to Japan from Kolkata, including flights, hotels and sightseeing, under ₹5 lakh.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Health check |
| POST | `/api/travel` | Generate a travel plan |

## Deployment

The project uses Docker for deployment on Render. Configure the environment variables on Render and ensure the container includes `uvx` and the local weather MCP server.

## Limitations

Flight and hotel recommendations and budget estimates are not confirmed booking quotes. Weather forecasts are limited to the period supported by the provider.

## License

See [LICENSE](LICENSE) for license terms.

## Author

**Dipankar Sahu** — [GitHub](https://github.com/dipankar-datasci)
