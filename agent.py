"""
Billy Agent - Claude-powered NBA research terminal.
"""

import os
import json
import numpy as np
import anthropic
from dotenv import load_dotenv

from tools.stats import (
    get_player_info, get_player_stats, get_game_log, get_team_roster,
    get_league_leaders, get_quarter_stats, get_clutch_stats,
    get_shot_zone_leaders, get_matchup_stats, get_game_matchups,
)
from tools.contracts import get_player_contract, get_team_salaries, get_team_cap_info
from tools.odds import get_odds, get_props
from tools.news import get_news, get_digest as get_news_digest
from tools.scores import (
    get_scoreboard, get_game_detail, get_box_score, get_standings,
)
from tools.quant import compute_trend, compute_splits, check_trade_salary, find_trade_pieces
from utils.logging import log_query

# Load environment
load_dotenv()

# Load system prompt
PROMPT_PATH = os.path.join(os.path.dirname(__file__), 'prompts', 'system.txt')
with open(PROMPT_PATH, 'r') as f:
    SYSTEM_PROMPT = f.read()

# Claude client
client = anthropic.Anthropic()

# Max tool calls per query (safety limit)
MAX_TOOL_CALLS = 10

# Tool definitions
TOOLS = [
    {
        "name": "get_player_info",
        "description": "Get biographical info for an NBA player: height, weight, age, draft year/pick, college, country, years pro. Use this alongside get_player_stats for player lookups.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name (e.g., 'Tyrese Maxey', 'LeBron James')"
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_player_stats",
        "description": "Get season statistics for an NBA player including points, assists, rebounds, shooting percentages. Returns a career_summary with all seasons so you can see prior year stats. Use the season parameter to look up a specific previous season.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name (e.g., 'Tyrese Maxey', 'LeBron James')"
                },
                "season": {
                    "type": "string",
                    "description": "Optional season to look up (e.g., '2023-24', '2024-25'). If omitted, returns the most recent season with games played."
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_game_log",
        "description": "Get recent game-by-game stats for a player. Useful for trend analysis and recent form. Can pull game logs from previous seasons.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name"
                },
                "num_games": {
                    "type": "integer",
                    "description": "Number of recent games to retrieve (default 10)",
                    "default": 10
                },
                "season": {
                    "type": "string",
                    "description": "Optional season to pull logs from (e.g., '2023-24'). Defaults to current season."
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_team_roster",
        "description": "Get current roster for an NBA team.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team_name": {
                    "type": "string",
                    "description": "Team name or abbreviation (e.g., 'Knicks', 'NYK', 'New York')"
                }
            },
            "required": ["team_name"]
        }
    },
    {
        "name": "get_player_contract",
        "description": "Get contract details for a player including current salary, AAV, years remaining, and year-by-year salary breakdown.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name"
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_team_salaries",
        "description": "Get all player contracts for a team including salary cap and cap space. Useful for trade analysis and cap situations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team_abbrev": {
                    "type": "string",
                    "description": "Team abbreviation (e.g., 'NYK', 'PHI', 'LAL')"
                }
            },
            "required": ["team_abbrev"]
        }
    },
    {
        "name": "get_odds",
        "description": "Get current betting odds (spread, total, moneyline) for NBA games.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team1": {
                    "type": "string",
                    "description": "First team name (optional filter)"
                },
                "team2": {
                    "type": "string",
                    "description": "Second team name (optional filter)"
                }
            },
            "required": []
        }
    },
    {
        "name": "get_props",
        "description": "Get player prop betting lines. Note: Limited availability on free API tier.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name (optional filter)"
                }
            },
            "required": []
        }
    },
    {
        "name": "compute_trend",
        "description": "Analyze if a player is trending up or down by comparing recent games to season average.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name"
                },
                "stat": {
                    "type": "string",
                    "description": "Stat to analyze: 'pts', 'ast', 'reb', etc.",
                    "default": "pts"
                },
                "window": {
                    "type": "integer",
                    "description": "Number of recent games to compare (default 5)",
                    "default": 5
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "compute_splits",
        "description": "Compute performance splits (home/away, vs specific team, recent vs earlier).",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "Player name"
                },
                "split_type": {
                    "type": "string",
                    "description": "Type of split: 'home_away', 'vs_team', or 'recent'",
                    "enum": ["home_away", "vs_team", "recent"]
                },
                "split_value": {
                    "type": "string",
                    "description": "For 'vs_team' split, the opponent team abbreviation (e.g., 'NYK')"
                }
            },
            "required": ["player_name", "split_type"]
        }
    },
    {
        "name": "check_trade_salary",
        "description": "Validate if a trade works under CBA salary matching rules.",
        "input_schema": {
            "type": "object",
            "properties": {
                "outgoing": {
                    "type": "array",
                    "description": "Players being sent out with their salaries",
                    "items": {
                        "type": "object",
                        "properties": {
                            "player": {"type": "string"},
                            "salary": {"type": "integer"}
                        }
                    }
                },
                "incoming": {
                    "type": "array",
                    "description": "Players being received with their salaries",
                    "items": {
                        "type": "object",
                        "properties": {
                            "player": {"type": "string"},
                            "salary": {"type": "integer"}
                        }
                    }
                },
                "team_over_cap": {
                    "type": "boolean",
                    "description": "Whether the acquiring team is over the salary cap",
                    "default": True
                }
            },
            "required": ["outgoing", "incoming"]
        }
    },
    {
        "name": "find_trade_pieces",
        "description": "Find players on a team whose combined salaries could match a target salary for a trade.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team_abbrev": {
                    "type": "string",
                    "description": "Team abbreviation (e.g., 'NYK')"
                },
                "target_salary": {
                    "type": "integer",
                    "description": "Target salary to match (the incoming player's salary)"
                }
            },
            "required": ["team_abbrev", "target_salary"]
        }
    },
    {
        "name": "get_league_leaders",
        "description": "Get league-wide stat leaders for the full season, or look up where a single player ranks. Supports base stats (pts, ast, reb, blk, stl, stocks) AND advanced stats (def_rating, off_rating, net_rating, ts_pct, usg_pct). Useful for 'who leads the league in blocks', 'top 3pt shooters', 'all-defense candidates', 'best defensive ratings', 'top 10 by stocks', or 'where does maxey rank in scoring'. Call multiple times with different stats to build a complete picture (e.g., stocks + def_rating for defensive analysis).",
        "input_schema": {
            "type": "object",
            "properties": {
                "stat": {
                    "type": "string",
                    "description": "Stat to sort/rank by. Base: 'pts', 'ast', 'reb', 'blk', 'stl', 'stocks' (STL+BLK), 'fg3_pct', 'fg_pct'. Advanced: 'def_rating' (lower=better), 'off_rating', 'net_rating', 'ts_pct', 'usg_pct'. Default 'pts'.",
                    "default": "pts"
                },
                "player_name": {
                    "type": "string",
                    "description": "Optional player name — returns that player's stats and league rank"
                },
                "min_gp": {
                    "type": "integer",
                    "description": "Minimum games played filter (default 20). Use a low value like 5-10 for award discussions to avoid cutting eligible candidates — then note GP context in the response.",
                    "default": 20
                },
                "min_mpg": {
                    "type": "number",
                    "description": "Minimum minutes per game filter (default 0). Important for advanced stats like def_rating to filter out low-minute players — use 20+ for meaningful results.",
                    "default": 0
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of results to return (default 10)",
                    "default": 10
                }
            },
            "required": []
        }
    },
    {
        "name": "get_quarter_stats",
        "description": "Get per-quarter stats — league leaders for a specific quarter, or a single player's quarter stats. Useful for 'best 4th quarter scorers', 'top Q1 3pt shooters', or 'maxey 4th quarter stats'. Use totals=true with min_fga for queries like 'best Q4 3pt shooter with 50+ attempts'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "quarter": {
                    "type": "integer",
                    "description": "Quarter number (1-4)"
                },
                "stat": {
                    "type": "string",
                    "description": "Stat to sort by: 'pts', 'fg3_pct', 'fg3m', 'fg3a', 'ast', 'reb', 'fg_pct', etc. Default 'pts'.",
                    "default": "pts"
                },
                "player_name": {
                    "type": "string",
                    "description": "Optional player name to filter to one player"
                },
                "min_gp": {
                    "type": "integer",
                    "description": "Minimum games played filter (default 20, important for % stats)",
                    "default": 20
                },
                "min_fga": {
                    "type": "integer",
                    "description": "Minimum field goal attempts in that quarter (default 0). For 3PT stats, filters by FG3A. Use with totals=true for actual attempt counts like 'min 50 3PA'.",
                    "default": 0
                },
                "totals": {
                    "type": "boolean",
                    "description": "If true, returns season totals instead of per-game averages. Use this when filtering by actual attempt counts (e.g., 'min 50 3PA').",
                    "default": False
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of results to return (default 10)",
                    "default": 10
                }
            },
            "required": ["quarter"]
        }
    },
    {
        "name": "get_clutch_stats",
        "description": "Get clutch time stats (last 5 minutes, within 5 points) — league leaders or a single player. Useful for 'clutch scorers', 'best clutch 3pt shooters', or 'maxey clutch stats'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "stat": {
                    "type": "string",
                    "description": "Stat to sort by: 'pts', 'fg3_pct', 'ast', 'reb', 'fg_pct', etc. Default 'pts'.",
                    "default": "pts"
                },
                "player_name": {
                    "type": "string",
                    "description": "Optional player name to filter to one player"
                },
                "min_gp": {
                    "type": "integer",
                    "description": "Minimum games played filter (default 20)",
                    "default": 20
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of results to return (default 10)",
                    "default": 10
                }
            },
            "required": []
        }
    },
    {
        "name": "get_shot_zone_leaders",
        "description": "Get shooting leaders by court zone (left corner 3, right corner 3, above the break 3, mid-range, paint, restricted area), or a single player's zone-by-zone breakdown. Use zone='all' with a player_name to get their full shot chart breakdown.",
        "input_schema": {
            "type": "object",
            "properties": {
                "zone": {
                    "type": "string",
                    "description": "Shot zone: 'left_corner_3', 'right_corner_3', 'corner_3' (both corners combined), 'above_the_break_3' (or 'top'), 'mid_range', 'paint', 'restricted_area' (or 'rim'). Use 'all' with player_name for full breakdown."
                },
                "player_name": {
                    "type": "string",
                    "description": "Optional player name. With zone='all', returns all zones for that player."
                },
                "min_fga": {
                    "type": "integer",
                    "description": "Minimum total FGA in that zone for the season (default 30). Filters out low-volume shooters.",
                    "default": 30
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of results to return (default 10)",
                    "default": 10
                }
            },
            "required": ["zone"]
        }
    },
    {
        "name": "get_matchup_stats",
        "description": "Get player-vs-player matchup data. Shows who defends a player the most and how the player shoots against each defender, or who a player guards and how those opponents shoot. Useful for 'best defenders against Brunson', 'how does Brunson do against Daniels', 'who does Wembanyama guard'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {
                    "type": "string",
                    "description": "The primary player to look up"
                },
                "vs_player": {
                    "type": "string",
                    "description": "Optional specific opponent to filter to (e.g., 'Dyson Daniels')"
                },
                "mode": {
                    "type": "string",
                    "description": "'offense' = who defends this player and how does he shoot against them (default). 'defense' = who does this player guard and how do those opponents shoot.",
                    "enum": ["offense", "defense"],
                    "default": "offense"
                },
                "min_poss": {
                    "type": "number",
                    "description": "Minimum partial possessions for the matchup (default 20). Lower for specific vs_player lookups.",
                    "default": 20
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of matchups to return (default 10)",
                    "default": 10
                }
            },
            "required": ["player_name"]
        }
    },
    {
        "name": "get_game_matchups",
        "description": "Get player-vs-player matchup data for a specific game. Use this for per-game defensive matchups like 'who defended Cade in last night's game'. Requires a game_id (use get_game_log or ask user for date to find the game).",
        "input_schema": {
            "type": "object",
            "properties": {
                "game_id": {
                    "type": "string",
                    "description": "NBA game ID (e.g., '0022500742')"
                },
                "player_name": {
                    "type": "string",
                    "description": "Optional player name to filter matchups for"
                }
            },
            "required": ["game_id"]
        }
    },
    {
        "name": "get_news",
        "description": "Get recent NBA news and insider reports. Returns latest headlines from curated NBA insiders (Twitter, RSS, Reddit), or search by topic/team. Use for trade rumors, injury reports, breaking news, or 'what's happening with [team/player]'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "Optional topic to search (e.g., 'knicks', 'trade rumors', 'injury'). If omitted, returns latest insider headlines."
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of items to return (default 10)",
                    "default": 10
                }
            },
            "required": []
        }
    },
    {
        "name": "get_news_digest",
        "description": "Get a clustered news digest — groups recent headlines into storylines. Use for overview/summary requests like 'what's happening in the NBA', 'give me a news digest', or 'summarize today's NBA news'. Optionally scoped to a team.",
        "input_schema": {
            "type": "object",
            "properties": {
                "scope": {
                    "type": "string",
                    "description": "Optional team name or abbreviation to scope the digest (e.g., 'knicks', 'LAL'). If omitted, returns league-wide digest."
                }
            },
            "required": []
        }
    },
    {
        "name": "get_team_cap_info",
        "description": "Get team payroll, salary cap, and cap space with multi-year outlook. Use for detailed cap analysis, 'how much cap space do the knicks have', or 'are the lakers over the cap'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team_abbrev": {
                    "type": "string",
                    "description": "Team abbreviation (e.g., 'NYK', 'PHI', 'LAL')"
                }
            },
            "required": ["team_abbrev"]
        }
    },
    {
        "name": "get_scoreboard",
        "description": "Get today's NBA scoreboard — scores, schedule, game status. Returns all games for a given date with scores, quarter breakdowns, and game status (upcoming/live/final). If no date given, defaults to today (falls back to yesterday if no games today).",
        "input_schema": {
            "type": "object",
            "properties": {
                "game_date": {
                    "type": "string",
                    "description": "Date in 'YYYY-MM-DD' format. Defaults to today."
                }
            },
            "required": []
        }
    },
    {
        "name": "get_game_detail",
        "description": "Get detailed game summary — quarter-by-quarter scores, top performers (pts leaders), team stats (FG%, 3PT%, FT%, REB, AST, TOV). Requires a game_id from get_scoreboard.",
        "input_schema": {
            "type": "object",
            "properties": {
                "game_id": {
                    "type": "string",
                    "description": "NBA game ID (e.g., '0022500789')"
                }
            },
            "required": ["game_id"]
        }
    },
    {
        "name": "get_box_score",
        "description": "Get full box score for a game — player-by-player stats (MIN, PTS, REB, AST, STL, BLK, FG, 3PT, FT, +/-) for both teams. Requires a game_id from get_scoreboard.",
        "input_schema": {
            "type": "object",
            "properties": {
                "game_id": {
                    "type": "string",
                    "description": "NBA game ID (e.g., '0022500789')"
                }
            },
            "required": ["game_id"]
        }
    },
    {
        "name": "get_standings",
        "description": "Get current NBA standings by conference — wins, losses, win%, games back, home/road records, L10, streak. Use for 'standings', 'eastern conference standings', 'where are the knicks in the standings'.",
        "input_schema": {
            "type": "object",
            "properties": {
                "conference": {
                    "type": "string",
                    "description": "Optional — 'East' or 'West'. If omitted, returns both conferences."
                }
            },
            "required": []
        }
    }
]

