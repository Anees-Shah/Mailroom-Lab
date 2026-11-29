import json

import httpx
import pytest

from mailroom.sender import SendFailed, SendRefused, Settings, get_email, send_email


def fake_server(requests):
    """A stand-in for the practice server: it records every request and answers like Resend."""
    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST" and request.url.path == "/emails":
            return httpx.Response(200, json={"id": "email-123"})
        if request.method == "GET" and request.url.path == "/emails/email-123":
            return httpx.Response(200, json={"id": "email-123", "last_event": "delivered"})
        return httpx.Response(404, json={"message": "not found"})
    return httpx.MockTransport(answer)


PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")


def test_send_posts_to_emails_with_from_to_subject_text_and_the_key_as_a_bearer_header():
    requests = []
    sent = send_email(PRACTICE, "delivered@resend.dev", "Hello", "Hi there", transport=fake_server(requests))
    assert sent.status_code == 200
    assert sent.id == "email-123"
    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == "http://localhost:4000/emails"
    assert request.headers["Authorization"] == "Bearer re_practice"
    assert json.loads(request.content) == {"from": "onboarding@resend.dev", "to": ["delivered@resend.dev"],
                                           "subject": "Hello", "text": "Hi there"}


def test_the_address_and_the_key_come_from_the_environment():
    settings = Settings.from_environment({"RESEND_API_URL": "http://localhost:4123", "RESEND_API_KEY": "re_test"})
    assert settings == Settings(api_url="http://localhost:4123", api_key="re_test")


def test_without_the_environment_the_address_and_key_default_to_the_practice_server():
    assert Settings.from_environment({}) == Settings(api_url="http://localhost:4000", api_key="re_practice")


def test_sending_is_refused_unless_the_address_is_localhost():
    requests = []
    real = Settings(api_url="https://api.resend.com", api_key="re_practice")
    with pytest.raises(SendRefused):
        send_email(real, "delivered@resend.dev", "Hello", "Hi", transport=fake_server(requests))
    assert requests == []


def test_a_recipient_not_at_example_com_or_resend_dev_is_refused_before_any_request():
    requests = []
    with pytest.raises(SendRefused):
        send_email(PRACTICE, "sara.ali@gmail.com", "Hello", "Hi", transport=fake_server(requests))
    assert requests == []


def test_getting_the_email_back_gives_its_status():
    requests = []
    assert get_email(PRACTICE, "email-123", transport=fake_server(requests)) == "delivered"


def test_spaces_around_the_key_in_the_environment_are_trimmed():
    settings = Settings.from_environment({"RESEND_API_KEY": "  re_test  "})
    assert settings.api_key == "re_test"


def test_a_failed_request_never_shows_the_key():
    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot send {request.headers['Authorization']}", request=request)
    secret = Settings(api_url="http://localhost:4000", api_key="re_secret_value")
    with pytest.raises(SendFailed) as failed:
        send_email(secret, "delivered@resend.dev", "Hello", "Hi", transport=httpx.MockTransport(broken))
    assert "re_secret_value" not in str(failed.value)
