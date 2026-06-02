#!/usr/bin/env python3
"""
Billy - Your Personal Sports Quant
NBA research terminal powered by Claude.
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

import anthropic
from datetime import datetime, timedelta
from agent import run_agent
from tools.news import get_news, get_digest, get_tweet_detail, get_cached_headlines, clear_cached_headlines, get_injury_report
from tools.scores import get_scoreboard, get_game_detail, get_box_score, get_standings
from tools.odds import get_odds, get_events, get_props, _match_event_to_teams


def print_banner():
    """Print welcome banner."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ██████╗ ██╗██╗     ██╗  ██╗   ██╗                         ║
║   ██╔══██╗██║██║     ██║  ╚██╗ ██╔╝                         ║
║   ██████╔╝██║██║     ██║   ╚████╔╝                          ║
║   ██╔══██╗██║██║     ██║    ╚██╔╝                           ║
║   ██████╔╝██║███████╗███████╗██║                            ║
║   ╚═════╝ ╚═╝╚══════╝╚══════╝╚═╝                            ║
║                                                              ║
║   Your Personal Sports Quant                                 ║
║                                                              ║
║   Commands:                                                  ║
║   - Just type your question                                  ║
║   - 'scores' for today's scoreboard                         ║
║   - 'scores yesterday' for yesterday's games                ║
║   - 'scores standings' for conference standings             ║
║   - 'news' or 'news <topic>' for NBA news wire              ║
║   - 'news digest' or 'news digest <team>' for storylines    ║
║   - 'quit' or 'exit' to leave                               ║
║   - 'clear' to clear conversation                           ║
║                                                              ║
║   Examples:                                                  ║
║   > maxey                                                    ║
║   > compare maxey brunson                                    ║
║   > can the knicks trade for trae young?                    ║
║   > is maxey trending up?                                   ║
║   > odds lakers celtics                                     ║
║   > scores                                                   ║
║   > scores yesterday                                        ║
║   > scores standings                                        ║
║   > news                                                    ║
║   > news knicks                                             ║
║   > news digest                                             ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")


def _display_headlines(headlines, page, page_size=10):
    """Render one page of headlines."""
    total_pages = (len(headlines) + page_size - 1) // page_size
    start = page * page_size
    end = min(start + page_size, len(headlines))
    page_items = headlines[start:end]

    print()
    print("══════════════════════════════════════════════════════════")
    print(f"  NBA NEWS WIRE  |  Page {page + 1}/{total_pages}")
    print("══════════════════════════════════════════════════════════")

    for i, item in enumerate(page_items):
        num = start + i + 1
        time_ago = item["time_ago"].rjust(6)
        handle = f"@{item['author_handle']}"
        # Source type indicator for non-twitter items
        src = item.get("source_type", "twitter")
        if src == "reddit":
            handle = item["author_handle"]  # already has r/ prefix
        elif src == "rss":
            handle = item["author_handle"]
        # Truncate text to ~80 chars for headline view
        text = item["text"].replace('\n', ' ')
        if len(text) > 80:
            text = text[:77] + "..."
        print(f"\n  {num:>2}. [{time_ago}] {handle}")
        print(f"      {text}")

    print()
    print("──────────────────────────────────────────────────────────")
    print(f"  Commands: [1-{end}] detail | [n]ext | [p]rev | [q]uit")
    print("──────────────────────────────────────────────────────────")


def _summarize_tweet(tweet_text):
    """Call Claude Haiku for a one-sentence tweet summary."""
    try:
        client = anthropic.Anthropic()
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=100,
            messages=[{
                "role": "user",
                "content": f"Summarize this NBA tweet in one sentence. Be concise and factual:\n\n{tweet_text}"
            }]
        )
        return response.content[0].text
    except Exception:
        return None


