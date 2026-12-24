"""Unit tests for the environment checks, using fake HTTP and memory readers."""
from dataclasses import replace  # builds a Settings copy with temp folders

from ramayana_rag.config.settings import Settings  # configuration under test
from ramayana_rag.doctor.checks import CheckResult, run_checks  # code under test


def tags(*names):  # builds an Ollama model list reply
    """Return a reply shaped like the Ollama list-models endpoint."""
    return {"models": [{"name": name} for name in names]}  # one entry per installed model


def make_settings(tmp_path):  # settings whose folders are empty temp folders
    """Return Settings pointing at temp storage so no real data is touched."""
    return replace(Settings(), text_dir=tmp_path / "text", index_dir=tmp_path / "index")  # both folders are absent


def by_name(results):  # looks up results by check name
    """Return a dict of check name to CheckResult."""
    return {result.name: result for result in results}  # names are unique


def test_ollama_down_is_reported(tmp_path):  # a dead server must not raise
    def down(url):  # fake transport that fails like a refused connection
        raise ConnectionError("refused")  # the failure run_checks must absorb

    results = by_name(run_checks(make_settings(tmp_path), down, lambda: 32.0))  # run every check
    assert results["ollama"].ok is False  # the server check fails
    assert "refused" in results["ollama"].detail  # the reason is shown
    assert results["models"].ok is False  # models cannot be confirmed either


def test_missing_model_is_reported(tmp_path):  # one model absent from the server
    settings = make_settings(tmp_path)  # temp settings
    reply = tags()  # no model is installed on the server
    results = by_name(run_checks(settings, lambda url: reply, lambda: 32.0))  # run every check
    assert results["ollama"].ok is True  # the server answered
    assert results["models"].ok is False  # a model is missing
    assert settings.generator_model in results["models"].detail  # the missing model is named


def test_all_models_present_is_ok(tmp_path):  # the happy path for the model check
    settings = make_settings(tmp_path)  # temp settings
    reply = tags(settings.generator_model, settings.judge_model)  # both models installed
    results = by_name(run_checks(settings, lambda url: reply, lambda: 32.0))  # run every check
    assert results["models"].ok is True  # nothing is missing


def test_low_memory_is_reported(tmp_path):  # too little free memory for the larger model
    settings = make_settings(tmp_path)  # temp settings
    results = by_name(run_checks(settings, lambda url: tags(), lambda: 2.0))  # only 2 GB free
    assert results["memory"].ok is False  # memory check fails
    assert "2.0" in results["memory"].detail  # the measured value is shown


def test_memory_reader_failure_is_reported(tmp_path):  # a broken reader must not raise
    def broken():  # fake reader that fails
        raise OSError("no meminfo")  # the failure run_checks must absorb

    results = by_name(run_checks(make_settings(tmp_path), lambda url: tags(), broken))  # run every check
    assert results["memory"].ok is False  # reported, not raised


def test_missing_index_and_text_are_reported(tmp_path):  # nothing built yet
    results = by_name(run_checks(make_settings(tmp_path), lambda url: tags(), lambda: 32.0))  # run every check
    assert results["index"].ok is False  # no parent store file
    assert results["text"].ok is False  # no cached source text


def test_present_index_and_text_are_ok(tmp_path):  # both artefacts exist
    settings = make_settings(tmp_path)  # temp settings
    settings.index_dir.mkdir(parents=True)  # index folder
    (settings.index_dir / "parents.json").write_text("{}", encoding="utf-8")  # the file the builder writes last
    settings.text_dir.mkdir(parents=True)  # text folder
    (settings.text_dir / "shastri_full.txt").write_text("x", encoding="utf-8")  # the cached source
    results = by_name(run_checks(settings, lambda url: tags(), lambda: 32.0))  # run every check
    assert results["index"].ok is True  # index found
    assert results["text"].ok is True  # text found


def test_results_are_check_results(tmp_path):  # the return type contract
    results = run_checks(make_settings(tmp_path), lambda url: tags(), lambda: 32.0)  # run every check
    assert all(isinstance(result, CheckResult) for result in results)  # every item has the record type
