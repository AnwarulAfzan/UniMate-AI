import json
import logging
import re
from typing import Any, Dict

logger = logging.getLogger(__name__)


def repair_and_parse_json(text: str) -> Dict[str, Any]:
    """Robustly parse LLM JSON responses, repairing markdown wrapping, unescaped characters, and truncated tokens."""
    if not text:
        raise ValueError("Empty response received from model.")

    s = text.strip()
    # Strip markdown code blocks
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    s = s.strip()

    start = s.find("{")
    if start != -1:
        s = s[start:]

    # 1. First attempt: standard parse with strict=False (allows raw newlines/tabs inside strings)
    try:
        return json.loads(s, strict=False)
    except Exception:
        pass

    # 2. Second attempt: strip trailing characters after last closing brace
    last_brace = s.rfind("}")
    if last_brace != -1:
        candidate = s[:last_brace + 1]
        try:
            return json.loads(candidate, strict=False)
        except Exception:
            pass

    # 3. Third attempt: Repair unclosed strings, open braces, and brackets
    in_string = False
    escape = False
    stack = []
    repaired_chars = []

    for c in s:
        if escape:
            repaired_chars.append(c)
            escape = False
            continue
        if c == "\\":
            escape = True
            repaired_chars.append(c)
            continue
        if c == '"':
            in_string = not in_string
            repaired_chars.append(c)
            continue

        if not in_string:
            if c in ("{", "["):
                stack.append("}" if c == "{" else "]")
            elif c in ("}", "]"):
                if stack and stack[-1] == c:
                    stack.pop()

        repaired_chars.append(c)

    # If truncated inside an open string, close it
    if in_string:
        repaired_chars.append('"')

    # Close any open objects/arrays in LIFO order
    while stack:
        repaired_chars.append(stack.pop())

    repaired_str = "".join(repaired_chars)
    # Remove trailing commas before closing braces/brackets: `, }` -> `}`
    repaired_str = re.sub(r",\s*([\]}])", r"\1", repaired_str)

    try:
        return json.loads(repaired_str, strict=False)
    except Exception as e:
        logger.warning(f"JSON repair failed: {e}. Raw snippet: {repaired_str[:200]}...{repaired_str[-200:]}")
        raise ValueError(f"Could not parse or repair model JSON output: {str(e)}")
