import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field

from docs_parser import load_documents
from query_parser import extract_info
from rag_engine import get_answer
from vector_store import VectorStore

DOCUMENTS = Path(__file__).parent / "documents"

app = FastAPI(title="Document question answering")


class Query(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


@lru_cache(maxsize=1)
def get_store():
    """Reads and indexes the documents on the first question; restart to pick up new files."""
    return VectorStore(OpenAI(timeout=60), load_documents(DOCUMENTS))


@app.post("/evaluate_query")
def evaluate(body: Query):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "Set OPENAI_API_KEY to answer questions.")
    if not load_documents(DOCUMENTS):
        raise HTTPException(503, "Put at least one PDF, DOCX, EML or TXT file in the documents folder.")
    try:
        store = get_store()
        decision = get_answer(store.client, store, body.query)
    except (OpenAIError, ValueError) as error:
        raise HTTPException(502, f"OpenAI could not answer: {type(error).__name__}") from error
    return {"query_details": extract_info(body.query), "decision": decision}
