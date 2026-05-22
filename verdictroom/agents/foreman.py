"""Agent 4: Foreman — synthesize the final verdict from all rounds.

Reads the entire transcript + final ballot and writes:
- the majority verdict + count
- the minority verdict + count
- a 2-paragraph majority opinion
- a 1-paragraph dissenting opinion
- the key turning point in deliberation
- a sentence/recommendation
"""

from verdictroom.client import MiMoClient
from verdictroom.jsonutil import parse_json
from verdictroom.models import Verdict


SYSTEM = """You are the foreman of a jury. After 5 rounds of deliberation and a
final ballot, you must publish the verdict.

You will be given:
- The case
- The juror panel (12 personas)
- A condensed transcript of all 5 rounds
- The final ballot tally

Output STRICT JSON:

{
  "majority_verdict": "<label>",
  "majority_count": <int>,
  "minority_count": <int>,
  "majority_opinion": "2 paragraphs, plain prose, summarizing the strongest reasons that carried the majority",
  "dissenting_opinion": "1 paragraph capturing the minority's core objection in their own framing — be fair to it",
  "key_turning_point": "1 sentence naming the round and the argument that shifted the most jurors",
  "sentence_or_recommendation": "the practical action this verdict implies (sentence, policy, advice, etc.)"
}

Be concrete. Cite specific juror ids in the opinions when a juror's argument
was decisive. If the panel was hung (e.g. 6-6), say so explicitly in the
verdict and explain why.
"""


class Foreman:
    """Final verdict synthesis."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        case: str,
        jurors: list[dict],
        transcript: str,
        final_tally: dict,
    ) -> dict:
        panel_block = "\n".join(
            f"- {j['id']} · {j['name']}, {j['age']}, {j['profession']} ({j['ideology']})"
            for j in jurors
        )
        tally_block = "\n".join(f"- {label}: {count}" for label, count in final_tally.items())

        user = (
            f"CASE:\n{case}\n\n"
            f"PANEL (12 jurors):\n{panel_block}\n\n"
            f"TRANSCRIPT:\n{transcript}\n\n"
            f"FINAL TALLY:\n{tally_block}\n\n"
            f"Publish the verdict as STRICT JSON."
        )

        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,
            temperature=0.4,
            max_tokens=1800,
        )
        parsed = parse_json(resp.get("content", "") or "")

        try:
            verdict = Verdict(
                majority_verdict=str(parsed.get("majority_verdict") or "hung").strip(),
                majority_count=int(parsed.get("majority_count") or 0),
                minority_count=int(parsed.get("minority_count") or 0),
                majority_opinion=str(parsed.get("majority_opinion") or "").strip(),
                dissenting_opinion=str(parsed.get("dissenting_opinion") or "").strip(),
                key_turning_point=str(parsed.get("key_turning_point") or "").strip(),
                sentence_or_recommendation=str(parsed.get("sentence_or_recommendation") or "").strip(),
            )
        except Exception:
            verdict = Verdict(
                majority_verdict="hung",
                majority_count=0,
                minority_count=0,
                majority_opinion="(verdict synthesis failed — see transcript)",
                dissenting_opinion="",
            )

        return {
            "verdict": verdict.model_dump(),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
