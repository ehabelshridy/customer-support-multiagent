"""
FastAPI backend for the Customer Support Multi-Agent System.

Endpoints:
    POST /login                       exchange username/password for a token
    POST /tickets                     submit a new ticket, runs the graph until
                                       it finishes OR pauses at human_approval
    GET  /tickets/{thread_id}         poll current status of a ticket
    POST /tickets/{thread_id}/approve resume a paused ticket with a human decision
    GET  /tickets                     list all tickets seen this process lifetime
    GET  /health                      liveness check

Every /tickets endpoint requires a Bearer token. Customers only see their own
tickets; operators see all tickets and are the only ones who can approve.
"""

import os
import uuid
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langgraph.types import Command

from app.auth import authenticate, create_token, current_user, require_customer, require_operator
from app.graph import get_compiled_graph_with_sqlite_checkpointer

app = FastAPI(title="Customer Support Multi-Agent System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://localhost:4173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

graph, _checkpointer_cm = get_compiled_graph_with_sqlite_checkpointer()

# In-memory index of thread_id -> lightweight ticket metadata, purely so the
# frontend can list tickets without re-querying every checkpoint. This is not
# the source of truth (the checkpointer is); it's just a UI convenience cache.
_ticket_index: dict[str, dict] = {}


class LoginRequest(BaseModel):
    username: str
    password: str


class NewTicketRequest(BaseModel):
    message: str


class ApprovalRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    notes: str | None = None


def _snapshot_to_response(thread_id: str, snapshot) -> dict:
    state = snapshot.values
    is_interrupted = bool(snapshot.next)  # non-empty `next` means graph is paused

    interrupt_payload = None
    if is_interrupted and snapshot.tasks:
        for task in snapshot.tasks:
            if task.interrupts:
                interrupt_payload = task.interrupts[0].value
                break

    return {
        "thread_id": thread_id,
        "ticket_id": state.get("ticket_id"),
        "customer_id": state.get("customer_id"),
        "original_message": state.get("original_message"),
        "category": state.get("category"),
        "routing_confidence": state.get("routing_confidence"),
        "final_status": state.get("final_status"),
        "final_response": state.get("final_response"),
        "requires_approval": state.get("requires_approval", False),
        "awaiting_human": is_interrupted,
        "interrupt_payload": interrupt_payload,
        "order_id": state.get("order_id"),
        "refund_amount": state.get("refund_amount"),
        "retrieved_context": state.get("retrieved_context"),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


def _get_owned_snapshot(thread_id: str, user: dict):
    """
    Return the ticket's state only if this user may see it. Someone else's
    ticket gives the same 404 as a missing one, so IDs can't be probed.
    """
    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
    if not snapshot.values or (
        user["role"] != "operator" and snapshot.values.get("customer_id") != user["customer_id"]
    ):
        raise HTTPException(status_code=404, detail="Ticket not found")
    return snapshot


@app.post("/login")
def login(req: LoginRequest):
    user = authenticate(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Wrong username or password")
    return {"token": create_token(user), **user}


@app.post("/tickets")
def create_ticket(req: NewTicketRequest, user: dict = Depends(require_customer)):
    thread_id = str(uuid.uuid4())
    ticket_id = f"TICKET-{thread_id[:8]}"
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "ticket_id": ticket_id,
        "customer_id": user["customer_id"],
        "original_message": req.message,
        "retry_count": 0,
        "error_log": [],
        "requires_approval": False,
    }

    graph.invoke(initial_state, config=config)
    snapshot = graph.get_state(config)

    _ticket_index[thread_id] = {"ticket_id": ticket_id, "customer_id": user["customer_id"]}

    return _snapshot_to_response(thread_id, snapshot)


@app.get("/tickets")
def list_tickets(user: dict = Depends(current_user)):
    results = []
    for thread_id, meta in list(_ticket_index.items()):
        if user["role"] != "operator" and meta["customer_id"] != user["customer_id"]:
            continue
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = graph.get_state(config)
        if snapshot.values:
            results.append(_snapshot_to_response(thread_id, snapshot))
    return results


@app.get("/tickets/{thread_id}")
def get_ticket(thread_id: str, user: dict = Depends(current_user)):
    snapshot = _get_owned_snapshot(thread_id, user)
    return _snapshot_to_response(thread_id, snapshot)


@app.post("/tickets/{thread_id}/approve")
def approve_ticket(thread_id: str, req: ApprovalRequest, user: dict = Depends(require_operator)):
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = _get_owned_snapshot(thread_id, user)
    if not snapshot.next:
        raise HTTPException(status_code=400, detail="Ticket is not awaiting approval")

    graph.invoke(
        Command(resume={"decision": req.decision, "notes": req.notes}),
        config=config,
    )
    result_snapshot = graph.get_state(config)
    return _snapshot_to_response(thread_id, result_snapshot)
