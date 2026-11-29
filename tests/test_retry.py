import httpx
import pytest

from mailroom.sender import SendFailed, Settings, idempotency_key, send_email

PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")
ISSUE = "issues/issue-01.md"


def server(*answers: int | type[httpx.TransportError]) -> tuple[httpx.MockTransport, list[httpx.Request]]:
    """A fake server that gives the answers in turn: a status code, or an httpx error to raise."""
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        given = answers[min(len(requests), len(answers)) - 1]
        if isinstance(given, int):
            return httpx.Response(given, json={"id": "email-123", "message": f"answered {given}"})
        raise given("no luck", request=request)

    return httpx.MockTransport(answer), requests


def send(transport, waits):
    return send_email(PRACTICE, "delivered@resend.dev", "Hello", "Hi", transport=transport,
                      key=idempotency_key(ISSUE, "delivered@resend.dev"), sleep=waits.append)


@pytest.mark.parametrize("first_failure", [httpx.ConnectError, httpx.ReadTimeout, 429, 500, 503])
def test_no_connection_a_timeout_a_429_and_a_5xx_are_retried(first_failure):
    transport, requests = server(first_failure, 200)
    assert send(transport, []).id == "email-123"
    assert len(requests) == 2


@pytest.mark.parametrize("status", [400, 401, 404, 409, 422])
def test_a_4xx_is_never_retried(status):
    transport, requests = server(status, 200)
    with pytest.raises(SendFailed):
        send(transport, [])
    assert len(requests) == 1


def test_at_most_3_tries_then_it_gives_up():
    transport, requests = server(503)
    with pytest.raises(SendFailed):
        send(transport, [])
    assert len(requests) == 3


def test_the_waits_between_tries_grow():
    transport, requests = server(503)
    waits = []
    with pytest.raises(SendFailed):
        send(transport, waits)
    assert len(waits) == 2
    assert waits[1] > waits[0] > 0


def test_every_send_has_an_idempotency_key_made_from_the_issue_and_the_recipient():
    transport, requests = server(503, 200)
    send(transport, [])
    keys = {request.headers["Idempotency-Key"] for request in requests}
    assert keys == {idempotency_key(ISSUE, "delivered@resend.dev")}  # the same key on every try
    assert idempotency_key(ISSUE, "a@example.com") != idempotency_key(ISSUE, "b@example.com")
    assert idempotency_key(ISSUE, "a@example.com") != idempotency_key("issues/issue-02.md", "a@example.com")
