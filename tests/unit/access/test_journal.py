"""The journal of security events."""
import logging  # what is written

from ramayana_rag.access import journal  # unit under test


def test_a_sender_cannot_invent_lines(caplog):  # an address or a name may hold anything
    with caplog.at_level(logging.INFO, "ramayana_rag.security"):  # what the owner sees
        journal.note("wrong code", address="1.1.1.1\n2027-01-01 SECURITY signed in person='Owner'" + "x" * 500)  # an attack on the reader of the journal
    assert "\n" not in caplog.records[0].getMessage() and len(caplog.records[0].getMessage()) < 120  # one short line


def test_the_journal_is_written_and_a_full_disk_does_no_harm(tmp_path):  # opened by the page and the engine
    before = list(journal.LOGGER.handlers)  # of other tests
    journal.LOGGER.handlers.clear()  # begin anew
    try:  # put everything back afterwards
        (tmp_path / "file").write_text("")  # stands where a folder should be
        journal.open_journal(tmp_path / "file" / "security.log")  # impossible
        assert len(journal.LOGGER.handlers) == 1  # only the terminal
        journal.LOGGER.handlers.clear()  # again
        journal.open_journal(tmp_path / "logs" / "security.log")  # as usual
        journal.open_journal(tmp_path / "logs" / "security.log")  # twice
        journal.note("signed in", person="Tutor")  # one event
        assert (tmp_path / "logs" / "security.log").read_text().count("signed in person='Tutor'") == 1  # one line
    finally:  # for other tests
        for handler in journal.LOGGER.handlers:  # ours
            handler.close()  # give the file back
        journal.LOGGER.handlers[:] = before  # as it was
        journal.LOGGER.propagate = True  # so that tests can read it


def test_a_flood_does_not_fill_the_journal(caplog):  # thousands of refusals in a minute
    with caplog.at_level(logging.INFO, "ramayana_rag.security"):  # what the owner sees
        for _ in range(100):  # the same event
            journal.note("too many requests", address="7.7.7.7")  # refused again
        journal.note("signed in", person="Tutor")  # something else
    assert len(caplog.records) == 6 and "signed in" in caplog.records[-1].getMessage()  # five and one