def _display_detail(item):
    """Show full detail view for a single news item. Returns after user input."""
    print()
    print("══════════════════════════════════════════════════════════")
    print(f"  @{item['author_handle']} ({item['author_name']})")
    print(f"  {item['created_at']}  ({item['time_ago']})")
    print("══════════════════════════════════════════════════════════")
    print()

    # Full text
    for line in item["text"].split('\n'):
        print(f"  {line}")

    print()

    # Metrics
    metrics = item.get("metrics", {})
    likes = metrics.get("like_count", 0)
    rts = metrics.get("retweet_count", 0)
    print(f"  ♥ {likes:,}  ↻ {rts:,}")

    # URL
    url = item.get("url", f"https://x.com/{item['author_handle']}/status/{item['id']}")
    print(f"  {url}")

    print()
    print("──────────────────────────────────────────────────────────")
    print("  Commands: [s]ummarize | Enter to go back")
    print("──────────────────────────────────────────────────────────")

    # Wait for user command
    try:
        cmd = input().strip().lower()
        if cmd == 's':
            print()
            print("  Summarizing...")
            summary = _summarize_tweet(item["text"])
            if summary:
                print(f"  TL;DR: {summary}")
            else:
                print("  TL;DR: (summary unavailable)")
            print()
            print("  Press Enter to go back")
            try:
                input()
            except (KeyboardInterrupt, EOFError):
                pass
    except (KeyboardInterrupt, EOFError):
        pass


def _display_digest(result):
    """Display a news digest."""
    if "error" in result:
        print(f"\n  Error: {result['error']}")
        return

    digest = result.get("digest", [])
    scope = result.get("scope", "league")
    age = result.get("age_minutes", 0)
    cached = result.get("cached", False)

    scope_label = scope.upper() if scope != "league" else "NBA"
    cache_label = f"Generated {age}m ago" if cached else "Generated just now"

    print()
    print("══════════════════════════════════════════════════════════")
    print(f"  {scope_label} NEWS DIGEST  |  {cache_label}")
    print("══════════════════════════════════════════════════════════")

    for i, story in enumerate(digest, 1):
        headline = story.get("headline", "UNTITLED")
        bullets = story.get("bullets", [])
        sources = story.get("sources", [])

        print(f"\n  {i}. {headline}")
        for bullet in bullets:
            print(f"     - {bullet}")
        if sources:
            print(f"     Sources: {', '.join(sources)}")

    print()
    print("──────────────────────────────────────────────────────────")
    print("  Press Enter to go back")
    print("──────────────────────────────────────────────────────────")

    try:
        input()
    except (KeyboardInterrupt, EOFError):
        pass


def _display_scoreboard(data):
    """Render scoreboard list view."""
    games = data.get("games", [])
    date_display = data.get("date_display", "")
    count = data.get("games_count", 0)

    print()
    print("══════════════════════════════════════════════════════════════")
    print(f"  NBA SCOREBOARD  |  {date_display}  |  {count} Game{'s' if count != 1 else ''}")
    print("══════════════════════════════════════════════════════════════")

    if not games:
        print("\n  No games scheduled.")
    else:
        for i, g in enumerate(games, 1):
            away = g["away_team"]
            home = g["home_team"]
            status = g["status"]

            if g["is_final"] or g["is_live"]:
                away_score = g["away_score"] if g["away_score"] is not None else "--"
                home_score = g["home_score"] if g["home_score"] is not None else "--"
                score_str = f"{away} {str(away_score):>3}    @ {home} {str(home_score):>3}"
            else:
                score_str = f"{away}  --    @ {home}  --"

            # Add broadcast info for upcoming games
            extra = ""
            if g["is_upcoming"] and g.get("broadcast"):
                extra = f"  {g['broadcast']}"

            print(f"\n   {i:>2}. {score_str}    {status}{extra}")

    print()
    print("──────────────────────────────────────────────────────────────")
    max_num = len(games) if games else 0
    if max_num > 0:
        print(f"  Commands: [1-{max_num}] detail | [s]tandings | [y]esterday | [n]ext day | [q]uit")
    else:
        print("  Commands: [s]tandings | [y]esterday | [n]ext day | [q]uit")
    print("──────────────────────────────────────────────────────────────")


