# AegisOps - Incident Triage & Runbook RAG Helper

A lightweight incident triage assistant I built to combine SRE operational workflows with LangGraph agents, hybrid RAG search, and automated testing.

When an engineer pastes an alert or error log, the agent classifies the incident severity, checks live service health from PostgreSQL, searches internal Markdown runbooks using hybrid search (vector similarity + keyword rank), and suggests grounded fix steps with source citations.

## What It Does

- **Structured Triage (LangGraph + Pydantic):** Extracts severity (P1/P2/P3), service name, and a clean search query from messy alert text, with automatic model fallback if the primary Gemini endpoint spikes.
- **Hybrid Search in One Database (PostgreSQL + pgvector):** Combines semantic embeddings (gemini-embedding-001, 768 dims) with Postgres tsvector keyword ranking so exact error codes (exit code 137, 503, FATAL) and natural descriptions both match well.
- **Live Telemetry Tool:** Checks a service_status table in Postgres before replying so answers reflect actual service state.
- **Hallucination Guardrail:** If the top retrieval score drops below 0.45, the agent refuses to guess commands and asks to escalate.
- **Automated Eval Suite (pytest + GitHub Actions):** Tests structured triage, DB tool lookups, citation accuracy, and out-of-scope refusal on every push.

## Architecture

    User / Web UI (static/index.html)
           |
           v
    FastAPI (/api/triage)
           |
           v
    LangGraph Workflow
      1. triage_node        -> Gemini Flash (Pydantic severity + service extraction)
      2. gather_context     -> Hybrid Search (pgvector + tsvector) + DB health tool
      3. respond_node       -> Grounded fix steps + citation check (refuses if score < 0.45)
           |
           v
    PostgreSQL 16 (pgvector embeddings + full-text index + service_status table)
<img width="1376" height="768" alt="image" src="https://github.com/user-attachments/assets/a420aa5f-8d84-4d9e-8dc5-bda6f1a64f95" />

## Running Locally

### 1. Clone and create virtual environment

    git clone https://github.com/Satish-Kuppan/aegisops-agentic-platform.git
    cd aegisops-agentic-platform
    python -m venv venv
    # Windows PowerShell:
    .\venv\Scripts\Activate.ps1
    # Linux / Mac:
    source venv/bin/activate

    pip install -r requirements.txt

### 2. Add your own API key (Important)
Never commit real API keys to Git. Copy `.env.example` to `.env` and paste your own free Gemini API key from Google AI Studio:

    cp .env.example .env

Inside `.env`:

    GEMINI_API_KEY=use_your_own_api_key_here
    DATABASE_URL=postgresql+psycopg://aegis:aegispass@localhost:5432/aegisops

### 3. Start Postgres (pgvector) and load runbooks

    docker compose up -d
    python -m app.rag.ingest

### 4. Start the FastAPI server

    uvicorn app.main:app --reload

Open `http://127.0.0.1:8000` in your browser (or `http://127.0.0.1:8000/docs` for Swagger API docs).

### 5. Run evaluations

    pytest -v

## Deploying on AWS (EC2 Free Tier)

1. Launch an Ubuntu `t2.micro` / `t3.micro` EC2 instance and allow inbound TCP ports `22` and `8000` in the Security Group.
2. Install Docker and Docker Compose on the instance, clone this repo, and create your `.env` file with your own `GEMINI_API_KEY`.
3. Run the database and build the app container:

       docker compose up -d
       docker build -t aegisops-app .
       docker run -d --name aegisops-api --network host --env-file .env aegisops-app
       docker exec aegisops-api python -m app.rag.ingest

4. Visit `http://<YOUR_EC2_PUBLIC_IP>:8000`.
