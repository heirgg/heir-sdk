package heir_test

import (
	"context"
	"errors"
	"fmt"
	"os"
	"time"

	heir "github.com/heirgg/heir-sdk/go"
)

// Only examples with expected output run. Examples that use live clients compile without making requests.

func ExampleMatchScorecard() {
	// In an integration, read Fixture.Assignment from League.Fixture.
	// A played result with an assignment requires each Game's published reference.
	assignment := heir.MatchAssignmentView{
		ID: "mixed-week-1", Sides: []string{"north", "south"}, WinsNeeded: 2, DefaultGamemode: "SKM",
		Games: []heir.AssignedGame{
			{Ref: "mixed-game-1", Gamemode: "SKM", Unit: heir.ScoreUnitRounds},
			{Ref: "mixed-game-2", Gamemode: "HPT", Unit: heir.ScoreUnitTicks},
			{Ref: "mixed-game-3", Gamemode: "SKM", Unit: heir.ScoreUnitRounds},
		},
	}
	scores := map[string][]int64{"mixed-game-1": {7, 3}, "mixed-game-2": {90, 150}, "mixed-game-3": {7, 4}}
	card := heir.MatchScorecard{ID: assignment.ID, Sides: assignment.Sides}
	for _, game := range assignment.Games {
		pair, ok := scores[game.Ref]
		if !ok {
			return
		}
		card.Games = append(card.Games, heir.ScorecardGame{
			Ref: game.Ref, Gamemode: game.Gamemode, Unit: game.Unit, Scores: pair,
		})
	}
	// Pass this request to League.ReportFixtureResult with a stable idempotency key.
	report := heir.FixtureResultRequest{
		WinnerRosterID: assignment.Sides[0], WinnerScore: 2, LoserScore: 1, Scorecard: &card,
	}
	for _, game := range report.Scorecard.Games {
		fmt.Println(game.Ref, game.Gamemode, game.Scores)
	}
	// Output:
	// mixed-game-1 SKM [7 3]
	// mixed-game-2 HPT [90 150]
	// mixed-game-3 SKM [7 4]
}

func ExampleClient_League() {
	ctx := context.Background()
	client := heir.NewClient(heir.WithAPIKey(os.Getenv("HEIR_API_KEY")))
	nacl := client.League("nacl")

	answer, err := nacl.Player(ctx, "mordhau", "A1B2C3D4E5F67890", &heir.PlayerQuery{Category: heir.CategoryCompetitive})
	if err != nil {
		var apiErr *heir.APIError
		if errors.As(err, &apiErr) && apiErr.IsRateLimited() {
			fmt.Println("wait", apiErr.RetryAfter)
		}
		return
	}
	if answer.Player != nil {
		fmt.Println(answer.Player.DisplayName)
	}
}

func ExamplePage_All() {
	ctx := context.Background()
	nacl := heir.NewClient(heir.WithAPIKey(os.Getenv("HEIR_API_KEY"))).League("nacl")
	first, err := nacl.Rosters(ctx, &heir.RostersQuery{Category: heir.CategoryCompetitive, PageSize: 50})
	if err != nil {
		return
	}
	for roster, err := range first.All(ctx) {
		if err != nil {
			return
		}
		fmt.Println(roster.Name, roster.TeamMMR)
	}
}

func ExampleStats_SubmitMatch() {
	ctx := context.Background()
	client := heir.NewClient(heir.WithAPIKey(os.Getenv("HEIR_API_KEY")))
	reference, gamemode, matchType := "lobby-42-2026-10-16-1900", "SKM", heir.MatchTypePug
	ada, brann, a, b := "A1B2C3D4E5F67890", "0F1E2D3C4B5A6978", "a", "b"
	n := func(v float64) *float64 { return &v }

	receipt, err := client.Stats.SubmitMatch(ctx, heir.HeirMatchFile{
		Format:    heir.HeirMatchFormatHeirMatchV1,
		Gamemode:  &heir.HeirMatchGamemode{Key: &gamemode},
		Type:      &matchType,
		Reference: &reference,
		StartedAt: time.Date(2026, 10, 16, 19, 0, 0, 0, time.UTC),
		Maps: []heir.HeirMatchMap{{
			Winner: &a, Score: &heir.HeirMatchScore{A: 7, B: 4},
			Players: []heir.HeirMatchPlayer{
				{Identity: &ada, Side: &a, Stats: map[string]*float64{"kills": n(18), "deaths": n(9), "score": n(2140)}},
				{Identity: &brann, Side: &b, Stats: map[string]*float64{"kills": n(11), "deaths": n(15), "score": n(1310)}},
			},
		}},
	})
	if err != nil {
		return
	}
	fmt.Println(receipt.Status, receipt.Problems)
}

func ExampleStats_BeginMatch() {
	ctx := context.Background()
	client := heir.NewClient(heir.WithAPIKey(os.Getenv("HEIR_API_KEY")))
	if _, err := client.Stats.BeginMatch(ctx, heir.BeginMatchRequest{MatchID: "lobby-42", StartedAt: time.Now().UnixMilli()}); err != nil {
		return
	}
	round := heir.RoundUnit{Index: 0, Players: []map[string]interface{}{{"playfabId": "A1B2C3D4E5F67890", "side": 0, "kills": 2, "deaths": 0, "teamKills": 0, "suicides": 0, "score": 240}}}
	units := heir.AppendUnitsRequest{Games: []heir.GameSubmission{{SchemaRef: "mordhau.skirmish@1", GameID: "map-1", Rounds: []heir.RoundUnit{round}}}}
	if _, err := client.Stats.AppendUnits(ctx, "lobby-42", units, heir.WithIdempotencyKey("lobby-42:map-1:round-0")); err != nil {
		return
	}
	if _, err := client.Stats.AppendUnits(ctx, "lobby-42", units, heir.DryRun()); err != nil {
		return
	}
	done, err := client.Stats.Finalize(ctx, "lobby-42")
	if err != nil {
		return
	}
	fmt.Println(done.Status, done.HeldForReview)
}

func ExampleMatchTemplate_ToMatchFile() {
	// In an integration, get this template from client.Stats.Gamemodes(ctx).
	template := heir.MatchTemplate{Format: heir.HeirMatchFormatHeirMatchV1}
	file := template.ToMatchFile()
	reference := "game-server-match-42"
	file.Reference = &reference
	file.StartedAt = time.Date(2026, 10, 30, 12, 0, 0, 0, time.UTC)
	fmt.Println(file.Format, *file.Reference, file.StartedAt.Format(time.RFC3339))
	// Add the match's players and results to file.Maps, then call client.Stats.SubmitMatch(ctx, file).
	// Output: heir-match-v1 game-server-match-42 2026-10-30T12:00:00Z
}
