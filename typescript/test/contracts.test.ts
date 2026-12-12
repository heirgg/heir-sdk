import {readFileSync} from "node:fs";
import {describe, expect, it} from "vitest";
import {Heir, Page, type LeaderboardRatingCohort, type LeagueRecognition, type PublicOperations, type RosterGamemodeTeamMmr, type StandingsOrder, type StatOperations, type TeamMmrSource} from "../src/index.js";

// Webhook deliveries are inbound notifications, not endpoints callers invoke.
type Operation = Exclude<keyof PublicOperations, `webhook_${string}`> | keyof StatOperations;
interface ContractCase {operationId: Operation; method: string; path: string; requestBody?: unknown; responseBody: unknown}
const cases = (JSON.parse(readFileSync(new URL("../../tests/contracts.json", import.meta.url), "utf8")) as {cases: ContractCase[]}).cases;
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
});
