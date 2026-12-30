# TripMate AI — Intelligent Multi-Agent Travel Planning Platform

TripMate AI is an AI-powered travel planning application built with LangGraph and the Model Context Protocol (MCP). It combines flight research, hotel recommendations, weather information, budget estimation and itinerary generation through a supervisor-led workflow with input guardrails and human-in-the-loop (HITL) review.

**Live Demo:** [TripMate AI](https://tripmate-ai-intelligent-multi-agent.onrender.com/)

## Application Demo

### Travel Planning Interface

![TripMate AI travel planning interface](docs/screenshots/homepage.webp)

### Supervisor and Draft Travel Plan

The supervisor selects the agents relevant to the request. In this example, the Weather Agent is skipped because weather information was not requested.

![Supervisor execution plan and draft itinerary](docs/screenshots/supervisor.webp)

### Human-in-the-Loop Approval

![Draft review and revision feedback](docs/screenshots/human-approval.webp)

## Features

- **Supervisor-based routing:** Selects relevant agents according to the travel request and displays the execution plan.
- **Input guardrails:** Screen travel requests before specialist agents are executed.
- **MCP tool integration:** Retrieves flight-related information, hotel suggestions and weather data.
- **Budget-aware itinerary planning:** Generates a structured travel plan using the available information and user constraints.
- **Human-in-the-loop:** Pauses the workflow for review, allowing the user to approve the draft or request changes with feedback.
- **Persistent state:** Stores LangGraph checkpoints in PostgreSQL to resume travel-planning threads.

## Architecture

```mermaid
flowchart TD
    U[User Request] --> A[FastAPI]
    A --> S[Supervisor Agent]
    S --> G{Input Guardrail}
    G -->|Blocked| X[Rejection Response]
    G -->|Allowed| P[Agent Selection]

    P --> Specialists
    subgraph Specialists["Selected specialist agents — sequential execution"]
        F[Flight Agent] --> H[Hotel Agent]
        H --> W[Weather Agent]
        W --> B[Budget Agent]
    end

    Specialists --> I[Itinerary Agent]
    P -->|No specialist needed| I
    I --> D[Draft Itinerary]
    D --> HITL[Human Review]
    HITL -->|Approve or submit feedback| R[Final Response Agent]
    R --> O[Final Travel Plan]

    F -.-> AV[AviationStack MCP]
    H -.-> T[Tavily MCP]
    W -.-> OW[Custom Weather MCP]
    HITL -.-> DB[(PostgreSQL Checkpoints)]
```

- **Orchestration:** LangGraph uses conditional routing to run the selected specialist agents in order, skipping unneeded agents. The itinerary agent integrates their results.
- **MCP integration:** Tavily uses remote Streamable HTTP, while AviationStack and the custom OpenWeather server use local stdio.
- **LLM inference:** GPT-OSS 120B through Groq.
- **Persistence:** PostgreSQL stores graph state and supports resuming interrupted workflows using the same thread ID.

## Tech Stack

Python, LangGraph, LangChain, MCP, Groq, FastAPI, PostgreSQL, Tavily, AviationStack, OpenWeather, HTML/CSS/JavaScript, Docker and Render.

## Project Structure

```text
├── app.py                        # FastAPI application and approval endpoint
├── backend.py                    # Supervisor, agents, guardrails and HITL
├── mcp_client.py                 # MCP client and tool integrations
├── custom_weather_mcp_server.py  # Local weather MCP server
├── tools/                        # Direct API integrations
├── static/                       # Frontend assets
├── templates/                    # HTML templates
├── docs/screenshots/             # Application demo screenshots
├── requirements.txt
├── Dockerfile
├── LICENSE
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

The MCP client starts the local weather and AviationStack servers when their tools are needed. No separate weather server startup is required.

**Example request:**

> Plan a 7-day trip to Switzerland from Kolkata, including flights, hotels and sightseeing, under ₹20 lakh.

Review the supervisor's selected agents and the generated draft. Approve the draft or submit revision feedback to receive the final travel plan.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/` | Travel planning web interface |
| GET | `/health` | Health check |
| POST | `/api/travel` | Start a travel-planning run and generate a draft |
| POST | `/api/travel/approve` | Resume the paused workflow after human review |

**Generate a draft — `POST /api/travel`**

```json
{
  "message": "Plan a 7-day Switzerland trip from Kolkata under 20 lakhs.",
  "thread_id": null
}
```

**Approve the draft — `POST /api/travel/approve`**

```json
{
  "thread_id": "your_returned_thread_id",
  "approved": true,
  "feedback": ""
}
```

Use the thread ID returned by the draft request. To request changes, set `approved` to `false` and provide revision feedback. The final response incorporates that feedback.

## Deployment

The project uses Docker for deployment on Render. Configure the environment variables on Render, ensure PostgreSQL is accessible and include `uvx` and the custom weather MCP server in the container.

## Limitations

- Flight and hotel recommendations and budget estimates are not confirmed booking quotes.
- Weather information is limited to the selected destination and the provider's available forecast period.
- LLM and external API rate limits may affect availability.
- LLM-based input guardrails are application-level checks, not a complete security boundary.

## License

See [LICENSE](LICENSE) for license terms.

## Author

**Dipankar Sahu** — [GitHub](https://github.com/dipankar-datasci)
