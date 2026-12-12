"""Offline pagination, write and status regressions for both public clients."""

from __future__ import annotations

import httpx
import pytest

from heir import AsyncHeir, AsyncPage, Heir, HeirAPIError, HeirInputError, Page, RequestOptions

from .fake_api import FakeAPI, respond

NOW = "2026-12-07T00:00:00Z"
CACHE = {"cache-control": "public, max-age=300"}
KEY = "fixture-change-01"


def pages() -> FakeAPI:
    def weeks(page: int) -> dict[str, object]:
        week = {
            "week": "2026-12-07" if not page else "2026-11-30",
            "regions": ["NA"],
            "fixtures": 1,
            "played": 0,
            "cancelled": 0,
            "firstAt": None,
            "lastAt": None,
        }
        return {
            "weeks": [week],
            "page": page,
            "pageSize": 1,
            "hasMore": not page,
            "nextToken": "t1" if not page else None,
        }

    def standings(page: int) -> dict[str, object]:
        row = {
            "rosterId": "a",
            "name": "A" if not page else "B",
            "position": page + 1,
            "wins": 0,
            "losses": 0,
            "roundsWon": 0,
            "roundsLost": 0,
            "teamMmr": 1500,
            "provisional": False,
        }
        return {
            "season": 1,
            "standings": [row],
            "snapshotAt": NOW,
            "snapshotExpiresAt": NOW,
            "page": page,
            "pageSize": 1,
            "hasMore": not page,
            "nextToken": None,
        }

    return FakeAPI(
        respond(200, weeks(0)), respond(200, weeks(1)), respond(200, standings(0)), respond(200, standings(1))
    )


def check_continuations(api: FakeAPI) -> None:
    assert api.calls == 4
    assert api.requests[1].headers["x-source"] == "initial"
    assert dict(api.requests[1].url.params) == {"from": NOW, "to": NOW, "pageSize": "1", "nextToken": "t1"}
    assert dict(api.requests[3].url.params) == {"season": "1", "page": "1", "pageSize": "1"}


def test_pagination() -> None:
    api = pages()
    with httpx.Client(transport=api.transport()) as http, Heir(http_client=http) as client:
        league = client.league("nacl")
        headers = {"X-Source": "initial"}
        first = league.schedules(from_=NOW, to=NOW, page=0, page_size=1, options=RequestOptions(headers=headers))
        headers["X-Source"] = "changed"
        assert isinstance(first, Page)
        assert [week.week for week in first] == ["2026-12-07", "2026-11-30"]
        table = league.standings(season=1, page_size=1)
        assert table.has_more and table.next_token is None
        assert [row.name for row in table] == ["A", "B"]
    check_continuations(api)


@pytest.mark.anyio
async def test_async_pagination() -> None:
    api = pages()
    async with httpx.AsyncClient(transport=api.transport()) as http, AsyncHeir(http_client=http) as client:
        league = client.league("nacl")
        headers = {"X-Source": "initial"}
        first = await league.schedules(from_=NOW, to=NOW, page=0, page_size=1, options=RequestOptions(headers=headers))
        headers["X-Source"] = "changed"
        assert isinstance(first, AsyncPage)
        assert [week.week async for week in first] == ["2026-12-07", "2026-11-30"]
        table = await league.standings(season=1, page_size=1)
        assert table.has_more and table.next_token is None
        assert [row.name async for row in table] == ["A", "B"]
    check_continuations(api)


def changes() -> FakeAPI:
    queued = {"id": "job", "status": "queued", "result": None, "error": None, "statusUrl": "/changes/job"}
    seasons = respond(200, {"seasons": []}, CACHE)
    return FakeAPI(
        seasons,
        respond(503, {"error": "busy", "message": "Wait"}, {"retry-after": "0"}),
        respond(200, {"fixtureId": "f"}, CACHE),
        seasons,
        respond(202, queued, CACHE),
        respond(200, {**queued, "status": "completed", "statusUrl": None}, CACHE),
        seasons,
        respond(400, {**queued, "status": "failed", "error": "Already played.", "statusUrl": None}),
        respond(200, [{"name": "A"}], CACHE),
        respond(200, [], CACHE),
    )


def verify_changes(api: FakeAPI, error: HeirAPIError) -> None:
    assert [r.method for r in api.requests] == [
        "GET",
        "PATCH",
        "PATCH",
        "GET",
        "GET",
        "GET",
        "GET",
        "GET",
        "GET",
        "GET",
    ]
    assert [r.headers["idempotency-key"] for r in api.requests[1:3]] == [KEY, KEY]
    assert api.body(1) == api.body(2) == {"streamUrl": None}
    assert error.status_code == 400 and error.code == "failed" and error.message == "Already played."
    assert error.body["status"] == "failed"


def test_changes() -> None:
    api = changes()
    with httpx.Client(transport=api.transport()) as http, Heir(http_client=http, api_key="fixture") as client:
        league = client.league("nacl")
        league.seasons()
        with pytest.raises(HeirInputError):
            league.cancel_fixture("f", idempotency_key="short")
        league.update_fixture("f", {"stream_url": None}, idempotency_key=KEY)
        league.seasons()
        assert league.change("job").status == "queued"
        assert league.change("job").status == "completed"
        league.seasons()
        with pytest.raises(HeirAPIError) as caught:
            league.change("job")
        assert league.export_data("teams") == [{"name": "A"}]
        assert league.export_data("teams") == []
    verify_changes(api, caught.value)


@pytest.mark.anyio
async def test_async_changes() -> None:
    api = changes()
    async with (
        httpx.AsyncClient(transport=api.transport()) as http,
        AsyncHeir(http_client=http, api_key="fixture") as client,
    ):
        league = client.league("nacl")
        await league.seasons()
        with pytest.raises(HeirInputError):
            await league.cancel_fixture("f", idempotency_key="short")
        await league.update_fixture("f", {"stream_url": None}, idempotency_key=KEY)
        await league.seasons()
        assert (await league.change("job")).status == "queued"
        assert (await league.change("job")).status == "completed"
        await league.seasons()
        with pytest.raises(HeirAPIError) as caught:
            await league.change("job")
        assert await league.export_data("teams") == [{"name": "A"}]
        assert await league.export_data("teams") == []
    verify_changes(api, caught.value)
