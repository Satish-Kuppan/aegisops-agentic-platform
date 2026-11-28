from typing import TypedDict, List, Optional
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import GEMINI_API_KEY, CHAT_MODEL, FALLBACK_MODEL
from app.rag.retriever import hybrid_search
from app.agents.tools import check_service_health


class TriageSchema(BaseModel):
    severity: str = Field(description="P1 for outage/crash, P2 for degraded/slow, P3 for minor question")
    service_name: Optional[str] = Field(default=None, description="service name if mentioned like auth-service or orders-api")
    search_query: str = Field(description="short technical query to search runbooks")


class AgentState(TypedDict):
    user_query: str
    severity: str
    service_name: Optional[str]
    search_query: str
    live_status: dict
    retrieved_docs: List[dict]
    final_answer: str
    citations: List[str]


def extract_text(content) -> str:
    # handle both plain string and list-of-blocks responses from gemini models
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        return "\n".join(parts).strip()
    return str(content)


def get_llm(structured_schema=None):
    if not GEMINI_API_KEY or "your_google" in GEMINI_API_KEY:
        raise ValueError("Please add your GEMINI_API_KEY in .env first")

    primary = ChatGoogleGenerativeAI(
        model=CHAT_MODEL,
        google_api_key=GEMINI_API_KEY,
        temperature=0.1,
        thinking_budget=0,
        max_retries=1,
        timeout=20,
    )
    backup = ChatGoogleGenerativeAI(
        model=FALLBACK_MODEL,
        google_api_key=GEMINI_API_KEY,
        max_retries=1,
        timeout=20,
    )

    if structured_schema:
        return primary.with_structured_output(structured_schema).with_fallbacks(
            [backup.with_structured_output(structured_schema)]
        )
    return primary.with_fallbacks([backup])


def triage_node(state: AgentState) -> dict:
    llm = get_llm(structured_schema=TriageSchema)
    prompt = (
        "You are an on-call triage helper. Extract the incident severity, "
        "affected service name (if any), and a good search query for internal runbooks.\n\n"
        f"Ticket: {state['user_query']}"
    )
    result = llm.invoke(prompt)
    return {
        "severity": result.severity,
        "service_name": result.service_name,
        "search_query": result.search_query,
    }


def gather_context_node(state: AgentState) -> dict:
    docs = hybrid_search(state["search_query"], top_k=3)
    status_info = check_service_health(state.get("service_name") or "")
    return {
        "retrieved_docs": docs,
        "live_status": status_info,
    }


def respond_node(state: AgentState) -> dict:
    docs = state.get("retrieved_docs", [])
    top_score = docs[0]["hybrid_score"] if docs else 0.0

    if not docs or top_score < 0.45:
        return {
            "final_answer": (
                "I could not find a matching runbook for this issue in the knowledge base. "
                "Please escalate to the on-call lead or add a runbook for this error."
            ),
            "citations": [],
        }

    context_blocks = []
    used_files = []
    for d in docs:
        context_blocks.append(f"[{d['source_file']} | {d['section_title']}]\n{d['content']}")
        if d["source_file"] not in used_files:
            used_files.append(d["source_file"])

    llm = get_llm()
    prompt = f"""You are an SRE assistant helping debug an incident.
Answer ONLY using the runbook context and live service status below.
Keep it practical, clear, and mention the source runbook filename in brackets like [k8s_oomkilled.md].
Do not invent commands that are not in the runbooks.

User Ticket: {state['user_query']}
Detected Severity: {state['severity']}
Live DB Service Check: {state['live_status']}

Retrieved Runbooks:
{chr(10).join(context_blocks)}
"""
    reply = llm.invoke(prompt)
    return {
        "final_answer": extract_text(reply.content),
        "citations": used_files,
    }


def build_graph():
    workflow = StateGraph(AgentState)
    workflow.add_node("triage", triage_node)
    workflow.add_node("gather_context", gather_context_node)
    workflow.add_node("respond", respond_node)

    workflow.set_entry_point("triage")
    workflow.add_edge("triage", "gather_context")
    workflow.add_edge("gather_context", "respond")
    workflow.add_edge("respond", END)
    return workflow.compile()


agent_app = build_graph()


if __name__ == "__main__":
    out = agent_app.invoke({"user_query": "auth-service keeps restarting with exit code 137"})
    print("Severity:", out["severity"])
    print("Live DB:", out["live_status"])
    print("Citations:", out["citations"])
    print("\nAnswer:\n", out["final_answer"])