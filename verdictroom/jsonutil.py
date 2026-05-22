"""Shared JSON-extraction helper used by every agent."""

import json
import re


_FENCE_RE = re.compile(r"```(?:json)?\s*(.+?)\s*```", re.DOTALL)


def parse_json(text: str) -> dict | list:
    """Best-effort JSON parser.

    Tolerates fenced code blocks, leading prose, and trailing junk by
    locating the largest balanced JSON object/array in the string.
    Returns {} on total failure.
    """
    if not text:
        return {}
    text = text.strip()
    # 1. Direct parse
    try:
        return json.loads(text)
    except Exception:
        pass
    # 2. Strip code fences
    m = _FENCE_RE.search(text)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    # 3. Locate first { ... } or [ ... ] balanced span
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start < 0:
            continue
        depth = 0
        for i in range(start, len(text)):
            c = text[i]
            if c == opener:
                depth += 1
            elif c == closer:
                depth -= 1
                if depth == 0:
                    candidate = text[start : i + 1]
                    try:
                        return json.loads(candidate)
                    except Exception:
                        break
    return {}
