"""
Output formatting utilities.
"""


def format_table(headers: list, rows: list, alignments: list = None) -> str:
    """
    Format data as a simple ASCII table.

    Args:
        headers: Column headers
        rows: List of row data (each row is a list)
        alignments: Optional list of 'l', 'r', 'c' for each column

    Returns:
        Formatted table string
    """
    if not rows:
        return "No data"

    # Calculate column widths
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            if i < len(widths):
                widths[i] = max(widths[i], len(str(cell)))

    # Default alignments
    if not alignments:
        alignments = ['l'] * len(headers)

    def align_cell(text, width, alignment):
        text = str(text)
        if alignment == 'r':
            return text.rjust(width)
        elif alignment == 'c':
            return text.center(width)
        else:
            return text.ljust(width)

    # Build table
    lines = []

    # Header
    header_line = "  ".join(align_cell(h, widths[i], alignments[i])
                           for i, h in enumerate(headers))
    lines.append(header_line)

    # Separator
    sep_line = "  ".join("-" * w for w in widths)
    lines.append(sep_line)

    # Rows
    for row in rows:
        row_line = "  ".join(align_cell(cell, widths[i], alignments[i])
                           for i, cell in enumerate(row))
        lines.append(row_line)

    return "\n".join(lines)


def format_player_card(stats: dict, contract: dict = None) -> str:
    """
    Format player info as a card.

    Args:
        stats: Player stats dict
        contract: Optional contract dict

    Returns:
        Formatted card string
    """
    lines = []

    # Header
    name = stats.get('player', 'Unknown')
    team = stats.get('team', '???')
    lines.append(f"{name.upper()} | {team}")
    lines.append("-" * 40)

    # Stats
    lines.append(f"Season:  {stats.get('ppg', 0)} PTS | {stats.get('apg', 0)} AST | {stats.get('rpg', 0)} REB")
    lines.append(f"Shooting: {stats.get('fg_pct', 0)}% FG | {stats.get('fg3_pct', 0)}% 3PT | {stats.get('ft_pct', 0)}% FT")
    lines.append(f"Games:   {stats.get('games', 0)} | MPG: {stats.get('mpg', 0)}")

    # Contract if available
    if contract and 'error' not in contract:
        lines.append("-" * 40)
        lines.append(f"Contract: {contract.get('aav', 'N/A')} / {contract.get('years_remaining', '?')} yrs remaining")

    return "\n".join(lines)
