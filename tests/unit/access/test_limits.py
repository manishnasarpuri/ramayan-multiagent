"""Limits for every person."""
from datetime import date  # an invented calendar

import pytest  # raises check

from ramayana_rag.access.limits import Limits, Refused  # units under test


def test_a_day_has_so_many_questions_and_the_next_begins_anew(tmp_path):  # the main use
    day = [date(2027, 1, 1)]  # can be changed
    limits = Limits(tmp_path / "logs" / "usage.json", 2, today=lambda: day[0])  # two a day
    for left in (1, 0):  # both
        with limits.turn("a"):  # answered
            pass  # at once
        assert limits.left("a") == left  # one less
    with pytest.raises(Refused, match="tomorrow"):  # the third
        with limits.turn("a"):  # not begun
            pytest.fail("the question was asked")  # must not happen
    assert limits.left("b") == 2 and Limits(tmp_path / "logs" / "usage.json", 2, today=lambda: day[0]).left("a") == 0  # others are free, and a restart forgets nothing
    day[0] = date(2027, 1, 2)  # tomorrow
    assert limits.left("a") == 2  # all again


def test_one_question_at_a_time_and_the_turn_always_comes_back(tmp_path):  # several tabs
    limits = Limits(tmp_path / "usage.json", 9)  # enough
    with pytest.raises(KeyboardInterrupt):  # as when the reader clicks Stop
        with limits.turn("a"):  # the first tab
            with pytest.raises(Refused, match="another tab"):  # the second tab
                with limits.turn("a"):  # not begun
                    pytest.fail("the question was asked")  # must not happen
            with limits.turn("b"):  # somebody else
                pass  # is not concerned
            raise KeyboardInterrupt  # stopped
    with limits.turn("a"):  # free again
        assert limits.left("a") == 7  # the refused one was not counted


def test_a_damaged_file_does_not_stop_the_app(tmp_path):  # switched off while writing
    for text in ("", "[]", "{\"day\": 1}", "not json"):  # all of no use
        (tmp_path / "usage.json").write_text(text)  # as found
        assert Limits(tmp_path / "usage.json", 3).left("a") == 3  # as if new


def test_all_visitors_together_have_a_limit_too(tmp_path):  # many codes, or codes passed on
    limits = Limits(tmp_path / "usage.json", 5, 2)  # two for everybody
    for person in "ab":  # one each
        with limits.turn(person):  # answered
            pass  # at once
    with pytest.raises(Refused, match="All questions"):  # a third person
        with limits.turn("c"):  # not begun
            pytest.fail("the question was asked")  # must not happen


def test_the_pace_is_limited_and_a_refused_question_does_not_count(tmp_path):  # a program that asks without a pause
    from ramayana_rag.resilience.rate import RateLimiter  # so many in a minute
    limits = Limits(tmp_path / "usage.json", 9, pace=RateLimiter(2, 60, lambda: 0.0))  # two a minute
    for _ in range(2):  # both
        with limits.turn("a"):  # answered
            pass  # at once
    with pytest.raises(Refused, match="wait 60 seconds"):  # the third
        with limits.turn("a"):  # not begun
            pytest.fail("the question was asked")  # must not happen
    assert limits.left("a") == 7  # only two were counted


def test_a_full_disk_opens_no_door(tmp_path):  # the counts cannot be written
    (tmp_path / "file").write_text("")  # stands where the folder should be
    limits = Limits(tmp_path / "file" / "usage.json", 1)  # impossible to write
    with limits.turn("a"):  # still works
        pass  # answered
    with pytest.raises(Refused, match="tomorrow"):  # and still counts
        with limits.turn("a"):  # not begun
            pytest.fail("the question was asked")  # must not happen