def _display_game_detail(detail, odds_data=None, injuries=None):
    """Render game detail view (final or live)."""
    if "error" in detail:
        print(f"\n  Error: {detail['error']}")
        return

    home = detail["home_team"]
    away = detail["away_team"]
    status = detail["status"]

    print()
    print("══════════════════════════════════════════════════════════════")

    if detail.get("is_final") or detail.get("is_live"):
        home_score = detail.get("home_score", "--")
        away_score = detail.get("away_score", "--")
        print(f"  {away} {away_score}  @  {home} {home_score}  |  {status}")
    else:
        broadcast = ""
        if detail.get("broadcast"):
            broadcast = f"  |  {detail['broadcast']}"
        print(f"  {away}  @  {home}  |  {status}{broadcast}")

    print("══════════════════════════════════════════════════════════════")

    # Quarter scores
    quarters = detail.get("quarters", {})
    if quarters:
        # Build header
        q_labels = list(quarters.keys())
        header = "        " + "".join(f"{q:>6}" for q in q_labels) + "   TOT"
        print()
        print(header)

        away_total = detail.get("away_score", 0)
        home_total = detail.get("home_score", 0)
        away_qs = "  " + away + "   " + "".join(f"{quarters[q][1]:>6}" for q in q_labels) + f"   {away_total}"
        home_qs = "  " + home + "   " + "".join(f"{quarters[q][0]:>6}" for q in q_labels) + f"   {home_total}"
        print(away_qs)
        print(home_qs)

    # Top performers
    performers = detail.get("top_performers", [])
    if performers:
        print()
        print("  TOP PERFORMERS")
        for p in performers:
            name = p["player"]
            # Shorten first name to initial
            parts = name.split()
            if len(parts) >= 2:
                short_name = f"{parts[0][0]}. {' '.join(parts[1:])}"
            else:
                short_name = name
            team = p.get("team", "")
            pts = p.get("pts", 0)
            ast = p.get("ast", 0)
            reb = p.get("reb", 0)
            print(f"  {short_name:<16} {team:<5} {pts} PTS  {ast} AST  {reb} REB")

    # Team stats
    ts = detail.get("team_stats", {})
    if ts.get("home") and ts.get("away"):
        h = ts["home"]
        a = ts["away"]
        print()
        print("  TEAM STATS")
        print(f"  {'':14} {away:>8}  {home:>8}")
        print(f"  {'FG%':14} {a['fg_pct']:>8.3f}  {h['fg_pct']:>8.3f}")
        print(f"  {'3PT%':14} {a['fg3_pct']:>8.3f}  {h['fg3_pct']:>8.3f}")
        print(f"  {'FT%':14} {a['ft_pct']:>8.3f}  {h['ft_pct']:>8.3f}")
        print(f"  {'REB':14} {a['reb']:>8}  {h['reb']:>8}")
        print(f"  {'AST':14} {a['ast']:>8}  {h['ast']:>8}")
        print(f"  {'TOV':14} {a['tov']:>8}  {h['tov']:>8}")

    # Odds overlay
    if odds_data and "games" in odds_data and odds_data["games"]:
        game_odds = odds_data["games"][0]
        bookmaker = game_odds.get("bookmaker", "")
        print(f"\n  ODDS  ({bookmaker})")

        spread = game_odds.get("spread")
        if spread:
            hl = spread.get("home_line", "")
            hp = spread.get("home_price", "")
            al = spread.get("away_line", "")
            ap = spread.get("away_price", "")
            hl_str = f"+{hl}" if hl and float(hl) > 0 else str(hl)
            al_str = f"+{al}" if al and float(al) > 0 else str(al)
            print(f"  Spread:    {home} {hl_str}  ({hp})  |  {away} {al_str}  ({ap})")

        total = game_odds.get("total")
        if total:
            line = total.get("line", "")
            total_score = None
            if detail.get("is_final") and detail.get("home_score") is not None and detail.get("away_score") is not None:
                total_score = detail["home_score"] + detail["away_score"]
            if total_score is not None and line:
                result = "OVER" if total_score > float(line) else ("UNDER" if total_score < float(line) else "PUSH")
                marker = "\u2713" if result != "PUSH" else "\u2014"
                print(f"  Total:     O/U {line}  {marker} {result} ({total_score})")
            else:
                print(f"  Total:     O/U {line}")

        ml = game_odds.get("moneyline")
        if ml:
            hm = ml.get("home", "")
            am = ml.get("away", "")
            hm_str = f"+{hm}" if hm and int(hm) > 0 else str(hm)
            am_str = f"+{am}" if am and int(am) > 0 else str(am)
            print(f"  Moneyline: {home} {hm_str}  |  {away} {am_str}")

    # Injury notes
    if injuries:
        print(f"\n  INJURY NOTES")
        for team_abbrev, items in injuries.items():
            for item in items:
                print(f"  - [{item['time_ago']}] @{item['source']}: {item['headline'][:80]}")

    print()
    print("──────────────────────────────────────────────────────────────")
    if detail.get("is_final") or detail.get("is_live"):
        print("  Commands: [b]ox score | Enter to go back")
    else:
        print("  Commands: Enter to go back")
    print("──────────────────────────────────────────────────────────────")


