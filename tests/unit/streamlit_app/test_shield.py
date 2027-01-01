"""The layer in front of the page on the internet."""
import asyncio  # runs the layer without a server

import pytest  # many cases

from ramayana_rag.streamlit_app.shield import HEADERS, LARGEST_BODY, MOST_PAGES_EACH, Shield, address_of  # units under test


def visit(shield, path="/", method="GET", address="1.1.1.1", kind="http", **headers):  # one request
    """Return the messages a visitor gets."""
    got = []  # filled by send
    async def send(message):  # to the visitor
        got.append(message)  # remember
    async def receive():  # from the visitor
        return {"type": "websocket.connect"}  # enough for the tests
    scope = {"type": kind, "path": path, "method": method, "client": (address, 1), "headers": [(name.replace("_", "-").encode(), value.encode()) for name, value in headers.items()]}  # as a server builds it
    asyncio.run(shield(scope, receive, send))  # from beginning to end
    return got  # all messages


async def page(scope, receive, send):  # stands for the page server
    """Answer every request."""
    await send({"type": "http.response.start", "status": 200, "headers": [(b"x-frame-options", b"ALLOWALL"), (b"content-type", b"text/html")]} if scope["type"] == "http" else {"type": "websocket.accept"})  # with a header that is too weak


def test_every_reply_has_the_security_headers():  # also refusals
    for reply in (visit(Shield(page)), visit(Shield(page), "/_stcore/metrics"), visit(Shield(page), "/_stcore/metrics/")):  # a page and hidden figures
        sent = [(name.decode(), value.decode()) for name, value in reply[0]["headers"]]  # as the browser sees them
        assert all(sent.count(pair) == 1 for pair in HEADERS.items()) and ("x-frame-options", "ALLOWALL") not in sent  # ours, each once
    assert reply[0]["status"] == 404  # the figures are not shown


def test_one_address_is_slowed_down_and_others_are_not():  # a flood from one place
    shield = Shield(page, requests=3)  # few, so that the test is quick
    assert [visit(shield)[0]["status"] for _ in range(4)] == [200, 200, 200, 429] and visit(shield, address="2.2.2.2")[0]["status"] == 200  # only the first one
    assert any(name == b"retry-after" and int(value) > 0 for name, value in visit(shield)[0]["headers"])  # told when to come back


@pytest.mark.parametrize("length", [str(LARGEST_BODY + 1), "-5", "x", None])  # too large, impossible, and hidden
def test_large_uploads_are_not_read(length):  # before the page sees them
    more = {} if length is None else {"content_length": length}  # what the visitor says
    assert visit(Shield(page), method="PUT", **more)[0]["status"] == 413 and visit(Shield(page), method="PUT", content_length="100")[0]["status"] == 200  # a normal one passes


def test_open_pages_are_counted_and_given_back():  # each keeps memory
    async def staying(scope, receive, send):  # a page that stays open
        await asyncio.sleep(0.05)  # a moment
        opened.append(1)  # it was let in
    opened, refused = [], []  # results
    shield = Shield(staying, pages=1000)  # only the number at the same time counts here
    async def open_page():  # one tab
        async def send(message):  # to the visitor
            refused.append(message)  # only refusals send something here
        async def receive():  # from the visitor
            return {"type": "websocket.connect"}  # the request
        await shield({"type": "websocket", "path": "/", "client": ("1.1.1.1", 1), "headers": []}, receive, send)  # until it is closed
    async def many():  # at the same time
        await asyncio.gather(*(open_page() for _ in range(MOST_PAGES_EACH + 5)))  # five too many
    asyncio.run(many())  # all of them
    assert len(opened) == MOST_PAGES_EACH and len(refused) == 5 and shield._open == {}  # refused, and nothing is left


def test_an_invented_address_is_not_believed():  # a visitor may send any list
    assert address_of("9.9.9.9, 1.1.1.1", "10.0.0.1", 1) == "1.1.1.1"  # only what the host's own server added at the end
    assert address_of("9.9.9.9", "10.0.0.1", 0) == address_of("", "10.0.0.1", 1) == address_of("9.9.9.9", "10.0.0.1", 2) == "10.0.0.1"  # no server, no list, too short a list