class NumpyEncoder(json.JSONEncoder):
    """Handle numpy types in JSON serialization."""
    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


# Tool execution mapping
TOOL_FUNCTIONS = {
    "get_player_info": get_player_info,
    "get_player_stats": get_player_stats,
    "get_game_log": get_game_log,
    "get_team_roster": get_team_roster,
    "get_player_contract": get_player_contract,
    "get_team_salaries": get_team_salaries,
    "get_odds": get_odds,
    "get_props": get_props,
    "compute_trend": compute_trend,
    "compute_splits": compute_splits,
    "check_trade_salary": check_trade_salary,
    "find_trade_pieces": find_trade_pieces,
    "get_league_leaders": get_league_leaders,
    "get_quarter_stats": get_quarter_stats,
    "get_clutch_stats": get_clutch_stats,
    "get_shot_zone_leaders": get_shot_zone_leaders,
    "get_matchup_stats": get_matchup_stats,
    "get_game_matchups": get_game_matchups,
    "get_news": get_news,
    "get_news_digest": get_news_digest,
    "get_team_cap_info": get_team_cap_info,
    "get_scoreboard": get_scoreboard,
    "get_game_detail": get_game_detail,
    "get_box_score": get_box_score,
    "get_standings": get_standings,
}


def _tool_status_message(tool_name: str, tool_input: dict) -> str:
    """Generate a human-readable status message for a tool call."""
    name = tool_input.get("player_name", tool_input.get("team_name", ""))

    messages = {
        "get_player_info": f"Looking up {name}...",
        "get_player_stats": f"Fetching stats for {name}...",
        "get_game_log": f"Pulling game log for {name}...",
        "get_team_roster": f"Loading roster for {tool_input.get('team_name', '')}...",
        "get_player_contract": f"Checking contract for {name}...",
        "get_team_salaries": f"Fetching {tool_input.get('team_abbrev', '')} salaries...",
        "get_odds": "Fetching odds...",
        "get_props": f"Fetching props{' for ' + name if name else ''}...",
        "compute_trend": f"Computing trend for {name}...",
        "compute_splits": f"Computing splits for {name}...",
        "check_trade_salary": "Validating trade structure...",
        "find_trade_pieces": f"Finding trade pieces on {tool_input.get('team_abbrev', '')}...",
        "get_league_leaders": f"Fetching league leaders{' for ' + name if name else ''}...",
        "get_quarter_stats": f"Fetching Q{tool_input.get('quarter', '')} stats{' for ' + name if name else ''}...",
        "get_clutch_stats": f"Fetching clutch stats{' for ' + name if name else ''}...",
        "get_shot_zone_leaders": f"Fetching shot zone data{' for ' + name if name else ''}...",
        "get_matchup_stats": f"Fetching matchup data for {name}...",
        "get_game_matchups": f"Fetching game matchups{' for ' + name if name else ''}...",
        "get_news": f"Fetching NBA news...",
        "get_news_digest": f"Generating news digest...",
        "get_team_cap_info": f"Fetching cap info for {tool_input.get('team_abbrev', '')}...",
        "get_scoreboard": f"Fetching scoreboard...",
        "get_game_detail": f"Fetching game detail...",
        "get_box_score": f"Fetching box score...",
        "get_standings": f"Fetching standings...",
    }

    return messages.get(tool_name, f"Running {tool_name}...")


