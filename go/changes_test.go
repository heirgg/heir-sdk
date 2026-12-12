package heir

import (
	"context"
	"errors"
	"testing"
)

func TestLeagueChangeRetry(t *testing.T) {
	t.Parallel()
	h := newHarness([]step{respond(503, "{}"), respond(200, `{"fixtureId":"fixture"}`)}, WithAPIKey("fixture"))
	_, err := h.Client.League("example").ClearFixtureStream(context.Background(), "fixture")
	if err != nil {
		t.Fatal(err)
	}
	if h.api.calls() != 2 {
		t.Fatalf("expected two attempts, got %d", h.api.calls())
	}
	first := h.api.requests[0].Header.Get("Idempotency-Key")
	if first == "" || first != h.api.requests[1].Header.Get("Idempotency-Key") {
		t.Fatal("retry changed the submission key")
	}
	for _, body := range h.api.bodies {
		assertContractJSON(t, []byte(body), []byte(`{"streamUrl":null}`))
	}
}

func TestLeagueChangeRefusal(t *testing.T) {
	t.Parallel()
	h := newHarness([]step{respond(400, `{"status":"failed","error":"Fixture already played."}`)})
	_, err := h.Client.League("example").Change(context.Background(), "change")
	var refusal *APIError
	if !errors.As(err, &refusal) || refusal.Code != "failed" || refusal.Message != "Fixture already played." {
		t.Fatalf("expected the command refusal, got %v", err)
	}
}

func TestLeagueChangeRejectsDryRun(t *testing.T) {
	t.Parallel()
	h := newHarness([]step{})
	_, err := h.Client.League("example").CancelFixture(context.Background(), "fixture", DryRun())
	if err == nil || h.api.calls() != 0 {
		t.Fatal("unsupported dry run must stop before submission")
	}
}

func TestHistoricalStandings(t *testing.T) {
	t.Parallel()
	h := newHarness([]step{
		respond(200, `{"standings":[],"page":0,"pageSize":1,"hasMore":true,"nextToken":null}`),
		respond(200, `{"standings":[],"page":1,"pageSize":1,"hasMore":false,"nextToken":null}`),
	})
	season := 3
	first, err := h.Client.League("example").Standings(context.Background(), &StandingsQuery{Season: &season, PageSize: 1})
	if err != nil {
		t.Fatal(err)
	}
	second, err := first.Next(context.Background())
	if err != nil || second == nil || second.HasMore() {
		t.Fatalf("second page %v, error %v", second, err)
	}
	if q := h.api.requests[1].URL.Query(); q.Get("page") != "1" || q.Get("season") != "3" || q.Has("nextToken") {
		t.Fatalf("query %v", q)
	}
}