def _display_game_detail_upcoming(detail, odds_data=None, props_data=None, injuries=None):
    """Render upcoming game detail with odds, props, and injury overlay."""
    home = detail["home_team"]
    away = detail["away_team"]
    status = detail["status"]

    print()
    print("══════════════════════════════════════════════════════════════")
    broadcast = ""
    if detail.get("broadcast"):
        broadcast = f"  |  {detail['broadcast']}"
    print(f"  {away}  @  {home}  |  {status}{broadcast}")
    print("══════════════════════════════════════════════════════════════")

    # Odds overlay
    if odds_data and "games" in odds_data and odds_data["games"]:
        game_odds = odds_data["games"][0]
        bookmaker = game_odds.get("bookmaker", "")
        print(f"\n  ODDS  ({bookmaker})")

        spread = game_odds.get("spread")
        if spread:
            hl = spread.get("home_line", "")
            hp = spread.get("home_price", "")
            al = spread.get("away_line", "")
            ap = spread.get("away_price", "")
            hl_str = f"+{hl}" if hl and float(hl) > 0 else str(hl)
            al_str = f"+{al}" if al and float(al) > 0 else str(al)
            print(f"  Spread:    {home} {hl_str}  ({hp})  |  {away} {al_str}  ({ap})")

        total = game_odds.get("total")
        if total:
            line = total.get("line", "")
            print(f"  Total:     O/U {line}")

        ml = game_odds.get("moneyline")
        if ml:
            hm = ml.get("home", "")
            am = ml.get("away", "")
            hm_str = f"+{hm}" if hm and int(hm) > 0 else str(hm)
            am_str = f"+{am}" if am and int(am) > 0 else str(am)
            print(f"  Moneyline: {home} {hm_str}  |  {away} {am_str}")
    else:
        print("\n  ODDS  (unavailable)")

    # Props overlay
    if props_data and "players" in props_data and props_data["players"]:
        bookmaker = props_data.get("bookmaker", "")
        print(f"\n  PROPS  ({bookmaker})")
        for player in props_data["players"][:10]:  # Limit to top 10 players
            name = player["name"]
            # Shorten to initial + last name
            name_parts = name.split()
            if len(name_parts) >= 2:
                short = f"{name_parts[0][0]}. {' '.join(name_parts[1:])}"
            else:
                short = name
            if len(short) > 14:
                short = short[:14]

            line_strs = []
            for line in player["lines"]:
                market = line["market"].upper()[:3]  # PTS, AST, REB
                val = line.get("line", "")
                over = line.get("over", "")
                under = line.get("under", "")
                over_str = f"+{over}" if over and int(over) > 0 else str(over)
                under_str = f"+{under}" if under and int(under) > 0 else str(under)
                line_strs.append(f"{market} O/U {val}  ({over_str}/{under_str})")
            print(f"  {short:<16} {'    '.join(line_strs)}")

    # Injury notes
    if injuries:
        print(f"\n  INJURY NOTES")
        for team_abbrev, items in injuries.items():
            for item in items:
                print(f"  - [{item['time_ago']}] @{item['source']}: {item['headline'][:80]}")

    print()
    print("──────────────────────────────────────────────────────────────")
    print("  Commands: Enter to go back")
    print("──────────────────────────────────────────────────────────────")


