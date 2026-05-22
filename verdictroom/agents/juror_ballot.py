"""Agent 3: JurorBallot — extract a structured vote from a juror's statement.

Run after each round. Returns {verdict, confidence, reasoning} per juror so
the deliberation engine can compute a tally and detect vote shifts.
"""

from verdictroom.client import MiMoClient
from verdictroom.jsonutil import parse_json


SYSTEM = """You convert a juror's spoken statement into a structured ballot.

Given the case prompt and the juror's most recent statement, output STRICT
JSON describing how this juror would vote RIGHT NOW:

{
  "verdict": "<short label, e.g. guilty | not_guilty | yes | no | permissible | impermissible | abstain>",
  "confidence": 0.0-1.0,
  "reasoning": "1-sentence justification grounded ONLY in what the juror said"
}

Rules:
- The verdict label set should match the case (binary unless the case clearly
  has more options). Pick consistent labels across the whole jury — if other
  jurors used "guilty"/"not_guilty", do the same.
- If the juror is openly undecided, use "abstain" with low confidence.
- DO NOT invent positions the juror did not state.
- JSON only, no prose.
"""


class JurorBallot:
    """Extracts a structured vote from a juror's statement."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        juror: dict,
        case: str,
        statement: str,
        verdict_options_hint: str = "",
    ) -> dict:
        user = (
            f"CASE:\n{case}\n\n"
            f"JUROR: {juror['id']} · {juror['name']} ({juror['ideology']})\n\n"
            f"STATEMENT:\n{statement}\n\n"
            + (f"Verdict options used so far: {verdict_options_hint}\n\n" if verdict_options_hint else "")
            + "Return ballot JSON only."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,
            temperature=0.1,
            max_tokens=180,
        )
        parsed = parse_json(resp.get("content", "") or "")
        verdict = (parsed.get("verdict") or "abstain").strip().lower().replace(" ", "_")
        try:
            conf = float(parsed.get("confidence") or 0.5)
        except Exception:
            conf = 0.5
        conf = max(0.0, min(1.0, conf))
        return {
            "juror_id": juror["id"],
            "verdict": verdict,
            "confidence": conf,
            "reasoning": (parsed.get("reasoning") or "").strip(),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
