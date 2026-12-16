"""Report a synthetic three-Game Fixture and read its award without contacting a server."""

import json
from pathlib import Path

import httpx

from heir import FixtureResultRequest, Heir, MatchScorecard, ScorecardGame


def main() -> None:
    cases = json.loads((Path(__file__).resolve().parents[2] / "tests/contracts.json").read_text())["cases"]

    def offline(request: httpx.Request) -> httpx.Response:
        case = next(c for c in cases if c["path"] == request.url.path and c["method"] == request.method)
        if request.method == "POST":
            assert json.loads(request.content) == case["requestBody"]
        return httpx.Response(202 if request.method == "POST" else 200, json=case["responseBody"])

    with (
        httpx.Client(transport=httpx.MockTransport(offline)) as http,
        Heir(http_client=http, api_key="example") as client,
    ):
        league = client.league("nacl")
        fixture_id = "9f6d2a70-0000-4000-8000-000000000000"
        assignment = league.fixture(fixture_id).fixture.assignment
        if assignment is None:
            raise ValueError("Expected a Fixture with a published Game assignment.")

        # Keep each score with its Game reference. Skirmish appears twice.
        scores = {"mixed-game-1": [7, 3], "mixed-game-2": [90, 150], "mixed-game-3": [7, 4]}
        games = [
            ScorecardGame(ref=g.ref, gamemode=g.gamemode, unit=g.unit, scores=scores[g.ref]) for g in assignment.games
        ]
        report = FixtureResultRequest(
            winner_roster_id=assignment.sides[0],
            winner_score=2,
            loser_score=1,
            scorecard=MatchScorecard(id=assignment.id, sides=assignment.sides, games=games),
        )
        # Keep this key for retries of this report only. API access requires write scope and both gamemodes.
        job = league.report_fixture_result(fixture_id, report, idempotency_key="example-week-1-report")
        current = league.change(job.id) if job.status == "queued" else job
        if current.status == "completed":
            result = next(r for r in league.results().results if r.fixture_id == fixture_id)
            if result.award:
                print("Standings points in side order", result.award.points)
        else:
            print("Check the change again later", current.id)


if __name__ == "__main__":
    main()
