"""Sending: talk to the practice mail server's REST API. Guards run before any request is made."""

from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

DEFAULT_API_URL = "http://localhost:4000"
DEFAULT_API_KEY = "re_practice"
FROM_ADDRESS = "onboarding@resend.dev"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
PRACTICE_RECIPIENT_DOMAINS = ("@example.com", "@resend.dev")
TIMEOUT_SECONDS = 10.0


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


def _client(settings: Settings, transport: httpx.BaseTransport | None) -> httpx.Client:
    return httpx.Client(
        base_url=settings.api_url,
        headers={"Authorization": f"Bearer {settings.api_key}"},
        timeout=TIMEOUT_SECONDS,
        transport=transport,
    )


START_SERVER = "npx emulate@0.12.3 start --service resend"


def _server_message(response: httpx.Response) -> str:
    """The `message` field of the server's error body: {"statusCode", "name", "message"}."""
    try:
        return str(response.json()["message"])
    except (ValueError, KeyError, TypeError):
        return response.text.strip()[:200] or "no message"


def _request(settings: Settings, method: str, path: str, transport: httpx.BaseTransport | None,
             body: dict[str, object] | None = None, not_found: str = "") -> httpx.Response:
    """Make one request, once: nothing here is retried. Each failure gets its own plain message,
    and no message ever contains the key."""
    try:
        with _client(settings, transport) as client:
            response = client.request(method, path, json=body)
        response.raise_for_status()
        return response
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        server_says = _server_message(error.response)
        if status == 404 and not_found:
            message = not_found
        elif status == 422:
            message = f"The server refused the email (422): {server_says}"
        elif status == 401:
            message = f"The server refused the key (401): {server_says}"
        else:
            message = f"{settings.api_url} answered {status} to {method} {path}: {server_says}"
    except httpx.ConnectError:
        message = (f"The practice server is not running at {settings.api_url}. "
                   f"Start it in a second terminal with: {START_SERVER}")
    except httpx.TimeoutException:
        message = f"{settings.api_url} did not answer within {TIMEOUT_SECONDS:g} seconds."
    except httpx.HTTPError as error:
        # httpx's own text can include the request's headers, so only its kind is shown.
        message = f"{method} {settings.api_url}{path} failed: {type(error).__name__}."
    raise SendFailed(message.replace(settings.api_key, "***")) from None


def send_email(settings: Settings, to: str, subject: str, text: str,
               transport: httpx.BaseTransport | None = None) -> SentEmail:
    """POST /emails. Both guards run first, so a refused send makes no request at all."""
    check_address(settings.api_url)
    check_recipient(to)
    body: dict[str, object] = {"from": FROM_ADDRESS, "to": [to], "subject": subject, "text": text}
    response = _request(settings, "POST", "/emails", transport, body)
    return SentEmail(status_code=response.status_code, id=response.json()["id"])


def get_email(settings: Settings, email_id: str, transport: httpx.BaseTransport | None = None) -> str:
    """GET /emails/{id}, and give back the email's status."""
    check_address(settings.api_url)
    data = _request(settings, "GET", f"/emails/{email_id}", transport,
                    not_found=f"The id {email_id} is unknown: the server has no email with it (404).").json()
    return str(data.get("status") or data.get("last_event") or "unknown")
