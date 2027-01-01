"""The waiting line."""
import threading  # several questions at once
import time  # gives them time to arrive

from ramayana_rag.resilience.line import WaitingLine  # unit under test


def test_the_order_is_kept_and_a_full_line_says_so():  # the main use
    line = WaitingLine(3)  # three questions
    first, second, third = line.join(), line.join(), line.join()  # full now
    assert line.join() is None and len(line) == 3  # the fourth is refused
    assert [line.ahead(place) for place in (first, second, third)] == [0, 1, 2]  # as they came
    line.leave(second)  # gives up
    line.leave(second)  # twice does no harm
    assert line.ahead(third) == 1 and line.join() is not None  # moved up, and room for one
    line.leave(first)  # answered
    assert line.ahead(third) == 0  # its turn


def test_twenty_at_once_are_answered_one_by_one():  # with real threads
    line, order, inside, most = WaitingLine(20), [], [], []  # what happened
    def ask(number):  # one visitor
        place = line.join()  # at the end
        arrived.append(number)  # in this order
        ready.release()  # the next one may arrive
        while line.ahead(place, 0.5):  # wait
            pass  # still somebody before us
        inside.append(number)  # our turn
        most.append(len(inside))  # how many at the same time
        time.sleep(0.002)  # work
        order.append(number)  # done
        inside.remove(number)  # out again
        line.leave(place)  # the next one
    arrived, ready = [], threading.Semaphore(0)  # so that the order is known
    threads = [threading.Thread(target=ask, args=(number,)) for number in range(20)]  # twenty visitors
    for thread in threads:  # one after the other
        thread.start()  # arrives
        ready.acquire()  # has a place
    for thread in threads:  # all of them
        thread.join(10)  # finished
    assert order == arrived and max(most) == 1 and len(line) == 0  # fair, never two at once, and empty at the end
