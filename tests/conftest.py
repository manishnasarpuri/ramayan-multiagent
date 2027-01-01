"""Shared test fixtures."""
import pytest  # fixtures


@pytest.fixture(autouse=True)  # for every test
def closed_breakers():  # a test must not feel the failures of another one
    """Close all circuit breakers before every test."""
    from ramayana_rag import bootstrap  # breakers of the models
    from ramayana_rag.access import journal  # does not repeat itself
    from ramayana_rag.streamlit_app import client  # breaker of the engine
    for breaker in (*bootstrap.BREAKERS.values(), client.ENGINE):  # all there are
        breaker.good()  # as at the start
    journal.SAME._events.clear()  # nothing was said yet
