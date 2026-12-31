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
