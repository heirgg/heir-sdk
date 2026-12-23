import {segment, type Http, type Query, type RequestOptions} from "./http.js";
import {HeirInputError} from "./errors.js";
import {newIdempotencyKey} from "./stats.js";
import {Page} from "./pagination.js";
import type {
  EligibilityRequest, EligibilityResponse, Fixture, FixtureResponse, FixturesQuery, FixturesResponse, InventoryBatchRequest, InventoryBatchResponse, InventoryQuery,
  InventoryResponse, LeaderboardEntry, LeaderboardQuery, LeaderboardResponse, LeagueConfigResponse, LeagueItemsResponse, MatchResponse, PlayerLookupRequest, PlayerLookupResponse,
  PlayerMatch, PlayerMatchesQuery, PlayerMatchesResponse, PlayerQuery, PlayerResponse, PlayerStatsResponse, Roster, RosterQuery, RosterResponse, RostersQuery, RostersResponse,
  Standing, StandingsQuery, StandingsResponse, ScheduleWeek, SchedulesQuery, SchedulesResponse, ResultsQuery, ResultsResponse, SeasonsResponse, MembersQuery,
  MembersResponse, LiveResponse, HonoursResponse, RatingHistoryQuery, RatingHistoryResponse, TournamentsQuery, TournamentsResponse, TournamentResponse,
  TournamentParticipantsResponse, TournamentMatchesResponse, TournamentStandingsResponse, TournamentPlacementsResponse, ExportDataset, ExportQuery, ExportRows,
  FixtureCreateRequest, FixtureUpdateRequest, FixtureResultRequest, TournamentParticipantCreateRequest, FixtureChangeResponse, ChangeResponse
} from "./types.js";

/** Options for a League change. Changes are live and do not support a dry run. */
export interface LeagueWriteOptions extends RequestOptions {
  /** A fresh key per change. Generated once per call unless supplied. Save one yourself for retries across calls. */
  idempotencyKey?: string | undefined;
  dryRun?: never;
}

/**
 * One League's public data, exports and Organizer changes. Get one from `heir.league("nacl")` by vanity name or
 * Discord server ID. All reads require this League's developer key. Exports and writes require the appropriate developer key scope.
 */
export class League {
  private readonly base: string;

  constructor(private readonly http: Http, readonly ref: string) {
    this.base = `/public/v1/leagues/${segment(ref)}`;
  }

  /** One current Member by linked game account, for nameplates and player cards. `player` is null for an unknown or departed identity. */
  player(credential: string, identifier: string, query: PlayerQuery = {}, options?: RequestOptions): Promise<PlayerResponse> {
    return this.get(`/players/${segment(credential)}/${segment(identifier)}`, query, options);
  }

  /** Up to 100 game accounts at once, each answered in order, including duplicates and unavailable identities. */
  lookupPlayers(request: PlayerLookupRequest, options?: RequestOptions): Promise<PlayerLookupResponse> {
    return this.post("/players/lookup", request, options);
  }

  /** The Player's League win/loss record and stored performance totals for the scope. */
  playerStats(credential: string, identifier: string, query: PlayerQuery = {}, options?: RequestOptions): Promise<PlayerStatsResponse> {
    return this.get(`/players/${segment(credential)}/${segment(identifier)}/stats`, query, options);
  }

  /** The Player's rated results and MMR changes, newest first. */
  playerMatches(credential: string, identifier: string, query: PlayerMatchesQuery = {}, options?: RequestOptions): Promise<Page<PlayerMatch, PlayerMatchesResponse>> {
    return this.page(`/players/${segment(credential)}/${segment(identifier)}/matches`, query, body => body.matches, (next, saved) => this.playerMatches(credential, identifier, next, saved), options);
  }

  /** Active Rosters with their Team tags, logos, captain and Team MMR. */
  rosters(query: RostersQuery = {}, options?: RequestOptions): Promise<Page<Roster, RostersResponse>> {
    return this.page("/rosters", query, body => body.rosters, (next, saved) => this.rosters(next, saved), options);
  }

  /** One active Roster and its seated Members. */
  roster(id: string, query: RosterQuery = {}, options?: RequestOptions): Promise<RosterResponse> {
    return this.get(`/rosters/${segment(id)}`, query, options);
  }

  /** Current Members ordered by MMR, Heir Rating, wins, losses or a stat total. Use a leaderboardStats key for metric "stat". */
  leaderboard(query: LeaderboardQuery = {}, options?: RequestOptions): Promise<Page<LeaderboardEntry, LeaderboardResponse>> {
    return this.page("/leaderboards", query, body => body.entries, (next, saved) => this.leaderboard(next, saved), options);
  }

  /** Roster standings in competition order. Page.next follows numbered pages for past Seasons and the cursor for the current one. */
  standings(query: StandingsQuery = {}, options?: RequestOptions): Promise<Page<Standing, StandingsResponse>> {
    return this.page("/standings", query, body => body.standings, (next, saved) => this.standings(next, saved), options, query.season !== undefined);
  }

