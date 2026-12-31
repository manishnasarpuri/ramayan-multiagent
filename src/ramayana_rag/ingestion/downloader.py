"""Fetches the source text once and caches it on disk.

Used only when the index is built: the first step.
"""
from pathlib import Path  # destination path type
from typing import Callable  # type of the injected HTTP function


class NotTheBook(ValueError):  # something else arrived
    """Raised when the downloaded text is not the book, such as a page that says the archive is offline."""


class Downloader:  # one job: get a URL's text into a file
    """Downloads a URL to a file, skipping the network when the file already exists."""

    def __init__(self, http_get: Callable[[str], str], is_book: Callable[[str], bool] = bool):  # injected, so tests need no network
        self._http_get = http_get  # takes a URL and returns the response text
        self._is_book = is_book  # tells the book from anything else that may arrive

    def fetch(self, url: str, dest: Path) -> Path:  # returns where the text now lives
        """Write the text at url to dest unless the book is already there, and return dest; raise NotTheBook when something else arrives."""
        if dest.exists() and self._is_book(dest.read_text(encoding="utf-8", errors="replace")):  # a good cached copy means no request is needed
            return dest  # reuse the cached file
        text = self._http_get(url)  # the only network touchpoint
        if not self._is_book(text):  # keeping it would spoil every later build
            raise NotTheBook(f"{url} did not send the book")  # nothing is saved
        dest.parent.mkdir(parents=True, exist_ok=True)  # make sure the target folder exists
        draft = dest.with_suffix(".part")  # half a book never gets the final name
        draft.write_text(text, encoding="utf-8")  # store as UTF-8 so diacritics survive
        draft.replace(dest)  # complete, so it may be used
        return dest  # tell the caller where the file is
