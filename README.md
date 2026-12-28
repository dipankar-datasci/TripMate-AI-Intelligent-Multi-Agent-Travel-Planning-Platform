# TripMate AI — Intelligent Multi-Agent Travel Planning Platform

TripMate AI converts natural-language travel requests into organized trip plans. It combines flight-status research, accommodation discovery, AI-generated itineraries and budget estimates through a sequential LangGraph workflow.

The application is designed to help travelers explore destinations and plan trips from a single interface. Flight and hotel research is combined with a language model to produce a readable travel plan, rather than requiring the user to manually collect information from multiple sources.

## Capabilities

- **Flight research:** Resolves departure and destination locations to airport codes and retrieves available flight-status records through AviationStack.
- **Accommodation discovery:** Uses Tavily web search to find relevant hotel information.
- **Itinerary generation:** Produces day-by-day activity suggestions, transport ideas and estimated trip expenses.
- **Travel planning assistant:** Combines retrieved information and itinerary suggestions into a structured response.
- **Persistent conversation state:** Stores LangGraph checkpoints in PostgreSQL using thread identifiers.
- **Web access:** Provides a FastAPI application with a browser-based interface.
- **Observability:** Supports LangSmith tracing for monitoring workflow executions, errors, latency and LLM usage.

## System Architecture

TripMate AI currently uses a sequential workflow with four specialized nodes.

```mermaid
flowchart TD
    A[User request] --> B[FastAPI]
    B --> C[Flight Agent]
    C --> D[Hotel Agent]
    D --> E[Itinerary Agent]
    E --> F[Final Response Agent]
    F --> G[Travel plan]

    C -.-> H[AviationStack]
    D -.-> I[Tavily]
    E -.-> J[Groq LLM]
    F -.-> J

    C -.-> K[(PostgreSQL checkpoints)]
    D -.-> K
    E -.-> K
    F -.-> K
```

| Component | Responsibility |
| --- | --- |
| Flight Agent | Extracts the travel route and retrieves flight-status information. |
| Hotel Agent | Searches the web for accommodation suggestions. |
| Itinerary Agent | Uses the LLM to draft a practical travel schedule based on the request and retrieved information. |
| Final Response Agent | Consolidates the draft and research results into a structured travel response. |

The flight and hotel nodes use external tools directly. The itinerary and final response nodes invoke the language model. PostgreSQL persists workflow state, while LangGraph coordinates the execution.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.12 (development environment) |
| API server | FastAPI, Uvicorn |
| Frontend | Jinja2, HTML, CSS, JavaScript |
| Workflow orchestration | LangGraph, LangChain |
| Language model | GPT-OSS 120B via Groq |
| State persistence | PostgreSQL, Psycopg, PostgresSaver |
| Web search | Tavily |
| Flight research | AviationStack |
| Observability | LangSmith (optional) |

## Repository Structure

```text
.
├── app.py                  # FastAPI entry point
├── backend.py              # LangGraph workflow and PostgreSQL checkpointer
├── tools/
│   ├── flight_tool.py      # Airport resolution and flight-status research
│   └── tavily_tool.py      # Web search integration
├── static/                 # Frontend assets
├── templates/              # HTML templates
├── test.py                 # Manual travel-planning test
├── requirements.txt        # Python dependencies
└── README.md
```

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/dipankar-datasci/TripMate-AI-Intelligent-Multi-Agent-Travel-Planning-Platform.git
cd TripMate-AI-Intelligent-Multi-Agent-Travel-Planning-Platform
```

### 2. Create the Python environment

The project is developed with Python 3.12 in a Conda environment.

```bash
conda create -n travel python=3.12 -y
conda activate travel
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the project root. Obtain API keys for Groq, Tavily and AviationStack, and configure an accessible PostgreSQL database.

```dotenv
DATABASE_URL=postgresql://username:password@hostname:5432/database_name?sslmode=require
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
DEFAULT_ORIGIN_IATA=CCU
```

Replace the placeholders with your own credentials. The database connection example is intended for a hosted PostgreSQL server such as Render.

`CCU` sets Kolkata as the default departure airport for the flight tool when no origin is specified. Explicitly provided origins can override this default.

The current LLM is configured in `backend.py` as `openai/gpt-oss-120b`.

**Never commit the `.env` file or real API keys to GitHub.**

#### Optional: LangSmith tracing

To enable workflow tracing, add the following settings to your environment:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=TripMate-AI
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
```

The endpoint above is for the AWS-hosted LangSmith workspace used during development. Use the endpoint assigned to your own workspace if it differs.

### 4. Start the application

```bash
python app.py
```

Open the application at [http://127.0.0.1:8000](http://127.0.0.1:8000).

Interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Using TripMate AI

Example travel requests:

> Plan a seven-day Japan trip from Kolkata, including flights, hotels and sightseeing, within a budget of ₹5 lakh.

> Suggest a five-day Dubai itinerary from Kolkata for a budget of ₹1 lakh.

> Plan a four-day Goa vacation with accommodation, local transportation and sightseeing.

A complete travel response can include:

- Trip overview
- Flight information
- Accommodation suggestions
- Day-by-day itinerary
- Estimated travel budget
- Practical recommendations

## API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Application health check |
| POST | `/api/travel` | Submit a travel-planning request |

Example request using Windows PowerShell:

```powershell
$body = @{
    message = "Plan a 5-day Dubai trip from Kolkata under 1 lakh."
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/travel" `
    -Method Post -ContentType "application/json" -Body $body
```

Refer to the interactive API documentation for the request and response schemas implemented by the running application.

## Testing and Monitoring

Run the manual terminal test:

```bash
python test.py
```

Enter a travel request when prompted. This test executes the real workflow and can consume external API quotas.

When LangSmith tracing is enabled, inspect individual workflow nodes, LLM requests, execution time and failures from the tracing dashboard.

## Current Scope and Limitations

- AviationStack provides flight-status data; it does not guarantee future flight availability, fare quotes or ticket booking.
- Hotel suggestions and prices require independent verification for the intended travel dates.
- Generated itineraries and budgets are planning estimates and may contain inaccuracies.
- The current workflow executes all four nodes sequentially. Intent-based routing and more robust follow-up handling are planned improvements.
- External API quotas and service availability can affect response times and successful completion.
- TripMate AI is a planning assistant, not a booking or payment platform.

## Planned Improvements

- Intent-based agent routing and request validation
- More context-aware conversation handling
- Source attribution and itinerary consistency checks
- Token-budget management and rate-limit-aware retries
- Automated workflow evaluation and deployment

## Contributing

Create a feature branch, make focused changes, run the relevant tests and submit a pull request for review. Keep credentials and local environment files out of version control.

## Project Credit

This project is an adaptation and extension of [TripMate AI — A Multi-Agent Travel Planner with LangGraph](https://github.com/entbappy/TripMate-AI-A-Multi-Agent-Travel-Planner-with-LangGraph). The original project provided the foundation for the workflow. This implementation uses a Kolkata-first configuration, revised location resolution and search tools, and the development and monitoring setup described above.
