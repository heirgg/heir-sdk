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
    Heir,
    LeaderboardRatingCohort,
    LeaderboardResponse,
    Page,
    RosterGamemodeTeamMmr,
)

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "tests/contracts.json").read_text())["cases"]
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
        assert exact(json.loads(request.content) if request.content else None) == exact(case.get("requestBody"))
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
        assert exact(body) == exact(case["responseBody"])
        return
    assert exact(body.model_dump(mode="json", by_alias=True, exclude_unset=True)) == exact(case["responseBody"])


def exact(value: Any) -> str:
    """The JSON text of `value`, so `10` and `10.0` differ, as they do on the wire."""
    return json.dumps(value, sort_keys=True)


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