  /** Fixtures in scheduled-time order. Filter by status, date range, schedule week or Roster. */
  fixtures(query: FixturesQuery = {}, options?: RequestOptions): Promise<Page<Fixture, FixturesResponse>> {
    return this.page("/fixtures", query, body => body.fixtures, (next, saved) => this.fixtures(next, saved), options);
  }

  /** Published weeks, newest first. Pass a returned week to fixtures to read its matches. */
  schedules(query: SchedulesQuery = {}, options?: RequestOptions): Promise<Page<ScheduleWeek, SchedulesResponse>> {
    return this.page("/schedules", query, body => body.weeks, (next, saved) => this.schedules(next, saved), options);
  }

  /** Official results. Increment the zero-based page while hasMore is true. */
  results(query: ResultsQuery = {}, options?: RequestOptions): Promise<ResultsResponse> {
    return this.get("/results", query, options);
  }

  /** Each Season's dates, current Season first. */
  seasons(options?: RequestOptions): Promise<SeasonsResponse> {
    return this.get("/seasons", {}, options);
  }

  /** Members by name, optionally filtered by Free Agent status. Discord IDs require read scope. */
  members(query: MembersQuery = {}, options?: RequestOptions): Promise<MembersResponse> {
    return this.get("/members", query, options);
  }

  /** The League's live session and fixture, when present. */
  live(options?: RequestOptions): Promise<LiveResponse> {
    return this.get("/live", {}, options);
  }

  /** Past Season champions and tournament winners. */
  honours(options?: RequestOptions): Promise<HonoursResponse> {
    return this.get("/honours", {}, options);
  }

  /** Heir Rating over time for a linked Player, optionally limited to one gamemode. */
  playerRatingHistory(credential: string, identifier: string, query: RatingHistoryQuery = {}, options?: RequestOptions): Promise<RatingHistoryResponse> {
    return this.get(`/players/${segment(credential)}/${segment(identifier)}/rating-history`, query, options);
  }

  /** One numbered page of visible tournaments filtered by status or date. */
  tournaments(query: TournamentsQuery = {}, options?: RequestOptions): Promise<TournamentsResponse> {
    return this.get("/tournaments", query, options);
  }

  /** A tournament's details, format and rules. */
  tournament(id: string, options?: RequestOptions): Promise<TournamentResponse> {
    return this.get(`/tournaments/${segment(id)}`, {}, options);
  }

  /** Tournament entries with their status, seed and Players. */
  tournamentParticipants(id: string, options?: RequestOptions): Promise<TournamentParticipantsResponse> {
    return this.get(`/tournaments/${segment(id)}/participants`, {}, options);
  }

  /** Tournament bracket matches and their results. */
  tournamentMatches(id: string, options?: RequestOptions): Promise<TournamentMatchesResponse> {
    return this.get(`/tournaments/${segment(id)}/matches`, {}, options);
  }

  /** Tournament standings by stage and group. Keep optional exact points and tiebreaks as decimal strings. */
  tournamentStandings(id: string, options?: RequestOptions): Promise<TournamentStandingsResponse> {
    return this.get(`/tournaments/${segment(id)}/standings`, {}, options);
  }

  /** Final placements for a tournament. */
  tournamentPlacements(id: string, options?: RequestOptions): Promise<TournamentPlacementsResponse> {
    return this.get(`/tournaments/${segment(id)}/placements`, {}, options);
  }

  /** Download JSON rows using read scope on a plan with exports. The SDK never caches them. */
  exportData(dataset: ExportDataset, query: ExportQuery = {}, options?: RequestOptions): Promise<ExportRows> {
    return this.http.request({method: "GET", path: `${this.base}/exports/${segment(dataset)}`, query: {...query, format: "json"},
      exportRows: true, idempotent: true, cacheable: false}, options);
  }

  /** Add a fixture to a published week. Requires write scope. */
  createFixture(request: FixtureCreateRequest, options?: LeagueWriteOptions): Promise<FixtureChangeResponse> {
    return this.write("POST", "/fixtures", request, options);
  }

  /** Move a fixture or update its stream URL. Send null to clear the URL. Requires write scope. */
  updateFixture(id: string, request: FixtureUpdateRequest, options?: LeagueWriteOptions): Promise<FixtureChangeResponse> {
    return this.write("PATCH", `/fixtures/${segment(id)}`, request, options);
  }

  /** Cancel a scheduled fixture. Requires write scope. */
  cancelFixture(id: string, options?: LeagueWriteOptions): Promise<FixtureChangeResponse> {
    return this.write("DELETE", `/fixtures/${segment(id)}`, undefined, options);
  }

  /** Record a result or forfeit with write scope. If queued, poll change(response.id).
   * For played results, copy any Fixture assignment into a scorecard in side order.
   * The key must cover each Game. Reuse the same idempotencyKey for retries of this report.
   */
  reportFixtureResult(id: string, request: FixtureResultRequest, options?: LeagueWriteOptions): Promise<ChangeResponse> {
    return this.write("POST", `/fixtures/${segment(id)}/result`, request, options);
  }

