import asyncio
import json

import httpx

from mailroom.plan import PlanEntry
from mailroom.sender import Settings, send_all_at_once

PRACTICE = Settings(api_url="http://localhost:4000", api_key="re_practice")
ENTRIES = [PlanEntry(to=f"reader{number:02}@example.com", subject="Hello", text="Hi") for number in range(24)]


def test_sending_at_once_keeps_the_plans_order():
    async def answer(request: httpx.Request) -> httpx.Response:
        to = json.loads(request.content)["to"][0]
        number = int(to[len("reader"):len("reader") + 2])
        await asyncio.sleep((24 - number) * 0.002)  # later entries answer first
        return httpx.Response(200, json={"id": f"id-for-{to}"})

    results = asyncio.run(send_all_at_once(PRACTICE, ENTRIES, at_once=5, latency=0,
                                           transport=httpx.MockTransport(answer)))
    assert [result.to for result in results] == [entry.to for entry in ENTRIES]
    assert [result.id for result in results] == [f"id-for-{entry.to}" for entry in ENTRIES]


def test_never_more_than_5_requests_run_at_once():
    running = 0
    most = 0

    async def answer(request: httpx.Request) -> httpx.Response:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        running -= 1
        return httpx.Response(200, json={"id": "an-id"})

    asyncio.run(send_all_at_once(PRACTICE, ENTRIES, at_once=5, latency=0, transport=httpx.MockTransport(answer)))
    assert most <= 5
