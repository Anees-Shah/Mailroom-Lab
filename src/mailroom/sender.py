"""Sending: talk to the practice mail server's REST API.

Guards run before any request is made. Only what can succeed later is retried: no connection,
a timeout, a 429 or a 5xx, at most 3 tries with growing waits, and never a 4xx. Every POST carries
an idempotency key, so a retry can never send the same email twice.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from mailroom.plan import PlanEntry, idempotency_key

__all__ = ["SendFailed", "SendRefused", "SendResult", "SentEmail", "Settings", "get_email", "idempotency_key",
           "send_all_at_once", "send_all_one_by_one", "send_email"]

DEFAULT_API_URL = "http://localhost:4000"
DEFAULT_API_KEY = "re_practice"
FROM_ADDRESS = "onboarding@resend.dev"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
PRACTICE_RECIPIENT_DOMAINS = ("@example.com", "@resend.dev")
TIMEOUT_SECONDS = 10.0
START_SERVER = "npx emulate@0.12.3 start --service resend"
MAX_TRIES = 3
FIRST_WAIT_SECONDS = 0.5  # then 1.0: each wait is twice the one before


class SendRefused(Exception):
    """A guard said no, before any request was made."""


class SendFailed(Exception):
    """A request was tried and did not work. Its message never contains the key."""


@dataclass(frozen=True)
class Settings:
    """Where to send and with which key. Both come from the environment, never from the code."""

    api_url: str
    api_key: str

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> "Settings":
        return cls(
            api_url=(environment.get("RESEND_API_URL") or "").strip() or DEFAULT_API_URL,
            api_key=(environment.get("RESEND_API_KEY") or "").strip() or DEFAULT_API_KEY,
        )


@dataclass(frozen=True)
class SentEmail:
    status_code: int
    id: str


@dataclass(frozen=True)
class SendResult:
    """What happened to one entry of the plan: its id if it was sent, or why it was not."""

    to: str
    id: str | None
    error: str | None


# ---- Guards -------------------------------------------------------------------------------------

def check_address(api_url: str) -> None:
    """Guard 1: sending works only against a server on this computer."""
    host = urlparse(api_url).hostname
    if host not in LOCAL_HOSTS:
        raise SendRefused(f"Refusing to send to {api_url}: sending works only against localhost.")


def check_recipient(to: str) -> None:
    """Guard 2: practice mail goes only to @example.com or @resend.dev."""
    if not to.lower().endswith(PRACTICE_RECIPIENT_DOMAINS):
        raise SendRefused(f"Refusing to send to {to}: practice mail goes only to "
                          f"{' or '.join(PRACTICE_RECIPIENT_DOMAINS)}.")


def check_plan(settings: Settings, entries: list[PlanEntry]) -> None:
    """Both guards for a whole plan, before the first request: one bad recipient stops the send."""
    check_address(settings.api_url)
    for entry in entries:
        check_recipient(entry.to)


# ---- What a failure means, and whether to try again ---------------------------------------------

def _headers(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.api_key}"}


def _body(to: str, subject: str, text: str) -> dict[str, object]:
    return {"from": FROM_ADDRESS, "to": [to], "subject": subject, "text": text}


def _key_header(key: str | None) -> dict[str, str]:
    return {"Idempotency-Key": key} if key else {}


def can_succeed_later(error: httpx.HTTPError) -> bool:
    """No connection, a timeout, a 429 or a 5xx might work on another try. A 4xx never will."""
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        return status == 429 or status >= 500
    return isinstance(error, (httpx.ConnectError, httpx.TimeoutException))


def _wait_before_try(number: int) -> float:
    """The wait before try `number` (2, 3, ...): 0.5 s, then 1.0 s."""
    return FIRST_WAIT_SECONDS * 2 ** (number - 2)


def _server_message(response: httpx.Response) -> str:
    """The `message` field of the server's error body: {"statusCode", "name", "message"}."""
    try:
        return str(response.json()["message"])
    except (ValueError, KeyError, TypeError):
        return response.text.strip()[:200] or "no message"


def _failure(settings: Settings, method: str, path: str, error: httpx.HTTPError,
             not_found: str = "", tries: int = 1) -> SendFailed:
    """Each kind of failure gets its own plain message, and no message ever contains the key."""
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        server_says = _server_message(error.response)
        if status == 404 and not_found:
            message = not_found
        elif status == 422:
            message = f"The server refused the email (422): {server_says}"
        elif status == 409:
            message = f"The server refused the email (409): {server_says}"
        elif status == 401:
            message = f"The server refused the key (401): {server_says}"
        else:
            message = f"{settings.api_url} answered {status} to {method} {path}: {server_says}"
    elif isinstance(error, httpx.ConnectError):
        message = (f"The practice server is not running at {settings.api_url}. "
                   f"Start it in a second terminal with: {START_SERVER}")
    elif isinstance(error, httpx.TimeoutException):
        message = f"{settings.api_url} did not answer within {TIMEOUT_SECONDS:g} seconds."
    else:
        # httpx's own text can include the request's headers, so only its kind is shown.
        message = f"{method} {settings.api_url}{path} failed: {type(error).__name__}."
    if tries > 1:
        message += f" (gave up after {tries} tries)"
    return SendFailed(message.replace(settings.api_key, "***"))


