"""The same one-email send, written with the official `resend` SDK, to compare with sender.py (httpx)."""

import resend

from mailroom.sender import FROM_ADDRESS, SendFailed, Settings, check_address, check_recipient


def send_email_with_sdk(settings: Settings, to: str, subject: str, text: str) -> str:
    """POST /emails through the SDK. Gives back the email's id: the SDK does not show the status code."""
    check_address(settings.api_url)
    check_recipient(to)
    # The SDK reads RESEND_API_URL and RESEND_API_KEY itself when imported, and defaults to the
    # real service. Always set both from our own Settings, after our guards have run.
    resend.api_url = settings.api_url
    resend.api_key = settings.api_key
    params: resend.Emails.SendParams = {"from": FROM_ADDRESS, "to": [to], "subject": subject, "text": text}
    try:
        response = resend.Emails.send(params)
    except resend.exceptions.ResendError as error:
        raise SendFailed(f"The SDK failed ({error.code}): {error.message}".replace(settings.api_key, "***")) from None
    return response["id"]
