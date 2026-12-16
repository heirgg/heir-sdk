package heir

import (
	"context"
	"net/url"
	"regexp"
	"strconv"
)

var leagueChangeKey = regexp.MustCompile("^[a-zA-Z0-9_.:-]{8,200}$")

// The same request options and key are reused on every transport retry.
func leagueWrite[T any](
	ctx context.Context,
	l *League,
	request call,
	options []RequestOption,
) (*T, error) {
	var opts requestOptions
	for _, option := range options {
		if option == nil {
			return nil, &ConfigError{Field: "requestOption", Message: "must not be nil"}
		}
		option(&opts)
	}
	if opts.dryRun {
		return nil, &ConfigError{Field: "dryRun", Message: "League changes do not support a dry run"}
	}
	if !opts.idempotencyKeySet {
		options = append(append([]RequestOption{}, options...), WithIdempotencyKey(NewIdempotencyKey()))
	} else if !leagueChangeKey.MatchString(opts.idempotencyKey) {
		return nil, &ConfigError{Field: "idempotencyKey", Message: "invalid League Idempotency-Key"}
	}
	request.idempotent = true
	var out T
	if err := l.client.do(ctx, request, &out, options...); err != nil {
		return nil, err
	}
	l.client.ClearCache()
	return &out, nil
}

// CreateFixture adds a fixture to a published schedule.
// Requires write scope. Reuse WithIdempotencyKey when retrying the same change.
func (l *League) CreateFixture(
	ctx context.Context,
	request FixtureCreateRequest,
	options ...RequestOption,
) (*FixtureChangeResponse, error) {
	return leagueWrite[FixtureChangeResponse](
		ctx,
		l,
		call{method: "POST", path: l.base + "/fixtures", body: request},
		options,
	)
}

// SchedulesQuery filters the Schedules response. Omit optional fields to use API defaults.
type SchedulesQuery struct {
	From      string
	To        string
	Page      int
	PageSize  int
	NextToken string
}

// Schedules reads a page of schedule weeks.
func (l *League) Schedules(
	ctx context.Context,
	query *SchedulesQuery,
	options ...RequestOption,
) (*Page[ScheduleWeek, *SchedulesResponse], error) {
	q := valueOf(query)
	values := listValues("", "", q.Page, q.PageSize, q.NextToken)
	if q.From != "" {
		values.Set("from", q.From)
	}
	if q.To != "" {
		values.Set("to", q.To)
	}
	page, err := get[SchedulesResponse](
		ctx,
		l,
		"/schedules",
		values,
		options,
	)
	if err != nil {
		return nil, err
	}
	next := func(ctx context.Context, token string) (*Page[ScheduleWeek, *SchedulesResponse], error) {
		continuation := q
		continuation.Page = 0
		continuation.NextToken = token
		return l.Schedules(ctx, &continuation, options...)
	}
	return newPage(
		page,
		page.Weeks,
		page.HasMore,
		page.NextToken,
		next,
	), nil
}

// ResultsQuery filters the Results response. Omit optional fields to use API defaults.
type ResultsQuery struct {
	From     string
	To       string
	RosterID string
	Season   *int
	Order    string
	Page     int
	PageSize int
}

// Results reads a numbered page of official results.
func (l *League) Results(
	ctx context.Context,
	query *ResultsQuery,
	options ...RequestOption,
) (*ResultsResponse, error) {
	q := valueOf(query)
	values := listValues("", "", q.Page, q.PageSize, "")
	if q.From != "" {
		values.Set("from", q.From)
	}
	if q.To != "" {
		values.Set("to", q.To)
	}
	if q.RosterID != "" {
		values.Set("rosterId", q.RosterID)
	}
	if q.Season != nil {
		values.Set("season", strconv.Itoa(*q.Season))
	}
	if q.Order != "" {
		values.Set("order", q.Order)
	}
	return get[ResultsResponse](
		ctx,
		l,
		"/results",
		values,
		options,
	)
}

// Seasons reads the League Seasons, newest first.
func (l *League) Seasons(
	ctx context.Context,
	options ...RequestOption,
) (*SeasonsResponse, error) {
	return get[SeasonsResponse](
		ctx,
		l,
		"/seasons",
		nil,
		options,
	)
}

