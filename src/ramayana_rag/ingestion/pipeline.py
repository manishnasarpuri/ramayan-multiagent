"""Runs download, clean, parse, chunk and index in order.

Not a stage of answering: used only when the index is built; runs the steps in order.
"""
from pathlib import Path  # type of the cached file location
from typing import Callable, Protocol  # step types and small local interfaces

from ramayana_rag.domain.models import Passage  # parse output type
from ramayana_rag.domain.protocols import Chunker  # chunking interface
from ramayana_rag.indexing.builder import BuildReport  # the result this pipeline returns


class Fetcher(Protocol):  # the download step as the pipeline needs it
    """Gets a URL's text into a file."""

    def fetch(self, url: str, dest: Path) -> Path:  # one method, matches Downloader
        """Return the path of the file holding the text."""
        ...  # implemented by Downloader or a fake


class Indexer(Protocol):  # the build step as the pipeline needs it
    """Writes chunks and passages into the stores."""

    def build(self, chunks, passages) -> BuildReport:  # one method, matches IndexBuilder
        """Return the counts of what was written."""
        ...  # implemented by IndexBuilder or a fake


class IngestionPipeline:  # one job: order the steps
    """Runs every ingestion step; creates no concrete class itself."""

    def __init__(self, downloader: Fetcher, chunker: Chunker, builder: Indexer, source_url: str, raw_path: Path, read: Callable[[Path], str], clean: Callable[[str], str], parse: Callable[[str], list[Passage]]):  # all steps injected
        self._downloader = downloader  # fetches the source file
        self._chunker = chunker  # splits passages into chunks
        self._builder = builder  # writes the stores
        self._source_url = source_url  # where the text comes from
        self._raw_path = raw_path  # where the download is cached
        self._read = read  # loads the cached file as text
        self._clean = clean  # removes front matter and scanning noise
        self._parse = parse  # turns cleaned text into passages

    def run(self) -> BuildReport:  # the single public operation
        """Execute download, clean, parse, chunk and build, and return the report."""
        path = self._downloader.fetch(self._source_url, self._raw_path)  # step 1: get the raw file
        cleaned = self._clean(self._read(path))  # step 2: remove header and footer
        passages = self._parse(cleaned)  # step 3: split into paragraphs
        chunks = self._chunker.split(passages)  # step 4: make child chunks
        return self._builder.build(chunks, passages)  # step 5: write the stores and report
