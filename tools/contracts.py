"""
Contract data tools — SQLite-first (from Basketball-Reference scraper) with CSV fallback.
"""

import json
import os
import re
import sqlite3

import pandas as pd
from datetime import datetime

# Paths
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'contracts.db')
CSV_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'nba_contracts.csv')

# CSV cache
_contracts_df = None


def _current_season_key():
    """Get current season key like '2025-26' for JSON salary lookups."""
    now = datetime.now()
    year = now.year if now.month >= 10 else now.year - 1
    return f"{year}-{str(year + 1)[-2:]}"


def _get_db():
    """Get a SQLite connection if the contracts DB exists."""
    if os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.Error:
            return None
    return None


# ---------------------------------------------------------------------------
# CSV fallback (original Spotrac loader)
# ---------------------------------------------------------------------------

def _load_contracts_csv():
    """Load and parse the Spotrac CSV."""
    global _contracts_df
    if _contracts_df is None:
        _contracts_df = pd.read_csv(CSV_PATH)

        # Clean up team column (has extra whitespace like "BOS                  BOS")
        _contracts_df['Team_Clean'] = _contracts_df['Team                     Currently With'].str.split().str[0]

        # Parse salary strings to integers
        def parse_salary(s):
            if pd.isna(s):
                return 0
            return int(re.sub(r'[$,]', '', str(s)))

        _contracts_df['Value_Int'] = _contracts_df['Value'].apply(parse_salary)
        _contracts_df['AAV_Int'] = _contracts_df['AAV'].apply(parse_salary)

    return _contracts_df


def _get_player_contract_csv(player_name):
    """Get player contract from CSV (fallback)."""
    try:
        df = _load_contracts_csv()
    except Exception:
        return None

    matches = df[df['Player'].str.lower().str.contains(player_name.lower(), na=False)]
    if matches.empty:
        return None

    row = matches.iloc[0]
    current_year = datetime.now().year
    years_remaining = max(0, int(row['End']) - current_year + 1)

    return {
        "player": row['Player'],
        "team": row['Team_Clean'],
        "position": row['Pos'],
        "current_salary": row['AAV'],
        "current_salary_int": int(row['AAV_Int']),
        "aav": row['AAV'],
        "aav_int": int(row['AAV_Int']),
        "contract_years": f"{int(row['Start'])}-{int(row['End'])}",
        "years_remaining": years_remaining,
    }


def _get_team_salaries_csv(team_abbrev):
    """Get team salaries from CSV (fallback)."""
    try:
        df = _load_contracts_csv()
    except Exception:
        return None

    team_df = df[df['Team_Clean'] == team_abbrev.upper()]
    if team_df.empty:
        return None

    team_df = team_df.sort_values('AAV_Int', ascending=False)

    contracts = []
    for _, row in team_df.iterrows():
        contracts.append({
            "player": row['Player'],
            "position": row['Pos'],
            "aav": row['AAV'],
            "aav_int": int(row['AAV_Int']),
            "end_year": int(row['End']),
            "years_remaining": max(0, int(row['End']) - datetime.now().year + 1),
        })

    total_salary = int(team_df['AAV_Int'].sum())

    return {
        "team": team_abbrev.upper(),
        "total_salary": total_salary,
        "total_salary_formatted": f"${total_salary:,}",
        "player_count": len(contracts),
        "contracts": contracts,
    }


# ---------------------------------------------------------------------------
# SQLite readers
# ---------------------------------------------------------------------------

def _get_player_contract_db(conn, player_name):
    """Get player contract from SQLite."""
    season_key = _current_season_key()

    row = conn.execute(
        "SELECT * FROM player_contracts WHERE LOWER(player_name) LIKE ? LIMIT 1",
        (f"%{player_name.lower()}%",),
    ).fetchone()

    if not row:
        return None

    salaries = json.loads(row['salaries_json'])
    current_salary = salaries.get(season_key, 0)

    # If current season not found, use the first available
    if current_salary == 0 and salaries:
        first_key = sorted(salaries.keys())[0]
        current_salary = salaries[first_key]

    years_remaining = len(salaries)

    # Compute AAV
    total_value = sum(salaries.values())
    aav = total_value // years_remaining if years_remaining > 0 else 0

    # Build contract years string
    sorted_years = sorted(salaries.keys())
    if sorted_years:
        start_year = sorted_years[0].split('-')[0]
        end_year = "20" + sorted_years[-1].split('-')[1]
        contract_years = f"{start_year}-{end_year}"
    else:
        contract_years = "N/A"

    guaranteed = row['guaranteed']

    return {
        "player": row['player_name'],
        "team": row['team'],
        "position": None,
        "current_salary": f"${current_salary:,}",
        "current_salary_int": current_salary,
        "aav": f"${aav:,}",
        "aav_int": current_salary,  # CBA matching uses current season salary
        "contract_years": contract_years,
        "years_remaining": years_remaining,
        "guaranteed": f"${guaranteed:,}" if guaranteed else None,
        "guaranteed_int": guaranteed,
        "salary_by_year": salaries,
    }