  /** Enter a Roster with write scope. If queued, poll change(response.id). */
  addTournamentParticipant(id: string, request: TournamentParticipantCreateRequest, options?: LeagueWriteOptions): Promise<ChangeResponse> {
    return this.write("POST", `/tournaments/${segment(id)}/participants`, request, options);
  }

  /** Read a queued change with the original write key. A failed change throws HeirApiError. */
  async change(id: string, options?: RequestOptions): Promise<ChangeResponse> {
    const result = await this.http.request<ChangeResponse>({method: "GET", path: `${this.base}/changes/${segment(id)}`, idempotent: true, cacheable: false}, options);
    if (result.status === "completed") this.http.clearCache();
    return result;
  }

  /** One fixture: its Rosters, time, status, stream link and recorded result. */
  fixture(id: string, options?: RequestOptions): Promise<FixtureResponse> {
    return this.get(`/fixtures/${segment(id)}`, {}, options);
  }

  /** An official result or approved recording by UUID. */
  match(id: string, options?: RequestOptions): Promise<MatchResponse> {
    return this.get(`/matches/${segment(id)}`, {}, options);
  }

  /** Game credentials, active gamemodes, rating categories, rank definitions and batch limits. */
  config(options?: RequestOptions): Promise<LeagueConfigResponse> {
    return this.get("/config", {}, options);
  }

  /**
   * Check up to 100 game accounts against a fixture and one of its Rosters. Requires the League's developer key with
   * the gamemode granted. Advisory: it reserves no seats. Call it from your server.
   */
  checkEligibility(request: EligibilityRequest, options?: RequestOptions): Promise<EligibilityResponse> {
    return this.post("/eligibility/check", request, options);
  }

  /** The items one game account's owner holds in the League's shop right now. An empty list is a normal answer. */
  inventory(credential: string, identifier: string, query: InventoryQuery = {}, options?: RequestOptions): Promise<InventoryResponse> {
    return this.get(`/inventory/${segment(credential)}/${segment(identifier)}`, query, options);
  }

  /** The same for up to 100 game accounts at once, such as everyone on a server. Not cached. */
  inventories(credential: string, request: InventoryBatchRequest, options?: RequestOptions): Promise<InventoryBatchResponse> {
    return this.post(`/inventory/${segment(credential)}`, request, options);
  }

  /** Every item the League's shop knows, and the kinds of game account its inventory calls accept. */
  items(options?: RequestOptions): Promise<LeagueItemsResponse> {
    return this.get("/items", {}, options);
  }

  private async write<T>(method: "POST" | "PATCH" | "DELETE", path: string, body: unknown, options: LeagueWriteOptions = {}): Promise<T> {
    if ("dryRun" in options) throw new HeirInputError("League changes do not support dryRun.");
    const {idempotencyKey = newIdempotencyKey(), ...rest} = options;
    if (typeof idempotencyKey !== "string" || !/^[A-Za-z0-9_.:-]{8,200}$/.test(idempotencyKey)) {
      throw new HeirInputError("Use 8 to 200 letters, digits, dots, dashes, colons or underscores for idempotencyKey.");
    }
    const response = await this.http.request<T>({method, path: this.base + path, body, idempotencyKey, idempotent: true, cacheable: false}, rest);
    this.http.clearCache();
    return response;
  }

  private get<T>(path: string, query: Query, options?: RequestOptions): Promise<T> {
    return this.http.request<T>({method: "GET", path: this.base + path, query, idempotent: true, cacheable: true}, options);
  }

  private post<T>(path: string, body: unknown, options?: RequestOptions): Promise<T> {
    // These POSTs read and never write, so they are safe to send again; their answers are not cached by the API.
    return this.http.request<T>({method: "POST", path: this.base + path, body, idempotent: true, cacheable: false}, options);
  }

  private async page<Item, Body extends {page: number; pageSize: number; hasMore: boolean; nextToken: string | null}, Q extends {page?: number; pageSize?: number; nextToken?: string}>(
    path: string, query: Q, items: (body: Body) => readonly Item[], fetchNext: (query: Q, options: RequestOptions) => Promise<Page<Item, Body>>, options?: RequestOptions,
    allowNumberedPages = false
  ): Promise<Page<Item, Body>> {
    const savedQuery = {...query};
    const savedOptions = {...options, ...(options?.headers ? {headers: {...options.headers}} : {})};
    const body = await this.get<Body>(path, savedQuery as Record<string, string | number | undefined>, savedOptions);
    // Past standings can have more rows without issuing a continuation token.
    const nextPage = body.page + 1;
    const fetchNumbered = allowNumberedPages && body.nextToken === null ? () => {
      const {nextToken: _nextToken, ...filters} = savedQuery;
      return fetchNext({...filters, page: nextPage} as Q, savedOptions);
    } : undefined;
    // A continuation keeps the filters and page size; `page` cannot be combined with a token.
    return new Page(body, items(body), nextToken => {
      const {page: _page, ...rest} = savedQuery;
      return fetchNext({...rest, nextToken} as Q, savedOptions);
    }, fetchNumbered);
  }
}
