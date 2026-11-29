"""The guard: check a Claude Code hook's tool call with Mailroom's own recipient rule.

One copy of the rule: the studio's send-guard hook asks Mailroom instead of keeping its own.
"""

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from mailroom.sender import SendRefused, check_recipient

GUARDED_TOOLS = {"send-email", "send-batch-emails"}
ADDRESS_FIELDS = ("to", "cc", "bcc")


class HookCall(BaseModel):
    """What a Claude Code hook sends on standard input. Only the tool's name and input matter here."""

    model_config = ConfigDict(extra="ignore")

    tool_name: str
    tool_input: dict[str, Any] = {}


def short_name(tool_name: str) -> str:
    """send-email, whether it arrives as send-email or as an MCP tool like mcp__resend__send-email."""
    return tool_name.rsplit("__", 1)[-1]


def _addresses(value: object) -> list[str]:
    """An address field can be one address, or a list of them."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def _emails(call: HookCall) -> list[dict[str, Any]]:
    """send-email carries one email; send-batch-emails carries a list of them under `emails`."""
    if short_name(call.tool_name) == "send-batch-emails":
        emails = call.tool_input.get("emails", [])
        return [email for email in emails if isinstance(email, dict)] if isinstance(emails, list) else []
    return [call.tool_input]


def guard_reasons(call: HookCall) -> list[str]:
    """Why this tool call must not run. Empty when it may: every address passes, or it is another tool."""
    if short_name(call.tool_name) not in GUARDED_TOOLS:
        return []
    reasons: list[str] = []
    for email in _emails(call):
        for field in ADDRESS_FIELDS:
            for address in _addresses(email.get(field)):
                try:
                    check_recipient(address)
                except SendRefused as refused:
                    reasons.append(f"{field}: {refused}")
    return reasons


def read_hook_call(text: str) -> HookCall:
    """The hook's JSON, through the model: it is outside data. A broken call raises ValueError."""
    try:
        return HookCall.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as error:
        raise ValueError(f"Mailroom guard could not read the hook's tool call: {type(error).__name__}.") from None
