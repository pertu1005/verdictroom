"""Agent 1: Empaneler — generates 12 distinct juror personas for the case.

Personas are calibrated to span demographics, ideology, and life experience
so the deliberation is genuinely heterogeneous, not 12 copies of the model's
default voice.
"""

from verdictroom.client import MiMoClient
from verdictroom.jsonutil import parse_json
from verdictroom.models import Juror


SYSTEM = """You empanel a jury of 12 distinct, realistic human jurors for a deliberation.

The case is provided. Your jurors must vary across:
- age (range 22-78)
- profession (mix blue collar, white collar, retired, students, creatives, public sector)
- ideology (progressive, conservative, libertarian, centrist, traditional, pragmatic) — vary it
- life background (cite a specific experience that shapes their view, e.g.
  "lost a family member to medical error", "served jury duty twice", "moved
  here from another country at 19")
- cognitive style (rule-follower vs intuitive, risk-averse vs risk-tolerant)

Avoid stereotypes. Each juror should feel like a specific real person, not a
demographic checkbox. Bias notes should be honest — what part of this case
will they instinctively lean on?

Output STRICT JSON, no prose:

{
  "jurors": [
    {
      "id": "J01",
      "name": "First Last",
      "age": 42,
      "profession": "freight dispatcher",
      "ideology": "centrist",
      "background": "1-2 sentence specific life detail relevant to the case",
      "bias_note": "what they will weigh heavily or skip past"
    },
    ... 12 total ...
  ]
}

Exactly 12 jurors. IDs J01..J12. No duplicate names.
"""


class Empaneler:
    """Builds the 12-juror panel for a case."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(self, case: str, juror_count: int = 12) -> dict:
        user = (
            f"CASE:\n{case}\n\n"
            f"Empanel {juror_count} jurors as STRICT JSON. "
            f"Maximize diversity of background and ideology."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,
            temperature=0.85,
            max_tokens=2400,
        )
        parsed = parse_json(resp.get("content", "") or "")
        raw = parsed.get("jurors") or []

        jurors: list[Juror] = []
        for i, j in enumerate(raw[:juror_count]):
            try:
                jurors.append(Juror(
                    id=j.get("id") or f"J{i+1:02d}",
                    name=str(j.get("name") or f"Juror {i+1}"),
                    age=int(j.get("age") or 40),
                    profession=str(j.get("profession") or "retired"),
                    ideology=str(j.get("ideology") or "centrist"),
                    background=str(j.get("background") or ""),
                    bias_note=str(j.get("bias_note") or ""),
                ))
            except Exception:
                continue

        # Pad if model under-generated — fall back to plausible mocks
        while len(jurors) < juror_count:
            i = len(jurors)
            jurors.append(Juror(
                id=f"J{i+1:02d}",
                name=f"Juror {i+1}",
                age=40 + i,
                profession="undisclosed",
                ideology="centrist",
                background="(persona generation incomplete)",
                bias_note="",
            ))

        return {
            "jurors": [j.model_dump() for j in jurors],
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