// MembersQuery filters the Members response. Omit optional fields to use API defaults.
type MembersQuery struct {
	FreeAgent *bool
	Page      int
	PageSize  int
}

// Members reads a numbered page of Members.
func (l *League) Members(
	ctx context.Context,
	query *MembersQuery,
	options ...RequestOption,
) (*MembersResponse, error) {
	q := valueOf(query)
	values := listValues("", "", q.Page, q.PageSize, "")
	if q.FreeAgent != nil {
		values.Set("freeAgent", strconv.FormatBool(*q.FreeAgent))
	}
	return get[MembersResponse](
		ctx,
		l,
		"/members",
		values,
		options,
	)
}

// Live reads the current live Match.
func (l *League) Live(
	ctx context.Context,
	options ...RequestOption,
) (*LiveResponse, error) {
	return get[LiveResponse](
		ctx,
		l,
		"/live",
		nil,
		options,
	)
}

// Honours reads past champions.
func (l *League) Honours(
	ctx context.Context,
	options ...RequestOption,
) (*HonoursResponse, error) {
	return get[HonoursResponse](
		ctx,
		l,
		"/honours",
		nil,
		options,
	)
}

// PlayerRatingHistoryQuery filters the PlayerRatingHistory response. Omit optional fields to use API defaults.
type PlayerRatingHistoryQuery struct {
	Gamemode string
}

// PlayerRatingHistory reads rating history for one linked identity.
func (l *League) PlayerRatingHistory(
	ctx context.Context,
	credential string,
	identifier string,
	query *PlayerRatingHistoryQuery,
	options ...RequestOption,
) (*RatingHistoryResponse, error) {
	if invalidSegment(credential) || invalidSegment(identifier) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	path := "/players/" + url.PathEscape(credential) + "/" + url.PathEscape(identifier) + "/rating-history"
	q := valueOf(query)
	values := url.Values{}
	if q.Gamemode != "" {
		values.Set("gamemode", q.Gamemode)
	}
	return get[RatingHistoryResponse](
		ctx,
		l,
		path,
		values,
		options,
	)
}

// TournamentsQuery filters the Tournaments response. Omit optional fields to use API defaults.
type TournamentsQuery struct {
	Status   FixtureStatus
	From     string
	To       string
	Page     int
	PageSize int
}

// Tournaments reads a numbered page of tournaments.
func (l *League) Tournaments(
	ctx context.Context,
	query *TournamentsQuery,
	options ...RequestOption,
) (*TournamentsResponse, error) {
	q := valueOf(query)
	values := listValues("", "", q.Page, q.PageSize, "")
	if q.Status != "" {
		values.Set("status", string(q.Status))
	}
	if q.From != "" {
		values.Set("from", q.From)
	}
	if q.To != "" {
		values.Set("to", q.To)
	}
	return get[TournamentsResponse](
		ctx,
		l,
		"/tournaments",
		values,
		options,
	)
}

// Tournament reads tournament details and rules.
func (l *League) Tournament(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*TournamentResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return get[TournamentResponse](
		ctx,
		l,
		"/tournaments/"+url.PathEscape(id),
		nil,
		options,
	)
}

// TournamentParticipants lists entries and lineups.
func (l *League) TournamentParticipants(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*TournamentParticipantsResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return get[TournamentParticipantsResponse](
		ctx,
		l,
		"/tournaments/"+url.PathEscape(id)+"/participants",
		nil,
		options,
	)
}

// AddTournamentParticipant submits a tournament entry. Poll Change while queued.
// Requires write scope. Reuse WithIdempotencyKey when retrying the same change.
func (l *League) AddTournamentParticipant(
	ctx context.Context,
	id string,
	request TournamentParticipantCreateRequest,
	options ...RequestOption,
) (*ChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return leagueWrite[ChangeResponse](
		ctx,
		l,
		call{method: "POST", path: l.base + "/tournaments/" + url.PathEscape(id) + "/participants", body: request},
		options,
	)
}

// TournamentMatches lists the tournament matches.
func (l *League) TournamentMatches(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*TournamentMatchesResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return get[TournamentMatchesResponse](
		ctx,
		l,
		"/tournaments/"+url.PathEscape(id)+"/matches",
		nil,
		options,
	)
}

