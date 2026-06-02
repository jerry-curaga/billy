"""
Scores tools - scoreboard, box scores, standings via nba_api.
"""

import time
from datetime import datetime, timedelta

from nba_api.stats.endpoints import (
    scoreboardv2,
    boxscoresummaryv3,
    boxscoretraditionalv3,
    leaguestandingsv3,
)
from nba_api.stats.static import teams


# Build team_id → abbreviation map at import time
_TEAM_ID_TO_ABBREV = {}
_TEAM_ID_TO_NAME = {}
for _t in teams.get_teams():
    _TEAM_ID_TO_ABBREV[_t['id']] = _t['abbreviation']
    _TEAM_ID_TO_NAME[_t['id']] = _t['full_name']


def _safe_int(val, default=None):
    """Safely convert to int, returning default for NaN/None."""
    if val is None:
        return default
    try:
        import math
        if isinstance(val, float) and math.isnan(val):
            return default
        return int(val)
    except (ValueError, TypeError):
        return default


def _format_game_date(date_str: str) -> str:
    """Format 'YYYY-MM-DD' → 'Friday, Feb 13'."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%A, %b %d").replace(" 0", " ")
    except (ValueError, TypeError):
        return date_str


def _parse_game_status(status_id, status_text: str) -> dict:
    """Parse game status into structured fields.

    status_id: 1=upcoming, 2=live, 3=final
    """
    status_id = int(status_id) if status_id else 1
    return {
        "is_upcoming": status_id == 1,
        "is_live": status_id == 2,
        "is_final": status_id == 3,
        "status": status_text.strip() if status_text else "TBD",
    }


def get_scoreboard(game_date: str = None) -> dict:
    """
    Get NBA scoreboard for a given date.

    Args:
        game_date: Date string 'YYYY-MM-DD'. Defaults to today,
                   falls back to yesterday if no games today.

    Returns:
        Dict with date info and list of games with scores/status.
    """
    if game_date:
        target_date = game_date
    else:
        target_date = datetime.now().strftime("%Y-%m-%d")

    try:
        time.sleep(0.6)
        sb = scoreboardv2.ScoreboardV2(game_date=target_date)
        dfs = sb.get_data_frames()
        game_header = dfs[0]  # GameHeader
        line_score = dfs[1]   # LineScore

        # Fall back to yesterday if no games today and no explicit date
        if game_header.empty and not game_date:
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            target_date = yesterday
            time.sleep(0.6)
            sb = scoreboardv2.ScoreboardV2(game_date=target_date)
            dfs = sb.get_data_frames()
            game_header = dfs[0]
            line_score = dfs[1]

        if game_header.empty:
            return {
                "date": target_date,
                "date_display": _format_game_date(target_date),
                "games_count": 0,
                "games": [],
            }

        # Build line score lookup: game_id + team_id → row
        # Also build a team_id → abbreviation fallback for non-standard teams (All-Star)
        ls_lookup = {}
        ls_team_abbrev = {}
        for _, row in line_score.iterrows():
            tid = _safe_int(row["TEAM_ID"])
            if tid is not None:
                key = (str(row["GAME_ID"]), tid)
                ls_lookup[key] = row
                abbrev = row.get("TEAM_ABBREVIATION")
                if abbrev and str(abbrev).strip():
                    ls_team_abbrev[tid] = str(abbrev).strip()

        games = []
        seen_game_ids = set()
        for _, gh in game_header.iterrows():
            game_id = str(gh["GAME_ID"])

            # Skip duplicate game rows (All-Star weekend returns multiples)
            if game_id in seen_game_ids:
                continue
            seen_game_ids.add(game_id)

            home_id = _safe_int(gh["HOME_TEAM_ID"])
            away_id = _safe_int(gh["VISITOR_TEAM_ID"])

            # Skip games with missing team IDs
            if home_id is None and away_id is None:
                continue

            # Get line score rows
            home_ls = ls_lookup.get((game_id, home_id)) if home_id else None
            away_ls = ls_lookup.get((game_id, away_id)) if away_id else None

            home_abbrev = _TEAM_ID_TO_ABBREV.get(home_id) or ls_team_abbrev.get(home_id, "TBD") if home_id else "TBD"
            away_abbrev = _TEAM_ID_TO_ABBREV.get(away_id) or ls_team_abbrev.get(away_id, "TBD") if away_id else "TBD"

            # Parse status
            status_info = _parse_game_status(
                gh.get("GAME_STATUS_ID"),
                gh.get("GAME_STATUS_TEXT", ""),
            )

            # Scores
            home_score = None
            away_score = None
            if home_ls is not None and not status_info["is_upcoming"]:
                home_score = _safe_int(home_ls["PTS"])
            if away_ls is not None and not status_info["is_upcoming"]:
                away_score = _safe_int(away_ls["PTS"])

            # Quarter scores
            quarters = {}
            if home_ls is not None and away_ls is not None:
                for q in range(1, 5):
                    hq = _safe_int(home_ls.get(f"PTS_QTR{q}"))
                    aq = _safe_int(away_ls.get(f"PTS_QTR{q}"))
                    if hq is not None and aq is not None:
                        quarters[f"Q{q}"] = [hq, aq]
                # Check for OT
                for ot in range(1, 11):
                    hot = _safe_int(home_ls.get(f"PTS_OT{ot}"))
                    aot = _safe_int(away_ls.get(f"PTS_OT{ot}"))
                    if hot is not None and aot is not None and (hot > 0 or aot > 0):
                        quarters[f"OT{ot}"] = [hot, aot]

            # Records
            home_record = ""
            away_record = ""
            if home_ls is not None:
                hw = home_ls.get("TEAM_WINS_LOSSES", "")
                if hw:
                    home_record = str(hw)
            if away_ls is not None:
                aw = away_ls.get("TEAM_WINS_LOSSES", "")
                if aw:
                    away_record = str(aw)

            # Broadcast
            broadcast = ""
            natl_tv = gh.get("NATL_TV_BROADCASTER_ABBREVIATION")
            if natl_tv and str(natl_tv).strip() and str(natl_tv).strip().lower() != "nan":
                broadcast = str(natl_tv).strip()

            games.append({
                "game_id": game_id,
                "status": status_info["status"],
                "home_team": home_abbrev,
                "away_team": away_abbrev,
                "home_score": home_score,
                "away_score": away_score,
                "home_record": home_record,
                "away_record": away_record,
                "quarters": quarters,
                "is_final": status_info["is_final"],
                "is_upcoming": status_info["is_upcoming"],
                "is_live": status_info["is_live"],
                "broadcast": broadcast,
            })

        return {
            "date": target_date,
            "date_display": _format_game_date(target_date),
            "games_count": len(games),
            "games": games,
        }

    except Exception as e:
        return {"error": f"Failed to fetch scoreboard: {str(e)}"}


def get_game_detail(game_id: str) -> dict:
    """
    Get detailed game summary — quarters, top performers, team stats.

    Args:
        game_id: NBA game ID (e.g., '0022500789')

    Returns:
        Dict with game details or error.
    """
    try:
        # Fetch game summary (V3 — V2 has data issues for 2025-26 season)
        time.sleep(0.6)
        summary = boxscoresummaryv3.BoxScoreSummaryV3(game_id=game_id)
        summary_dfs = summary.get_data_frames()

        # V3 DataFrames:
        # df[0] = GameSummary, df[1] = GameInfo, df[2] = Arena
        # df[4] = TeamScores (quarter scores), df[7] = TeamStats
        game_summary = summary_dfs[0]
        game_info = summary_dfs[1]
        arena_info = summary_dfs[2]
        team_scores = summary_dfs[4]
        team_stats_df = summary_dfs[7]

        if game_summary.empty:
            return {"error": f"No game data found for {game_id}"}

        gs = game_summary.iloc[0]
        home_id = int(gs["homeTeamId"])
        away_id = int(gs["awayTeamId"])

        home_abbrev = _TEAM_ID_TO_ABBREV.get(home_id, "???")
        away_abbrev = _TEAM_ID_TO_ABBREV.get(away_id, "???")

        status_info = _parse_game_status(
            gs.get("gameStatus"),
            gs.get("gameStatusText", ""),
        )

        # Quarter scores from team_scores
        home_ts = team_scores[team_scores["teamId"] == home_id]
        away_ts = team_scores[team_scores["teamId"] == away_id]

        home_score = None
        away_score = None
        quarters = {}

        if not home_ts.empty and not away_ts.empty:
            h = home_ts.iloc[0]
            a = away_ts.iloc[0]
            home_score = _safe_int(h.get("score"))
            away_score = _safe_int(a.get("score"))

            for q in range(1, 5):
                col = f"period{q}Score"
                hv = _safe_int(h.get(col))
                av = _safe_int(a.get(col))
                if hv is not None and av is not None:
                    quarters[f"Q{q}"] = [hv, av]

            # V3 doesn't have per-OT columns — compute OT from total minus regulation
            if home_score is not None and away_score is not None:
                reg_home = sum(quarters[f"Q{q}"][0] for q in range(1, 5) if f"Q{q}" in quarters)
                reg_away = sum(quarters[f"Q{q}"][1] for q in range(1, 5) if f"Q{q}" in quarters)
                ot_home = home_score - reg_home
                ot_away = away_score - reg_away
                if ot_home > 0 or ot_away > 0:
                    quarters["OT"] = [ot_home, ot_away]

        # Fetch box score for top performers
        time.sleep(0.6)
        box = boxscoretraditionalv3.BoxScoreTraditionalV3(game_id=game_id)
        box_dfs = box.get_data_frames()
        player_stats = box_dfs[0] if len(box_dfs) > 0 else None

        top_performers = []
        if player_stats is not None and not player_stats.empty:
            ps = player_stats.copy()
            # V3 column names
            def _c(candidates):
                for c in candidates:
                    if c in ps.columns:
                        return c
                return candidates[0]

            team_col = _c(["teamTricode", "TEAM_ABBREVIATION"])
            pts_col = _c(["points", "pts", "PTS"])
            ast_col = _c(["assists", "ast", "AST"])
            reb_col = _c(["reboundsTotal", "reb", "REB"])

            # V3 uses firstName + familyName instead of playerName
            has_split_name = "firstName" in ps.columns and "familyName" in ps.columns
            name_col = _c(["playerName", "PLAYER_NAME"]) if not has_split_name else None

            if pts_col in ps.columns:
                ps = ps.sort_values(pts_col, ascending=False).head(6)
                for _, row in ps.iterrows():
                    if has_split_name:
                        pname = f"{row.get('firstName', '')} {row.get('familyName', '')}".strip()
                    else:
                        pname = str(row.get(name_col, ""))
                    top_performers.append({
                        "player": pname,
                        "team": str(row.get(team_col, "")),
                        "pts": _safe_int(row.get(pts_col, 0), 0),
                        "ast": _safe_int(row.get(ast_col, 0), 0),
                        "reb": _safe_int(row.get(reb_col, 0), 0),
                    })

        # Team stats from V3 summary df[7]
        team_stats_data = {}
        if not team_stats_df.empty:
            for _, row in team_stats_df.iterrows():
                tid = _safe_int(row.get("teamId", 0), 0)
                side = "home" if tid == home_id else "away"
                team_stats_data[side] = {
                    "fg_pct": round(float(row.get("fieldGoalsPercentage", 0) or 0), 3),
                    "fg3_pct": round(float(row.get("threePointersPercentage", 0) or 0), 3),
                    "ft_pct": round(float(row.get("freeThrowsPercentage", 0) or 0), 3),
                    "reb": _safe_int(row.get("reboundsTotal", 0), 0),
                    "ast": _safe_int(row.get("assists", 0), 0),
                    "tov": _safe_int(row.get("turnovers", 0), 0),
                }

        # Other stats from V3 summary df[7]
        other_stats_data = {}
        if not team_stats_df.empty:
            home_row = team_stats_df[team_stats_df["teamId"] == home_id]
            away_row = team_stats_df[team_stats_df["teamId"] == away_id]
            if not home_row.empty and not away_row.empty:
                h = home_row.iloc[0]
                a = away_row.iloc[0]
                other_stats_data["pts_paint"] = [_safe_int(h.get("pointsInThePaint"), 0), _safe_int(a.get("pointsInThePaint"), 0)]
                other_stats_data["fast_break"] = [_safe_int(h.get("pointsFastBreak"), 0), _safe_int(a.get("pointsFastBreak"), 0)]
                other_stats_data["bench"] = [_safe_int(h.get("benchPoints"), 0), _safe_int(a.get("benchPoints"), 0)]
                other_stats_data["largest_lead"] = [_safe_int(h.get("biggestLead"), 0), _safe_int(a.get("biggestLead"), 0)]
                lc = _safe_int(h.get("leadChanges"))
                if lc is not None:
                    other_stats_data["lead_changes"] = lc

        # Attendance & arena from V3
        attendance = ""
        arena = ""
        if not game_info.empty:
            gi = game_info.iloc[0]
            att = gi.get("attendance")
            if att:
                att_int = _safe_int(att)
                attendance = f"{att_int:,}" if att_int else str(att)
        if not arena_info.empty:
            ai = arena_info.iloc[0]
            arena = str(ai.get("arenaName", ""))

        return {
            "game_id": game_id,
            "home_team": home_abbrev,
            "away_team": away_abbrev,
            "home_score": home_score,
            "away_score": away_score,
            "status": status_info["status"],
            "is_final": status_info["is_final"],
            "is_upcoming": status_info["is_upcoming"],
            "is_live": status_info["is_live"],
            "quarters": quarters,
            "top_performers": top_performers,
            "team_stats": team_stats_data,
            "other_stats": other_stats_data,
            "attendance": attendance,
            "arena": arena,
        }

    except Exception as e:
        return {"error": f"Failed to fetch game detail: {str(e)}"}


def get_box_score(game_id: str) -> dict:
    """
    Get full box score for a game.

    Args:
        game_id: NBA game ID (e.g., '0022500789')

    Returns:
        Dict with player-by-player box score or error.
    """
    try:
        # Get home/away context from game summary
        time.sleep(0.6)
        summary = boxscoresummaryv3.BoxScoreSummaryV3(game_id=game_id)
        gs = summary.get_data_frames()[0]
        if not gs.empty:
            home_team_id = int(gs.iloc[0]["homeTeamId"])
            away_team_id = int(gs.iloc[0]["awayTeamId"])
        else:
            home_team_id = None
            away_team_id = None

        time.sleep(0.6)
        box = boxscoretraditionalv3.BoxScoreTraditionalV3(game_id=game_id)
        box_dfs = box.get_data_frames()

        player_stats = box_dfs[0] if len(box_dfs) > 0 else None
        # df[1] = starters/bench split, df[2] = actual team totals
        team_totals = box_dfs[2] if len(box_dfs) > 2 else None

        if player_stats is None or player_stats.empty:
            return {"error": f"No box score data found for {game_id}"}

        # Detect column names (V3 uses camelCase)
        def _col(candidates, df):
            for c in candidates:
                if c in df.columns:
                    return c
            return candidates[0]

        # V3 uses firstName + familyName instead of playerName
        has_split_name = "firstName" in player_stats.columns and "familyName" in player_stats.columns
        name_col = None if has_split_name else _col(["playerName", "PLAYER_NAME"], player_stats)
        team_col = _col(["teamTricode", "TEAM_ABBREVIATION"], player_stats)
        team_id_col = _col(["teamId", "TEAM_ID"], player_stats)
        min_col = _col(["minutes", "MIN"], player_stats)
        pts_col = _col(["points", "pts", "PTS"], player_stats)
        reb_col = _col(["reboundsTotal", "reb", "REB"], player_stats)
        ast_col = _col(["assists", "ast", "AST"], player_stats)
        stl_col = _col(["steals", "stl", "STL"], player_stats)
        blk_col = _col(["blocks", "blk", "BLK"], player_stats)
        fgm_col = _col(["fieldGoalsMade", "FGM"], player_stats)
        fga_col = _col(["fieldGoalsAttempted", "FGA"], player_stats)
        fg3m_col = _col(["threePointersMade", "FG3M"], player_stats)
        fg3a_col = _col(["threePointersAttempted", "FG3A"], player_stats)
        ftm_col = _col(["freeThrowsMade", "FTM"], player_stats)
        fta_col = _col(["freeThrowsAttempted", "FTA"], player_stats)
        pm_col = _col(["plusMinusPoints", "PLUS_MINUS"], player_stats)
        pos_col = _col(["position", "START_POSITION"], player_stats)

        # Group by team
        team_ids = player_stats[team_id_col].unique()
        home_team = ""
        away_team = ""
        home_players = []
        away_players = []
        home_totals_data = {}
        away_totals_data = {}

        for tid in team_ids:
            try:
                tid_int = int(tid)
            except (ValueError, TypeError):
                tid_int = 0
            team_abbrev = _TEAM_ID_TO_ABBREV.get(tid_int, str(tid))
            is_home = (tid_int == home_team_id) if home_team_id else False
            team_df = player_stats[player_stats[team_id_col] == tid]

            players_list = []
            for _, row in team_df.iterrows():
                mins_raw = row.get(min_col, "")
                # V3 returns minutes as "PT36M20.00S" ISO format or similar
                mins_display = _parse_minutes(mins_raw)

                # In V3, starters have a non-empty position field (F, C, G)
                is_starter = False
                sv = row.get(pos_col, "")
                if isinstance(sv, str) and sv.strip():
                    is_starter = True

                fgm_v = int(row.get(fgm_col, 0) or 0)
                fga_v = int(row.get(fga_col, 0) or 0)
                fg3m_v = int(row.get(fg3m_col, 0) or 0)
                fg3a_v = int(row.get(fg3a_col, 0) or 0)
                ftm_v = int(row.get(ftm_col, 0) or 0)
                fta_v = int(row.get(fta_col, 0) or 0)

                if has_split_name:
                    pname = f"{row.get('firstName', '')} {row.get('familyName', '')}".strip()
                else:
                    pname = str(row.get(name_col, ""))

                players_list.append({
                    "player": pname,
                    "min": mins_display,
                    "pts": int(row.get(pts_col, 0) or 0),
                    "reb": int(row.get(reb_col, 0) or 0),
                    "ast": int(row.get(ast_col, 0) or 0),
                    "stl": int(row.get(stl_col, 0) or 0),
                    "blk": int(row.get(blk_col, 0) or 0),
                    "fg": f"{fgm_v}-{fga_v}",
                    "3pt": f"{fg3m_v}-{fg3a_v}",
                    "ft": f"{ftm_v}-{fta_v}",
                    "plus_minus": int(row.get(pm_col, 0) or 0),
                    "starter": is_starter,
                })

            # Sort: starters first, then bench by minutes (descending)
            starters = [p for p in players_list if p["starter"]]
            bench = [p for p in players_list if not p["starter"]]
            bench.sort(key=lambda x: _minutes_to_float(x["min"]), reverse=True)
            players_list = starters + bench

            # Assign to home/away based on game summary context
            if is_home:
                home_team = team_abbrev
                home_players = players_list
            else:
                away_team = team_abbrev
                away_players = players_list

        # Team totals
        if team_totals is not None and not team_totals.empty:
            tt_team_col = _col(["teamTricode", "TEAM_ABBREVIATION"], team_totals)
            for _, row in team_totals.iterrows():
                ta = str(row.get(tt_team_col, ""))
                tt_pts_col = _col(["points", "PTS"], team_totals)
                tt_reb_col = _col(["reboundsTotal", "REB"], team_totals)
                tt_ast_col = _col(["assists", "AST"], team_totals)
                tt_fgm_col = _col(["fieldGoalsMade", "FGM"], team_totals)
                tt_fga_col = _col(["fieldGoalsAttempted", "FGA"], team_totals)
                tt_fg3m_col = _col(["threePointersMade", "FG3M"], team_totals)
                tt_fg3a_col = _col(["threePointersAttempted", "FG3A"], team_totals)
                tt_ftm_col = _col(["freeThrowsMade", "FTM"], team_totals)
                tt_fta_col = _col(["freeThrowsAttempted", "FTA"], team_totals)

                totals = {
                    "pts": int(row.get(tt_pts_col, 0) or 0),
                    "reb": int(row.get(tt_reb_col, 0) or 0),
                    "ast": int(row.get(tt_ast_col, 0) or 0),
                    "fg": f"{int(row.get(tt_fgm_col, 0) or 0)}-{int(row.get(tt_fga_col, 0) or 0)}",
                    "3pt": f"{int(row.get(tt_fg3m_col, 0) or 0)}-{int(row.get(tt_fg3a_col, 0) or 0)}",
                    "ft": f"{int(row.get(tt_ftm_col, 0) or 0)}-{int(row.get(tt_fta_col, 0) or 0)}",
                }

                if ta == home_team:
                    home_totals_data = totals
                elif ta == away_team:
                    away_totals_data = totals

        return {
            "game_id": game_id,
            "home_team": home_team,
            "away_team": away_team,
            "home_players": home_players,
            "away_players": away_players,
            "home_totals": home_totals_data,
            "away_totals": away_totals_data,
        }

    except Exception as e:
        return {"error": f"Failed to fetch box score: {str(e)}"}


def _parse_minutes(raw) -> str:
    """Parse various minute formats into 'MM:SS' display string."""
    if raw is None:
        return "0:00"
    raw = str(raw).strip()
    if not raw or raw == "None":
        return "0:00"

    # ISO duration format: PT36M20.00S
    if raw.startswith("PT"):
        mins = 0
        secs = 0
        rest = raw[2:]  # strip PT
        if "M" in rest:
            parts = rest.split("M")
            mins = int(parts[0])
            rest = parts[1]
        if "S" in rest:
            secs = int(float(rest.replace("S", "")))
        return f"{mins}:{secs:02d}"

    # Already MM:SS or M:SS
    if ":" in raw:
        return raw

    # Plain number (minutes as float/int)
    try:
        m = float(raw)
        mins = int(m)
        secs = int((m - mins) * 60)
        return f"{mins}:{secs:02d}"
    except ValueError:
        return raw


def _minutes_to_float(min_str: str) -> float:
    """Convert 'MM:SS' to float minutes for sorting."""
    if not min_str or min_str == "0:00":
        return 0.0
    try:
        if ":" in min_str:
            parts = min_str.split(":")
            return float(parts[0]) + float(parts[1]) / 60
        return float(min_str)
    except (ValueError, IndexError):
        return 0.0


def get_standings(conference: str = None) -> dict:
    """
    Get current NBA standings.

    Args:
        conference: Optional — 'East' or 'West'. If omitted, returns both.

    Returns:
        Dict with standings by conference.
    """
    try:
        time.sleep(0.6)
        standings = leaguestandingsv3.LeagueStandingsV3()
        df = standings.get_data_frames()[0]

        if df.empty:
            return {"error": "No standings data available"}

        # Detect column names
        def _col(candidates):
            for c in candidates:
                if c in df.columns:
                    return c
            return candidates[0]

        conf_col = _col(["Conference", "CONFERENCE"])
        team_col = _col(["TeamCity", "TEAM_CITY"])
        name_col = _col(["TeamName", "TEAM_NAME"])
        slug_col = _col(["TeamSlug", "TEAM_SLUG"])
        wins_col = _col(["WINS", "W"])
        loss_col = _col(["LOSSES", "L"])
        pct_col = _col(["WinPCT", "W_PCT"])
        home_col = _col(["HOME", "HomeRecord"])
        road_col = _col(["ROAD", "RoadRecord"])
        l10_col = _col(["L10", "Last10"])
        streak_col = _col(["strCurrentStreak", "CurrentStreak", "STRK"])
        gb_col = _col(["ConferenceGamesBack", "GB"])

        # Determine current season string
        now = datetime.now()
        year = now.year if now.month >= 10 else now.year - 1
        season_str = f"{year}-{str(year + 1)[-2:]}"

        def _build_conference(conf_name):
            conf_df = df[df[conf_col].str.lower() == conf_name.lower()]
            # Sort by win pct descending
            conf_df = conf_df.sort_values(pct_col, ascending=False).reset_index(drop=True)

            teams_list = []
            for rank, (_, row) in enumerate(conf_df.iterrows(), 1):
                city = str(row.get(team_col, ""))
                name = str(row.get(name_col, ""))
                # Try to get abbreviation from slug or team static data
                abbrev = ""
                slug = str(row.get(slug_col, "")).upper()
                if slug:
                    # Try matching slug to team abbreviation
                    for t in teams.get_teams():
                        if t['abbreviation'].lower() == slug.lower() or t['nickname'].lower() == slug.lower():
                            abbrev = t['abbreviation']
                            break
                if not abbrev:
                    # Fallback: match by full name
                    full_name = f"{city} {name}"
                    for t in teams.get_teams():
                        if t['full_name'].lower() == full_name.lower():
                            abbrev = t['abbreviation']
                            break
                if not abbrev:
                    abbrev = slug[:3] if slug else name[:3].upper()

                wins = int(row.get(wins_col, 0))
                losses = int(row.get(loss_col, 0))
                w_pct = float(row.get(pct_col, 0))
                gb_val = row.get(gb_col, "-")
                gb_str = str(gb_val) if gb_val is not None else "-"
                if gb_str == "0.0" or gb_str == "0":
                    gb_str = "-"

                home_rec = str(row.get(home_col, ""))
                road_rec = str(row.get(road_col, ""))
                l10 = str(row.get(l10_col, ""))
                streak = str(row.get(streak_col, ""))

                teams_list.append({
                    "rank": rank,
                    "team": abbrev,
                    "name": f"{city} {name}",
                    "wins": wins,
                    "losses": losses,
                    "pct": f".{int(w_pct * 1000):03d}" if w_pct < 1 else "1.000",
                    "gb": gb_str,
                    "home": home_rec,
                    "road": road_rec,
                    "l10": l10,
                    "streak": streak,
                })

            return teams_list

        result = {"season": season_str}

        if conference and conference.lower().startswith("e"):
            result["east"] = _build_conference("East")
        elif conference and conference.lower().startswith("w"):
            result["west"] = _build_conference("West")
        else:
            result["east"] = _build_conference("East")
            result["west"] = _build_conference("West")

        return result

    except Exception as e:
        return {"error": f"Failed to fetch standings: {str(e)}"}
