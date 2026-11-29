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


@dataclass(frozen=True)
class Settings:
    """Where to send and with which key. Both come from the environment, never from the code."""

    api_url: str
    api_key: str

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> "Settings":
        return cls(
            api_url=environment.get("RESEND_API_URL") or DEFAULT_API_URL,
            api_key=environment.get("RESEND_API_KEY") or DEFAULT_API_KEY,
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


def send_email(settings: Settings, to: str, subject: str, text: str,
               transport: httpx.BaseTransport | None = None) -> SentEmail:
    """POST /emails. Both guards run first, so a refused send makes no request at all."""
    check_address(settings.api_url)
    check_recipient(to)
    body = {"from": FROM_ADDRESS, "to": [to], "subject": subject, "text": text}
    with _client(settings, transport) as client:
        response = client.post("/emails", json=body)
    response.raise_for_status()
    return SentEmail(status_code=response.status_code, id=response.json()["id"])


def get_email(settings: Settings, email_id: str, transport: httpx.BaseTransport | None = None) -> str:
    """GET /emails/{id}, and give back the email's status."""
    check_address(settings.api_url)
    with _client(settings, transport) as client:
        response = client.get(f"/emails/{email_id}")
    response.raise_for_status()
    data = response.json()
    return str(data.get("last_event") or data.get("status") or "unknown")
