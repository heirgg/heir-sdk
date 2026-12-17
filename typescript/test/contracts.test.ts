import {readFileSync} from "node:fs";
import {describe, expect, it} from "vitest";
import {Heir, Page, type LeaderboardRatingCohort, type LeagueRecognition, type PublicOperations, type RosterGamemodeTeamMmr, type StandingsOrder, type StatOperations, type TeamMmrSource} from "../src/index.js";
import type {FixtureResultRequest, MatchAward, MatchResponse, MatchScorecard} from "../src/index.js";

// Webhook deliveries are inbound notifications, not endpoints callers invoke.
type Operation = Exclude<keyof PublicOperations, `webhook_${string}`> | keyof StatOperations;
interface ContractCase {operationId: Operation; method: string; path: string; requestBody?: unknown; responseBody: unknown}
const {cases, scoring} = JSON.parse(readFileSync(new URL("../../tests/contracts.json", import.meta.url), "utf8")) as {
  cases: ContractCase[];
  scoring: {correctedAward: MatchAward; forbidden: {message: string}; missing: {error: string}};
};
const id = "9f6d2a70-0000-4000-8000-000000000000";
const identity = "A1B2C3D4E5F67890";

// The root check verifies fixture operation/method/path coverage. These calls exercise the public wrappers.
const calls = (client: Heir, body: never): Record<Operation, () => Promise<unknown>> => {
  const league = client.league("nacl");
  return {
    getLeaguePlayer: () => league.player("mordhau", identity),
    lookupLeaguePlayers: () => league.lookupPlayers(body),
    getLeaguePlayerStats: () => league.playerStats("mordhau", identity),
    getLeaguePlayerMatches: () => league.playerMatches("mordhau", identity),
    listLeagueRosters: () => league.rosters(),
    getLeagueRoster: () => league.roster(id),
    getLeagueLeaderboard: () => league.leaderboard(),
    getLeagueStandings: () => league.standings(),
    listLeagueFixtures: () => league.fixtures(),
    listLeagueSchedules: () => league.schedules(),
    listLeagueResults: () => league.results(),
    listLeagueSeasons: () => league.seasons(),
    listLeagueMembers: () => league.members(),
    getLeagueLive: () => league.live(),
    getLeagueHonours: () => league.honours(),
    getLeaguePlayerRatingHistory: () => league.playerRatingHistory("mordhau", identity),
    listLeagueTournaments: () => league.tournaments(),
    getLeagueTournament: () => league.tournament(id),
    listLeagueTournamentParticipants: () => league.tournamentParticipants(id),
    listLeagueTournamentMatches: () => league.tournamentMatches(id),
    getLeagueTournamentStandings: () => league.tournamentStandings(id),
    getLeagueTournamentPlacements: () => league.tournamentPlacements(id),
    createLeagueFixture: () => league.createFixture(body),
    updateLeagueFixture: () => league.updateFixture(id, body),
    cancelLeagueFixture: () => league.cancelFixture(id),
    exportLeagueData: () => league.exportData("teams"),
    reportLeagueFixtureResult: () => league.reportFixtureResult(id, body),
    addLeagueTournamentParticipant: () => league.addTournamentParticipant(id, body),
    getLeagueChange: () => league.change("api-" + "a".repeat(40)),
    getLeagueFixture: () => league.fixture(id),
    getLeagueMatch: () => league.match(id),
    getLeagueConfig: () => league.config(),
    checkLeagueEligibility: () => league.checkEligibility(body),
    getPlayerInventory: () => league.inventory("mordhau", identity),
    getPlayersInventory: () => league.inventories("mordhau", body),
    getLeagueItems: () => league.items(),
    submitCompleteMatch: () => client.stats.submitMatch(body),
    listGamemodes: () => client.stats.gamemodes(),
    listStatSchemas: () => client.stats.schemas(),
    beginMatch: () => client.stats.beginMatch(body),
    appendUnits: () => client.stats.appendUnits(id, body),
    heartbeatMatch: () => client.stats.heartbeat(id),
    finalizeMatch: () => client.stats.finalize(id),
    uploadMatch: () => client.stats.upload(body)
  };
};

