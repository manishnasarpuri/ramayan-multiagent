"""Chat client for Gemma at Cloudflare, used only when the reader has switched to it.

Free up to a daily amount. The question, pictures and the paragraphs that were found leave this computer.
"""
import re  # checks the account
from contextlib import contextmanager  # around every request
from typing import Callable, Iterator  # types of the readers of token and account, and of a reply

import httpx  # HTTP client

from ramayana_rag.llm.errors import LLMUnavailableError  # what every failure becomes
from ramayana_rag.llm.openai_client import OpenAIChatModel  # Cloudflare understands the same requests

ACCOUNT_NAME, TOKEN_NAME = "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"  # in the environment or the private file
MAX_REPLY_TOKENS = 4000  # as for the local model; also a limit on the free amount one answer can use
ASK_THE_OWNER = "The app cannot use its language model at the moment. Please tell the person who gave you the code."  # a visitor can do nothing else
USED_UP = ("3036", "4006")  # the free amount of the day; the first number is in Cloudflare's list, the second is the one users report


class CloudflareChatModel(OpenAIChatModel):  # implements the ChatModel protocol
    """Sends chat requests to Cloudflare, in the form OpenAI uses."""

    SERVICE, KEY_NAME = "Cloudflare", TOKEN_NAME  # for the sentences to the reader
    NO_KEY = f"Cloudflare needs two things. Write {ACCOUNT_NAME}=your-account and {TOKEN_NAME}=your-token in the file .env in the project folder, then try again."  # what to do

    def __init__(self, model: str, token: Callable[[], str], account: Callable[[], str], chance: float = 0.0, visitors: bool = False, transport: httpx.BaseTransport | None = None) -> None:  # name, readers of token and account, who reads the explanations, and a pretended server in tests
        """Keep what every request needs; token and account are read when they are needed."""
        super().__init__(model, token, transport=transport)  # the same way of sending
        self._account, self._chance, self._visitors = account, chance, visitors  # no chance means the same answer every time

    def _address(self) -> str:  # holds the account
        """Return where requests are sent; an account that is not one could lead the token to another place."""
        account = self._account()  # read again each time
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):  # missing, or not an account
            raise LLMUnavailableError("no account", self.NO_KEY)  # nothing is sent
        return f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"  # the only address the token is sent to

    def _payload(self, messages: list[dict], json_mode: bool, stream: bool) -> dict:  # one request
        """Return the body of a request, without thinking, which would use up the free amount."""
        payload = {"model": self._model, "messages": [self._message(message) for message in messages], "stream": stream, "store": False,  # not kept
                   "max_completion_tokens": MAX_REPLY_TOKENS, "temperature": self._chance, "chat_template_kwargs": {"enable_thinking": False}}  # as the local model is used
        return {**payload, "response_format": {"type": "json_object"}} if json_mode else payload  # structured when wanted

    def _refused(self, status: int, code: str) -> LLMUnavailableError:  # the server said no
        """Return the error for a refusal, explained in our own words."""
        if code in USED_UP:  # nothing is charged
            advice = "The free amount of Cloudflare for today is used up. It is renewed at midnight, London winter time (5:30 in the morning in India). Use the local model until then."  # what to do
        elif status == 429:  # no room, or too fast
            advice = "Cloudflare is busy at the moment. Wait a minute and try again."  # what to do
        elif status in (401, 403):  # wrong, deleted, or without the right
            advice = f"Cloudflare refused the token. Check {TOKEN_NAME} in the file .env; the token must be made for Workers AI."  # what to do
        elif code == "5007":  # no such model
            advice = f"Cloudflare does not have the model {self._model}. Check its name."  # what to do
        elif status == 404 or code in ("7000", "7003"):  # the address leads nowhere
            advice = f"Cloudflare does not know this account. Check {ACCOUNT_NAME} in the file .env."  # what to do
        elif status >= 500:  # not our fault
            advice = "Cloudflare has a problem at the moment. Try again later, or use the local model."  # what to do
        else:  # should not happen
            advice = f"Cloudflare did not accept the request (error {status}). Use the local model for now."  # what to do
        return LLMUnavailableError(f"Cloudflare answered {status} {code}", advice)  # detail and advice

    @contextmanager  # used by all three ways to ask
    def _reply(self, payload: dict, timeout: float) -> Iterator[httpx.Response]:  # an open reply
        """Send a request and hand over the reply; visitors read nothing about files, keys and a local model."""
        try:  # it may be refused
            with super()._reply(payload, timeout) as response:  # as usual
                yield response  # let the caller read
        except LLMUnavailableError as error:  # explained for the owner
            raise LLMUnavailableError(str(error), self._for_visitors(str(error))) if self._visitors else error  # or for a visitor

    @staticmethod  # needs no instance state
    def _for_visitors(detail: str) -> str:  # pure
        """Return what a visitor can do about a failure."""
        status, _, code = detail.removeprefix("Cloudflare answered ").partition(" ")  # as _refused writes it
        if code in USED_UP:  # nothing is charged
            return "The free questions of today are used up. Please come back after 5:30 in the morning, Indian time."  # when they are renewed
        if status == "429" or (status.isdigit() and int(status) >= 500) or status in ("ConnectError", "ConnectTimeout", "ReadTimeout", "RemoteProtocolError", "ReadError"):  # it will pass
            return "The language model is busy or cannot be reached at the moment. Please try again in a minute."  # wait
        return ASK_THE_OWNER  # account, token or model

    @staticmethod  # needs no instance state
    def _code(response: httpx.Response) -> str:  # short name of an error
        """Return Cloudflare's number for the error, or nothing."""
        try:  # usually JSON
            return str(response.json()["errors"][0]["code"])  # such as 4006
        except (ValueError, KeyError, IndexError, TypeError):  # something else, perhaps in the form of OpenAI
            return OpenAIChatModel._code(response)  # or nothing
