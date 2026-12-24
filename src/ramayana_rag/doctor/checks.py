"""Environment checks: model server, models, memory, source text and index.

Not a stage of answering: run by the doctor command.
"""
from dataclasses import dataclass  # simple immutable result record
from typing import Callable  # types of the injected readers

from ramayana_rag.bootstrap import PARENT_FILE, RAW_FILE  # file names shared with the build step
from ramayana_rag.config.settings import Settings  # paths and model names

MIN_FREE_GB = 14.0  # the larger model needs about this much memory while loaded; one model runs at a time


@dataclass(frozen=True)  # immutable so a result cannot change after it is reported
class CheckResult:  # one line of the doctor report
    """Outcome of one check."""

    name: str  # short label of the check
    ok: bool  # True when the check passed
    detail: str  # what was found, or why it failed


def run_checks(settings: Settings, http_get: Callable[[str], dict], free_memory_gb: Callable[[], float]) -> list[CheckResult]:  # never raises
    """Run every check with the injected readers and return the results in report order."""
    results: list[CheckResult] = []  # collected outcomes
    installed: set[str] = set()  # model names the server reported
    try:  # the server may be down or answer badly
        reply = http_get(settings.ollama_url.rstrip("/") + "/api/tags")  # the list-models endpoint
        installed = {model["name"] for model in reply["models"]}  # names of installed models
        results.append(CheckResult("ollama", True, f"reachable at {settings.ollama_url}"))  # server answered
    except Exception as error:  # any failure is a report line, not a crash
        results.append(CheckResult("ollama", False, f"not reachable at {settings.ollama_url}: {error}"))  # say why
    needed = [settings.generator_model, settings.judge_model]  # both roles must be installed
    missing = [name for name in needed if name not in installed]  # those the server does not list
    if missing:  # at least one model is absent or the server was unreachable
        results.append(CheckResult("models", False, "missing: " + ", ".join(missing)))  # name each one
    else:  # everything is installed
        results.append(CheckResult("models", True, "installed: " + ", ".join(needed)))  # list them
    try:  # the reader may fail on an unusual platform
        free = free_memory_gb()  # gigabytes available now
        results.append(CheckResult("memory", free >= MIN_FREE_GB, f"{free:.1f} GB available, {MIN_FREE_GB:.0f} GB wanted"))  # compare with the need
    except Exception as error:  # report instead of raising
        results.append(CheckResult("memory", False, f"could not read memory: {error}"))  # say why
    raw = settings.text_dir / RAW_FILE  # cached source text
    results.append(CheckResult("text", raw.exists(), str(raw) if raw.exists() else f"not found at {raw}; run the build command"))  # present or not
    parents = settings.index_dir / PARENT_FILE  # the file the builder writes last
    results.append(CheckResult("index", parents.exists(), str(parents) if parents.exists() else f"not found at {parents}; run the build command"))  # present or not
    return results  # in report order