describe("shared endpoint contracts", () => {
  it("includes every callable operation exactly once", () => {
    expect(cases.map(test => test.operationId).sort()).toEqual(Object.keys(calls(new Heir(), undefined as never)).sort());
  });

  it.each(cases)("$operationId", async test => {
    const client = new Heir({apiKey: "test-key", maxRetries: 0, fetch: async (url, init) => {
      expect(String(url)).toBe(`https://api.heir.gg${test.path}`);
      expect(init?.method).toBe(test.method);
      const headers = new Headers(init?.headers);
      expect(headers.get("authorization")).toBe("Bearer test-key");
      expect(headers.get("accept")).toBe("application/json");
      if (test.method === "POST" || test.method === "PATCH") {
        expect(headers.get("content-type")).toBe("application/json");
        expect(JSON.parse(String(init?.body))).toEqual(test.requestBody);
      } else expect(init?.body).toBeUndefined();
      if (["beginMatch", "appendUnits", "heartbeatMatch", "finalizeMatch", "uploadMatch", "createLeagueFixture", "updateLeagueFixture",
        "cancelLeagueFixture", "reportLeagueFixtureResult", "addLeagueTournamentParticipant"].includes(test.operationId)) {
        expect(headers.get("idempotency-key")).toMatch(/^[0-9a-f-]{36}$/);
      }
      return new Response(JSON.stringify(test.responseBody), {headers: {"content-type": "application/json"}});
    }});
    const answer = await calls(client, test.requestBody as never)[test.operationId]();
    expect(answer instanceof Page ? answer.body : answer).toEqual(test.responseBody);
  });
});

