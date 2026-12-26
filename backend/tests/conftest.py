"""Run the real app against a throwaway database, with a fake classifier LLM."""

import os
import sys
import tempfile

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

_tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["CHECKPOINT_DB_PATH"] = os.path.join(_tmp, "checkpoints.db")

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app.db import seed
from app.nodes import classify


def _fake_llm(temperature=0.0):
    reply = '{"category": "refund", "confidence": 0.99, "reasoning": "test"}'
    return RunnableLambda(lambda _: AIMessage(content=reply))


@pytest.fixture
def client(monkeypatch):
    seed.main()  # fresh data for every test
    monkeypatch.setattr(classify, "get_llm", _fake_llm)
    from app import main

    main._ticket_index.clear()
    return TestClient(main.app)