def _display_box_score(box, props_data=None):
    """Render full box score with optional props hit/miss overlay."""
    if "error" in box:
        print(f"\n  Error: {box['error']}")
        return

    home = box["home_team"]
    away = box["away_team"]

    print()
    print("══════════════════════════════════════════════════════════════")
    home_pts = box.get("home_totals", {}).get("pts", "")
    away_pts = box.get("away_totals", {}).get("pts", "")
    print(f"  {away} {away_pts}  @  {home} {home_pts}  |  BOX SCORE")
    print("══════════════════════════════════════════════════════════════")

    def _print_team_box(team_abbrev, players, totals, team_name_lookup=None):
        pts_total = totals.get("pts", "") if totals else ""
        from tools.scores import _TEAM_ID_TO_NAME
        # Find full team name
        full_name = team_abbrev
        for tid, abbr in _TEAM_ID_TO_ABBREV.items():
            if abbr == team_abbrev:
                full_name = _TEAM_ID_TO_NAME.get(tid, team_abbrev)
                break

        print(f"\n  {full_name.upper()} ({pts_total})")
        print(f"  {'Player':<16} {'MIN':>5} {'PTS':>4} {'REB':>4} {'AST':>4} {'STL':>4} {'BLK':>4}  {'FG':>7}  {'3PT':>6}  {'+/-':>4}")

        for p in players:
            name = p["player"]
            # Shorten to initial + last name
            parts = name.split()
            if len(parts) >= 2:
                short = f"{parts[0][0]}. {' '.join(parts[1:])}"
            else:
                short = name
            if len(short) > 15:
                short = short[:15]

            print(f"  {short:<16} {p['min']:>5} {p['pts']:>4} {p['reb']:>4} {p['ast']:>4} {p['stl']:>4} {p['blk']:>4}  {p['fg']:>7}  {p['3pt']:>6}  {p['plus_minus']:>+4d}")

        if totals:
            print(f"  {'TOTALS':<16} {'':>5} {totals.get('pts', ''):>4} {totals.get('reb', ''):>4} {totals.get('ast', ''):>4} {'':>4} {'':>4}  {totals.get('fg', ''):>7}  {totals.get('3pt', ''):>6}")

    from tools.scores import _TEAM_ID_TO_ABBREV, _TEAM_ID_TO_NAME

    _print_team_box(away, box.get("away_players", []), box.get("away_totals", {}))
    _print_team_box(home, box.get("home_players", []), box.get("home_totals", {}))

    # Props hit/miss overlay
    if props_data and "players" in props_data and props_data["players"]:
        # Build player stats lookup from box score (last name matching)
        all_players = box.get("away_players", []) + box.get("home_players", [])
        player_stats_map = {}
        for p in all_players:
            # Key by last name for fuzzy matching with prop names
            name = p["player"]
            name_lower = name.lower()
            player_stats_map[name_lower] = p
            parts = name.split()
            if len(parts) >= 2:
                player_stats_map[parts[-1].lower()] = p

        MARKET_TO_STAT = {
            "points": "pts", "assists": "ast", "rebounds": "reb",
        }

        bookmaker = props_data.get("bookmaker", "")
        print(f"\n  PROPS RESULTS  ({bookmaker})")
        for prop_player in props_data["players"]:
            prop_name = prop_player["name"]
            # Try to match prop player to box score player
            matched = None
            prop_lower = prop_name.lower()
            if prop_lower in player_stats_map:
                matched = player_stats_map[prop_lower]
            else:
                prop_parts = prop_name.split()
                if len(prop_parts) >= 2:
                    last = prop_parts[-1].lower()
                    if last in player_stats_map:
                        matched = player_stats_map[last]

            if not matched:
                continue

            # Shorten name
            name_parts = prop_name.split()
            if len(name_parts) >= 2:
                short = f"{name_parts[0][0]}. {' '.join(name_parts[1:])}"
            else:
                short = prop_name
            if len(short) > 14:
                short = short[:14]

            result_strs = []
            for line in prop_player["lines"]:
                market = line["market"]
                stat_key = MARKET_TO_STAT.get(market)
                if not stat_key or stat_key not in matched:
                    continue
                actual = matched[stat_key]
                prop_line = line.get("line")
                if prop_line is None:
                    continue
                if actual > prop_line:
                    marker = "\u2713 OVER"
                elif actual < prop_line:
                    marker = "\u2717 UNDER"
                else:
                    marker = "\u2014 PUSH"
                label = market.upper()[:3]
                result_strs.append(f"{label} {actual}  (O/U {prop_line}) {marker}")
            if result_strs:
                print(f"  {short:<16} {'    '.join(result_strs)}")

    print()
    print("──────────────────────────────────────────────────────────────")
    print("  Commands: Enter to go back")
    print("──────────────────────────────────────────────────────────────")


