"""Unit tests for the command line, with fake command handlers."""
import pytest  # raises check for unknown commands

from ramayana_rag.__main__ import build_parser, main  # code under test


def test_cli_has_four_commands():  # the contract of the tool
    parser = build_parser()  # the argument parser
    for name in ("build", "serve", "page", "doctor"):  # every documented command
        assert parser.parse_args([name]).command == name  # parses and records its name


def test_cli_rejects_unknown_command():  # anything else is an error
    with pytest.raises(SystemExit):  # argparse exits on bad input
        build_parser().parse_args(["frobnicate"])  # not a command


def test_main_dispatches_to_the_named_handler():  # routing check
    calls = []  # records which handler ran
    handlers = {"build": lambda: calls.append("build") or 0,  # fake build
                "serve": lambda: calls.append("serve") or 0,  # fake serve
                "doctor": lambda: calls.append("doctor") or 0}  # fake doctor
    assert main(["doctor"], handlers) == 0  # returns the handler's exit code
    assert calls == ["doctor"]  # only the named handler ran


def test_the_page_does_not_start_beside_another_program(monkeypatch, capsys):  # both cannot use one port
    from ramayana_rag.streamlit_app import client  # asks who is there
    monkeypatch.setattr(client, "problems", lambda base: [client.TAKEN])  # somebody else
    monkeypatch.setattr("subprocess.Popen", lambda *args, **more: pytest.fail("the engine was started"))  # must not happen
    monkeypatch.setattr("signal.signal", lambda *args: None)  # leave the test program alone
    assert main(["page"]) == 1 and client.TAKEN in capsys.readouterr().out  # said in the terminal


def test_the_page_opens_to_others_only_with_codes(monkeypatch, capsys, tmp_path):  # never by accident
    from dataclasses import replace  # the usual settings with small changes
    from ramayana_rag.config import settings  # replaced below
    usual = replace(settings.get_settings(), access_file=tmp_path / ".access")  # nobody invited
    monkeypatch.delenv("RAG_ACCESS", raising=False)  # nor by the host
    monkeypatch.setattr("subprocess.Popen", lambda *args, **more: pytest.fail("the engine was started"))  # must not happen
    monkeypatch.setattr("subprocess.run", lambda *args, **more: pytest.fail("the page was started"))  # nor this
    monkeypatch.setattr("signal.signal", lambda *args: None)  # leave the test program alone
    for changed, said in ((replace(usual, page_host="0.0.0.0"), "RAG_HOSTED=1"), (replace(usual, hosted=True), "Nobody has an access code")):  # open without codes, and codes without people
        monkeypatch.setattr(settings, "get_settings", lambda changed=changed: changed)  # as if set so
        assert main(["page"]) == 1 and said in capsys.readouterr().out  # refused, with the reason


def test_people_are_invited_and_removed(monkeypatch, capsys, tmp_path):  # by the owner
    from dataclasses import replace  # the usual settings with small changes
    from ramayana_rag.config import settings  # replaced below
    changed = replace(settings.get_settings(), access_file=tmp_path / ".access")  # not the real list
    monkeypatch.setattr(settings, "get_settings", lambda: changed)  # as if set so
    assert main(["invite", "My tutor"]) == 0 and "Access code for My tutor: " in capsys.readouterr().out  # shown once
    assert main(["invite", "a:b"]) == 1 and main(["remove", "My tutor"]) == 0 and main(["remove", "My tutor"]) == 1  # refused, gone, unknown


