package heir

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"reflect"
	"slices"
	"strings"
	"testing"
	"time"
)

type contractFixtures struct {
	Cases []struct {
		OperationID  string          `json:"operationId"`
		Method       string          `json:"method"`
		Path         string          `json:"path"`
		RequestBody  json.RawMessage `json:"requestBody"`
		ResponseBody json.RawMessage `json:"responseBody"`
	} `json:"cases"`
	Scoring struct {
		Forbidden      json.RawMessage `json:"forbidden"`
		Missing        json.RawMessage `json:"missing"`
		CorrectedAward MatchAward      `json:"correctedAward"`
	} `json:"scoring"`
}

func readContractFixtures(t *testing.T) contractFixtures {
	t.Helper()
	raw, err := os.ReadFile("../tests/contracts.json")
	if os.IsNotExist(err) {
		t.Skip("shared fixtures are available in the repository checkout")
	}
	if err != nil {
		t.Fatal(err)
	}
	var fixtures contractFixtures
	if err := json.Unmarshal(raw, &fixtures); err != nil {
		t.Fatal(err)
	}
	return fixtures
}

func TestSharedOperationContracts(t *testing.T) {
	fixtures := readContractFixtures(t)
	ctx := context.Background()
	const credential, identifier, id = "mordhau", "A1B2C3D4E5F67890", "9f6d2a70-0000-4000-8000-000000000000"
	type invoke func(*testing.T, *Client, json.RawMessage) (any, error)
	calls := map[string]invoke{
		"createLeagueFixture": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").CreateFixture(ctx, contractBody[FixtureCreateRequest](t, b))
		},
		"listLeagueSchedules": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").Schedules(ctx, nil))
		},
		"listLeagueResults": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Results(ctx, nil)
		},
		"listLeagueSeasons": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Seasons(ctx)
		},
		"listLeagueMembers": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Members(ctx, nil)
		},
		"getLeagueLive": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Live(ctx)
		},
		"getLeagueHonours": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Honours(ctx)
		},
		"getLeaguePlayerRatingHistory": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").PlayerRatingHistory(ctx, credential, identifier, nil)
		},
		"listLeagueTournaments": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Tournaments(ctx, nil)
		},
		"getLeagueTournament": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Tournament(ctx, id)
		},
		"listLeagueTournamentParticipants": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").TournamentParticipants(ctx, id)
		},
		"addLeagueTournamentParticipant": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").AddTournamentParticipant(ctx, id, contractBody[TournamentParticipantCreateRequest](t, b))
		},
		"listLeagueTournamentMatches": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").TournamentMatches(ctx, id)
		},
		"getLeagueTournamentStandings": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").TournamentStandings(ctx, id)
		},
		"getLeagueTournamentPlacements": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").TournamentPlacements(ctx, id)
		},
		"updateLeagueFixture": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").UpdateFixture(ctx, id, contractBody[FixtureUpdateRequest](t, b))
		},
		"cancelLeagueFixture": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").CancelFixture(ctx, id)
		},
		"exportLeagueData": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").ExportData(ctx, "teams", nil)
		},
		"reportLeagueFixtureResult": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").ReportFixtureResult(ctx, id, contractBody[FixtureResultRequest](t, b))
		},
		"getLeagueChange": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Change(ctx, "api-"+strings.Repeat("a", 40))
		},
		"getLeaguePlayer": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Player(ctx, credential, identifier, nil)
		},
		"lookupLeaguePlayers": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").LookupPlayers(ctx, contractBody[PlayerLookupRequest](t, b))
		},
		"getLeaguePlayerStats": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").PlayerStats(ctx, credential, identifier, nil)
		},
		"getLeaguePlayerMatches": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").PlayerMatches(ctx, credential, identifier, nil))
		},
		"listLeagueRosters": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").Rosters(ctx, nil))
		},
		"getLeagueRoster": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Roster(ctx, id, nil)
		},
		"getLeagueLeaderboard": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").Leaderboard(ctx, nil))
		},
		"getLeagueStandings": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").Standings(ctx, nil))
		},
		"listLeagueFixtures": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return contractPage(c.League("nacl").Fixtures(ctx, nil))
		},
		"getLeagueFixture": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Fixture(ctx, id)
		},
		"getLeagueMatch":  func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.League("nacl").Match(ctx, id) },
		"getLeagueConfig": func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.League("nacl").Config(ctx) },
		"checkLeagueEligibility": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").CheckEligibility(ctx, contractBody[EligibilityRequest](t, b))
		},
		"getPlayerInventory": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Inventory(ctx, credential, identifier, nil)
		},
		"getPlayersInventory": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.League("nacl").Inventories(ctx, credential, contractBody[InventoryBatchRequest](t, b))
		},
		"getLeagueItems": func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.League("nacl").Items(ctx) },
		"submitCompleteMatch": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.Stats.SubmitMatch(ctx, contractBody[HeirMatchFile](t, b))
		},
		"listGamemodes":   func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.Stats.Gamemodes(ctx) },
		"listStatSchemas": func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.Stats.Schemas(ctx) },
		"beginMatch": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.Stats.BeginMatch(ctx, contractBody[BeginMatchRequest](t, b))
		},
		"appendUnits": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.Stats.AppendUnits(ctx, id, contractBody[AppendUnitsRequest](t, b))
		},
		"heartbeatMatch": func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.Stats.Heartbeat(ctx, id) },
		"finalizeMatch":  func(t *testing.T, c *Client, b json.RawMessage) (any, error) { return c.Stats.Finalize(ctx, id) },
		"uploadMatch": func(t *testing.T, c *Client, b json.RawMessage) (any, error) {
			return c.Stats.Upload(ctx, contractBody[UploadMatchRequest](t, b))
		},
	}
	if len(fixtures.Cases) != len(calls) {
		t.Fatalf("fixtures=%d SDK operations=%d", len(fixtures.Cases), len(calls))
	}
	for _, fixture := range fixtures.Cases {
		t.Run(fixture.OperationID, func(t *testing.T) {
			invoke, ok := calls[fixture.OperationID]
			if !ok {
				t.Fatal("SDK operation is missing")
			}
			h := newHarness([]step{respond(200, string(fixture.ResponseBody))}, WithAPIKey("contract-key"))
			response, err := invoke(t, h.Client, fixture.RequestBody)
			if err != nil {
				t.Fatal(err)
			}
			if h.api.calls() != 1 {
				t.Fatalf("requests=%d", h.api.calls())
			}
			request := h.api.requests[0]
			if request.Method != fixture.Method || request.URL.RequestURI() != fixture.Path {
				t.Errorf("request=%s %s", request.Method, request.URL.RequestURI())
			}
			if request.Header.Get("Authorization") != "Bearer contract-key" {
				t.Error("missing authorization")
			}
			if len(fixture.RequestBody) > 0 {
				assertContractJSON(t, []byte(h.api.bodies[0]), fixture.RequestBody)
				if request.Header.Get("Content-Type") != "application/json" {
					t.Error("missing JSON content type")
				}
			} else if h.api.bodies[0] != "" {
				t.Error("GET sent a body")
			}
			if fixture.Method == "POST" && strings.HasPrefix(fixture.Path, statsBase) && fixture.OperationID != "submitCompleteMatch" && request.Header.Get("Idempotency-Key") == "" {
				t.Error("tracking request has no idempotency key")
			}
			switch fixture.OperationID {
			case "createLeagueFixture", "updateLeagueFixture", "cancelLeagueFixture", "reportLeagueFixtureResult", "addLeagueTournamentParticipant":
				if request.Header.Get("Idempotency-Key") == "" {
					t.Fatal("missing change key")
				}
			}
			encoded, err := json.Marshal(response)
			if err != nil {
				t.Fatal(err)
			}
			assertContractJSON(t, encoded, fixture.ResponseBody)
		})
	}
}

