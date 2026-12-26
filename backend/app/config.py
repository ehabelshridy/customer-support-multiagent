"""
Central configuration for the Customer Support Multi-Agent System.

All LLM and embedding calls use the OpenAI API. Nodes get their models from
the get_llm() and get_embeddings() factories below.
"""

import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# General settings
# ---------------------------------------------------------------------------
# OpenAI settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-6-luna")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

# Routing / business thresholds
ROUTING_CONFIDENCE_THRESHOLD = float(os.getenv("ROUTING_CONFIDENCE_THRESHOLD", "0.7"))
REFUND_AUTO_APPROVE_LIMIT = float(os.getenv("REFUND_AUTO_APPROVE_LIMIT", "100"))
MAX_AGENT_RETRIES = int(os.getenv("MAX_AGENT_RETRIES", "2"))

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/
DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "app", "db", "support_system.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "app", "db", "schema.sql")
SUPPORT_DOCS_DIR = os.path.join(BASE_DIR, "data", "support_docs")
CHROMA_PERSIST_DIR = os.path.join(BASE_DIR, "app", "rag", "chroma_store")

# Checkpointer (for LangGraph interrupt / human-in-the-loop persistence)
CHECKPOINT_DB_PATH = os.getenv("CHECKPOINT_DB_PATH", os.path.join(BASE_DIR, "app", "db", "checkpoints.db"))


def _require_api_key() -> str:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set in the environment (see .env.example).")
    return OPENAI_API_KEY


@lru_cache(maxsize=4)
def get_llm(temperature: float = 0.0):
    """Chat model factory, cached per temperature value."""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=OPENAI_CHAT_MODEL,
        api_key=_require_api_key(),
        temperature=temperature,
        # GPT-6 models only accept a custom temperature with reasoning off.
        reasoning_effort="none",
    )


@lru_cache(maxsize=1)
def get_embeddings():
    """Embedding model for the dense (Chroma) retriever."""
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=OPENAI_EMBEDDING_MODEL, api_key=_require_api_key())
