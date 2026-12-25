"""Command line: build the index, open the page, serve the engine behind it, or check the environment.

Before stage 1: starts the page and the engine.
"""
import argparse  # command and option parsing
import sys  # exit code and default arguments
from typing import Callable, Sequence  # types of the handler table


def build_parser() -> argparse.ArgumentParser:  # the parser, separate so tests can inspect it
    """Return a parser with the commands."""
    parser = argparse.ArgumentParser(prog="ramayana_rag", description="Ramayana question answering")  # top-level parser
    commands = parser.add_subparsers(dest="command", required=True)  # one sub-command is mandatory
    commands.add_parser("build", help="download the text and build the indexes")  # full ingestion
    commands.add_parser("notes", help="write the chapter notes that quick answers need; takes hours, can be stopped and continued")  # once after a build
    commands.add_parser("serve", help="start only the engine, without a page")  # web server
    commands.add_parser("page", help="open the page, and start the engine behind it if needed")  # the usual command
    commands.add_parser("doctor", help="check the environment")  # health report
    return parser  # ready to parse


def _build() -> int:  # handler for the build command
    """Run the full ingestion pipeline with the real embedder and stores."""
    from ramayana_rag.bootstrap import build_pipeline  # imported here so other commands start fast
    from ramayana_rag.config.settings import get_settings  # shared configuration
    report = build_pipeline(get_settings()).run()  # download, clean, parse, chunk, index
    print(f"indexed {report.passages} paragraphs, {report.chunks} chunks, {report.sargas} chapters")  # tell the user what was written
    return 0  # success


def _notes() -> int:  # handler for the notes command
    """Write notes for every chapter that has none, one line per chapter."""
    from ramayana_rag.bootstrap import build_note_writer  # wiring
    from ramayana_rag.config.settings import get_settings  # shared configuration
    for place, done, total in build_note_writer(get_settings()).run():  # one by one
        print(f"{done} of {total}: {place}", flush=True)  # progress
    return 0  # all chapters have notes


def _serve() -> int:  # handler for the serve command
    """Start the engine, a web API, on the configured host and port."""
    import uvicorn  # the server, imported only when serving
    from ramayana_rag.api.app import create_app  # app factory
    from ramayana_rag.bootstrap import build_choice, build_conversations, build_listener, build_passage_lookup, build_status_source  # wiring functions
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.question_log import open_log  # reports on every question
    settings = get_settings()  # host, port and paths
    open_log(settings.question_log)  # to this terminal and a file
    choice = build_choice(settings)  # the switch between the local model and OpenAI
    app = create_app(build_conversations(settings, choice), build_status_source(settings, choice=choice), build_passage_lookup(settings), build_listener(settings).hear, choice.choose)  # wire the app
    uvicorn.run(app, host=settings.host, port=settings.port, access_log=False)  # blocks until stopped; a line for every request would hide the reports
    return 0  # normal shutdown


def _page() -> int:  # handler for the page command
    """Run the Streamlit page, starting the engine first when it is not running, and stop what was started here."""
    import os  # environment of the page
    import signal  # notices a request to stop
    import subprocess  # runs both servers
    from pathlib import Path  # locates the page
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.streamlit_app import client, look  # readiness check, and the page's colours
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # stop like Ctrl+C does, so nothing is left running
    settings = get_settings()  # host and ports
    api = f"http://{settings.host}:{settings.port}"  # address of the engine
    engine = subprocess.Popen([sys.executable, "-m", "ramayana_rag", "serve"]) if "The app's engine is not reachable." in client.problems(api) else None  # start it only when needed
    page = Path(__file__).parent / "streamlit_app" / "page.py"  # the script to run
    try:  # stop the engine whatever happens
        return subprocess.run([sys.executable, "-m", "streamlit", "run", str(page), "--server.address", settings.host, "--server.port", str(settings.page_port),  # this Mac only
                               "--server.headless", "true", "--browser.gatherUsageStats", "false", "--client.toolbarMode", "viewer", *(f"--theme.{name}={value}" for name, value in look.THEME.items())], env={**os.environ, "RAG_API_URL": api}).returncode  # no usage reports are sent
    finally:  # the page was closed
        if engine is not None:  # started by this command
            engine.terminate()  # stop it too


def _doctor() -> int:  # handler for the doctor command
    """Print each check with OK or the reason it failed."""
    import httpx  # real HTTP for the live check
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.doctor.checks import run_checks  # the checks
    from ramayana_rag.doctor.memory import available_memory_gb  # real memory reader

    def http_get(url: str) -> dict:  # real transport returning decoded JSON
        """GET the URL and return its JSON body."""
        response = httpx.get(url, timeout=3.0)  # short wait for a local server
        response.raise_for_status()  # error codes become exceptions
        return response.json()  # decoded body

    results = run_checks(get_settings(), http_get, available_memory_gb)  # run every check
    for result in results:  # one line per check
        print(f"[{'OK' if result.ok else 'FAIL'}] {result.name}: {result.detail}")  # status and detail
    return 0 if all(result.ok for result in results) else 1  # non-zero when anything failed


def main(argv: Sequence[str] | None = None, handlers: dict[str, Callable[[], int]] | None = None) -> int:  # entry point
    """Parse the arguments, run the named handler and return its exit code."""
    table = handlers or {"build": _build, "notes": _notes, "serve": _serve, "page": _page, "doctor": _doctor}  # real handlers unless tests inject fakes
    args = build_parser().parse_args(argv)  # exits with usage text on bad input
    return table[args.command]()  # run the chosen command


if __name__ == "__main__":  # run as python -m ramayana_rag
    sys.exit(main())  # pass the exit code to the shell
