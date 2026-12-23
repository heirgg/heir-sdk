# Changelog

User-visible changes are recorded here before release. TypeScript, Python, and Go publish independently; an entry under **Unreleased** does not mean a registry version is available.

## Unreleased

### Changed

- A Season where Players enter on their own can have a Player champion, who has no Roster. In honours, that champion's `rosterId` is now `null` in TypeScript, `roster_id` is `None` in Python and `RosterID` is `nil` in Go, where it changed from `string` to `*string`. The new `kind` says whether the champion is a `roster` or a `player`.

- The tracking catalog now represents unlimited concurrent live Matches as `null`. Check for `null` in TypeScript, `None` in Python, and `nil` before dereferencing Go’s `LiveSessions`, which changed from `int64` to `*int64`. Connected servers and live API sessions share the allowance.

- Every developer API call now requires a League-issued bearer key, including reads. Pass it with `apiKey` in TypeScript, `api_key` in Python or `WithAPIKey` in Go. Existing key permissions still apply.

### Added

- Members, Player stats and the win and loss leaderboards name a Season run from Manage in `managedSeason`, because their records don't count its results yet. After that Season ends, standings name it in `finishedSeason` until the next one has a result.
- Tournament details can include each published stage’s ordered Games, default gamemode and series length before participants are assigned. Read `stageRotations` in TypeScript, `stage_rotations` in Python or `StageRotations` in Go.
- TypeScript, Python and Go support mixed gamemode rotations and Fixture scorecards. Optional scoring rules, assignments, awards, Season points and exact tournament standings are available on existing reads. Older responses can omit these fields.
- League configuration includes optional ranked stats for each gamemode, with the field key, display name, direction and aggregation. Stat leaderboards accept a gamemode and category together. Leaderboard responses can identify the resolved gamemode.
- Stat submissions can select a compatible gamemode with `modeKey`. Completed Games can report field size, finish status, clock evidence and voided Rounds.

### Fixed

- TypeScript timeouts and caller cancellation now cover response-body reads and retry waits. Retry timers keep pending Node operations alive.
- TypeScript CommonJS consumers resolve CommonJS declarations. Cached response mutation no longer affects later reads.
- All clients apply retry-delay limits consistently and isolate cache behavior from custom request headers and response variations.
- Python preserves populated mutable defaults in submitted models and handles case-insensitive headers without duplicate authorization values.
- SDK input/protocol errors, Go custom-client timeout classification, cache freshness, and revalidation metadata are more consistent.

### Added

- League leaderboards carry `cohort` for a Heir Rating board under a League formula: how many Players it compares, the minimum before anyone is rated, and the recent-map window (`LeaderboardRatingCohort`).
- League config carries the League's `recognition` (`verified`, `official` or null). Player reads, lookups and eligibility verdicts carry `canonicalIdentifier`, the identifier in the form match detail names Players by.
- League config carries the League's team rating rules: `teamMmrSource` (`players` or `roster`, `TeamMmrSource`), `teamMmrByGamemode`, `standingsOrder` (`record`, `mmr` or `wins`, `StandingsOrder`), `mmrPlacementMatches` and `mmrStartingMmr`. Rosters carry `gamemodeTeamMmrs` (`RosterGamemodeTeamMmr`) when the League rates each Roster per gamemode. In a League where Rosters have their own rating, a Roster's Casual Team MMR is null. Standings rows arrive in the League's standings order.
- Shared fixtures covering every documented operation, transport regressions, installed-package consumer checks, and runnable integration examples.
- Explicit spec synchronization with filename mapping, backend revision/hash provenance, and release checks for committed source snapshots.
- Separate build, publishing, and release-note jobs with pinned Actions; prerelease channels and artifact checks for release retries.
- Contributor, support, security-reporting, and release-owner guidance.

### Changed

- MMR values are whole numbers, as the API documents them: a Player's MMR, a rated match's MMR before, after and change, and Roster and standing Team MMR are `int` in Python and `int64` in Go. TypeScript types are unchanged.
- Invalid retry/timeout settings and empty explicit idempotency keys now fail before sending requests.
- TypeScript creates League wrappers on demand and snapshots pagination filters/options. Cached responses with `Vary` bypass storage conservatively.
- TypeScript uses the native TypeScript 7 checker, Vitest 5, tsup 9, and patched esbuild 0.28.2. Compiler-API generation tools are isolated from the primary checker; the published runtime remains dependency-free and supports Node 20.
- Python requires AnyIO 4.14.2 or newer for upstream security fixes. Its development and build dependencies now use a universal, tested constraints file while retaining Python 3.10 support.
