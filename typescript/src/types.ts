// Friendly names for the generated types. The generated modules are the whole truth; these are the parts a caller
// reaches for. Both documents define an `Error` component, exported here as PublicApiError and StatApiError so
// neither shadows the global Error.
import type {components as PublicComponents, operations as PublicOperations} from "./generated/public.js";
import type {components as StatComponents, operations as StatOperations} from "./generated/stats.js";

export type {paths as PublicPaths, operations as PublicOperations, components as PublicComponents, webhooks as PublicWebhooks} from "./generated/public.js";
export type {paths as StatPaths, operations as StatOperations, components as StatComponents} from "./generated/stats.js";

type PublicSchema<Name extends keyof PublicComponents["schemas"]> = PublicComponents["schemas"][Name];
type StatSchema<Name extends keyof StatComponents["schemas"]> = StatComponents["schemas"][Name];
type QueryOf<Op extends keyof PublicOperations> = NonNullable<PublicOperations[Op]["parameters"]["query"]>;

// League reads.
export type Player = PublicSchema<"Player">;
export type Rank = PublicSchema<"Rank">;
export type Roster = PublicSchema<"Roster">;
export type Fixture = PublicSchema<"Fixture">;
/** Published scoring policy and the per-Game evidence required to report a mixed Match. */
export type GamemodeScoringRules = PublicSchema<"GamemodeScoringRules">;
export type GamemodeRotation = PublicSchema<"GamemodeRotation">;
export type StageRotation = PublicSchema<"StageRotation">;
export type StageGame = StageRotation["games"][number];
export type MatchAssignmentView = PublicSchema<"MatchAssignmentView">;
export type MatchScorecard = PublicSchema<"MatchScorecard">;
export type MatchAward = PublicSchema<"MatchAward">;
export type RotationGame = NonNullable<GamemodeRotation["games"]>[number];
export type AssignedGame = MatchAssignmentView["games"][number];
export type ScorecardGame = MatchScorecard["games"][number];
export type ScoreUnit = AssignedGame["unit"];
export type MatchAwardBreakdown = MatchAward["breakdown"];
export type PlayerResponse = PublicSchema<"PlayerResponse">;
export type PlayerLookupRequest = PublicSchema<"PlayerLookupRequest">;
export type PlayerLookupResponse = PublicSchema<"PlayerLookupResponse">;
export type PlayerLookupResult = PlayerLookupResponse["players"][number];
export type PlayerStatsResponse = PublicSchema<"PlayerStatsResponse">;
export type PlayerMatchesResponse = PublicSchema<"PlayerMatchesResponse">;
export type PlayerMatch = PlayerMatchesResponse["matches"][number];
export type RostersResponse = PublicSchema<"RostersResponse">;
export type RosterResponse = PublicSchema<"RosterResponse">;
export type RosterMember = RosterResponse["members"][number];
export type RosterGamemodeTeamMmr = NonNullable<Roster["gamemodeTeamMmrs"]>[number];
export type LeaderboardResponse = PublicSchema<"LeaderboardResponse">;
export type LeaderboardEntry = LeaderboardResponse["entries"][number];
export type LeaderboardRatingCohort = NonNullable<LeaderboardResponse["cohort"]>;
export type StandingsResponse = PublicSchema<"StandingsResponse">;
export type Standing = StandingsResponse["standings"][number];
export type FixturesResponse = PublicSchema<"FixturesResponse">;
export type FixtureResponse = PublicSchema<"FixtureResponse">;
export type MatchResponse = PublicSchema<"MatchResponse">;
export type Match = MatchResponse["match"];
export type LeagueConfigResponse = PublicSchema<"LeagueConfigResponse">;
export type LeagueRecognition = NonNullable<LeagueConfigResponse["recognition"]>;
export type TeamMmrSource = NonNullable<LeagueConfigResponse["teamMmrSource"]>;
export type StandingsOrder = NonNullable<LeagueConfigResponse["standingsOrder"]>;
export type EligibilityRequest = PublicSchema<"EligibilityRequest">;
export type EligibilityResponse = PublicSchema<"EligibilityResponse">;
export type EligibilityVerdict = EligibilityResponse["players"][number];
export type LeagueError = PublicSchema<"LeagueError">;
export type LeagueErrorCode = LeagueError["error"];

export type ScheduleWeek = PublicSchema<"ScheduleWeek">;
export type SchedulesResponse = PublicSchema<"SchedulesResponse">;
export type Result = PublicSchema<"Result">;
export type ResultsResponse = PublicSchema<"ResultsResponse">;
export type SeasonsResponse = PublicSchema<"SeasonsResponse">;
export type Member = PublicSchema<"Member">;
export type MembersResponse = PublicSchema<"MembersResponse">;
export type LiveResponse = PublicSchema<"LiveResponse">;
export type HonoursResponse = PublicSchema<"HonoursResponse">;
export type RatingHistoryResponse = PublicSchema<"RatingHistoryResponse">;
export type Tournament = PublicSchema<"Tournament">;
export type TournamentsResponse = PublicSchema<"TournamentsResponse">;
export type TournamentResponse = PublicSchema<"TournamentResponse">;
export type TournamentParticipantsResponse = PublicSchema<"TournamentParticipantsResponse">;
export type TournamentMatchesResponse = PublicSchema<"TournamentMatchesResponse">;
export type TournamentStandingsResponse = PublicSchema<"TournamentStandingsResponse">;
export type TournamentPlacementsResponse = PublicSchema<"TournamentPlacementsResponse">;
export type ExportDataset = PublicOperations["exportLeagueData"]["parameters"]["path"]["dataset"];
export type ExportRows = PublicOperations["exportLeagueData"]["responses"][200]["content"]["application/json"];

