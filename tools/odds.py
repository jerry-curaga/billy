"""
Odds tools - uses The Odds API for betting lines.
"""

import os
import requests

API_KEY = os.getenv("THE_ODDS_API_KEY")
BASE_URL = "https://api.the-odds-api.com/v4"

# Build abbreviation → full name map for matching scoreboard abbrevs to Odds API names
_ABBREV_TO_FULL = {}
try:
    from nba_api.stats.static import teams as _nba_teams
    for _t in _nba_teams.get_teams():
        _ABBREV_TO_FULL[_t['abbreviation'].lower()] = _t['full_name'].lower()
except ImportError:
    pass


def _team_matches(team_query: str, team_name: str) -> bool:
    """Check if a team name matches the query (supports abbreviations)."""
    query_lower = team_query.lower()
    name_lower = team_name.lower()

    # Direct substring or word match
    parts = name_lower.split()
    if query_lower in name_lower or any(query_lower == part for part in parts):
        return True

    # Abbreviation match: expand "NYK" → "new york knicks", compare to Odds API name
    full = _ABBREV_TO_FULL.get(query_lower)
    if full and full == name_lower:
        return True

    return False


def get_odds(team1: str = None, team2: str = None) -> dict:
    """
    Get current betting lines for NBA games.

    Args:
        team1: First team name (optional filter)
        team2: Second team name (optional filter)

    Returns:
        Dict with odds info or error
    """
    if not API_KEY:
        return {"error": "THE_ODDS_API_KEY not set in environment"}

    try:
        url = f"{BASE_URL}/sports/basketball_nba/odds"
        params = {
            "apiKey": API_KEY,
            "regions": "us",
            "markets": "spreads,totals,h2h",
            "oddsFormat": "american"
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()

        games = response.json()

        if not games:
            return {"error": "No NBA games found with odds"}

        results = []

        for game in games:
            home = game['home_team']
            away = game['away_team']

            # Filter if team specified
            if team1:
                if not (_team_matches(team1, home) or _team_matches(team1, away)):
                    continue
            if team2:
                if not (_team_matches(team2, home) or _team_matches(team2, away)):
                    continue

            # Parse bookmaker odds (use first available)
            if not game.get('bookmakers'):
                continue

            bookmaker = game['bookmakers'][0]
            odds_data = {
                "home_team": home,
                "away_team": away,
                "commence_time": game['commence_time'],
                "bookmaker": bookmaker['title'],
                "spread": None,
                "total": None,
                "moneyline": None
            }

            for market in bookmaker.get('markets', []):
                if market['key'] == 'spreads':
                    for outcome in market['outcomes']:
                        if outcome['name'] == home:
                            odds_data['spread'] = {
                                "home_line": outcome.get('point'),
                                "home_price": outcome.get('price'),
                                "away_line": -outcome.get('point') if outcome.get('point') else None,
                                "away_price": market['outcomes'][1].get('price') if len(market['outcomes']) > 1 else None
                            }
                            break

                elif market['key'] == 'totals':
                    for outcome in market['outcomes']:
                        if outcome['name'] == 'Over':
                            odds_data['total'] = {
                                "line": outcome.get('point'),
                                "over_price": outcome.get('price'),
                                "under_price": market['outcomes'][1].get('price') if len(market['outcomes']) > 1 else None
                            }
                            break

                elif market['key'] == 'h2h':
                    odds_data['moneyline'] = {}
                    for outcome in market['outcomes']:
                        if outcome['name'] == home:
                            odds_data['moneyline']['home'] = outcome.get('price')
                        else:
                            odds_data['moneyline']['away'] = outcome.get('price')

            results.append(odds_data)

        if not results:
            return {"error": f"No games found matching '{team1}' vs '{team2}'"}

        return {
            "games_count": len(results),
            "games": results
        }

    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch odds: {str(e)}"}


def get_events() -> list:
    """Get list of upcoming NBA events with IDs."""
    if not API_KEY:
        return []

    try:
        url = f"{BASE_URL}/sports/basketball_nba/events"
        params = {"apiKey": API_KEY}
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException:
        return []


def _match_event_to_teams(events, team1, team2=None):
    """Find event ID matching two teams. Returns event_id or None."""
    for event in events:
        home = event.get("home_team", "")
        away = event.get("away_team", "")
        if _team_matches(team1, home) or _team_matches(team1, away):
            if team2 is None or (_team_matches(team2, home) or _team_matches(team2, away)):
                return event["id"]
    return None


def get_game_odds(event_id: str) -> dict:
    """
    Get odds for a specific game by event ID.

    Args:
        event_id: Odds API event ID

    Returns:
        Dict with spread, total, moneyline or error.
    """
    if not API_KEY:
        return {"error": "THE_ODDS_API_KEY not set in environment"}

    try:
        url = f"{BASE_URL}/sports/basketball_nba/events/{event_id}/odds"
        params = {
            "apiKey": API_KEY,
            "regions": "us",
            "markets": "spreads,totals,h2h",
            "oddsFormat": "american"
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data or not data.get("bookmakers"):
            return {"error": "No odds available for this event"}

        bookmaker = data["bookmakers"][0]
        odds_data = {
            "home_team": data.get("home_team", ""),
            "away_team": data.get("away_team", ""),
            "bookmaker": bookmaker["title"],
            "spread": None,
            "total": None,
            "moneyline": None,
        }

        for market in bookmaker.get("markets", []):
            if market["key"] == "spreads":
                for outcome in market["outcomes"]:
                    if outcome["name"] == data.get("home_team"):
                        odds_data["spread"] = {
                            "home_line": outcome.get("point"),
                            "home_price": outcome.get("price"),
                            "away_line": -outcome.get("point") if outcome.get("point") else None,
                            "away_price": market["outcomes"][1].get("price") if len(market["outcomes"]) > 1 else None,
                        }
                        break

            elif market["key"] == "totals":
                for outcome in market["outcomes"]:
                    if outcome["name"] == "Over":
                        odds_data["total"] = {
                            "line": outcome.get("point"),
                            "over_price": outcome.get("price"),
                            "under_price": market["outcomes"][1].get("price") if len(market["outcomes"]) > 1 else None,
                        }
                        break

            elif market["key"] == "h2h":
                odds_data["moneyline"] = {}
                for outcome in market["outcomes"]:
                    if outcome["name"] == data.get("home_team"):
                        odds_data["moneyline"]["home"] = outcome.get("price")
                    else:
                        odds_data["moneyline"]["away"] = outcome.get("price")

        return {"games_count": 1, "games": [odds_data]}

    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch game odds: {str(e)}"}


def get_props(event_id: str, markets: str = None) -> dict:
    """
    Get player props for a specific game.

    Args:
        event_id: Odds API event ID
        markets: Comma-separated prop markets.
                 Default: "player_points,player_assists,player_rebounds"

    Returns:
        Dict with props grouped by player or error.
    """
    if not API_KEY:
        return {"error": "THE_ODDS_API_KEY not set in environment"}

    if not markets:
        markets = "player_points,player_assists,player_rebounds"

    try:
        url = f"{BASE_URL}/sports/basketball_nba/events/{event_id}/odds"
        params = {
            "apiKey": API_KEY,
            "regions": "us",
            "markets": markets,
            "oddsFormat": "american"
        }

        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data or not data.get("bookmakers"):
            return {"error": "No props available for this event"}

        # Use first bookmaker with prop markets
        bookmaker = None
        for bk in data.get("bookmakers", []):
            if bk.get("markets"):
                bookmaker = bk
                break

        if not bookmaker:
            return {"error": "No props available from any bookmaker"}

        # Parse markets → group by player
        players_map = {}  # name → list of lines

        for market in bookmaker.get("markets", []):
            market_key = market["key"]
            # Extract short market name: player_points → points
            short_name = market_key.replace("player_", "")

            for outcome in market.get("outcomes", []):
                player_name = outcome.get("description", "")
                if not player_name:
                    continue

                line = outcome.get("point")
                price = outcome.get("price")
                side = outcome.get("name", "").lower()  # "Over" or "Under"

                if player_name not in players_map:
                    players_map[player_name] = {}

                if short_name not in players_map[player_name]:
                    players_map[player_name][short_name] = {
                        "market": short_name,
                        "line": line,
                    }

                if side == "over":
                    players_map[player_name][short_name]["over"] = price
                elif side == "under":
                    players_map[player_name][short_name]["under"] = price

        # Convert to list format
        players_list = []
        for name, markets_dict in sorted(players_map.items()):
            players_list.append({
                "name": name,
                "lines": list(markets_dict.values()),
            })

        return {
            "players": players_list,
            "bookmaker": bookmaker["title"],
            "event_id": event_id,
        }

    except requests.exceptions.RequestException as e:
        return {"error": f"Failed to fetch props: {str(e)}"}