func TestMixedFixtureReport(t *testing.T) {
	t.Parallel()
	fixtures := readContractFixtures(t)
	var request, queued, original json.RawMessage
	for _, fixture := range fixtures.Cases {
		switch fixture.OperationID {
		case "reportLeagueFixtureResult":
			request, queued = fixture.RequestBody, fixture.ResponseBody
		case "getLeagueMatch":
			original = fixture.ResponseBody
		}
	}
	report := contractBody[FixtureResultRequest](t, request)
	summary := report
	summary.Scorecard = nil
	corrected := contractBody[MatchResponse](t, original)
	corrected.Match.Award = &fixtures.Scoring.CorrectedAward
	after, err := json.Marshal(corrected)
	if err != nil {
		t.Fatal(err)
	}
	h := newHarness([]step{
		respond(403, string(fixtures.Scoring.Forbidden)),
		respond(400, string(fixtures.Scoring.Missing)),
		respond(503, "{}"),
		respond(202, string(queued)),
		respond(200, string(original)),
		respond(200, string(after)),
	}, WithAPIKey("contract-key"))
	ctx := context.Background()
	league := h.League("nacl")
	const id = "9f6d2a70-0000-4000-8000-000000000000"
	_, err = league.ReportFixtureResult(ctx, id, report)
	var refusal *APIError
	if !errors.As(err, &refusal) || refusal.StatusCode != 403 || refusal.Code != "forbidden" {
		t.Fatalf("expected gamemode permission error, got %v", err)
	}
	_, err = league.ReportFixtureResult(ctx, id, summary)
	if !errors.As(err, &refusal) || refusal.StatusCode != 400 || refusal.Code != "failed" {
		t.Fatalf("expected missing scorecard error, got %v", err)
	}
	job, err := league.ReportFixtureResult(
		ctx,
		id,
		report,
		WithIdempotencyKey("mixed-week-1"),
	)
	if err != nil || job.Status != ChangeResponseStatusQueued || h.api.calls() != 4 {
		t.Fatalf("queued report=%v err=%v attempts=%d", job, err, h.api.calls())
	}
	for i := 2; i < 4; i++ {
		if h.api.requests[i].Header.Get("Idempotency-Key") != "mixed-week-1" {
			t.Fatal("retry changed the scorecard key")
		}
		assertContractJSON(t, []byte(h.api.bodies[i]), request)
	}
	for _, want := range [][]string{{"24", "9"}, {"24", "8"}} {
		answer, err := league.Match(ctx, id)
		if err != nil || answer.Match.Award == nil || !slices.Equal(answer.Match.Award.Points, want) {
			t.Fatalf("expected current points %v, got %v err=%v", want, answer, err)
		}
	}
}