def test_a_crashed_engine_is_started_again_but_not_for_ever(monkeypatch):  # visitors must not wait for the owner
    from ramayana_rag.streamlit_app import client  # asks who is there
    started, stopped = [], []  # programs in order
    class Program:  # stands for a running program
        """The engine is always crashed; the page runs for some rounds."""

        def __init__(self, command, **more):  # as subprocess does
            """Remember what was started."""
            self.engine, self.returncode, self.rounds = "serve" in command, 0, 0  # which one
            started.append("engine" if self.engine else "page")  # in order

        def poll(self):  # asked every second
            """Return None while the program runs."""
            self.rounds += 1  # one more look
            return 1 if self.engine else (0 if self.rounds > 20 else None)  # the engine is down, the page ends after a while

        def terminate(self):  # at the end
            """Remember what was stopped."""
            stopped.append(self)  # only programs that still run
    monkeypatch.setattr(client, "problems", lambda base: [client.NOT_REACHABLE])  # no engine yet
    monkeypatch.setattr("subprocess.Popen", Program)  # nothing real
    monkeypatch.setattr("time.sleep", lambda seconds: None)  # no waiting in a test
    monkeypatch.setattr("signal.signal", lambda *args: None)  # leave the test program alone
    assert main(["page"]) == 0 and started == ["engine", "page"] + ["engine"] * 5 and stopped == []  # five new tries, then it is left alone


@pytest.mark.parametrize("page_open, engine_open", [(True, False), (False, True)])  # visitors on a private engine, and the other way round
def test_the_page_refuses_an_engine_of_the_other_mode(monkeypatch, capsys, tmp_path, page_open, engine_open):  # a private engine notes questions and may use OpenAI
    from dataclasses import replace  # the usual settings with small changes
    from ramayana_rag.access import codes  # somebody is invited
    from ramayana_rag.config import settings  # replaced below
    from ramayana_rag.streamlit_app import client  # asks who is there
    changed = replace(settings.get_settings(), hosted=page_open, access_file=tmp_path / ".access")  # not the real list
    monkeypatch.delenv(codes.VARIABLE, raising=False)  # only the file counts
    codes.invite("Tutor", changed.access_file)  # so that only the engine is wrong
    monkeypatch.setattr(settings, "get_settings", lambda: changed)  # as if set so
    monkeypatch.setattr(client, "_status", lambda base: {"index_ready": True, "ollama_ok": True, "hosted": engine_open})  # an engine is already running
    monkeypatch.setattr("subprocess.Popen", lambda *args, **more: pytest.fail("the page was started"))  # must not happen
    monkeypatch.setattr("signal.signal", lambda *args: None)  # leave the test program alone
    assert main(["page"]) == 1 and "Stop it and start the app again" in capsys.readouterr().out  # refused, with the reason


def test_the_engine_for_visitors_needs_account_and_token(monkeypatch, capsys, tmp_path):  # otherwise every question would fail
    from dataclasses import replace  # the usual settings with small changes
    from ramayana_rag.config import settings  # replaced below
    for name in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):  # nothing of this computer
        monkeypatch.delenv(name, raising=False)  # not set
    changed = replace(settings.get_settings(), hosted=True, writer="cloudflare", key_file=tmp_path / ".env", journal_file=tmp_path / "journal.log")  # without a key
    monkeypatch.setattr(settings, "get_settings", lambda: changed)  # as if set so
    monkeypatch.setattr("ramayana_rag.bootstrap.pack_is_whole", lambda folder: True)  # the book is there
    monkeypatch.setattr("uvicorn.run", lambda *args, **more: pytest.fail("the engine was started"))  # must not happen
    assert main(["serve"]) == 1 and "CLOUDFLARE_API_TOKEN" in capsys.readouterr().out  # with the reason


def test_the_daily_limits_fit_the_free_amount():  # Cloudflare stops for everybody when it is used up
    import os, subprocess, sys  # settings are read once, so another program is asked  # noqa: E401
    shown = lambda **more: subprocess.run([sys.executable, "-c", "from ramayana_rag.config.settings import get_settings as s; print(s().daily_questions, s().daily_total)"], env={**os.environ, **more}, capture_output=True, text=True).stdout.split()  # noqa: E731  # both limits
    assert shown(RAG_WRITER="cloudflare") == ["10", "40"] and shown(RAG_WRITER="local") == ["30", "150"] and shown(RAG_WRITER="cloudflare", RAG_DAILY_TOTAL="20") == ["10", "20"]  # smaller, as before, and as wished