def _with_retry(settings: Settings, method: str, path: str, attempt: Callable[[], httpx.Response],
                sleep: Callable[[float], None], not_found: str = "") -> httpx.Response:
    """Run `attempt` up to MAX_TRIES times, but only again after a failure that can succeed later."""
    for number in range(1, MAX_TRIES + 1):
        if number > 1:
            sleep(_wait_before_try(number))
        try:
            response = attempt()
            response.raise_for_status()
            return response
        except httpx.HTTPError as error:
            if number == MAX_TRIES or not can_succeed_later(error):
                raise _failure(settings, method, path, error, not_found, number) from None
    raise AssertionError("unreachable")


async def _with_retry_async(settings: Settings, method: str, path: str,
                            attempt: Callable[[], Awaitable[httpx.Response]],
                            sleep: Callable[[float], Awaitable[None]]) -> httpx.Response:
    """The same retry rules as _with_retry, for asyncio."""
    for number in range(1, MAX_TRIES + 1):
        if number > 1:
            await sleep(_wait_before_try(number))
        try:
            response = await attempt()
            response.raise_for_status()
            return response
        except httpx.HTTPError as error:
            if number == MAX_TRIES or not can_succeed_later(error):
                raise _failure(settings, method, path, error, tries=number) from None
    raise AssertionError("unreachable")


def _client(settings: Settings, transport: httpx.BaseTransport | None) -> httpx.Client:
    return httpx.Client(base_url=settings.api_url, headers=_headers(settings),
                        timeout=TIMEOUT_SECONDS, transport=transport)


# ---- One email ----------------------------------------------------------------------------------

def send_email(settings: Settings, to: str, subject: str, text: str,
               transport: httpx.BaseTransport | None = None, key: str | None = None,
               sleep: Callable[[float], None] = time.sleep) -> SentEmail:
    """POST /emails. Both guards run first, so a refused send makes no request at all."""
    check_address(settings.api_url)
    check_recipient(to)
    with _client(settings, transport) as client:
        response = _with_retry(settings, "POST", "/emails",
                               lambda: client.post("/emails", json=_body(to, subject, text),
                                                   headers=_key_header(key)),
                               sleep)
    return SentEmail(status_code=response.status_code, id=response.json()["id"])


def get_email(settings: Settings, email_id: str, transport: httpx.BaseTransport | None = None,
              sleep: Callable[[float], None] = time.sleep) -> str:
    """GET /emails/{id}, and give back the email's status."""
    check_address(settings.api_url)
    path = f"/emails/{email_id}"
    with _client(settings, transport) as client:
        response = _with_retry(settings, "GET", path, lambda: client.get(path), sleep,
                               not_found=f"The id {email_id} is unknown: the server has no email with it (404).")
    data = response.json()
    return str(data.get("status") or data.get("last_event") or "unknown")


# ---- The whole plan -----------------------------------------------------------------------------

def send_all_one_by_one(settings: Settings, entries: list[PlanEntry], latency: float,
                        transport: httpx.BaseTransport | None = None,
                        sleep: Callable[[float], None] = time.sleep) -> list[SendResult]:
    """Send every entry, one after another, waiting `latency` seconds before each request.
    One client for the whole run, so the connection is opened once and reused."""
    check_plan(settings, entries)
    results: list[SendResult] = []
    with _client(settings, transport) as client:
        for entry in entries:
            sleep(latency)
            body = _body(entry.to, entry.subject, entry.text)
            headers = _key_header(entry.idempotency_key)
            try:
                response = _with_retry(settings, "POST", "/emails",
                                       lambda: client.post("/emails", json=body, headers=headers), sleep)
                results.append(SendResult(entry.to, response.json()["id"], None))
            except SendFailed as failed:
                results.append(SendResult(entry.to, None, str(failed)))
    return results


async def send_all_at_once(settings: Settings, entries: list[PlanEntry], at_once: int, latency: float,
                           transport: httpx.AsyncBaseTransport | None = None,
                           sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> list[SendResult]:
    """Send every entry with asyncio, at most `at_once` at a time. Results come back in the plan's order."""
    check_plan(settings, entries)
    limit = asyncio.Semaphore(at_once)

    async def send_one(client: httpx.AsyncClient, entry: PlanEntry) -> SendResult:
        async with limit:  # wait here until fewer than `at_once` are running
            await sleep(latency)
            body = _body(entry.to, entry.subject, entry.text)
            headers = _key_header(entry.idempotency_key)
            try:
                response = await _with_retry_async(
                    settings, "POST", "/emails",
                    lambda: client.post("/emails", json=body, headers=headers), sleep)
                return SendResult(entry.to, response.json()["id"], None)
            except SendFailed as failed:
                return SendResult(entry.to, None, str(failed))

    async with httpx.AsyncClient(base_url=settings.api_url, headers=_headers(settings),
                                 timeout=TIMEOUT_SECONDS, transport=transport) as client:
        # gather gives the results in the order the tasks were given, whichever finishes first.
        return list(await asyncio.gather(*(send_one(client, entry) for entry in entries)))
