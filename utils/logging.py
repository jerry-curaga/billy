"""
Scratchpad logging for observability.
"""

import os
import json
from datetime import datetime

SCRATCHPAD_DIR = os.path.join(os.path.dirname(__file__), '..', '.billy', 'scratchpad')


def log_query(query: str, tools_called: list, response: str, tokens: dict = None):
    """
    Log a query and its results to the scratchpad.

    Args:
        query: User's original query
        tools_called: List of {"tool": str, "input": dict, "output": dict}
        response: Final response text
        tokens: Optional token usage {"input": int, "output": int}
    """
    os.makedirs(SCRATCHPAD_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    slug = query[:30].lower().replace(" ", "_").replace("?", "")
    slug = ''.join(c for c in slug if c.isalnum() or c == '_')
    filename = f"{timestamp}_{slug}.md"

    tools_str = ""
    for i, tool in enumerate(tools_called, 1):
        tools_str += f"{i}. `{tool['tool']}({json.dumps(tool.get('input', {}), default=str)})`\n"
        output = tool.get('output', {})
        if isinstance(output, dict) and 'error' in output:
            tools_str += f"   → Error: {output['error']}\n"
        else:
            # Truncate long outputs
            output_str = json.dumps(output, default=str)
            if len(output_str) > 200:
                output_str = output_str[:200] + "..."
            tools_str += f"   → {output_str}\n"

    content = f"""# Query: {query}

## Timestamp
{datetime.now().isoformat()}

## Tools Called
{tools_str if tools_str else "None"}

## Response
{response[:2000]}{"..." if len(response) > 2000 else ""}

## Tokens
- Input: {tokens.get('input', 'N/A') if tokens else 'N/A'}
- Output: {tokens.get('output', 'N/A') if tokens else 'N/A'}
"""

    filepath = os.path.join(SCRATCHPAD_DIR, filename)
    with open(filepath, 'w') as f:
        f.write(content)

    return filepath
