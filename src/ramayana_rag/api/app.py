"""Builds the FastAPI application from its dependencies; holds no route logic.

Before stage 1: builds the web API that receives the question in stage 2.
"""
from typing import Callable  # types of the injected functions

from fastapi import FastAPI  # the application class

from ramayana_rag.api.routes import build_router  # endpoints


def create_app(agent, status_source: Callable[[], dict], passage_lookup: Callable[[str], str | None], hear: Callable[[bytes], str] | None = None, choose: Callable[[str], tuple[bool, str]] | None = None) -> FastAPI:  # the factory
    """Return the app with its routes attached to the given collaborators."""
    app = FastAPI(title="Ramayana RAG")  # the application object
    app.include_router(build_router(agent, status_source, passage_lookup, hear, choose))  # attach the endpoints
    return app  # ready for uvicorn or a test client