func contractBody[T any](t *testing.T, raw json.RawMessage) T {
	t.Helper()
	var body T
	if err := json.Unmarshal(raw, &body); err != nil {
		t.Fatal(err)
	}
	return body
}

func contractPage[I, B any](page *Page[I, B], err error) (any, error) {
	if err != nil {
		return nil, err
	}
	return page.Body, nil
}

func assertContractJSON(t *testing.T, actual, expected []byte) {
	t.Helper()
	var got, want any
	if err := json.Unmarshal(actual, &got); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(expected, &want); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(normalizeContractDates(got), normalizeContractDates(want)) {
		t.Errorf("JSON mismatch\ngot: %s\nwant: %s", actual, expected)
	}
}

// Go formats equivalent RFC3339 timestamps without redundant fractional zeros.
func normalizeContractDates(value any) any {
	switch v := value.(type) {
	case string:
		if date, err := time.Parse(time.RFC3339Nano, v); err == nil {
			return date.UTC().Format(time.RFC3339Nano)
		}
	case []any:
		for i := range v {
			v[i] = normalizeContractDates(v[i])
		}
	case map[string]any:
		for key, item := range v {
			v[key] = normalizeContractDates(item)
		}
	}
	return value
}

func TestLeagueReadsKeepCohortRecognitionAndCanonicalIdentifiers(t *testing.T) {
	raw, err := os.ReadFile("../tests/contracts.json")
	if os.IsNotExist(err) {
		t.Skip("shared fixtures are available in the repository checkout")
	}
	if err != nil {
		t.Fatal(err)
	}
	var fixtures struct {
		Cases []struct {
			OperationID  string          `json:"operationId"`
			ResponseBody json.RawMessage `json:"responseBody"`
		} `json:"cases"`
	}
	if err := json.Unmarshal(raw, &fixtures); err != nil {
		t.Fatal(err)
	}
	bodies := map[string]json.RawMessage{}
	for _, fixture := range fixtures.Cases {
		bodies[fixture.OperationID] = fixture.ResponseBody
	}
	ctx := context.Background()
	h := newHarness([]step{respond(200, string(bodies["getLeagueLeaderboard"]))})
	page, err := h.Client.League("nacl").Leaderboard(ctx, nil)
	if err != nil {
		t.Fatal(err)
	}
	want := LeaderboardRatingCohort{Population: 42, MinimumPopulation: 10, RecentGameWindow: 30, BelowMinimum: false}
	if page.Body.Cohort == nil || *page.Body.Cohort != want {
		t.Fatalf("cohort=%+v", page.Body.Cohort)
	}
	withoutCohort := contractBody[LeaderboardResponse](t, []byte(`{"metric":"mmr","category":"overall","entries":[],"page":0,"pageSize":25,"hasMore":false,"nextToken":null,"snapshotAt":"2026-10-30T12:00:00.000Z","snapshotExpiresAt":"2026-10-30T12:00:00.000Z"}`))
	if withoutCohort.Cohort != nil {
		t.Fatal("an absent cohort decoded as present")
	}
	if encoded, err := json.Marshal(withoutCohort); err != nil || strings.Contains(string(encoded), "cohort") {
		t.Fatalf("absent cohort encoded: %s %v", encoded, err)
	}
	config := contractBody[LeagueConfigResponse](t, bodies["getLeagueConfig"])
	if config.Recognition == nil || *config.Recognition != LeagueRecognitionVerified || !config.Recognition.Valid() {
		t.Fatalf("recognition=%v", config.Recognition)
	}
	lookup := contractBody[PlayerLookupResponse](t, bodies["lookupLeaguePlayers"])
	eligibility := contractBody[EligibilityResponse](t, bodies["checkLeagueEligibility"])
	if lookup.Players[0].CanonicalIdentifier != "A1B2C3D4E5F67890" || eligibility.Players[0].CanonicalIdentifier != "A1B2C3D4E5F67890" {
		t.Fatalf("canonical identifiers=%q %q", lookup.Players[0].CanonicalIdentifier, eligibility.Players[0].CanonicalIdentifier)
	}
}

