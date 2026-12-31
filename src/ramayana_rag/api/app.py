"""Builds the FastAPI application from its dependencies; holds no route logic.

Runs once, when the engine starts.
"""
from typing import Callable  # types of the injected functions

from fastapi import FastAPI  # the application class
from starlette.middleware.trustedhost import TrustedHostMiddleware  # checks under which name the engine is called

from ramayana_rag.api.routes import build_router  # endpoints

NAMES = ["127.0.0.1", "localhost"]  # this computer, as the page and a browser call it


def create_app(agent, status_source: Callable[[], dict], passage_lookup: Callable[[str], str | None], hear: Callable[[bytes], str] | None = None, choose: Callable[[str], tuple[bool, str]] | None = None) -> FastAPI:  # the factory
    """Return the app with its routes attached to the given collaborators."""
    app = FastAPI(title="Ramayana RAG")  # the application object
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=NAMES)  # a foreign web page cannot reach the engine under a name of its own
    app.include_router(build_router(agent, status_source, passage_lookup, hear, choose))  # attach the endpoints
    return app  # ready for uvicorn or a test client
