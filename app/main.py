import time
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text
from app.db.database import engine, init_db
from app.agents.graph import agent_app

app = FastAPI(title="AegisOps Incident Triage API", version="1.0.0")
app.mount("/static", StaticFiles(directory="static"), name="static")


class TicketRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Incident alert or error log")


class TicketResponse(BaseModel):
    severity: str
    service_name: str | None
    live_status: dict
    citations: list[str]
    answer: str
    latency_ms: int


@app.on_event("startup")
def startup_event():
    init_db()


@app.get("/")
def serve_home():
    return FileResponse("static/index.html")


@app.get("/health")
def health_check():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@app.get("/api/services")
def list_services():
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT service_name, status, last_error FROM service_status ORDER BY service_name;")
        ).mappings().all()
    return [dict(r) for r in rows]


@app.post("/api/triage", response_model=TicketResponse)
def triage_ticket(req: TicketRequest):
    start = time.perf_counter()
    try:
        result = agent_app.invoke({"user_query": req.query})
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return TicketResponse(
        severity=result["severity"],
        service_name=result.get("service_name"),
        live_status=result.get("live_status", {}),
        citations=result.get("citations", []),
        answer=result["final_answer"],
        latency_ms=elapsed_ms,
    )