// TournamentStandings reads standings by stage and group.
// Keep optional exact points and tiebreaks as decimal strings.
func (l *League) TournamentStandings(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*TournamentStandingsResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return get[TournamentStandingsResponse](
		ctx,
		l,
		"/tournaments/"+url.PathEscape(id)+"/standings",
		nil,
		options,
	)
}

// TournamentPlacements reads the final placements.
func (l *League) TournamentPlacements(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*TournamentPlacementsResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return get[TournamentPlacementsResponse](
		ctx,
		l,
		"/tournaments/"+url.PathEscape(id)+"/placements",
		nil,
		options,
	)
}

// UpdateFixture moves a fixture or changes its stream link.
// Requires write scope. Reuse WithIdempotencyKey when retrying the same change.
func (l *League) UpdateFixture(
	ctx context.Context,
	id string,
	request FixtureUpdateRequest,
	options ...RequestOption,
) (*FixtureChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return leagueWrite[FixtureChangeResponse](
		ctx,
		l,
		call{method: "PATCH", path: l.base + "/fixtures/" + url.PathEscape(id), body: request},
		options,
	)
}

// CancelFixture cancels the scheduled fixture.
// Requires write scope. Reuse WithIdempotencyKey when retrying the same change.
func (l *League) CancelFixture(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*FixtureChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return leagueWrite[FixtureChangeResponse](
		ctx,
		l,
		call{method: "DELETE", path: l.base + "/fixtures/" + url.PathEscape(id)},
		options,
	)
}

// ExportDataQuery filters the ExportData response. Omit optional fields to use API defaults.
type ExportDataQuery struct {
	TournamentID string
	Gamemode     string
}

// ExportData returns the JSON export rows. Requires a key with read scope.
func (l *League) ExportData(
	ctx context.Context,
	dataset string,
	query *ExportDataQuery,
	options ...RequestOption,
) ([]map[string]any, error) {
	if invalidSegment(dataset) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	q := valueOf(query)
	values := url.Values{}
	values.Set("format", "json")
	if q.TournamentID != "" {
		values.Set("tournamentId", q.TournamentID)
	}
	if q.Gamemode != "" {
		values.Set("gamemode", q.Gamemode)
	}
	rows, err := get[[]map[string]any](
		ctx,
		l,
		"/exports/"+url.PathEscape(dataset),
		values,
		options,
	)
	if err != nil {
		return nil, err
	}
	return *rows, nil
}

// ReportFixtureResult reports a result or forfeit. Poll Change while queued.
// Requires write scope. Reuse WithIdempotencyKey when retrying the same change.
// For played results, copy any Fixture assignment into a scorecard in side order.
// The key must cover each Game.
func (l *League) ReportFixtureResult(
	ctx context.Context,
	id string,
	request FixtureResultRequest,
	options ...RequestOption,
) (*ChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	return leagueWrite[ChangeResponse](
		ctx,
		l,
		call{method: "POST", path: l.base + "/fixtures/" + url.PathEscape(id) + "/result", body: request},
		options,
	)
}

// Change reads an accepted operation using its original write key.
func (l *League) Change(
	ctx context.Context,
	id string,
	options ...RequestOption,
) (*ChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "path", Message: "invalid League path parameter"}
	}
	result, err := get[ChangeResponse](
		ctx,
		l,
		"/changes/"+url.PathEscape(id),
		nil,
		append(append([]RequestOption{}, options...), NoCache()),
	)
	if err == nil && result.Status == "completed" {
		l.client.ClearCache()
	}
	return result, err
}

func invalidSegment(s string) bool { return s == "" || s == "." || s == ".." }

// ClearFixtureStream clears the URL with an explicit JSON null. An omitted URL leaves it unchanged.
func (l *League) ClearFixtureStream(ctx context.Context, id string, options ...RequestOption) (*FixtureChangeResponse, error) {
	if invalidSegment(id) {
		return nil, &ConfigError{Field: "id", Message: "invalid fixture ID"}
	}
	return leagueWrite[FixtureChangeResponse](
		ctx,
		l,
		call{method: "PATCH", path: l.base + "/fixtures/" + url.PathEscape(id), body: map[string]any{"streamUrl": nil}},
		options,
	)
}
