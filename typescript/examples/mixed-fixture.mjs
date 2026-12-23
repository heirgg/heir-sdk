import assert from "node:assert/strict";
import {client, fixture, id, leagueRef, live} from "./support.mjs";

if (live) throw new Error("This example uses synthetic scores and only runs offline.");
const league = client().league(leagueRef);
const {assignment} = (await league.fixture(id)).fixture;
if (!assignment) throw new Error("Expected a Fixture with a published Game assignment.");

// Keep each score with its Game reference. Skirmish appears twice.
const scores = new Map([["mixed-game-1", [7, 3]], ["mixed-game-2", [90, 150]], ["mixed-game-3", [7, 4]]]);
const games = assignment.games.map(({ref, gamemode, unit}) => {
  if (!scores.has(ref)) throw new Error(`Missing Game ${ref}`);
  return {ref, gamemode, unit, scores: scores.get(ref)};
});
const report = {
  winnerRosterId: assignment.sides[0], winnerScore: 2, loserScore: 1,
  scorecard: {id: assignment.id, sides: assignment.sides, games}
};
assert.deepEqual(report, fixture("reportLeagueFixtureResult").requestBody);
// Keep this key for retries of this report only. The key for API access needs write scope and both gamemodes.
const job = await league.reportFixtureResult(id, report, {idempotencyKey: "example-week-1-report"});
const current = job.status === "queued" ? await league.change(job.id) : job;
if (current.status === "completed") {
  const {results} = await league.results();
  console.log("Standings points in side order", results.find(result => result.fixtureId === id)?.award?.points);
} else {
  console.log("Check the change again later", current.id);
}