// Changes made on behalf of the Organizer who created the key.
export type FixtureCreateRequest = PublicSchema<"FixtureCreateRequest">;
export type FixtureUpdateRequest = PublicSchema<"FixtureUpdateRequest">;
export type FixtureResultRequest = PublicSchema<"FixtureResultRequest">;
export type TournamentParticipantCreateRequest = PublicSchema<"TournamentParticipantCreateRequest">;
export type ChangeResponse = PublicSchema<"ChangeResponse">;
export type FixtureChangeResponse = PublicSchema<"FixtureChangeResponse">;

// Inventory.
export type Item = PublicSchema<"Item">;
export type InventoryResponse = PublicSchema<"InventoryResponse">;
export type InventoryBatchRequest = PublicSchema<"InventoryBatchRequest">;
export type InventoryBatchResponse = PublicSchema<"InventoryBatchResponse">;
export type LeagueItemsResponse = PublicSchema<"LeagueItemsResponse">;
export type LeagueItem = LeagueItemsResponse["items"][number];
export type LeagueCredential = LeagueItemsResponse["credentials"][number];
export type PublicApiError = PublicSchema<"Error">;
export type PublicApiErrorCode = PublicApiError["error"];

// Query parameters, as the API declares them.
export type PlayerQuery = QueryOf<"getLeaguePlayer">;
export type PlayerMatchesQuery = QueryOf<"getLeaguePlayerMatches">;
export type RostersQuery = QueryOf<"listLeagueRosters">;
export type RosterQuery = QueryOf<"getLeagueRoster">;
export type LeaderboardQuery = QueryOf<"getLeagueLeaderboard">;
export type StandingsQuery = QueryOf<"getLeagueStandings">;
export type FixturesQuery = QueryOf<"listLeagueFixtures">;
export type SchedulesQuery = QueryOf<"listLeagueSchedules">;
export type ResultsQuery = QueryOf<"listLeagueResults">;
export type MembersQuery = Omit<QueryOf<"listLeagueMembers">, "freeAgent"> & {freeAgent?: boolean | "true" | "false"};
export type RatingHistoryQuery = QueryOf<"getLeaguePlayerRatingHistory">;
export type TournamentsQuery = QueryOf<"listLeagueTournaments">;
export type ExportQuery = Omit<QueryOf<"exportLeagueData">, "format">;
export type InventoryQuery = QueryOf<"getPlayerInventory">;
export type RatingCategory = NonNullable<PlayerQuery["category"]>;
export type LeaderboardMetric = NonNullable<LeaderboardQuery["metric"]>;
export type FixtureStatus = NonNullable<FixturesQuery["status"]>;

// Stat submission.
export type HeirMatchFile = StatSchema<"HeirMatchFile">;
export type HeirMatchMap = StatSchema<"HeirMatchMap">;
export type HeirMatchPlayer = StatSchema<"HeirMatchPlayer">;
export type HeirMatchRound = StatSchema<"HeirMatchRound">;
export type HeirMatchGamemode = StatSchema<"HeirMatchGamemode">;
export type MatchEntryReceipt = StatSchema<"MatchEntryReceipt">;
export type GamemodeCatalog = StatSchema<"GamemodeCatalog">;
export type StatSchemaCatalog = StatSchema<"StatSchemaCatalog">;
export type StatSchemaEntry = StatSchema<"StatSchema">;
export type BeginMatchRequest = StatSchema<"BeginMatchRequest">;
export type BeginMatchResponse = StatSchema<"BeginMatchResponse">;
export type AppendUnitsRequest = StatSchema<"AppendUnitsRequest">;
export type AppendUnitsResponse = StatSchema<"AppendUnitsResponse">;
export type HeartbeatMatchResponse = StatSchema<"HeartbeatMatchResponse">;
export type FinalizeMatchResponse = StatSchema<"FinalizeMatchResponse">;
export type UploadMatchRequest = StatSchema<"UploadMatchRequest">;
export type UploadMatchResponse = StatSchema<"UploadMatchResponse">;
export type GameSubmission = StatSchema<"GameSubmission">;
export type RoundUnit = StatSchema<"RoundUnit">;
export type GameResult = StatSchema<"GameResult">;
export type StatApiError = StatSchema<"Error">;
export type StatApiErrorCode = StatApiError["error"];
export type StatOperationId = keyof StatOperations;
