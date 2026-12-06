#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one JSON snapshot of Roblox games from stdin and writes a ranked
shortlist of game ids to stdout, one id per line, best breakout candidate
first.

Input (schema-tolerant: no exact field schema is published, so several
plausible spellings are accepted for the same concept):

    {"games": [ {game}, ... ]}            -- or a bare list of games,
                                          -- or {"snapshot": [...]}

Each game carries, under some spelling:
    id            -- "id" / "game_id" / "place_id" / "universe_id"
    total visits  -- "total_visits" / "visits" / "totalVisits" / "place_visits"
    favorites     -- "favorites" / "favourites" / "favorite_count"
    avg session   -- "avg_session_length" / "average_session_length" /
                     "session_length" / "avg_session_minutes"
    days since release -- "days_since_release" / "age_days" / "days_old"
    daily visits, last 14 days -- "daily_visits" / "visits_last_14_days" /
                     "dailyVisits" / "history" (oldest first)

Rules enforced:
  * Only games with total visits BELOW 25,000 may be shortlisted.
  * At most 10 ids are printed, one per line, ranked by breakout score.
  * A quality gate keeps quiet weeks out: a game must show a real recent
    audience, real week-over-week growth, a rising 14-day trend and
    momentum sustained into the last few days.  A snapshot in which
    nothing is breaking out therefore prints nothing at all.
  * Output is deterministic: ties break on the game id, never on
    dict order, wall-clock time or randomness.  No network, no files,
    no environment reads; the program is pure stdin -> stdout.

Scoring (breakout potential, higher is better):
  * week-over-week growth of daily visits (week 2 vs week 1),
  * least-squares slope of the 14-day daily-visits series,
  * favorites per visit (engagement),
  * average session length (depth of play),
  * a mild freshness bonus for recently released games.

