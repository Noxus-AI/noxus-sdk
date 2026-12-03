"""Run waits must confirm stored status even after a terminal event or EOF."""

import asyncio
import json
import time
from typing import Callable

import httpx
import pytest

from noxus_sdk.client import Client
from noxus_sdk.resources.runs import Run, RunFailureError

_FAILURE_META = {
    "error": "This workspace has used all 2 of its AI Operations",
    "error_code": "payment_required",
    "error_type": "PaymentRequiredError",
}


def _run(
    handler: Callable[[httpx.Request], httpx.Response], status: str = "running"
) -> Run:
    client = Client(
        api_key="test",
        load_nodes=False,
        load_me=False,
        transport=httpx.MockTransport(handler),
    )
    return Run(
        client=client,
        id="run",
        group_id="group",
        workflow_id="workflow",
        input={},
        status=status,
        progress=0,
        created_at="2026-10-16T00:00:00Z",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    ("stream", "status"),
    [
        ("terminal", "completed"),
        ("eof", "completed"),
        ("error", "completed"),
        ("terminal", "failed"),
        ("eof", "awaiting_human_feedback"),
    ],
)
async def test_wait_confirms_terminal_status(
    asynchronous: bool, stream: str, status: str
) -> None:
    reads = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal reads
        if request.url.path.endswith("/events"):
            if stream == "error":
                return httpx.Response(503)
            data = json.dumps({"data": {"workflow_status": status}})
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text=f"event: message\ndata: {data}\n\n"
                if stream == "terminal"
                else "",
            )
        if request.url.path == "/v1/runs/run":
            return httpx.Response(200, json={"meta": _FAILURE_META})
        reads += 1
        assert reads <= 2, "wait kept polling after the stored status became terminal"
        return httpx.Response(
            200,
            json={
                "status": "running" if reads == 1 else status,
                "output": None if reads == 1 else {"answer": "ready"},
            },
        )

    run = _run(handler)

    async def wait() -> Run | dict | None:
        if asynchronous:
            return await run.a_wait(interval=0, output_only=True)
        return run.wait(interval=0, output_only=True)

    if status == "failed":
        with pytest.raises(
            RunFailureError, match="used all 2 of its AI Operations"
        ) as e:
            await wait()
        assert (e.value.error_code, e.value.error_type) == (
            "payment_required",
            "PaymentRequiredError",
        )
    else:
        assert await wait() == {"answer": "ready"}
    assert run.status == status
    assert reads == 2


def test_a_failed_run_still_raises_when_its_reason_cannot_be_read() -> None:
    run = _run(lambda request: httpx.Response(403), status="failed")

    with pytest.raises(RunFailureError, match="^failed$") as e:
        run.wait(interval=0)
    assert e.value.error is None


@pytest.mark.asyncio
@pytest.mark.parametrize("asynchronous", [False, True])
async def test_wait_follows_a_resumed_run_past_its_replayed_pause(
    asynchronous: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stream replays a run's history, so a run that was paused and then
    resumed shows its old pause first: waiting goes on following the stream,
    never falling back to polling."""
    reads = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal reads
        if request.url.path.endswith("/events"):
            events = "".join(
                f"event: message\ndata: {json.dumps({'data': {'workflow_status': s}})}\n\n"
                for s in ("awaiting_human_feedback", "running", "completed")
            )
            return httpx.Response(
                200, headers={"content-type": "text/event-stream"}, text=events
            )
        reads += 1
        status = "running" if reads == 1 else "completed"
        return httpx.Response(
            200, json={"status": status, "output": {"answer": "ready"}}
        )

    real_sleep = asyncio.sleep

    def no_polling(seconds: float) -> None:
        raise AssertionError(f"wait fell back to polling every {seconds} s")

    async def no_async_polling(seconds: float) -> None:
        if seconds >= 1:
            no_polling(seconds)
        await real_sleep(seconds)

    monkeypatch.setattr(time, "sleep", no_polling)
    monkeypatch.setattr(asyncio, "sleep", no_async_polling)
    run = _run(handler)
    if asynchronous:
        assert await run.a_wait(interval=60, output_only=True) == {"answer": "ready"}
    else:
        assert run.wait(interval=60, output_only=True) == {"answer": "ready"}
    assert run.status == "completed"
