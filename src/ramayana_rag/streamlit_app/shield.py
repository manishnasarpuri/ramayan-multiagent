"""Stands in front of the page on the internet: limits every address, refuses what is too large, and sends the security headers.

Before the door: it sees every request, also those of people without a code.
"""
import threading  # counts open pages
from typing import Callable  # type of the refusal

from ramayana_rag.access import journal  # what was refused
from ramayana_rag.resilience.rate import RateLimiter  # so many in a minute

HEADERS = {  # sent with every reply
    "x-content-type-options": "nosniff",  # a browser must not guess the kind of a file
    "x-frame-options": "DENY",  # no other website may show the page inside its own
    "content-security-policy": "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",  # the same for newer browsers, and no plug-ins; scripts are left to Streamlit, which needs its own
    "referrer-policy": "no-referrer",  # the address of the page stays private
    "permissions-policy": "camera=(), microphone=(), geolocation=()",  # nothing of the visitor's device is needed
    "strict-transport-security": "max-age=31536000",  # browsers come back only with https; ignored without it
    "x-robots-tag": "noindex, nofollow",  # not for search engines
}
HIDDEN = ("/_stcore/metrics",)  # figures about the visits are for the owner only
LARGEST_BODY = 26_000_000  # bytes, a little more than the page accepts
MOST_PAGES, MOST_PAGES_EACH = 120, 40  # open pages at the same time, of all and of one address; a whole class in one room shares an address


def address_of(forwarded: str, direct: str, proxies: int) -> str:  # pure
    """Return the address of a visitor. The servers of the host add it at the end of a list; what the visitor wrote before that is not believed."""
    listed = [part.strip() for part in forwarded.split(",") if part.strip()]  # the visitor can invent the beginning
    return listed[-proxies] if 0 < proxies <= len(listed) else direct  # only as many as the host really has


class Shield:  # a layer around the page server
    """Lets a request pass only within the limits."""

    def __init__(self, app, proxies: int = 0, requests: int = 1500, uploads: int = 60, pages: int = 80) -> None:  # limits for one address in a minute; opening a page takes about 27 requests
        """Keep the page server and the limits."""
        self._app, self._proxies = app, proxies  # the server behind, and how to know a visitor
        self._limits = {"request": RateLimiter(requests, 60), "upload": RateLimiter(uploads, 60), "page": RateLimiter(pages, 60)}  # one for each kind
        self._open: dict[str, int] = {}  # open pages by address
        self._lock = threading.Lock()  # counts change one after the other

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:  # the interface of every such layer
        """Check one request or connection and pass it on."""
        if scope["type"] not in ("http", "websocket"):  # the server starts or stops
            await self._app(scope, receive, send)  # not our business
            return  # done
        sent = {name.decode("latin-1").lower(): value.decode("latin-1") for name, value in scope["headers"]}  # of the visitor
        address = address_of(sent.get("x-forwarded-for", ""), (scope.get("client") or ["unknown"])[0], self._proxies)  # who it is
        if scope["type"] == "websocket":  # a page is being opened
            await self._page(address, scope, receive, send)  # it stays open
            return  # closed

        async def with_headers(message: dict) -> None:  # every reply passes here
            """Add the security headers to a reply."""
            if message["type"] == "http.response.start":  # its beginning
                kept = [(name, value) for name, value in message["headers"] if name.decode("latin-1").lower() not in HEADERS]  # ours count
                message = {**message, "headers": [*kept, *((name.encode(), value.encode()) for name, value in HEADERS.items())]}  # added
            await send(message)  # to the visitor

        kind = "upload" if scope["method"] not in ("GET", "HEAD", "OPTIONS") else "request"  # files are more work
        left = self._limits[kind].wait(address)  # zero means go
        length = sent.get("content-length", "0")  # what the visitor says
        if left:  # too many
            journal.note("too many requests", kind=kind, address=address)  # for the owner
            await self._refuse(with_headers, 429, left)  # come back later
        elif scope["path"].rstrip("/") in HIDDEN:  # not for visitors
            await self._refuse(with_headers, 404)  # as if it did not exist
        elif not length.isdigit() or int(length) > LARGEST_BODY or kind == "upload" and "content-length" not in sent:  # too large, or a size that is hidden
            await self._refuse(with_headers, 413)  # not read
        else:  # an ordinary request
            await self._app(scope, receive, with_headers)  # pass it on

    async def _page(self, address: str, scope: dict, receive: Callable, send: Callable) -> None:  # as long as a page is open
        """Pass a connection on when neither this address nor everybody together has too many."""
        with self._lock:  # one after the other
            allowed = sum(self._open.values()) < MOST_PAGES and self._open.get(address, 0) < MOST_PAGES_EACH and not self._limits["page"].wait(address)  # all three
            if allowed:  # one more
                self._open[address] = self._open.get(address, 0) + 1  # until it is closed
        if not allowed:  # refused
            journal.note("too many open pages", address=address)  # for the owner
            await receive()  # the request itself has to be taken first
            await send({"type": "websocket.close", "code": 1013})  # try again later
            return  # done
        try:  # it may break off at any time
            await self._app(scope, receive, send)  # until it is closed
        finally:  # in every case
            with self._lock:  # as above
                self._open[address] -= 1  # one less
                if not self._open[address]:  # the last one
                    del self._open[address]  # forget the address

    @staticmethod  # needs no instance state
    async def _refuse(send: Callable, status: int, seconds: float = 0) -> None:  # a short reply
        """Send a refusal, with the time to wait when there is one."""
        later = [(b"retry-after", str(int(seconds) + 1).encode())] if seconds else []  # in seconds
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"text/plain"), *later]})  # its beginning
        await send({"type": "http.response.body", "body": b"Not now." if seconds else b"Not possible."})  # no details