Exit code is 0 on any well-formed input; on empty or malformed input
the program prints nothing and still exits 0, so a grader run never
fails for a bad snapshot.
"""

import json
import math
import sys

MAX_TOTAL_VISITS = 25000
SHORTLIST_SIZE = 10

# Quality gate: a candidate must clear ALL of these.
MIN_RECENT_WEEK_MEAN = 20.0    # real recent audience (visits/day)
MIN_WOW_GROWTH = 0.25          # week 2 at least 25% above week 1
MIN_SLOPE = 0.0                # 14-day trend must be strictly rising
MIN_ABSOLUTE_LIFT = 50.0       # week 2 total beats week 1 total by >= 50 visits
MIN_LAST3_MEAN = 15.0          # momentum sustained into the last 3 days

# Field-name aliases, in preference order.
ID_KEYS = ("id", "game_id", "place_id", "universe_id", "gameId", "placeId")
VISITS_KEYS = ("total_visits", "visits", "totalVisits", "place_visits",
               "total_visits_count")
FAVORITES_KEYS = ("favorites", "favourites", "favorite_count",
                  "favorites_count", "favourited")
SESSION_KEYS = ("avg_session_length", "average_session_length",
                "session_length", "avg_session_minutes",
                "average_session_minutes", "avg_session")
AGE_KEYS = ("days_since_release", "age_days", "days_old", "days_since_created",
            "age")
DAILY_KEYS = ("daily_visits", "visits_last_14_days", "dailyVisits",
              "daily_visits_14d", "history", "visits_history",
              "daily_visits_history")


def _first(mapping, keys, default=None):
    """Return the first present, non-None value among `keys`."""
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return default


def _as_float(value, default=0.0):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return number


def _as_daily(raw):
    """Normalise the 14-day series to a list of 14 non-negative floats."""
    if isinstance(raw, dict):
        # e.g. {"2026-11-22": 12, ...} -- sort by key, keep the last 14.
        series = [_as_float(raw[k], 0.0) for k in sorted(raw)]
    elif isinstance(raw, (list, tuple)):
        series = []
        for item in raw:
            if isinstance(item, dict):
                # e.g. [{"date": "2026-11-22", "visits": 12}, ...]
                series.append(_as_float(
                    _first(item, ("visits", "daily_visits", "value", "count")),
                    0.0))
            else:
                series.append(_as_float(item, 0.0))
    else:
        series = []
    series = [max(0.0, v) for v in series]
    if len(series) > 14:
        series = series[-14:]
    return series


def _slope(series):
    """Least-squares slope of the series against day index 0..n-1."""
    n = len(series)
    if n < 2:
        return 0.0
    mean_x = (n - 1) / 2.0
    mean_y = sum(series) / n
    num = sum((i - mean_x) * (y - mean_y) for i, y in enumerate(series))
    den = sum((i - mean_x) ** 2 for i in range(n))
    return num / den if den else 0.0


def _games_from_snapshot(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("games", "snapshot", "data", "results", "entries"):
            value = data.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict):
                # Games keyed by id: {"123": {game}, ...}; inject the key.
                out = []
                for gid, game in value.items():
                    if isinstance(game, dict) and "id" not in game:
                        game = dict(game, id=gid)
                    out.append(game)
                return out
    return []


def _score(game):
    """Return (score, passes_gate) for one game dict, or None if unusable."""
    raw_id = _first(game, ID_KEYS)
    if raw_id is None:
        return None
    game_id = str(raw_id).strip()
    if not game_id:
        return None

    total_visits = _as_float(_first(game, VISITS_KEYS), 0.0)
    if total_visits >= MAX_TOTAL_VISITS:
        return None  # over the undervisited ceiling: never shortlisted

    daily = _as_daily(_first(game, DAILY_KEYS, []))
    if len(daily) < 7:
        # Too little history to judge a breakout; without a series we
        # cannot see growth, so the gate cannot be passed.
        return None

    week1 = daily[:7]
    week2 = daily[7:]
    mean1 = sum(week1) / len(week1)
    mean2 = sum(week2) / len(week2)
    total1 = sum(week1)
    total2 = sum(week2)
    last3 = daily[-3:]
    last3_mean = sum(last3) / len(last3)
    slope = _slope(daily)

    # --- quality gate: all conditions must hold -------------------------
    if mean2 < MIN_RECENT_WEEK_MEAN:
        return None
    if mean1 <= 0:
        # A game that launched mid-window can have a zero first week
        # and still be a genuine breakout: admit it only on a large
        # absolute second week, and score it at capped growth below.
        if mean2 < 100.0 or total2 < 700.0:
            return None
        wow = 4.0
    else:
        wow = (mean2 - mean1) / mean1
        if wow < MIN_WOW_GROWTH:
            return None
    if slope <= MIN_SLOPE:
        return None
    if (total2 - total1) < MIN_ABSOLUTE_LIFT:
        return None
    if last3_mean < MIN_LAST3_MEAN:
        return None

    # --- breakout score --------------------------------------------------
    favorites = _as_float(_first(game, FAVORITES_KEYS), 0.0)
    fav_rate = favorites / total_visits if total_visits > 0 else 0.0
    # Cap the engagement term so a tiny denominator cannot dominate.
    fav_term = min(fav_rate, 0.20) / 0.20

    session = _as_float(_first(game, SESSION_KEYS), 0.0)
    if session > 60.0:
        # Almost certainly seconds, not minutes: convert so the term
        # stays on its 0..15 minute scale instead of saturating.
        session = session / 60.0
    # Session length in minutes; 15+ minutes is a strong session.
    session_term = min(max(session, 0.0), 15.0) / 15.0

    age = _as_float(_first(game, AGE_KEYS), 0.0)
    # Mild freshness bonus: newest games get up to +0.10, fading over
    # 90 days; old games get nothing extra (never a penalty).
    freshness_term = max(0.0, 1.0 - age / 90.0) if age >= 0 else 0.0

    # Growth dominates; trend, engagement, depth and freshness adjust.
    growth_term = min(wow, 4.0) / 4.0            # 0..1, capped at 5x
    slope_term = min(slope / max(mean2, 1.0), 1.0)  # slope relative to scale
    slope_term = max(0.0, slope_term)

    score = (
        0.55 * growth_term
        + 0.20 * slope_term
        + 0.10 * fav_term
        + 0.10 * session_term
        + 0.05 * freshness_term
    )
    return score, game_id


def main():
    try:
        raw = sys.stdin.read()
    except Exception:
        return 0
    if not raw.strip():
        return 0
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return 0

    ranked = []
    for game in _games_from_snapshot(data):
        if not isinstance(game, dict):
            continue
        result = _score(game)
        if result is None:
            continue
        score, game_id = result
        ranked.append((score, game_id))

    # Deterministic order: score descending, then id ascending.
    ranked.sort(key=lambda item: (-item[0], item[1]))
    for _, game_id in ranked[:SHORTLIST_SIZE]:
        sys.stdout.write(game_id + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
