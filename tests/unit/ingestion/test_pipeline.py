"""Tests for IngestionPipeline using fake steps."""
from pathlib import Path  # destination path type

from ramayana_rag.domain.models import Chunk, Passage  # data flowing through the steps
from ramayana_rag.indexing.builder import BuildReport  # the pipeline's result type
from ramayana_rag.ingestion.pipeline import IngestionPipeline  # unit under test

CALLS: list[str] = []  # shared log of step order


class FakeDownloader:  # implements the fetch step
    """Logs the call and returns a fixed path."""

    def fetch(self, url: str, dest: Path) -> Path:  # same signature as Downloader
        """Record the step."""
        CALLS.append("download")  # log order
        return dest  # pretend the file exists


class FakeChunker:  # implements Chunker
    """Logs the call and makes one chunk per passage."""

    def split(self, passages):  # Chunker protocol
        """Record the step."""
        CALLS.append("chunk")  # log order
        return [Chunk(p.passage_id, p.kanda, p.sarga, p.para, p.para, p.text) for p in passages]  # one each


class FakeBuilder:  # implements the build step
    """Logs the call and returns counts."""

    def build(self, chunks, passages) -> BuildReport:  # same signature as IndexBuilder
        """Record the step and report counts."""
        CALLS.append("build")  # log order
        return BuildReport(len(passages), len(chunks), 1)  # simple counts


def fake_read(path: Path) -> str:  # stands in for reading the file
    """Return raw text."""
    CALLS.append("read")  # log order
    return "raw"  # raw text


def fake_clean(raw: str) -> str:  # stands in for clean
    """Record the step."""
    CALLS.append("clean")  # log order
    return "cleaned"  # cleaned text


def fake_parse(text: str):  # stands in for parse
    """Record the step."""
    CALLS.append("parse")  # log order
    return [Passage("Bala", 1, 1, "a"), Passage("Bala", 1, 2, "b")]  # two passages


def make() -> IngestionPipeline:  # wires the pipeline with fakes
    """Return a pipeline built only from fakes."""
    CALLS.clear()  # fresh log
    return IngestionPipeline(FakeDownloader(), FakeChunker(), FakeBuilder(), "http://x", Path("raw.txt"), fake_read, fake_clean, fake_parse)  # parameters only


def test_pipeline_runs_steps_in_order():  # order check
    """Download, clean, parse, chunk, build run in that order."""
    make().run()  # execute
    assert [c for c in CALLS if c != "read"] == ["download", "clean", "parse", "chunk", "build"]  # exact order


def test_pipeline_reports_counts():  # counts check
    """The report carries the builder's counts."""
    report = make().run()  # execute
    assert report == BuildReport(passages=2, chunks=2, sargas=1)  # from the fake builder