def _display_standings(data):
    """Render standings display."""
    if "error" in data:
        print(f"\n  Error: {data['error']}")
        return

    season = data.get("season", "")

    print()
    print("══════════════════════════════════════════════════════════════")
    print(f"  NBA STANDINGS  |  {season} Season")
    print("══════════════════════════════════════════════════════════════")

    for conf_key, conf_label in [("east", "EASTERN CONFERENCE"), ("west", "WESTERN CONFERENCE")]:
        teams_list = data.get(conf_key)
        if teams_list is None:
            continue

        print(f"\n  {conf_label}")
        print(f"  {'#':>2}  {'Team':<5} {'W':>3}  {'L':>3}  {'PCT':>5}  {'GB':>5}  {'L10':>5}  {'STRK':>5}")

        for t in teams_list:
            rank = t["rank"]
            team = t["team"]
            wins = t["wins"]
            losses = t["losses"]
            pct = t["pct"]
            gb = t["gb"]
            l10 = t.get("l10", "")
            streak = t.get("streak", "")
            print(f"  {rank:>2}  {team:<5} {wins:>3}  {losses:>3}  {pct:>5}  {gb:>5}  {l10:>5}  {streak:>5}")

    print()
    print("──────────────────────────────────────────────────────────────")
    print("  Commands: Enter to go back")
    print("──────────────────────────────────────────────────────────────")


def _find_team_abbreviation(text):
    """Try to match user input to an NBA team abbreviation."""
    from nba_api.stats.static import teams as nba_teams
    text_lower = text.lower()
    for team in nba_teams.get_teams():
        if (text_lower == team['abbreviation'].lower() or
            text_lower in team['full_name'].lower() or
            text_lower == team['nickname'].lower()):
            return team['abbreviation']
    return None


