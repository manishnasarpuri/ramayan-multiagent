"""The rate limiter."""
from ramayana_rag.resilience import rate  # unit under test


def test_so_many_in_a_window_that_slides():  # the main use
    now = [0.0]  # an invented clock
    limiter = rate.RateLimiter(2, 10, lambda: now[0])  # two in ten seconds
    assert limiter.wait("a") == 0  # the first
    now[0] = 4  # a little later
    assert limiter.wait("a") == 0 and limiter.wait("a") == 6 and limiter.wait("b") == 0  # the third has to wait for the first to be forgotten; others do not
    now[0] = 10  # the first is forgotten
    assert limiter.wait("a") == 0 and limiter.wait("a") == 4  # one more, not two


def test_invented_visitors_do_not_fill_the_memory(monkeypatch):  # an attack with many addresses
    monkeypatch.setattr(rate, "MOST_KEYS", 50)  # so that the test is quick
    limiter = rate.RateLimiter(1, 10, lambda: 0.0)  # one each
    for number in range(500):  # many more than allowed
        limiter.wait(str(number))  # a new one every time
    assert len(limiter._events) == 50  # the oldest are gone
