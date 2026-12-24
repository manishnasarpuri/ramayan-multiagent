"""Fetches the source text once and caches it on disk.

Not a stage of answering: used only when the index is built, first step.
"""
from pathlib import Path  # destination path type
from typing import Callable  # type of the injected HTTP function


class Downloader:  # one job: get a URL's text into a file
    """Downloads a URL to a file, skipping the network when the file already exists."""

    def __init__(self, http_get: Callable[[str], str]):  # the HTTP function is injected so tests need no network
        self._http_get = http_get  # takes a URL and returns the response text

    def fetch(self, url: str, dest: Path) -> Path:  # returns where the text now lives
        """Write the text at url to dest unless dest already exists, and return dest."""
        if dest.exists():  # a cached copy means no request is needed
            return dest  # reuse the cached file
        text = self._http_get(url)  # the only network touchpoint
        dest.parent.mkdir(parents=True, exist_ok=True)  # make sure the target folder exists
        dest.write_text(text, encoding="utf-8")  # store as UTF-8 so diacritics survive
        return dest  # tell the caller where the file is
