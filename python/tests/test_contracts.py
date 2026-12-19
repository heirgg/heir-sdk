"""All public SDK operations against the shared wire fixtures, without network access."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from heir import (
    AsyncHeir,
    AsyncPage,
    FixtureResultRequest,
    Heir,
    HeirAPIError,
    LeaderboardRatingCohort,
    LeaderboardResponse,
    Page,
    RosterGamemodeTeamMmr,
)
from heir.models import StatSchemaCatalog

from .fake_api import FakeAPI, respond


@pytest.mark.parametrize("limit", [None, 0, 1, 5, 25])
def test_live_match_allowance(limit: int | None) -> None:
    catalog = StatSchemaCatalog.model_validate(
        {"game": "example", "liveSessions": limit, "requestsPerMinute": 120, "schemas": []}
    )
    assert catalog.live_sessions == limit
    assert catalog.model_dump(by_alias=True)["liveSessions"] == limit


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = json.loads((ROOT / "tests/contracts.json").read_text())
CASES = CONTRACTS["cases"]
ID = "9f6d2a70-0000-4000-8000-000000000000"
PLAYER = "A1B2C3D4E5F67890"


def invoke(client: Any, case: dict[str, Any]) -> Any:
    league = client.league("nacl")
    body = case.get("requestBody")
    calls = {
        "createLeagueFixture": lambda: league.create_fixture(body),
        "listLeagueSchedules": lambda: league.schedules(),
        "listLeagueResults": lambda: league.results(),
        "listLeagueSeasons": lambda: league.seasons(),
        "listLeagueMembers": lambda: league.members(),
        "getLeagueLive": lambda: league.live(),
        "getLeagueHonours": lambda: league.honours(),
        "getLeaguePlayerRatingHistory": lambda: league.player_rating_history("mordhau", PLAYER),
        "listLeagueTournaments": lambda: league.tournaments(),
        "getLeagueTournament": lambda: league.tournament(ID),
        "listLeagueTournamentParticipants": lambda: league.tournament_participants(ID),
        "addLeagueTournamentParticipant": lambda: league.add_tournament_participant(ID, body),
        "listLeagueTournamentMatches": lambda: league.tournament_matches(ID),
        "getLeagueTournamentStandings": lambda: league.tournament_standings(ID),
        "getLeagueTournamentPlacements": lambda: league.tournament_placements(ID),
        "updateLeagueFixture": lambda: league.update_fixture(ID, body),
        "cancelLeagueFixture": lambda: league.cancel_fixture(ID),
        "exportLeagueData": lambda: league.export_data("teams"),
        "reportLeagueFixtureResult": lambda: league.report_fixture_result(ID, body),
        "getLeagueChange": lambda: league.change("api-" + "a" * 40),
        "getLeaguePlayer": lambda: league.player("mordhau", PLAYER),
        "lookupLeaguePlayers": lambda: league.lookup_players("mordhau", [PLAYER]),
        "getLeaguePlayerStats": lambda: league.player_stats("mordhau", PLAYER),
        "getLeaguePlayerMatches": lambda: league.player_matches("mordhau", PLAYER),
        "listLeagueRosters": league.rosters,
        "getLeagueRoster": lambda: league.roster(ID),
        "getLeagueLeaderboard": league.leaderboard,
        "getLeagueStandings": league.standings,
        "listLeagueFixtures": league.fixtures,
        "getLeagueFixture": lambda: league.fixture(ID),
        "getLeagueMatch": lambda: league.match(ID),
        "getLeagueConfig": league.config,
        "checkLeagueEligibility": lambda: league.check_eligibility(
            "mordhau", [PLAYER], fixture_id=ID, roster_id=ID, gamemode="SKM"
        ),
        "getPlayerInventory": lambda: league.inventory("mordhau", PLAYER),
        "getPlayersInventory": lambda: league.inventories("mordhau", [PLAYER]),
        "getLeagueItems": league.items,
        "submitCompleteMatch": lambda: client.stats.submit_match(body),
        "listGamemodes": client.stats.gamemodes,
        "listStatSchemas": client.stats.schemas,
        "beginMatch": lambda: client.stats.begin_match(body),
        "appendUnits": lambda: client.stats.append_units(ID, body),
        "heartbeatMatch": lambda: client.stats.heartbeat(ID),
        "finalizeMatch": lambda: client.stats.finalize(ID),
        "uploadMatch": lambda: client.stats.upload(body),
    }
    return calls[case["operationId"]]()


def handler(case: dict[str, Any]) -> Any:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.method == case["method"]
        assert str(request.url) == "https://api.heir.gg" + case["path"]
        assert request.headers["authorization"] == "Bearer test-key"
        assert (json.loads(request.content) if request.content else None) == case.get("requestBody")
        if case["operationId"] in {"beginMatch", "appendUnits", "heartbeatMatch", "finalizeMatch", "uploadMatch"}:
            assert request.headers["idempotency-key"]
        if case["operationId"] in {
            "createLeagueFixture",
            "updateLeagueFixture",
            "cancelLeagueFixture",
            "reportLeagueFixtureResult",
            "addLeagueTournamentParticipant",
        }:
            assert request.headers["idempotency-key"]
        return httpx.Response(
            202 if case["operationId"] in {"reportLeagueFixtureResult", "addLeagueTournamentParticipant"} else 200,
            json=case["responseBody"],
        )

    return respond


def assert_body(result: Any, case: dict[str, Any]) -> None:
    body = result.body if isinstance(result, (Page, AsyncPage)) else result
    if case["operationId"] == "exportLeagueData":
        assert body == case["responseBody"]
        return
    assert body.model_dump(mode="json", by_alias=True, exclude_unset=True) == case["responseBody"]


def test_contract_fixtures_cover_the_openapi_operations() -> None:
    operations = {
        operation["operationId"]
        for name in ["public-openapi.json", "stat-submission-openapi.json"]
        for path in json.loads((ROOT / "spec" / name).read_text())["paths"].values()
        for method, operation in path.items()
        if method in {"get", "post", "patch", "delete"}
    }
    assert len(CASES) == len(operations) == 44
    assert {case["operationId"] for case in CASES} == operations


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["operationId"])
def test_sync_operation(case: dict[str, Any]) -> None:
    with (
        httpx.Client(transport=httpx.MockTransport(handler(case))) as http,
        Heir(api_key="test-key", http_client=http) as client,
    ):
        assert_body(invoke(client, case), case)


@pytest.mark.anyio
@pytest.mark.parametrize("case", CASES, ids=lambda case: case["operationId"])
async def test_async_operation(case: dict[str, Any]) -> None:
    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(handler(case))) as http,
        AsyncHeir(api_key="test-key", http_client=http) as client,
    ):
        assert_body(await invoke(client, case), case)


def test_league_reads_keep_cohort_recognition_and_canonical_identifiers() -> None:
    def answer(operation: str) -> Any:
        case = next(case for case in CASES if case["operationId"] == operation)
        with (
            httpx.Client(transport=httpx.MockTransport(handler(case))) as http,
            Heir(api_key="test-key", http_client=http) as client,
        ):
            return invoke(client, case)

    leaderboard = answer("getLeagueLeaderboard").body
    assert isinstance(leaderboard.cohort, LeaderboardRatingCohort)
    assert leaderboard.cohort.population == 42
    assert leaderboard.cohort.minimum_population == 10
    assert leaderboard.cohort.recent_game_window == 30
    assert leaderboard.cohort.below_minimum is False
    assert answer("getLeagueConfig").recognition == "verified"
    assert answer("lookupLeaguePlayers").players[0].canonical_identifier == PLAYER
    assert answer("checkLeagueEligibility").players[0].canonical_identifier == PLAYER


def test_leaderboard_cohort_is_optional() -> None:
    case = next(case for case in CASES if case["operationId"] == "getLeagueLeaderboard")
    body = {key: value for key, value in case["responseBody"].items() if key != "cohort"}
    model = LeaderboardResponse.model_validate(body)
    assert model.cohort is None
    assert model.model_dump(mode="json", by_alias=True, exclude_unset=True) == body


def test_league_reads_keep_team_rating_rules_and_gamemode_team_mmrs() -> None:
    def answer(operation: str) -> Any:
        case = next(case for case in CASES if case["operationId"] == operation)
        with (
            httpx.Client(transport=httpx.MockTransport(handler(case))) as http,
            Heir(api_key="test-key", http_client=http) as client,
        ):
            return invoke(client, case)

    config = answer("getLeagueConfig")
    assert config.team_mmr_source == "roster"
    assert config.team_mmr_by_gamemode is True
    assert config.standings_order == "mmr"
    assert config.mmr_placement_matches == 0
    assert config.mmr_starting_mmr == 1500
    roster = answer("getLeagueRoster").roster
    assert roster.team_mmr == 1600
    assert roster.gamemode_team_mmrs == [RosterGamemodeTeamMmr(gamemode="example", team_mmr=1550, provisional=False)]
    assert answer("listLeagueRosters").body.rosters[0].gamemode_team_mmrs is None
    assert answer("listLeagueFixtures").body.fixtures[0].assignment is None
    table = answer("getLeagueStandings").body
    assert table.studio_season_id == "96ad3a20-7678-40dd-b694-cfea38015535"
    assert table.ranking_criteria == ["Points", "Game difference"]
    second = table.standings[0]
    assert second.standings_points == "0"
    assert (second.position, second.region, second.region_position, second.shared) == (2, "NA", 1, False)
    assert (second.game_difference, second.point_difference) == (-2, -12)
    assert second.rank_explanation == "Tempest leads Revival by 5 points."
    assert second.qualification == "Outside the cut"
    swiss = answer("getLeagueTournamentStandings").groups[0]
    assert swiss.cut_order == "custom"
    row = swiss.standings[0]
    assert (row.points, row.exact_points, row.exact_buchholz, row.exact_sonneborn_berger) == (
        6,
        "40.125",
        "10.000001",
        "9.0000005",
    )


def mixed_report() -> tuple[FakeAPI, FixtureResultRequest, dict[str, Any]]:
    scoring = CONTRACTS["scoring"]
    report = next(case for case in CASES if case["operationId"] == "reportLeagueFixtureResult")
    match = next(case for case in CASES if case["operationId"] == "getLeagueMatch")["responseBody"]["match"]
    api = FakeAPI(
        respond(403, scoring["forbidden"]),
        respond(400, scoring["missing"]),
        respond(503, {"error": "busy"}, {"retry-after": "0"}),
        respond(202, report["responseBody"]),
        respond(200, {"match": match}),
        respond(200, {"match": {**match, "award": scoring["correctedAward"]}}),
    )
    summary = {k: v for k, v in report["requestBody"].items() if k != "scorecard"}
    return api, FixtureResultRequest.model_validate(report["requestBody"]), summary


def verify_mixed_report(api: FakeAPI, denied: HeirAPIError, missing: HeirAPIError) -> None:
    assert denied.status_code == 403 and denied.code == "forbidden"
    assert denied.message == CONTRACTS["scoring"]["forbidden"]["message"]
    assert missing.status_code == 400 and missing.code == "failed"
    assert missing.message == CONTRACTS["scoring"]["missing"]["error"]
    assert api.calls == 6
    assert [request.headers["idempotency-key"] for request in api.requests[2:4]] == ["mixed-week-1"] * 2
    expected = next(case for case in CASES if case["operationId"] == "reportLeagueFixtureResult")["requestBody"]
    assert api.body(2) == api.body(3) == expected


def test_retry_mixed_report_and_reread_corrected_award() -> None:
    api, report, summary = mixed_report()
    with httpx.Client(transport=api.transport()) as http, Heir(http_client=http, api_key="test-key") as client:
        league = client.league("nacl")
        with pytest.raises(HeirAPIError) as denied:
            league.report_fixture_result(ID, report)
        with pytest.raises(HeirAPIError) as missing:
            league.report_fixture_result(ID, summary)
        assert league.report_fixture_result(ID, report, idempotency_key="mixed-week-1").status == "queued"
        for points in (["24", "9"], ["24", "8"]):
            award = league.match(ID).match.award
            assert award is not None and award.points == points
    verify_mixed_report(api, denied.value, missing.value)


@pytest.mark.anyio
async def test_async_retry_mixed_report_and_reread_corrected_award() -> None:
    api, report, summary = mixed_report()
    async with (
        httpx.AsyncClient(transport=api.transport()) as http,
        AsyncHeir(http_client=http, api_key="test-key") as client,
    ):
        league = client.league("nacl")
        with pytest.raises(HeirAPIError) as denied:
            await league.report_fixture_result(ID, report)
        with pytest.raises(HeirAPIError) as missing:
            await league.report_fixture_result(ID, summary)
        assert (await league.report_fixture_result(ID, report, idempotency_key="mixed-week-1")).status == "queued"
        for points in (["24", "9"], ["24", "8"]):
            award = (await league.match(ID)).match.award
            assert award is not None and award.points == points
    verify_mixed_report(api, denied.value, missing.value)


@pytest.mark.anyio
async def test_postgres_match_replay() -> None:
    """Read the same synthetic PostgreSQL results through both transports."""
    rows = json.loads((ROOT / "tests/scoring-replay.json").read_text())
    expected = [None, ["24", "9"], None, ["9", "24"], ["10", "4"], ["17.1", "12"]]
    assert rows[1]["match"]["id"] == rows[2]["match"]["id"]
    api = FakeAPI(*(respond(200, row) for row in rows for _ in range(2)))
    with httpx.Client(transport=api.transport()) as sync_http, Heir(http_client=sync_http, api_key="test-key") as sync:
        async with (
            httpx.AsyncClient(transport=api.transport()) as http,
            AsyncHeir(http_client=http, api_key="test-key") as client,
        ):
            for index, (row, points) in enumerate(zip(rows, expected, strict=True)):
                identifier = row["match"]["id"]
                result = sync.league("nacl").match(identifier)
                assert result == await client.league("nacl").match(identifier)
                assert result.match.status == ("voided" if index == 2 else "approved")
                assert result.match.award_sides == row["match"].get("awardSides")
                assert (result.match.award.points if result.match.award else None) == points
                if index == 4:
                    assert result.match.award and result.match.award.reason == "ruling"