func TestLeagueReadsKeepTeamRatingRulesAndGamemodeTeamMMRs(t *testing.T) {
	raw, err := os.ReadFile("../tests/contracts.json")
	if os.IsNotExist(err) {
		t.Skip("shared fixtures are available in the repository checkout")
	}
	if err != nil {
		t.Fatal(err)
	}
	var fixtures struct {
		Cases []struct {
			OperationID  string          `json:"operationId"`
			ResponseBody json.RawMessage `json:"responseBody"`
		} `json:"cases"`
	}
	if err := json.Unmarshal(raw, &fixtures); err != nil {
		t.Fatal(err)
	}
	bodies := map[string]json.RawMessage{}
	for _, fixture := range fixtures.Cases {
		bodies[fixture.OperationID] = fixture.ResponseBody
	}
	config := contractBody[LeagueConfigResponse](t, bodies["getLeagueConfig"])
	if config.TeamMMRSource == nil || *config.TeamMMRSource != TeamMMRSourceRoster || !config.TeamMMRSource.Valid() {
		t.Fatalf("teamMmrSource=%v", config.TeamMMRSource)
	}
	if config.StandingsOrder == nil || *config.StandingsOrder != StandingsOrderMMR || !config.StandingsOrder.Valid() {
		t.Fatalf("standingsOrder=%v", config.StandingsOrder)
	}
	if config.TeamMMRByGamemode == nil || !*config.TeamMMRByGamemode || config.MMRPlacementMatches == nil || *config.MMRPlacementMatches != 0 ||
		config.MMRStartingMMR == nil || *config.MMRStartingMMR != 1500 {
		t.Fatalf("rules=%v %v %v", config.TeamMMRByGamemode, config.MMRPlacementMatches, config.MMRStartingMMR)
	}
	ctx := context.Background()
	h := newHarness([]step{respond(200, string(bodies["getLeagueRoster"]))})
	answer, err := h.Client.League("nacl").Roster(ctx, "9f6d2a70-0000-4000-8000-000000000000", nil)
	if err != nil {
		t.Fatal(err)
	}
	want := []RosterGamemodeTeamMMR{{Gamemode: "example", TeamMMR: 1550, Provisional: false}}
	if answer.Roster.TeamMMR == nil || *answer.Roster.TeamMMR != 1600 || len(answer.Roster.GamemodeTeamMMRs) != 1 || answer.Roster.GamemodeTeamMMRs[0] != want[0] {
		t.Fatalf("roster=%+v", answer.Roster)
	}
	rosters := contractBody[RostersResponse](t, bodies["listLeagueRosters"])
	standings := contractBody[StandingsResponse](t, bodies["getLeagueStandings"])
	if standings.StudioSeasonID == nil || *standings.StudioSeasonID != "96ad3a20-7678-40dd-b694-cfea38015535" {
		t.Fatal("missing Studio Season identifier")
	}
	second := standings.Standings[0]
	if second.RegionPosition == nil || *second.RegionPosition != 1 {
		t.Fatal("regional position changed")
	}
	if second.Shared == nil || *second.Shared {
		t.Fatal("explicit false for shared place was lost")
	}
	if second.PointDifference == nil || *second.PointDifference != -12 {
		t.Fatal("missing raw point difference")
	}
	if second.GameDifference == nil || *second.GameDifference != -2 {
		t.Fatal("missing Game difference")
	}
	if rosters.Rosters[0].GamemodeTeamMMRs != nil {
		t.Fatal("absent gamemodeTeamMmrs decoded as present")
	}
	if encoded, err := json.Marshal(rosters.Rosters[0]); err != nil || strings.Contains(string(encoded), "gamemodeTeamMmrs") {
		t.Fatalf("absent gamemodeTeamMmrs encoded: %s %v", encoded, err)
	}
}

