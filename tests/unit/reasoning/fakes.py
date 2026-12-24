"""Fake chat model shared by the reasoning tests."""
from ramayana_rag.domain.models import Hit  # search result record used by the helper


class FakeChat:  # implements the ChatModel protocol
    """Returns canned replies and records every call."""

    def __init__(self, replies: list[str]):  # replies are handed out in order
        self.replies = list(replies)  # queue of canned replies
        self.calls: list[dict] = []  # record of every call made

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # same signature as the protocol
        """Record the call and return the next canned reply."""
        self.calls.append({"role": role, "messages": messages, "json_mode": json_mode})  # keep for assertions
        return self.replies.pop(0)  # next reply in the queue

    def stream(self, role: str, messages: list[dict]):  # the same reply in small pieces
        """Record the call and yield the next canned reply five letters at a time."""
        reply = self.chat(role, messages, False)  # same queue and record
        yield from (reply[at:at + 5] for at in range(0, len(reply), 5))  # pieces cut across words and tags


def make_hit(kanda: str = "Ayodhya", sarga: int = 12, start: int = 4, end: int = 4, text: str = "Rama went to the forest.") -> Hit:  # test data builder
    """Build a Hit with sensible defaults."""
    return Hit(f"{kanda}-{sarga}-{start}", kanda, sarga, start, end, text, 1.0)  # chunk id, location, text, score
