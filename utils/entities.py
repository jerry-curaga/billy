"""
Entity tagger for NBA news items.
Uses nba_api static data to identify player and team mentions in text.
"""

import re
from nba_api.stats.static import players, teams


# Build lookup data once at import time
def _build_lookups():
    """Build player and team lookup structures from nba_api static data."""
    player_names = set()
    last_names = {}

    for p in players.get_active_players():
        full = p["full_name"]
        player_names.add(full)
        last = p["last_name"]
        # Only index last names 5+ chars to avoid false positives (Fox, Ball, etc.)
        if len(last) >= 5:
            last_names[last] = full

    team_lookup = {}  # pattern -> abbreviation
    for t in teams.get_teams():
        abbrev = t["abbreviation"]
        team_lookup[t["full_name"]] = abbrev
        team_lookup[t["nickname"]] = abbrev
        team_lookup[t["city"]] = abbrev
        team_lookup[abbrev] = abbrev

    return player_names, last_names, team_lookup


_PLAYER_NAMES, _LAST_NAMES, _TEAM_LOOKUP = _build_lookups()

# Pre-sort patterns longest first for greedy matching
_SORTED_PLAYER_FULL = sorted(_PLAYER_NAMES, key=len, reverse=True)
_SORTED_PLAYER_LAST = sorted(_LAST_NAMES.keys(), key=len, reverse=True)
_SORTED_TEAM_PATTERNS = sorted(_TEAM_LOOKUP.keys(), key=len, reverse=True)


def tag_entities(text):
    """
    Extract NBA player and team mentions from text.

    Returns:
        {"players": ["Tyrese Maxey", ...], "teams": ["NYK", ...]}
    """
    if not text:
        return {"players": [], "teams": []}

    found_players = set()
    found_teams = set()

    # Check full player names first (longer patterns win)
    for name in _SORTED_PLAYER_FULL:
        if name in text:
            found_players.add(name)

    # Check last names (5+ chars only) — map back to full name.
    # Skip if another player with that last name was already found via full-name match.
    found_last_names = {name.split()[-1] for name in found_players}
    for last, full in sorted(_LAST_NAMES.items(), key=lambda x: len(x[0]), reverse=True):
        if full not in found_players and last not in found_last_names and last in text:
            if re.search(r'\b' + re.escape(last) + r'\b', text):
                found_players.add(full)

    # Check team patterns — map to abbreviation
    for pattern in _SORTED_TEAM_PATTERNS:
        if pattern in text:
            found_teams.add(_TEAM_LOOKUP[pattern])

    return {
        "players": sorted(found_players),
        "teams": sorted(found_teams),
    }
