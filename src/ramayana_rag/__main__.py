"""Command line: build the index, open the page, serve the engine behind it, or check the environment.

Starts the page and the engine.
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
    commands.add_parser("pack", help="collect the files a host needs in data/host")  # before uploading
    commands.add_parser("invite", help="make an access code for a person, for the app on the internet").add_argument("name")  # who it is for
    commands.add_parser("remove", help="take a person's access code away").add_argument("name")  # who has to go
    return parser  # ready to parse


def _build() -> int:  # handler for the build command
    """Run the full ingestion pipeline with the real embedder and stores."""
    import httpx  # errors of the download
    from ramayana_rag.bootstrap import build_index  # imported here so other commands start fast
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.ingestion.downloader import NotTheBook  # the archive sent something else
    try:  # the archive may be offline
        report = build_index(get_settings())  # download, clean, parse, chunk, index
    except (httpx.HTTPError, NotTheBook) as error:  # no book arrived
        print(f"The book could not be downloaded from archive.org. Check the internet connection and try again later. ({error})")  # what to do
        return 1  # failure; nothing was changed
    print(f"indexed {report.passages} paragraphs, {report.chunks} chunks, {report.sargas} chapters")  # tell the user what was written
    return 0  # success


def _notes() -> int:  # handler for the notes command
    """Write notes for every chapter that has none, one line per chapter."""
    from ramayana_rag.bootstrap import build_note_writer  # wiring
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.llm.errors import LLMUnavailableError  # Ollama is needed for this
    writer = build_note_writer(get_settings())  # knows what is missing
    try:  # Ollama may stop during the hours
        for place, done, total in writer.run():  # one by one
            print(f"{done} of {total}: {place}", flush=True)  # progress
    except LLMUnavailableError as error:  # everything until then is saved
        print(f"{error.advice} What was written is saved; run the command again to go on.")  # what to do
        return 1  # failure
    if writer.unfinished:  # the model gave nothing usable for them
        print(f"No usable notes for {len(writer.unfinished)} chapters: {', '.join(writer.unfinished)}. Run the command again to try them once more.")  # not serious
    return 0  # all chapters have notes


def _serve() -> int:  # handler for the serve command
    """Start the engine, a web API, on the configured host and port."""
    import uvicorn  # the server, imported only when serving
    from ramayana_rag.api.app import create_app  # app factory
    from ramayana_rag.bootstrap import build_choice, build_listener, build_passage_lookup, build_status_source, build_translator  # wiring functions
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.question_log import open_log  # reports on every question
    from ramayana_rag.resilience.line import WaitingLine  # one question after the other
    settings = get_settings()  # host, port and paths
    if settings.hosted:  # others can reach it
        from ramayana_rag.access.journal import open_journal  # breakers report there
        from ramayana_rag.bootstrap import pack_is_whole, writer_is_ready  # checks the files and the keys
        open_journal(settings.journal_file)  # to the terminal and a file
        if not pack_is_whole(settings.index_dir.parent):  # missing, damaged or changed
            print("The files of the book are missing or were changed. Run: python -m ramayana_rag pack")  # what to do
            return 1  # failure
        if not writer_is_ready(settings):  # every question would fail
            print("Cloudflare has to write the answers, but CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN is missing. Put both into the host's secret store.")  # what to do
            return 1  # failure
    open_log(None if settings.hosted else settings.question_log)  # to this terminal and a file; the questions of visitors are nobody's business
    choice = build_choice(settings)  # the switch between the local model, OpenAI and Cloudflare
    app = create_app(build_translator(settings, choice), build_status_source(settings, choice=choice), build_passage_lookup(settings), build_listener(settings).hear, None if settings.hosted else choice.choose, WaitingLine(settings.longest_line), settings.longest_answer)  # wire the app
    uvicorn.run(app, host=settings.host, port=settings.port, access_log=False)  # blocks until stopped; a line for every request would hide the reports
    return 0  # normal shutdown


def _page() -> int:  # handler for the page command
    """Run the Streamlit page, starting the engine first when it is not running, and stop what was started here."""
    import os  # environment of the page
    import signal  # notices a request to stop
    import subprocess  # runs both servers
    import time  # looks after them
    from pathlib import Path  # locates the page
    from ramayana_rag.access.codes import members  # who may come in
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.resilience.rate import RateLimiter  # not too many restarts
    from ramayana_rag.streamlit_app import client, look  # readiness check, and the page's colours
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # stop like Ctrl+C does, so nothing is left running
    settings = get_settings()  # host and ports
    if not settings.hosted and settings.page_host != settings.host:  # open to others, but without codes
        print("The page can be opened to other computers only with RAG_HOSTED=1, which asks every visitor for an access code.")  # what is missing
        return 1  # failure
    if settings.hosted and not members(settings.access_file):  # nobody could come in
        print('Nobody has an access code yet. Make one first: python -m ramayana_rag invite "Name"')  # what to do
        return 1  # failure
    guarded = ["--client.showErrorDetails", "none", "--server.maxUploadSize", "25", "--server.maxMessageSize", "50", "--server.enableXsrfProtection", "true", "--server.enableCORS", "true"] if settings.hosted else []  # no details of faults, no huge files, no requests from other pages
    api = f"http://{settings.host}:{settings.port}"  # address of the engine
    found = client.problems(api)  # who answers there
    if client.TAKEN in found:  # not our engine
        print(client.TAKEN)  # nothing can be started beside it
        return 1  # failure
    if client.NOT_REACHABLE not in found and client.for_visitors(api) is not settings.hosted:  # a private engine notes questions and may use OpenAI
        print(f"An engine is already running, but not one for {'visitors' if settings.hosted else 'private use'}. Stop it and start the app again.")  # what to do
        return 1  # failure
    start = lambda: subprocess.Popen([sys.executable, "-m", "ramayana_rag", "serve"])  # noqa: E731  # the engine as a program of its own
    engine = start() if client.NOT_REACHABLE in found else None  # only when needed
    restarts = RateLimiter(5, 600)  # an engine that fails again and again is left alone
    page = Path(__file__).parent / "streamlit_app" / ("public.py" if settings.hosted else "page.py")  # the script to run, behind the shield when others can reach it
    shown = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(page), "--server.address", settings.page_host, "--server.port", str(settings.page_port), *guarded,  # this Mac only, unless hosted
                               "--server.headless", "true", "--browser.gatherUsageStats", "false", "--client.toolbarMode", "viewer", *(f"--theme.{name}={value}" for name, value in look.THEME.items())], env={**os.environ, "RAG_API_URL": api})  # no usage reports are sent
    try:  # stop both whatever happens
        while shown.poll() is None:  # as long as the page runs
            if engine is not None and engine.poll() is not None and not restarts.wait("engine"):  # it has crashed, perhaps because memory ran out
                print("The engine stopped unexpectedly and is started again.", flush=True)  # for the owner
                engine = start()  # visitors see "not reachable" for some seconds
            time.sleep(1)  # look again soon
        return shown.returncode  # the page has ended
    finally:  # the page was closed
        for program in (shown, engine):  # both
            if program is not None and program.poll() is None:  # started by this command, and still running
                program.terminate()  # stop it too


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


def _pack() -> int:  # handler for the pack command
    """Collect the files that a host needs."""
    from ramayana_rag.bootstrap import pack  # knows which
    from ramayana_rag.config.settings import get_settings  # shared configuration
    print(f"Ready in {pack(get_settings())}. This folder holds the text of the book: upload it only to private storage.")  # where, and a warning
    return 0  # success


def _invite(name: str) -> int:  # handler for the invite command
    """Make an access code and show it once."""
    from ramayana_rag.access.codes import invite  # makes and keeps it
    from ramayana_rag.config.settings import get_settings  # where the list is
    try:  # the name may be unusable
        code = invite(name, get_settings().access_file)  # an earlier code of this name stops working
    except ValueError as error:  # with a comma, for example
        print(error)  # what to do
        return 1  # failure
    print(f"Access code for {name}: {code}\nIt is shown only now. Send it to this person alone, not together with the link in a group.")  # only its fingerprint is kept
    return 0  # success


def _remove(name: str) -> int:  # handler for the remove command
    """Take an access code away."""
    from ramayana_rag.access.codes import remove  # changes the list
    from ramayana_rag.config.settings import get_settings  # where the list is
    gone = remove(name, get_settings().access_file)  # at once, also for an open page
    print(f"{name} can no longer sign in." if gone else f"There is no code for {name}.")  # what happened
    return 0 if gone else 1  # success or not


def main(argv: Sequence[str] | None = None, handlers: dict[str, Callable[[], int]] | None = None) -> int:  # entry point
    """Parse the arguments, run the named handler and return its exit code."""
    table = handlers or {"build": _build, "notes": _notes, "serve": _serve, "page": _page, "doctor": _doctor, "pack": _pack, "invite": _invite, "remove": _remove}  # real handlers unless tests inject fakes
    args = build_parser().parse_args(argv)  # exits with usage text on bad input
    return table[args.command](*([args.name] if hasattr(args, "name") else []))  # run the chosen command, with a name when it needs one


if __name__ == "__main__":  # run as python -m ramayana_rag
    sys.exit(main())  # pass the exit code to the shell