// TestOfficialMatchReplay uses the same synthetic PostgreSQL responses as TypeScript and Python.
func TestOfficialMatchReplay(t *testing.T) {
	data, err := os.ReadFile("../tests/scoring-replay.json")
	if err != nil {
		t.Fatal(err)
	}
	var rows []json.RawMessage
	if err := json.Unmarshal(data, &rows); err != nil {
		t.Fatal(err)
	}
	want := [][]string{nil, {"24", "9"}, nil, {"9", "24"}, {"10", "4"}, {"17.1", "12"}}
	if len(rows) != len(want) {
		t.Fatalf("got %d official reads", len(rows))
	}
	for i, row := range rows {
		value := contractBody[MatchResponse](t, row)
		t.Run(value.Match.ID+"-"+value.Match.Status, func(t *testing.T) {
			h := newHarness([]step{respond(200, string(row))}, WithAPIKey("contract-key"))
			reply, err := h.Client.League("nacl").Match(context.Background(), value.Match.ID)
			if err != nil {
				t.Fatal(err)
			}
			match := reply.Match
			if (match.Status == "voided") != (i == 2) || !slices.Equal(match.AwardSides, value.Match.AwardSides) {
				t.Fatalf("unexpected official result %+v", match)
			}
			if want[i] == nil {
				if match.Award != nil {
					t.Fatal("absent points became an award")
				}
				return
			}
			if match.Award == nil || !slices.Equal(match.Award.Points, want[i]) {
				t.Fatalf("want %v, got %+v", want[i], match.Award)
			}
			if i == 4 && match.Award.Reason != "ruling" {
				t.Fatal("missing administrative outcome")
			}
		})
	}
}

func TestLiveMatchAllowance(t *testing.T) {
	for _, tc := range []struct {
		wire  string
		value int64
	}{
		{"null", 0}, {"0", 0}, {"1", 1}, {"5", 5}, {"25", 25},
	} {
		t.Run(tc.wire, func(t *testing.T) {
			var catalog StatSchemaCatalog
			if err := json.Unmarshal([]byte(`{"liveSessions":`+tc.wire+`}`), &catalog); err != nil {
				t.Fatal(err)
			}
			if tc.wire == "null" {
				if catalog.LiveSessions != nil {
					t.Fatal("expected nil for an unlimited League")
				}
				return
			}
			if catalog.LiveSessions == nil || *catalog.LiveSessions != tc.value {
				t.Fatalf("got %+v, want a limit of %d", catalog, tc.value)
			}
		})
	}
}
