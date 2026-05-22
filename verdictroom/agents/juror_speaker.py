"""Agent 2: JurorSpeaker — generates a single juror's spoken statement for a round.

Each round has a different rhetorical mode (open, cross-examine, reframe,
holdout, final). The speaker is grounded in the juror's persona AND the
prior transcript so the conversation accumulates pressure across rounds.
"""

from verdictroom.client import MiMoClient
from verdictroom.models import Juror


ROUND_INSTRUCTIONS = {
    1: (
        "OPENING POSITIONS — State your initial verdict and the 1-2 strongest "
        "reasons that ground it. Stay in your character; reference your own "
        "background ONLY if it sharpens the point. Keep it under 120 words."
    ),
    2: (
        "CROSS-EXAMINATION — Pick the SINGLE weakest argument from another "
        "juror's opening (cite their juror_id) and challenge it directly. Do "
        "not restate your own position; pressure-test theirs. Under 110 words."
    ),
    3: (
        "EVIDENCE REFRAMING — Take a fact from the case you previously "
        "underweighted and re-examine it through another juror's framing. Be "
        "honest if your view shifted; if it did not, say what would shift it. "
        "Under 110 words."
    ),
    4: (
        "LAST HOLDOUTS — If you are in the minority on the prior ballot, "
        "defend your hold and explicitly answer the strongest opposing point. "
        "If you are in the majority, briefly acknowledge what you find "
        "compelling about the minority case before reaffirming. Under 110 words."
    ),
    5: (
        "FINAL BALLOT — Lock in your final verdict in 1 paragraph. State "
        "what you would have needed to be persuaded otherwise. Under 90 words."
    ),
}


SYSTEM = """You are speaking AS a specific juror in a deliberation room.

You will be given:
- Your juror persona (id, name, age, profession, ideology, background, bias)
- The case
- A condensed transcript of prior rounds (other jurors' statements + ballots)
- Instructions for the current round

Speak in the FIRST PERSON. Match the juror's likely vocabulary and rhetorical
style — a 67-year-old retired electrician does not talk like a 24-year-old
PhD student. Reference other jurors by id (e.g. "J03 said...") when the round
calls for it. Be specific, not generic. If your view shifts, say so plainly.

Output ONE paragraph of plain prose. NO JSON. NO meta-commentary about being
an AI. Stay strictly in character.
"""


class JurorSpeaker:
    """Renders a single juror's statement for a single round."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        juror: dict,
        case: str,
        round_index: int,
        transcript_block: str,
        prior_ballot_summary: str = "",
    ) -> dict:
        instr = ROUND_INSTRUCTIONS.get(round_index, ROUND_INSTRUCTIONS[5])

        user = (
            f"YOUR PERSONA:\n"
            f"id={juror['id']} · {juror['name']}, {juror['age']}, "
            f"{juror['profession']} · {juror['ideology']}\n"
            f"background: {juror.get('background','')}\n"
            f"bias note: {juror.get('bias_note','')}\n\n"
            f"CASE:\n{case}\n\n"
            f"PRIOR TRANSCRIPT:\n{transcript_block or '(none — this is round 1)'}\n\n"
            f"PRIOR BALLOT:\n{prior_ballot_summary or '(no ballot yet)'}\n\n"
            f"ROUND {round_index} INSTRUCTION:\n{instr}\n\n"
            f"Speak now."
        )

        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,
            temperature=0.75,
            max_tokens=380,
        )
        return {
            "text": (resp.get("content") or "").strip(),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
