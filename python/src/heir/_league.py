"""League operations for synchronous and asynchronous clients."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import quote

from pydantic import RootModel

from ._errors import HeirInputError
from ._pagination import AsyncPage, Page
from ._stats import new_idempotency_key
from ._transport import Call, RequestOptions, validate_request
from ._types import Category, FixtureStatus, Metric
from .models import (
    ChangeResponse,
    EligibilityRequest,
    EligibilityResponse,
    Fixture,
    FixtureChangeResponse,
    FixtureCreateRequest,
    FixtureResponse,
    FixtureResultRequest,
    FixturesResponse,
    FixtureUpdateRequest,
    HonoursResponse,
    InventoryBatchRequest,
    InventoryBatchResponse,
    InventoryResponse,
    LeaderboardEntry,
    LeaderboardResponse,
    LeagueConfigResponse,
    LeagueItemsResponse,
    LiveResponse,
    MatchResponse,
    MembersResponse,
    PlayerLookupRequest,
    PlayerLookupResponse,
    PlayerMatch,
    PlayerMatchesResponse,
    PlayerResponse,
    PlayerStatsResponse,
    RatingHistoryResponse,
    ResultsResponse,
    Roster,
    RosterResponse,
    RostersResponse,
    SchedulesResponse,
    ScheduleWeek,
    SeasonsResponse,
    Standing,
    StandingsResponse,
    TournamentMatchesResponse,
    TournamentParticipantCreateRequest,
    TournamentParticipantsResponse,
    TournamentPlacementsResponse,
    TournamentResponse,
    TournamentsResponse,
    TournamentStandingsResponse,
)

if TYPE_CHECKING:
    from ._client import AsyncHeir, Heir


def _segment(value: str) -> str:
    if not isinstance(value, str) or not value or value in {".", ".."}:
        raise HeirInputError("URL path parameters must be non-empty strings other than '.' or '..'")
    return quote(value, safe="")


def _list_query(
    *,
    category: str | None = None,
    gamemode: str | None = None,
    page: int | None,
    page_size: int | None,
    next_token: str | None,
    **extra: str | int | None,
) -> dict[str, str | int | None]:
    """The parameters every list shares. `page` cannot be combined with a token."""
    return {
        "category": category,
        "gamemode": gamemode,
        **extra,
        "page": None if next_token else page,
        "pageSize": page_size,
        "nextToken": next_token,
    }


def _page_options(options: RequestOptions | None) -> RequestOptions | None:
    """Keep continuation headers independent of later edits by the caller."""
    if options is None:
        return None
    return RequestOptions(headers=dict(options.headers) if options.headers else None, no_cache=options.no_cache)


class _ExportRows(RootModel[list[dict[str, Any]]]):
    pass


class _LeagueCalls:
    """Builds the calls; the two clients only send them."""

    #: The League as it was named: its vanity name or Discord server ID.
    ref: str

    def __init__(self, ref: str) -> None:
        self.ref = ref
        self._base = "/public/v1/leagues/" + _segment(ref)

    def _get(self, path: str, query: dict[str, str | int | None] | None = None, *, cacheable: bool = True) -> Call:
        return Call("GET", self._base + path, query=query, idempotent=True, cacheable=cacheable)

    def _post(self, path: str, body: Any) -> Call:
        # These POSTs read and never write, so they are safe to send again; the API does not cache them.
        return Call("POST", self._base + path, body=body, idempotent=True, cacheable=False)

    def _write(self, method: Literal["POST", "PATCH", "DELETE"], path: str, body: Any, key: str | None) -> Call:
        if key is not None and (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{8,200}", key)):
            raise HeirInputError("Invalid League Idempotency-Key")
        return Call(
            method,
            self._base + path,
            body=body,
            idempotent=True,
            idempotency_key=key or new_idempotency_key(),
            invalidate_cache=True,
        )

    def _players(self, credential: str, identifier: str, tail: str = "") -> str:
        return f"/players/{_segment(credential)}/{_segment(identifier)}{tail}"


class League(_LeagueCalls):
    """One League's reads, exports and changes.

    Public reads need no key. With the League's own developer key they draw on
    the plan's allowance instead of the per-address limit. Get one from ``Heir.league("nacl")``, by vanity name or
    Discord server ID.
    """

    def __init__(self, client: Heir, ref: str) -> None:
        super().__init__(ref)
        self._client = client

    def player(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerResponse:
        """One current Member by linked game account, for nameplates and player cards. ``player`` is None for an unknown
        or departed identity.
        """
        return self._client._send(
            self._get(self._players(credential, identifier), {"category": category, "gamemode": gamemode}),
            PlayerResponse,
            options,
        )

    def lookup_players(
        self,
        credential: str,
        identifiers: list[str],
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerLookupResponse:
        """Up to 100 game accounts at once, each answered in order, including duplicates and unavailable identities."""
        request = validate_request(
            PlayerLookupRequest,
            dict(credential=credential, identifiers=identifiers, **_set(category=category, gamemode=gamemode)),
        )
        return self._client._send(self._post("/players/lookup", request), PlayerLookupResponse, options)

    def player_stats(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerStatsResponse:
        """The Player's League win/loss record and stored performance totals for the scope."""
        return self._client._send(
            self._get(self._players(credential, identifier, "/stats"), {"category": category, "gamemode": gamemode}),
            PlayerStatsResponse,
            options,
        )

    def player_matches(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[PlayerMatch, PlayerMatchesResponse]:
        """The Player's rated results and MMR changes, newest first."""
        body = self._client._send(
            self._get(
                self._players(credential, identifier, "/matches"),
                _list_query(
                    category=category, gamemode=gamemode, page=page, page_size=page_size, next_token=next_token
                ),
            ),
            PlayerMatchesResponse,
            options,
        )
        return Page(
            body,
            body.matches,
            body.has_more,
            body.next_token,
            lambda token: self.player_matches(
                credential,
                identifier,
                category=category,
                gamemode=gamemode,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    def rosters(
        self,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[Roster, RostersResponse]:
        """Active Rosters with their Team tags, logos, captain and Team MMR."""
        body = self._client._send(
            self._get(
                "/rosters",
                _list_query(
                    category=category, gamemode=gamemode, page=page, page_size=page_size, next_token=next_token
                ),
            ),
            RostersResponse,
            options,
        )
        return Page(
            body,
            body.rosters,
            body.has_more,
            body.next_token,
            lambda token: self.rosters(
                category=category, gamemode=gamemode, page_size=page_size, next_token=token, options=options
            ),
        )

    def roster(
        self,
        id: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> RosterResponse:
        """One active Roster and its seated Members."""
        return self._client._send(
            self._get(f"/rosters/{_segment(id)}", {"category": category, "gamemode": gamemode}), RosterResponse, options
        )

    def leaderboard(
        self,
        *,
        metric: Metric | None = None,
        stat: str | None = None,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[LeaderboardEntry, LeaderboardResponse]:
        """Current Members ordered by MMR, Heir Rating, wins or losses.

        A five-minute snapshot; ``body.snapshot_at`` says which.
        """
        body = self._client._send(
            self._get(
                "/leaderboards",
                _list_query(
                    category=category,
                    gamemode=gamemode,
                    metric=metric,
                    stat=stat,
                    page=page,
                    page_size=page_size,
                    next_token=next_token,
                ),
            ),
            LeaderboardResponse,
            options,
        )
        return Page(
            body,
            body.entries,
            body.has_more,
            body.next_token,
            lambda token: self.leaderboard(
                metric=metric,
                stat=stat,
                category=category,
                gamemode=gamemode,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    def standings(
        self,
        *,
        season: int | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[Standing, StandingsResponse]:
        """Standings for one Season. Past Seasons use numbered pages when no cursor is returned."""
        options = _page_options(options)
        body = self._client._send(
            self._get("/standings", _list_query(season=season, page=page, page_size=page_size, next_token=next_token)),
            StandingsResponse,
            options,
        )
        next_page = body.page + 1
        return Page(
            body,
            body.standings,
            body.has_more,
            body.next_token,
            lambda token: self.standings(season=season, page_size=page_size, next_token=token, options=options),
            (lambda: self.standings(season=season, page=next_page, page_size=page_size, options=options))
            if season is not None and body.next_token is None
            else None,
        )

    def fixtures(
        self,
        *,
        status: FixtureStatus | None = None,
        from_: str | None = None,
        to: str | None = None,
        week: str | None = None,
        roster_id: str | None = None,
        order: Literal["asc", "desc"] | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[Fixture, FixturesResponse]:
        """Fixtures in scheduled-time order.

        Without ``status``, week/date filters include all statuses; otherwise
        only scheduled fixtures are returned.
        """
        body = self._client._send(
            self._get(
                "/fixtures",
                _list_query(
                    status=status,
                    **{"from": from_},
                    to=to,
                    week=week,
                    rosterId=roster_id,
                    order=order,
                    page=page,
                    page_size=page_size,
                    next_token=next_token,
                ),
            ),
            FixturesResponse,
            options,
        )
        return Page(
            body,
            body.fixtures,
            body.has_more,
            body.next_token,
            lambda token: self.fixtures(
                status=status,
                from_=from_,
                to=to,
                week=week,
                roster_id=roster_id,
                order=order,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    def fixture(self, id: str, *, options: RequestOptions | None = None) -> FixtureResponse:
        """One fixture: its Rosters, time, status, stream link and recorded result."""
        return self._client._send(self._get(f"/fixtures/{_segment(id)}"), FixtureResponse, options)

    def match(self, id: str, *, options: RequestOptions | None = None) -> MatchResponse:
        """An official result or approved recording by UUID."""
        return self._client._send(self._get(f"/matches/{_segment(id)}"), MatchResponse, options)

    def config(self, *, options: RequestOptions | None = None) -> LeagueConfigResponse:
        """Game credentials, active gamemodes, rating categories, rank definitions and batch limits."""
        return self._client._send(self._get("/config"), LeagueConfigResponse, options)

    def check_eligibility(
        self,
        credential: str,
        identifiers: list[str],
        *,
        fixture_id: str,
        roster_id: str,
        gamemode: str,
        options: RequestOptions | None = None,
    ) -> EligibilityResponse:
        """Check up to 100 game accounts against a fixture and one of its Rosters.

        Requires the League's developer key with the gamemode granted. Advisory: it reserves no seats. Call it from
        your server.
        """
        request = validate_request(
            EligibilityRequest,
            dict(
                credential=credential,
                identifiers=identifiers,
                fixture_id=fixture_id,
                roster_id=roster_id,
                gamemode=gamemode,
            ),
        )
        return self._client._send(self._post("/eligibility/check", request), EligibilityResponse, options)

    def inventory(
        self, credential: str, identifier: str, *, item: str | None = None, options: RequestOptions | None = None
    ) -> InventoryResponse:
        """The items one game account's owner holds in the League's shop right now. An empty list is a normal answer."""
        return self._client._send(
            self._get(f"/inventory/{_segment(credential)}/{_segment(identifier)}", {"item": item}),
            InventoryResponse,
            options,
        )

    def inventories(
        self, credential: str, identifiers: list[str], *, item: str | None = None, options: RequestOptions | None = None
    ) -> InventoryBatchResponse:
        """The same for up to 100 game accounts at once, such as everyone on a server. Not cached."""
        request = validate_request(InventoryBatchRequest, dict(identifiers=identifiers, **_set(item=item)))
        return self._client._send(
            self._post(f"/inventory/{_segment(credential)}", request), InventoryBatchResponse, options
        )

    def create_fixture(
        self,
        request: FixtureCreateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> FixtureChangeResponse:
        """Add a fixture to a published week.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return self._client._send(
            self._write(
                "POST",
                "/fixtures",
                request
                if isinstance(request, FixtureCreateRequest)
                else validate_request(FixtureCreateRequest, request),
                idempotency_key,
            ),
            FixtureChangeResponse,
            options,
        )

    def schedules(
        self,
        *,
        from_: str | None = None,
        to: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> Page[ScheduleWeek, SchedulesResponse]:
        """Published weeks, newest first. Iterate to fetch subsequent weeks with the same date filters."""
        options = _page_options(options)
        body = self._client._send(
            self._get(
                "/schedules",
                _list_query(page=page, page_size=page_size, next_token=next_token, to=to, **{"from": from_}),
            ),
            SchedulesResponse,
            options,
        )
        return Page(
            body,
            body.weeks,
            body.has_more,
            body.next_token,
            lambda token: self.schedules(from_=from_, to=to, page_size=page_size, next_token=token, options=options),
        )

    def results(
        self,
        *,
        from_: str | None = None,
        to: str | None = None,
        roster_id: str | None = None,
        season: int | None = None,
        order: Literal["asc", "desc"] | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> ResultsResponse:
        """Read a numbered page of official results."""
        return self._client._send(
            self._get(
                "/results",
                {
                    "from": from_,
                    "to": to,
                    "rosterId": roster_id,
                    "season": season,
                    "order": order,
                    "page": page,
                    "pageSize": page_size,
                },
            ),
            ResultsResponse,
            options,
        )

    def seasons(self, *, options: RequestOptions | None = None) -> SeasonsResponse:
        """List Seasons starting with the current one."""
        return self._client._send(self._get("/seasons"), SeasonsResponse, options)

    def members(
        self,
        *,
        free_agent: bool | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> MembersResponse:
        """Read a numbered page of Members, optionally filtered by Free Agent status."""
        return self._client._send(
            self._get(
                "/members",
                {
                    "freeAgent": str(free_agent).lower() if free_agent is not None else None,
                    "page": page,
                    "pageSize": page_size,
                },
            ),
            MembersResponse,
            options,
        )

    def live(self, *, options: RequestOptions | None = None) -> LiveResponse:
        """Read current live match details."""
        return self._client._send(self._get("/live"), LiveResponse, options)

    def honours(self, *, options: RequestOptions | None = None) -> HonoursResponse:
        """Read past champions."""
        return self._client._send(self._get("/honours"), HonoursResponse, options)

    def player_rating_history(
        self, credential: str, identifier: str, *, gamemode: str | None = None, options: RequestOptions | None = None
    ) -> RatingHistoryResponse:
        """Read rating history for one game identity."""
        return self._client._send(
            self._get(f"/players/{_segment(credential)}/{_segment(identifier)}/rating-history", {"gamemode": gamemode}),
            RatingHistoryResponse,
            options,
        )

    def tournaments(
        self,
        *,
        status: FixtureStatus | None = None,
        from_: str | None = None,
        to: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> TournamentsResponse:
        """Read a numbered page of public tournaments."""
        return self._client._send(
            self._get("/tournaments", {"status": status, "from": from_, "to": to, "page": page, "pageSize": page_size}),
            TournamentsResponse,
            options,
        )

    def tournament(self, id: str, *, options: RequestOptions | None = None) -> TournamentResponse:
        """Read tournament details and rules."""
        return self._client._send(self._get(f"/tournaments/{_segment(id)}"), TournamentResponse, options)

    def tournament_participants(
        self, id: str, *, options: RequestOptions | None = None
    ) -> TournamentParticipantsResponse:
        """List tournament entries and lineups."""
        return self._client._send(
            self._get(f"/tournaments/{_segment(id)}/participants"), TournamentParticipantsResponse, options
        )

    def add_tournament_participant(
        self,
        id: str,
        request: TournamentParticipantCreateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> ChangeResponse:
        """Submit a tournament entry. Poll change with the returned ID while queued.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return self._client._send(
            self._write(
                "POST",
                f"/tournaments/{_segment(id)}/participants",
                request
                if isinstance(request, TournamentParticipantCreateRequest)
                else validate_request(TournamentParticipantCreateRequest, request),
                idempotency_key,
            ),
            ChangeResponse,
            options,
        )

    def tournament_matches(self, id: str, *, options: RequestOptions | None = None) -> TournamentMatchesResponse:
        """Read tournament matches."""
        return self._client._send(self._get(f"/tournaments/{_segment(id)}/matches"), TournamentMatchesResponse, options)

    def tournament_standings(self, id: str, *, options: RequestOptions | None = None) -> TournamentStandingsResponse:
        """Read standings by stage and group. Keep optional exact points and tiebreaks as decimal strings."""
        return self._client._send(
            self._get(f"/tournaments/{_segment(id)}/standings"), TournamentStandingsResponse, options
        )

    def tournament_placements(self, id: str, *, options: RequestOptions | None = None) -> TournamentPlacementsResponse:
        """Read final tournament placements."""
        return self._client._send(
            self._get(f"/tournaments/{_segment(id)}/placements"), TournamentPlacementsResponse, options
        )

    def update_fixture(
        self,
        id: str,
        request: FixtureUpdateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> FixtureChangeResponse:
        """Move a fixture or change its stream link. Set streamUrl to null to clear it.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return self._client._send(
            self._write(
                "PATCH",
                f"/fixtures/{_segment(id)}",
                request
                if isinstance(request, FixtureUpdateRequest)
                else validate_request(FixtureUpdateRequest, request),
                idempotency_key,
            ),
            FixtureChangeResponse,
            options,
        )

    def cancel_fixture(
        self, id: str, *, idempotency_key: str | None = None, options: RequestOptions | None = None
    ) -> FixtureChangeResponse:
        """Cancel a fixture and its scheduled Match.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return self._client._send(
            self._write("DELETE", f"/fixtures/{_segment(id)}", None, idempotency_key), FixtureChangeResponse, options
        )

    def export_data(
        self,
        dataset: str,
        *,
        tournament_id: str | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> list[dict[str, Any]]:
        """Read the JSON export as a list of rows. Requires a key with read scope."""
        return (
            self._client._send(
                self._get(
                    f"/exports/{_segment(dataset)}",
                    {"format": "json", "tournamentId": tournament_id, "gamemode": gamemode},
                    cacheable=False,
                ),
                _ExportRows,
                options,
            )
        ).root

    def report_fixture_result(
        self,
        id: str,
        request: FixtureResultRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> ChangeResponse:
        """Report a result or forfeit. Poll change with the returned ID while queued.

        Requires write scope. Retain the same idempotency_key on retries.
        For played results, copy any Fixture assignment into a scorecard in side order.
        The key must cover each Game.
        """
        return self._client._send(
            self._write(
                "POST",
                f"/fixtures/{_segment(id)}/result",
                request
                if isinstance(request, FixtureResultRequest)
                else validate_request(FixtureResultRequest, request),
                idempotency_key,
            ),
            ChangeResponse,
            options,
        )

    def change(self, id: str, *, options: RequestOptions | None = None) -> ChangeResponse:
        """Read a queued change with the same write key that submitted it."""
        result = self._client._send(self._get(f"/changes/{_segment(id)}", cacheable=False), ChangeResponse, options)
        if result.status == "completed":
            self._client.clear_cache()
        return result

    def items(self, *, options: RequestOptions | None = None) -> LeagueItemsResponse:
        """Every item the League's shop knows, and the kinds of game account its inventory calls accept."""
        return self._client._send(self._get("/items"), LeagueItemsResponse, options)


class AsyncLeague(_LeagueCalls):
    """One League's public reads, from an ``AsyncHeir``. See ``League`` for what each read answers."""

    def __init__(self, client: AsyncHeir, ref: str) -> None:
        super().__init__(ref)
        self._client = client

    async def player(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerResponse:
        return await self._client._send(
            self._get(self._players(credential, identifier), {"category": category, "gamemode": gamemode}),
            PlayerResponse,
            options,
        )

    async def lookup_players(
        self,
        credential: str,
        identifiers: list[str],
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerLookupResponse:
        request = validate_request(
            PlayerLookupRequest,
            dict(credential=credential, identifiers=identifiers, **_set(category=category, gamemode=gamemode)),
        )
        return await self._client._send(self._post("/players/lookup", request), PlayerLookupResponse, options)

    async def player_stats(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> PlayerStatsResponse:
        return await self._client._send(
            self._get(self._players(credential, identifier, "/stats"), {"category": category, "gamemode": gamemode}),
            PlayerStatsResponse,
            options,
        )

    async def player_matches(
        self,
        credential: str,
        identifier: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[PlayerMatch, PlayerMatchesResponse]:
        body = await self._client._send(
            self._get(
                self._players(credential, identifier, "/matches"),
                _list_query(
                    category=category, gamemode=gamemode, page=page, page_size=page_size, next_token=next_token
                ),
            ),
            PlayerMatchesResponse,
            options,
        )
        return AsyncPage(
            body,
            body.matches,
            body.has_more,
            body.next_token,
            lambda token: self.player_matches(
                credential,
                identifier,
                category=category,
                gamemode=gamemode,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    async def rosters(
        self,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[Roster, RostersResponse]:
        body = await self._client._send(
            self._get(
                "/rosters",
                _list_query(
                    category=category, gamemode=gamemode, page=page, page_size=page_size, next_token=next_token
                ),
            ),
            RostersResponse,
            options,
        )
        return AsyncPage(
            body,
            body.rosters,
            body.has_more,
            body.next_token,
            lambda token: self.rosters(
                category=category, gamemode=gamemode, page_size=page_size, next_token=token, options=options
            ),
        )

    async def roster(
        self,
        id: str,
        *,
        category: Category | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> RosterResponse:
        return await self._client._send(
            self._get(f"/rosters/{_segment(id)}", {"category": category, "gamemode": gamemode}), RosterResponse, options
        )

    async def leaderboard(
        self,
        *,
        metric: Metric | None = None,
        stat: str | None = None,
        category: Category | None = None,
        gamemode: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[LeaderboardEntry, LeaderboardResponse]:
        body = await self._client._send(
            self._get(
                "/leaderboards",
                _list_query(
                    category=category,
                    gamemode=gamemode,
                    metric=metric,
                    stat=stat,
                    page=page,
                    page_size=page_size,
                    next_token=next_token,
                ),
            ),
            LeaderboardResponse,
            options,
        )
        return AsyncPage(
            body,
            body.entries,
            body.has_more,
            body.next_token,
            lambda token: self.leaderboard(
                metric=metric,
                stat=stat,
                category=category,
                gamemode=gamemode,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    async def standings(
        self,
        *,
        season: int | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[Standing, StandingsResponse]:
        """Standings for one Season. Past Seasons use numbered pages when no cursor is returned."""
        options = _page_options(options)
        body = await self._client._send(
            self._get("/standings", _list_query(season=season, page=page, page_size=page_size, next_token=next_token)),
            StandingsResponse,
            options,
        )
        next_page = body.page + 1
        return AsyncPage(
            body,
            body.standings,
            body.has_more,
            body.next_token,
            lambda token: self.standings(season=season, page_size=page_size, next_token=token, options=options),
            (lambda: self.standings(season=season, page=next_page, page_size=page_size, options=options))
            if season is not None and body.next_token is None
            else None,
        )

    async def fixtures(
        self,
        *,
        status: FixtureStatus | None = None,
        from_: str | None = None,
        to: str | None = None,
        week: str | None = None,
        roster_id: str | None = None,
        order: Literal["asc", "desc"] | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[Fixture, FixturesResponse]:
        body = await self._client._send(
            self._get(
                "/fixtures",
                _list_query(
                    status=status,
                    **{"from": from_},
                    to=to,
                    week=week,
                    rosterId=roster_id,
                    order=order,
                    page=page,
                    page_size=page_size,
                    next_token=next_token,
                ),
            ),
            FixturesResponse,
            options,
        )
        return AsyncPage(
            body,
            body.fixtures,
            body.has_more,
            body.next_token,
            lambda token: self.fixtures(
                status=status,
                from_=from_,
                to=to,
                week=week,
                roster_id=roster_id,
                order=order,
                page_size=page_size,
                next_token=token,
                options=options,
            ),
        )

    async def fixture(self, id: str, *, options: RequestOptions | None = None) -> FixtureResponse:
        return await self._client._send(self._get(f"/fixtures/{_segment(id)}"), FixtureResponse, options)

    async def match(self, id: str, *, options: RequestOptions | None = None) -> MatchResponse:
        return await self._client._send(self._get(f"/matches/{_segment(id)}"), MatchResponse, options)

    async def config(self, *, options: RequestOptions | None = None) -> LeagueConfigResponse:
        return await self._client._send(self._get("/config"), LeagueConfigResponse, options)

    async def check_eligibility(
        self,
        credential: str,
        identifiers: list[str],
        *,
        fixture_id: str,
        roster_id: str,
        gamemode: str,
        options: RequestOptions | None = None,
    ) -> EligibilityResponse:
        request = validate_request(
            EligibilityRequest,
            dict(
                credential=credential,
                identifiers=identifiers,
                fixture_id=fixture_id,
                roster_id=roster_id,
                gamemode=gamemode,
            ),
        )
        return await self._client._send(self._post("/eligibility/check", request), EligibilityResponse, options)

    async def inventory(
        self, credential: str, identifier: str, *, item: str | None = None, options: RequestOptions | None = None
    ) -> InventoryResponse:
        return await self._client._send(
            self._get(f"/inventory/{_segment(credential)}/{_segment(identifier)}", {"item": item}),
            InventoryResponse,
            options,
        )

    async def inventories(
        self, credential: str, identifiers: list[str], *, item: str | None = None, options: RequestOptions | None = None
    ) -> InventoryBatchResponse:
        request = validate_request(InventoryBatchRequest, dict(identifiers=identifiers, **_set(item=item)))
        return await self._client._send(
            self._post(f"/inventory/{_segment(credential)}", request), InventoryBatchResponse, options
        )

    async def create_fixture(
        self,
        request: FixtureCreateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> FixtureChangeResponse:
        """Add a fixture to a published week.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return await self._client._send(
            self._write(
                "POST",
                "/fixtures",
                request
                if isinstance(request, FixtureCreateRequest)
                else validate_request(FixtureCreateRequest, request),
                idempotency_key,
            ),
            FixtureChangeResponse,
            options,
        )

    async def schedules(
        self,
        *,
        from_: str | None = None,
        to: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        next_token: str | None = None,
        options: RequestOptions | None = None,
    ) -> AsyncPage[ScheduleWeek, SchedulesResponse]:
        """Published weeks, newest first. Iterate to fetch subsequent weeks with the same date filters."""
        options = _page_options(options)
        body = await self._client._send(
            self._get(
                "/schedules",
                _list_query(page=page, page_size=page_size, next_token=next_token, to=to, **{"from": from_}),
            ),
            SchedulesResponse,
            options,
        )
        return AsyncPage(
            body,
            body.weeks,
            body.has_more,
            body.next_token,
            lambda token: self.schedules(from_=from_, to=to, page_size=page_size, next_token=token, options=options),
        )

    async def results(
        self,
        *,
        from_: str | None = None,
        to: str | None = None,
        roster_id: str | None = None,
        season: int | None = None,
        order: Literal["asc", "desc"] | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> ResultsResponse:
        """Read a numbered page of official results."""
        return await self._client._send(
            self._get(
                "/results",
                {
                    "from": from_,
                    "to": to,
                    "rosterId": roster_id,
                    "season": season,
                    "order": order,
                    "page": page,
                    "pageSize": page_size,
                },
            ),
            ResultsResponse,
            options,
        )

    async def seasons(self, *, options: RequestOptions | None = None) -> SeasonsResponse:
        """List Seasons starting with the current one."""
        return await self._client._send(self._get("/seasons"), SeasonsResponse, options)

    async def members(
        self,
        *,
        free_agent: bool | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> MembersResponse:
        """Read a numbered page of Members, optionally filtered by Free Agent status."""
        return await self._client._send(
            self._get(
                "/members",
                {
                    "freeAgent": str(free_agent).lower() if free_agent is not None else None,
                    "page": page,
                    "pageSize": page_size,
                },
            ),
            MembersResponse,
            options,
        )

    async def live(self, *, options: RequestOptions | None = None) -> LiveResponse:
        """Read current live match details."""
        return await self._client._send(self._get("/live"), LiveResponse, options)

    async def honours(self, *, options: RequestOptions | None = None) -> HonoursResponse:
        """Read past champions."""
        return await self._client._send(self._get("/honours"), HonoursResponse, options)

    async def player_rating_history(
        self, credential: str, identifier: str, *, gamemode: str | None = None, options: RequestOptions | None = None
    ) -> RatingHistoryResponse:
        """Read rating history for one game identity."""
        return await self._client._send(
            self._get(f"/players/{_segment(credential)}/{_segment(identifier)}/rating-history", {"gamemode": gamemode}),
            RatingHistoryResponse,
            options,
        )

    async def tournaments(
        self,
        *,
        status: FixtureStatus | None = None,
        from_: str | None = None,
        to: str | None = None,
        page: int | None = None,
        page_size: int | None = None,
        options: RequestOptions | None = None,
    ) -> TournamentsResponse:
        """Read a numbered page of public tournaments."""
        return await self._client._send(
            self._get("/tournaments", {"status": status, "from": from_, "to": to, "page": page, "pageSize": page_size}),
            TournamentsResponse,
            options,
        )

    async def tournament(self, id: str, *, options: RequestOptions | None = None) -> TournamentResponse:
        """Read tournament details and rules."""
        return await self._client._send(self._get(f"/tournaments/{_segment(id)}"), TournamentResponse, options)

    async def tournament_participants(
        self, id: str, *, options: RequestOptions | None = None
    ) -> TournamentParticipantsResponse:
        """List tournament entries and lineups."""
        return await self._client._send(
            self._get(f"/tournaments/{_segment(id)}/participants"), TournamentParticipantsResponse, options
        )

    async def add_tournament_participant(
        self,
        id: str,
        request: TournamentParticipantCreateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> ChangeResponse:
        """Submit a tournament entry. Poll change with the returned ID while queued.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return await self._client._send(
            self._write(
                "POST",
                f"/tournaments/{_segment(id)}/participants",
                request
                if isinstance(request, TournamentParticipantCreateRequest)
                else validate_request(TournamentParticipantCreateRequest, request),
                idempotency_key,
            ),
            ChangeResponse,
            options,
        )

    async def tournament_matches(self, id: str, *, options: RequestOptions | None = None) -> TournamentMatchesResponse:
        """Read tournament matches."""
        return await self._client._send(
            self._get(f"/tournaments/{_segment(id)}/matches"), TournamentMatchesResponse, options
        )

    async def tournament_standings(
        self, id: str, *, options: RequestOptions | None = None
    ) -> TournamentStandingsResponse:
        """Read standings by stage and group. Keep optional exact points and tiebreaks as decimal strings."""
        return await self._client._send(
            self._get(f"/tournaments/{_segment(id)}/standings"), TournamentStandingsResponse, options
        )

    async def tournament_placements(
        self, id: str, *, options: RequestOptions | None = None
    ) -> TournamentPlacementsResponse:
        """Read final tournament placements."""
        return await self._client._send(
            self._get(f"/tournaments/{_segment(id)}/placements"), TournamentPlacementsResponse, options
        )

    async def update_fixture(
        self,
        id: str,
        request: FixtureUpdateRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> FixtureChangeResponse:
        """Move a fixture or change its stream link. Set streamUrl to null to clear it.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return await self._client._send(
            self._write(
                "PATCH",
                f"/fixtures/{_segment(id)}",
                request
                if isinstance(request, FixtureUpdateRequest)
                else validate_request(FixtureUpdateRequest, request),
                idempotency_key,
            ),
            FixtureChangeResponse,
            options,
        )

    async def cancel_fixture(
        self, id: str, *, idempotency_key: str | None = None, options: RequestOptions | None = None
    ) -> FixtureChangeResponse:
        """Cancel a fixture and its scheduled Match.

        Requires write scope. Retain the same idempotency_key on retries.
        """
        return await self._client._send(
            self._write("DELETE", f"/fixtures/{_segment(id)}", None, idempotency_key), FixtureChangeResponse, options
        )

    async def export_data(
        self,
        dataset: str,
        *,
        tournament_id: str | None = None,
        gamemode: str | None = None,
        options: RequestOptions | None = None,
    ) -> list[dict[str, Any]]:
        """Read the JSON export as a list of rows. Requires a key with read scope."""
        return (
            await self._client._send(
                self._get(
                    f"/exports/{_segment(dataset)}",
                    {"format": "json", "tournamentId": tournament_id, "gamemode": gamemode},
                    cacheable=False,
                ),
                _ExportRows,
                options,
            )
        ).root

    async def report_fixture_result(
        self,
        id: str,
        request: FixtureResultRequest | Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
        options: RequestOptions | None = None,
    ) -> ChangeResponse:
        """Report a result or forfeit. Poll change with the returned ID while queued.

        Requires write scope. Retain the same idempotency_key on retries.
        For played results, copy any Fixture assignment into a scorecard in side order.
        The key must cover each Game.
        """
        return await self._client._send(
            self._write(
                "POST",
                f"/fixtures/{_segment(id)}/result",
                request
                if isinstance(request, FixtureResultRequest)
                else validate_request(FixtureResultRequest, request),
                idempotency_key,
            ),
            ChangeResponse,
            options,
        )

    async def change(self, id: str, *, options: RequestOptions | None = None) -> ChangeResponse:
        """Read a queued change with the same write key that submitted it."""
        result = await self._client._send(
            self._get(f"/changes/{_segment(id)}", cacheable=False), ChangeResponse, options
        )
        if result.status == "completed":
            self._client.clear_cache()
        return result

    async def items(self, *, options: RequestOptions | None = None) -> LeagueItemsResponse:
        return await self._client._send(self._get("/items"), LeagueItemsResponse, options)


def _set(**values: Any) -> dict[str, Any]:
    """Only the keyword arguments that were given, so a model field left out stays unset and is not sent."""
    return {name: value for name, value in values.items() if value is not None}
