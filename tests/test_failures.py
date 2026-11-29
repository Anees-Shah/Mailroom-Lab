import httpx
import pytest

from mailroom.sender import SendFailed, Settings, get_email, send_email

PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")


def answering(status, body, requests):
    """A fake server that records every request and always gives the same answer."""
    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(status, json=body)
    return httpx.MockTransport(answer)


def test_a_422_shows_the_servers_message_and_is_never_retried():
    requests = []
    server = answering(422, {"statusCode": 422, "name": "validation_error",
                             "message": "Missing required field: subject"}, requests)
    with pytest.raises(SendFailed) as failed:
        send_email(PRACTICE, "delivered@resend.dev", "", "Hi", transport=server)
    assert "Missing required field: subject" in str(failed.value)
    assert len(requests) == 1


def test_a_404_says_the_id_is_unknown():
    requests = []
    server = answering(404, {"statusCode": 404, "name": "not_found", "message": "Email not found"}, requests)
    with pytest.raises(SendFailed) as failed:
        get_email(PRACTICE, "does-not-exist", transport=server)
    assert "does-not-exist" in str(failed.value)
    assert "unknown" in str(failed.value)


def test_no_connection_says_the_practice_server_is_not_running_and_how_to_start_it():
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)
    with pytest.raises(SendFailed) as failed:
        send_email(PRACTICE, "delivered@resend.dev", "Hello", "Hi", transport=httpx.MockTransport(refused))
    assert "not running" in str(failed.value)
    assert "npx emulate@0.12.3 start --service resend" in str(failed.value)
