"""The picture agent: says what a picture shows, so that the research agent can look for the scene. It works only when a picture is sent, and needs one call of the language model."""
import base64  # reads the first letters of the picture
import json  # takes the reply apart
from dataclasses import dataclass  # result record

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.domain.protocols import ChatModel  # the interface this class depends on
from ramayana_rag.reasoning.plain_words import only_words  # a picture can hold text for the model

LARGEST_PICTURE = 12_000_000  # letters of the encoded picture, about 9 MB
_KINDS = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")  # first bytes of JPEG and PNG
_TASK = (  # what the model has to do
    "A reader of the Valmiki Ramayana sends this picture and wants to know which scene it shows. Return only JSON {\"seen\": \"...\", \"scene\": \"...\"}. "  # who asks, and the shape of the reply
    "In \"seen\", say in one or two plain sentences who and what can be seen and what is happening; do not guess. "  # facts first
    "In \"scene\", name the scene of the Ramayana that fits best, with the names of the characters, in at most 15 words. "  # words to search for
    "Typical signs: a blue or green man with a bow is Rama; a golden deer is Maricha; monkeys are Hanuman, Sugriva or the army; ten heads are Ravana; a great bird is Jatayu; a sleeping giant is Kumbhakarna. "  # how the characters are usually painted
    "Drawings may be simple. Leave \"scene\" empty only when nothing fits, as with a car, a modern room or a landscape without figures."  # no guess without a reason
)


@dataclass(frozen=True)  # immutable result
class Seen:  # what the picture agent found out
    """What can be seen, and the scene it is probably about."""

    seen: str  # plain description
    scene: str  # empty when the picture has nothing to do with the book


class PictureAgent:  # one job: seeing
    """Asks the model what a picture shows."""

    def __init__(self, chat: ChatModel) -> None:  # injected
        """Keep the model."""
        self._chat = chat  # understands pictures

    @staticmethod  # needs no instance state
    def usable(picture: str) -> bool:  # checked before anything else
        """Return True for an encoded JPEG or PNG picture of a reasonable size."""
        try:  # it may be anything
            return len(picture) <= LARGEST_PICTURE and base64.b64decode(picture[:64], validate=True).startswith(_KINDS)  # known by its first bytes
        except ValueError:  # not encoded properly
            return False  # refuse it

    def run(self, picture: str) -> Seen:  # one call
        """Return what the picture shows; empty when the reply is unusable."""
        try:  # the model may return something else
            reply = json.loads(self._chat.chat("generator", [{"role": "user", "content": _TASK, "images": [picture]}], True))  # picture and task together
            result = Seen(*(only_words(" ".join(str(reply.get(key) or "").split())) for key in ("seen", "scene")))  # both on one line
        except (json.JSONDecodeError, AttributeError):  # not the expected JSON
            result = Seen("", "")  # as if nothing could be seen
        question_log.step("Picture", f"The model sees: {result.seen or 'nothing it can describe'}", f"- probably: {result.scene or 'nothing from the Ramayana'}")  # for the report
        return result  # the orchestrator makes a question of it

    @staticmethod  # needs no instance state
    def question(seen: Seen, asked: str) -> str:  # what the other agents work with
        """Return a full question about the scene, using the reader's own words when there are any."""
        return f"{asked.strip().rstrip('?')}? (about this scene: {seen.scene})" if asked.strip() else f"What happens in this scene: {seen.scene}?"  # the scene is what can be searched for