def execute_tool(tool_name: str, tool_input: dict) -> dict:
    """Execute a tool and return its result."""
    if tool_name not in TOOL_FUNCTIONS:
        return {"error": f"Unknown tool: {tool_name}"}

    try:
        func = TOOL_FUNCTIONS[tool_name]
        result = func(**tool_input)
        return result
    except Exception as e:
        return {"error": f"Tool execution failed: {str(e)}"}


def run_agent(user_query: str, conversation: list = None, on_status=None) -> str:
    """
    Run the Billy agent on a user query.

    Args:
        user_query: The user's question
        conversation: Optional existing conversation history
        on_status: Optional callback function for status updates

    Returns:
        The agent's response
    """
    if conversation is None:
        conversation = []

    conversation.append({"role": "user", "content": user_query})

    tools_called = []
    tool_call_count = 0
    total_input_tokens = 0
    total_output_tokens = 0

    is_first_call = True

    while True:
        # Emit status before calling Claude
        if on_status:
            if is_first_call:
                on_status("Analyzing...")
                is_first_call = False
            else:
                on_status("Analyzing results...")

        # Call Claude
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation
        )

        # Track tokens
        total_input_tokens += response.usage.input_tokens
        total_output_tokens += response.usage.output_tokens

        # Check for tool use
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if not tool_use_blocks:
            # No tools - extract final text response
            text_blocks = [b for b in response.content if b.type == "text"]
            final_response = text_blocks[0].text if text_blocks else "No response generated."

            # Log the query
            log_query(
                query=user_query,
                tools_called=tools_called,
                response=final_response,
                tokens={"input": total_input_tokens, "output": total_output_tokens}
            )

            return final_response

        # Safety limit
        tool_call_count += len(tool_use_blocks)
        if tool_call_count > MAX_TOOL_CALLS:
            return "I've hit my limit of tool calls for this query. Try breaking it into smaller questions."

        # Add assistant response to conversation
        conversation.append({"role": "assistant", "content": response.content})

        # Execute tools
        tool_results = []
        for tool_use in tool_use_blocks:
            if on_status:
                on_status(_tool_status_message(tool_use.name, tool_use.input))

            result = execute_tool(tool_use.name, tool_use.input)

            # Track for logging
            tools_called.append({
                "tool": tool_use.name,
                "input": tool_use.input,
                "output": result
            })

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_use.id,
                "content": json.dumps(result, cls=NumpyEncoder)
            })

        # Add tool results to conversation
        conversation.append({"role": "user", "content": tool_results})