describe("League reads added after the first SDK release", () => {
  const answer = (operationId: Operation) => {
    const body = cases.find(test => test.operationId === operationId)!.responseBody;
    return new Heir({maxRetries: 0, fetch: async () => new Response(JSON.stringify(body), {headers: {"content-type": "application/json"}})}).league("nacl");
  };

  it("keeps the leaderboard cohort, League recognition and canonical identifiers", async () => {
    const cohort: LeaderboardRatingCohort | undefined = (await answer("getLeagueLeaderboard").leaderboard()).body.cohort;
    expect(cohort).toEqual({population: 42, minimumPopulation: 10, recentGameWindow: 30, belowMinimum: false});
    const recognition: LeagueRecognition | null | undefined = (await answer("getLeagueConfig").config()).recognition;
    expect(recognition).toBe("verified");
    const lookup = await answer("lookupLeaguePlayers").lookupPlayers({credential: "mordhau", identifiers: [identity]});
    const canonical: string | undefined = lookup.players[0]?.canonicalIdentifier;
    expect(canonical).toBe(identity);
  });

  it("keeps the League's team rating rules and a Roster's gamemode Team MMRs", async () => {
    const config = await answer("getLeagueConfig").config();
    const source: TeamMmrSource | undefined = config.teamMmrSource, order: StandingsOrder | undefined = config.standingsOrder;
    expect([source, config.teamMmrByGamemode, order, config.mmrPlacementMatches, config.mmrStartingMmr]).toEqual(["roster", true, "mmr", 0, 1500]);
    const roster = (await answer("getLeagueRoster").roster(id)).roster;
    const gamemodes: RosterGamemodeTeamMmr[] | undefined = roster.gamemodeTeamMmrs;
    expect(roster.teamMmr).toBe(1600);
    expect(gamemodes).toEqual([{gamemode: "example", teamMmr: 1550, provisional: false}]);
    expect((await answer("listLeagueRosters").rosters()).body.rosters[0]?.gamemodeTeamMmrs).toBeUndefined();
  });

  it("keeps old Fixtures unassigned and distinguishes exact zero points from omitted values", async () => {
    expect((await answer("listLeagueFixtures").fixtures()).body.fixtures[0]?.assignment).toBeUndefined();
    const table = (await answer("getLeagueStandings").standings()).body;
    expect(table.studioSeasonId).toBe("96ad3a20-7678-40dd-b694-cfea38015535");
    expect(table.rankingCriteria).toEqual(["Points", "Game difference"]);
    expect(table.standings[0]).toMatchObject({
      standingsPoints: "0", position: 2, region: "NA", regionPosition: 1, shared: false,
      gameDifference: -2, pointDifference: -12, qualification: "Outside the cut",
      rankExplanation: "Tempest leads Revival by 5 points."
    });
    const [swiss] = (await answer("getLeagueTournamentStandings").tournamentStandings(id)).groups;
    expect(swiss?.cutOrder).toBe("custom");
    expect(swiss?.standings[0]).toMatchObject({
      points: 6, exactPoints: "40.125", exactBuchholz: "10.000001", exactSonnebornBerger: "9.0000005"
    });
  });

  it("keeps the same published Game references on retry and surfaces refusals and corrected awards", async () => {
    const assignment = (await answer("getLeagueFixture").fixture(id)).fixture.assignment!;
    const scores = [[7, 3], [90, 150], [7, 4]];
    const scorecard: MatchScorecard = {
      id: assignment.id, sides: assignment.sides,
      games: assignment.games.map(({ref, gamemode, unit}, i) => ({ref, gamemode, unit, scores: scores[i]!}))
    };
    const summary = {winnerRosterId: assignment.sides[0]!, winnerScore: 2, loserScore: 1};
    const report: FixtureResultRequest = {...summary, scorecard};
    const expected = cases.find(test => test.operationId === "reportLeagueFixtureResult")!;
    const {match} = cases.find(test => test.operationId === "getLeagueMatch")!.responseBody as MatchResponse;
    const replies: [number, unknown][] = [
      [403, scoring.forbidden], [400, scoring.missing], [503, {error: "busy"}], [202, expected.responseBody],
      [200, {match}], [200, {match: {...match, award: scoring.correctedAward}}]
    ];
    const requests: Request[] = [];
    const league = new Heir({apiKey: "test-key", fetch: async (url, init) => {
      requests.push(new Request(url, init));
      const [status, body] = replies.shift()!;
      return new Response(JSON.stringify(body), {status, headers: {"content-type": "application/json", "retry-after": "0"}});
    }}).league("nacl");
    await expect(league.reportFixtureResult(id, report)).rejects.toMatchObject({status: 403, code: "forbidden", message: scoring.forbidden.message});
    await expect(league.reportFixtureResult(id, summary)).rejects.toMatchObject({status: 400, code: "failed", message: scoring.missing.error});
    const job = await league.reportFixtureResult(id, report, {idempotencyKey: "mixed-week-1"});
    expect(job.status).toBe("queued");
    for (const request of requests.slice(2)) {
      expect(request.headers.get("idempotency-key")).toBe("mixed-week-1");
      expect(await request.json()).toEqual(expected.requestBody);
    }
    expect((await league.match(id)).match.award?.points).toEqual(["24", "9"]);
    expect((await league.match(id)).match.award?.points).toEqual(["24", "8"]);
    expect(requests).toHaveLength(6);
  });
});

// Synthetic public reads captured from the PostgreSQL schedule tests. Only IDs have been normalized.
it("replays Standard, mixed, voided, corrected, ruled and fractional official results", async () => {
  const rows = JSON.parse(readFileSync(new URL("../../tests/scoring-replay.json", import.meta.url), "utf8")) as MatchResponse[];
  const points = [undefined, ["24","9"], undefined, ["9","24"], ["10","4"], ["17.1","12"]];
  expect(rows[1]!.match.id).toBe(rows[2]!.match.id);
  for (const [index, row] of rows.entries()) {
    const league = new Heir({apiKey:"test-key", fetch:async () => Response.json(row)}).league("nacl");
    const {match} = await league.match(row.match.id);
    expect(match.status).toBe(index===2 ? "voided" : "approved");
    expect(match.award?.points).toEqual(points[index]);
    expect(match.awardSides).toEqual(row.match.awardSides);
    if (index===4) expect(match.award?.reason).toBe("ruling");
  }
});