def scores_mode(arg=None):
    """Scoreboard sub-mode with game browsing."""
    # Parse arg
    if arg and arg.lower() == "standings":
        print("\n  Fetching standings...")
        data = get_standings()
        _display_standings(data)
        try:
            input()
        except (KeyboardInterrupt, EOFError):
            pass
        return

    # Determine date
    current_date = None
    if arg and arg.lower() in ("yesterday", "y"):
        current_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    elif arg:
        # Check if it's a team filter or a date
        team_abbrev = _find_team_abbreviation(arg)
        if team_abbrev:
            # Filter mode — fetch today's scoreboard, show only matching games
            print(f"\n  Fetching scores for {team_abbrev}...")
            data = get_scoreboard()
            if "error" not in data:
                data["games"] = [g for g in data["games"]
                                 if g["home_team"] == team_abbrev or g["away_team"] == team_abbrev]
                data["games_count"] = len(data["games"])
        else:
            # Try as date
            current_date = arg
    else:
        current_date = None  # get_scoreboard defaults to today/yesterday

    # Fetch scoreboard
    if arg is None or current_date is not None or not (arg and _find_team_abbreviation(arg)):
        print("\n  Fetching scoreboard...")
        data = get_scoreboard(game_date=current_date)

    if "error" in data:
        print(f"\n  Error: {data['error']}")
        return

    # Interactive loop
    while True:
        _display_scoreboard(data)

        try:
            cmd = input("\nscores> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            break

        if not cmd:
            continue

        if cmd in ('q', 'quit', 'exit'):
            break

        if cmd == 's':
            print("\n  Fetching standings...")
            standings_data = get_standings()
            _display_standings(standings_data)
            try:
                input()
            except (KeyboardInterrupt, EOFError):
                pass
            continue

        if cmd in ('y', 'p'):
            # Previous day
            try:
                current = datetime.strptime(data["date"], "%Y-%m-%d")
                prev_date = (current - timedelta(days=1)).strftime("%Y-%m-%d")
                print("\n  Fetching scoreboard...")
                data = get_scoreboard(game_date=prev_date)
                if "error" in data:
                    print(f"\n  Error: {data['error']}")
                    break
            except (ValueError, KeyError):
                print("  Could not navigate to previous day.")
            continue

        if cmd == 'n':
            # Next day
            try:
                current = datetime.strptime(data["date"], "%Y-%m-%d")
                next_date = (current + timedelta(days=1)).strftime("%Y-%m-%d")
                print("\n  Fetching scoreboard...")
                data = get_scoreboard(game_date=next_date)
                if "error" in data:
                    print(f"\n  Error: {data['error']}")
                    break
            except (ValueError, KeyError):
                print("  Could not navigate to next day.")
            continue

        # Numeric selection — game detail
        try:
            selection = int(cmd)
            games = data.get("games", [])
            if 1 <= selection <= len(games):
                game = games[selection - 1]
                game_id = game["game_id"]

                if game["is_upcoming"]:
                    # Upcoming game — show with odds, props, injuries
                    print("\n  Fetching game info, odds & props...")
                    detail = get_game_detail(game_id)
                    if "error" in detail:
                        # Fall back to scoreboard data for upcoming games
                        detail = {
                            "home_team": game["home_team"],
                            "away_team": game["away_team"],
                            "status": game["status"],
                            "is_upcoming": True,
                        }
                    detail["broadcast"] = game.get("broadcast", "")

                    # Fetch odds for this matchup
                    odds = None
                    try:
                        odds = get_odds(team1=game["home_team"], team2=game["away_team"])
                    except Exception:
                        pass

                    # Fetch props via event matching
                    props = None
                    try:
                        events = get_events()
                        eid = _match_event_to_teams(events, game["home_team"], game["away_team"])
                        if eid:
                            props = get_props(eid)
                    except Exception:
                        pass

                    # Fetch injuries for both teams
                    injuries = {}
                    for team in [game["home_team"], game["away_team"]]:
                        report = get_injury_report(team)
                        if report:
                            injuries[team] = report

                    _display_game_detail_upcoming(detail, odds_data=odds, props_data=props, injuries=injuries)
                    try:
                        input()
                    except (KeyboardInterrupt, EOFError):
                        pass
                else:
                    # Completed/live game — show detail with odds + injuries
                    print("\n  Fetching game detail...")
                    detail = get_game_detail(game_id)

                    # Fetch odds (closing lines)
                    odds = None
                    try:
                        odds = get_odds(team1=game["home_team"], team2=game["away_team"])
                    except Exception:
                        pass

                    # Fetch injuries
                    injuries = {}
                    for team in [game["home_team"], game["away_team"]]:
                        report = get_injury_report(team)
                        if report:
                            injuries[team] = report

                    _display_game_detail(detail, odds_data=odds, injuries=injuries)

                    # Box score sub-command
                    try:
                        sub_cmd = input().strip().lower()
                        if sub_cmd == 'b':
                            print("\n  Fetching box score & props...")
                            box = get_box_score(game_id)

                            # Try to get props for overlay
                            props = None
                            try:
                                events = get_events()
                                eid = _match_event_to_teams(events, game["home_team"], game["away_team"])
                                if eid:
                                    props = get_props(eid)
                            except Exception:
                                pass

                            _display_box_score(box, props_data=props)
                            try:
                                input()
                            except (KeyboardInterrupt, EOFError):
                                pass
                    except (KeyboardInterrupt, EOFError):
                        pass

                continue
            else:
                print(f"  Invalid selection. Choose 1-{len(games)}.")
                continue
        except ValueError:
            print(f"  Unknown command: '{cmd}'. Use [1-N] detail, [s]tandings, [y]esterday, [n]ext, [q]uit.")
            continue


def digest_mode(scope=None):
    """News digest sub-mode — clusters headlines into storylines."""
    label = f" ({scope})" if scope else ""
    print(f"\n  Generating digest{label}...")

    result = get_digest(scope=scope)
    _display_digest(result)


def news_mode(topic=None):
    """Bloomberg-style news sub-mode with pagination."""
    label = f" ({topic})" if topic else ""
    print(f"\n  Fetching NBA news{label}...")

    # Fetch a batch of items
    result = get_news(topic=topic, limit=50)

    if "error" in result:
        print(f"\n  Error: {result['error']}")
        return

    headlines = result.get("headlines", [])
    if not headlines:
        print("\n  No headlines found.")
        return

    source = result.get("source", "unknown")
    if source == "database":
        source_label = "database"
    elif source == "insiders":
        source_label = "insiders"
    else:
        source_label = f"topic: {topic}"
    print(f"  Found {len(headlines)} headlines from {source_label}")

    page = 0
    page_size = 10

    while True:
        _display_headlines(headlines, page, page_size)

        try:
            cmd = input("\nnews> ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            print()
            break

        if not cmd:
            continue

        if cmd in ('q', 'quit', 'exit'):
            break

        if cmd == 'n':
            total_pages = (len(headlines) + page_size - 1) // page_size
            if page + 1 < total_pages:
                page += 1
            else:
                print("  Already on the last page.")
            continue

        if cmd == 'p':
            if page > 0:
                page -= 1
            else:
                print("  Already on the first page.")
            continue

        # Check for numeric selection
        try:
            selection = int(cmd)
            if 1 <= selection <= len(headlines):
                item = headlines[selection - 1]
                # For twitter items, try to fetch full detail from API
                if item.get("source_type") == "twitter":
                    detail = get_tweet_detail(item["id"])
                    if "error" not in detail:
                        _display_detail(detail)
                    else:
                        _display_detail(item)
                else:
                    _display_detail(item)
                continue
            else:
                print(f"  Invalid selection. Choose 1-{len(headlines)}.")
                continue
        except ValueError:
            print(f"  Unknown command: '{cmd}'. Use [1-N] detail, [n]ext, [p]rev, [q]uit.")
            continue


def main():
    """Main REPL loop."""
    print_banner()

    conversation = []

    while True:
        try:
            # Get user input
            user_input = input("\n> ").strip()

            # Handle special commands
            if not user_input:
                continue

            if user_input.lower() in ('quit', 'exit', 'q'):
                print("\nGoodbye!")
                break

            if user_input.lower() == 'clear':
                conversation = []
                clear_cached_headlines()
                print("Conversation cleared.")
                continue

            if user_input.lower() == 'help':
                print("""
Available queries:
- Player lookup: "maxey", "lebron james"
- Comparison: "compare maxey brunson"
- Trends: "is maxey trending up?", "maxey trend pts"
- Splits: "maxey home away splits", "maxey vs knicks"
- Team cap: "knicks salaries", "sixers cap situation"
- Trades: "can the knicks trade for trae young?"
- Odds: "odds lakers celtics", "today's nba odds"
- Props: "maxey props" (limited on free tier)
- Scores: "scores", "scores yesterday", "scores standings"
- News: "news", "news knicks", "news trade rumors"
- Digest: "news digest", "news digest knicks"
""")
                continue

            # SCORES command — direct to sub-mode (no LLM cost)
            if user_input.upper().startswith('SCORES'):
                parts = user_input.split(maxsplit=1)
                arg = parts[1] if len(parts) > 1 else None
                scores_mode(arg)
                continue

            # NEWS command — direct to sub-mode (no LLM cost)
            if user_input.upper().startswith('NEWS'):
                parts = user_input.split(maxsplit=2)
                if len(parts) >= 2 and parts[1].upper() == 'DIGEST':
                    scope = parts[2] if len(parts) > 2 else None
                    digest_mode(scope)
                    continue
                topic = parts[1] if len(parts) > 1 else None
                news_mode(topic)
                continue

            # News detail — bare number selects from cached headlines
            if user_input.isdigit():
                cached = get_cached_headlines()
                idx = int(user_input)
                if cached and 1 <= idx <= len(cached):
                    item = cached[idx - 1]
                    if item.get("source_type") == "twitter":
                        detail = get_tweet_detail(item["id"])
                        if "error" not in detail:
                            _display_detail(detail)
                        else:
                            _display_detail(item)
                    else:
                        _display_detail(item)
                    continue

            # Run the agent
            print()
            def show_status(msg):
                print(f"  {msg}")
            response = run_agent(user_input, conversation, on_status=show_status)
            print()
            print(response)

        except KeyboardInterrupt:
            print("\n\nInterrupted. Type 'quit' to exit.")
            continue

        except Exception as e:
            print(f"\nError: {str(e)}")
            print("Try again or type 'quit' to exit.")


if __name__ == "__main__":
    main()