def _get_team_salaries_db(conn, team_abbrev):
    """Get team salaries from SQLite."""
    season_key = _current_season_key()

    rows = conn.execute(
        "SELECT * FROM player_contracts WHERE team = ? ORDER BY player_name",
        (team_abbrev.upper(),),
    ).fetchall()

    if not rows:
        return None

    contracts = []
    for row in rows:
        salaries = json.loads(row['salaries_json'])
        current_salary = salaries.get(season_key, 0)
        if current_salary == 0 and salaries:
            first_key = sorted(salaries.keys())[0]
            current_salary = salaries[first_key]

        years_remaining = len(salaries)

        contracts.append({
            "player": row['player_name'],
            "position": None,
            "aav": f"${current_salary:,}",
            "aav_int": current_salary,
            "years_remaining": years_remaining,
        })

    # Sort by salary descending
    contracts.sort(key=lambda c: c['aav_int'], reverse=True)

    total_salary = sum(c['aav_int'] for c in contracts)

    result = {
        "team": team_abbrev.upper(),
        "total_salary": total_salary,
        "total_salary_formatted": f"${total_salary:,}",
        "player_count": len(contracts),
        "contracts": contracts,
    }

    # Add cap info if available
    cap_row = conn.execute(
        "SELECT value FROM contracts_meta WHERE key = 'salary_cap'"
    ).fetchone()
    if cap_row:
        salary_cap = int(cap_row['value'])
        result["salary_cap"] = salary_cap
        result["cap_space"] = salary_cap - total_salary

    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_player_contract(player_name: str) -> dict:
    """
    Get contract details for a player.

    Args:
        player_name: Player name (partial match supported)

    Returns:
        Dict with contract details or error
    """
    # Try SQLite first
    conn = _get_db()
    if conn:
        try:
            result = _get_player_contract_db(conn, player_name)
            if result:
                return result
        finally:
            conn.close()

    # Fallback to CSV
    result = _get_player_contract_csv(player_name)
    if result:
        return result

    return {"error": f"Contract not found for '{player_name}'"}


def get_team_salaries(team_abbrev: str) -> dict:
    """
    Get all contracts for a team.

    Args:
        team_abbrev: Team abbreviation (e.g., "NYK", "PHI")

    Returns:
        Dict with team salary info
    """
    # Try SQLite first
    conn = _get_db()
    if conn:
        try:
            result = _get_team_salaries_db(conn, team_abbrev)
            if result:
                return result
        finally:
            conn.close()

    # Fallback to CSV
    result = _get_team_salaries_csv(team_abbrev)
    if result:
        return result

    return {"error": f"No contracts found for team '{team_abbrev}'"}


def get_team_cap_info(team_abbrev: str) -> dict:
    """
    Get team payroll, salary cap, and cap space.

    Args:
        team_abbrev: Team abbreviation (e.g., "NYK", "PHI")

    Returns:
        Dict with cap info or error
    """
    conn = _get_db()
    if not conn:
        return {"error": "Contract database not available. Run: python collector.py --contracts"}

    try:
        season_key = _current_season_key()

        # Get team payroll from team_payrolls table
        payroll_row = conn.execute(
            "SELECT * FROM team_payrolls WHERE team = ?",
            (team_abbrev.upper(),),
        ).fetchone()

        # Get salary cap
        cap_row = conn.execute(
            "SELECT value FROM contracts_meta WHERE key = 'salary_cap'"
        ).fetchone()

        salary_cap = int(cap_row['value']) if cap_row else None

        if payroll_row:
            payrolls = json.loads(payroll_row['payrolls_json'])
            current_payroll = payrolls.get(season_key, 0)
            if current_payroll == 0 and payrolls:
                first_key = sorted(payrolls.keys())[0]
                current_payroll = payrolls[first_key]

            cap_space = (salary_cap - current_payroll) if salary_cap else None

            return {
                "team": team_abbrev.upper(),
                "team_name": payroll_row['team_name'],
                "payroll": current_payroll,
                "payroll_formatted": f"${current_payroll:,}",
                "salary_cap": salary_cap,
                "salary_cap_formatted": f"${salary_cap:,}" if salary_cap else None,
                "cap_space": cap_space,
                "cap_space_formatted": f"${cap_space:,}" if cap_space is not None else None,
                "over_cap": cap_space < 0 if cap_space is not None else None,
                "payroll_by_year": payrolls,
            }
        else:
            # Fall back to summing player_contracts
            team_result = _get_team_salaries_db(conn, team_abbrev)
            if not team_result:
                return {"error": f"No payroll data found for '{team_abbrev}'"}

            payroll = team_result['total_salary']
            cap_space = (salary_cap - payroll) if salary_cap else None

            return {
                "team": team_abbrev.upper(),
                "team_name": team_abbrev.upper(),
                "payroll": payroll,
                "payroll_formatted": f"${payroll:,}",
                "salary_cap": salary_cap,
                "salary_cap_formatted": f"${salary_cap:,}" if salary_cap else None,
                "cap_space": cap_space,
                "cap_space_formatted": f"${cap_space:,}" if cap_space is not None else None,
                "over_cap": cap_space < 0 if cap_space is not None else None,
            }
    finally:
        conn.close()
