"""Deliberation engine — orchestrates all 4 agents across N rounds.

Pipeline:
  1. Empaneler builds 12 jurors
  2. For each round 1..N:
       - All 12 jurors speak in parallel (JurorSpeaker, capped concurrency)
       - All 12 ballots are extracted in parallel (JurorBallot)
       - Tally is computed and stored on the round
  3. Foreman reads the full transcript + final tally and writes the verdict
"""

import asyncio
import time
import uuid
from collections import Counter

from verdictroom.client import MiMoClient
from verdictroom.tracker import TokenTracker
from verdictroom.config import ROUND_LABELS
from verdictroom.agents.empaneler import Empaneler
from verdictroom.agents.juror_speaker import JurorSpeaker
from verdictroom.agents.juror_ballot import JurorBallot
from verdictroom.agents.foreman import Foreman


class DeliberationEngine:
    """Orchestrates a full case — empanel → N rounds → final verdict."""

    def __init__(self, client: MiMoClient, tracker: TokenTracker):
        self.client = client
        self.tracker = tracker
        self.empaneler = Empaneler(client)
        self.speaker = JurorSpeaker(client)
        self.ballot = JurorBallot(client)
        self.foreman = Foreman(client)

    def _record(self, run_id: str, agent: str, tokens: int):
        self.tracker.record(tokens, agent=agent, run_id=run_id)

    @staticmethod
    def _format_transcript(rounds: list[dict], jurors_by_id: dict) -> str:
        """Compact prior-round transcript for grounding subsequent rounds."""
        chunks: list[str] = []
        for r in rounds:
            chunks.append(f"== Round {r['index']}: {r['label']} ==")
            for s in r["statements"]:
                jid = s["juror_id"]
                name = jurors_by_id.get(jid, {}).get("name", jid)
                chunks.append(f"[{jid} · {name}] {s['text']}")
            tally = r.get("tally") or {}
            if tally:
                chunks.append(
                    "Ballot: "
                    + ", ".join(f"{k}={v}" for k, v in tally.items())
                )
            chunks.append("")
        return "\n".join(chunks).strip()

    @staticmethod
    def _format_ballot_summary(ballot: list[dict]) -> str:
        """Compact prior-ballot summary fed back to each juror."""
        if not ballot:
            return ""
        c = Counter(v["verdict"] for v in ballot)
        return ", ".join(f"{k}={v}" for k, v in c.most_common())

    async def run(
        self,
        case: str,
        rounds: int = 5,
        juror_count: int = 12,
        progress_cb=None,
        concurrency: int = 6,
    ) -> dict:
        """Run a full case end-to-end."""
        run_id = str(uuid.uuid4())[:8]
        start = time.time()

        def emit(stage, **kw):
            if progress_cb:
                try:
                    progress_cb(stage, **kw)
                except Exception:
                    pass

        # 1. Empanel
        emit("empanel", status="start")
        empanel_res = await self.empaneler.run(case, juror_count=juror_count)
        self._record(run_id, "empaneler", empanel_res["tokens"])
        jurors: list[dict] = empanel_res["jurors"]
        jurors_by_id = {j["id"]: j for j in jurors}
        emit("empanel", status="done", count=len(jurors))

        # 2. Rounds
        rounds_data: list[dict] = []
        sem = asyncio.Semaphore(concurrency)
        verdict_options_hint = ""

        for r_idx in range(1, rounds + 1):
            label = ROUND_LABELS[r_idx - 1] if r_idx - 1 < len(ROUND_LABELS) else f"Round {r_idx}"
            emit("round", status="start", index=r_idx, label=label)

            transcript_block = self._format_transcript(rounds_data, jurors_by_id)
            prior_ballot = rounds_data[-1]["ballot"] if rounds_data else []
            prior_ballot_summary = self._format_ballot_summary(prior_ballot)

            # 2a. Statements (parallel, capped)
            async def speak_one(juror):
                async with sem:
                    return juror, await self.speaker.run(
                        juror=juror,
                        case=case,
                        round_index=r_idx,
                        transcript_block=transcript_block,
                        prior_ballot_summary=prior_ballot_summary,
                    )

            speak_results = await asyncio.gather(
                *(speak_one(j) for j in jurors), return_exceptions=False
            )
            statements: list[dict] = []
            for juror, sr in speak_results:
                self._record(run_id, "juror_speaker", sr.get("tokens", 0))
                statements.append({
                    "juror_id": juror["id"],
                    "text": sr.get("text") or "",
                    "targets": [],
                    "tokens": sr.get("tokens", 0),
                })

            # 2b. Ballots (parallel, capped)
            async def vote_one(juror, statement_text):
                async with sem:
                    return await self.ballot.run(
                        juror=juror,
                        case=case,
                        statement=statement_text,
                        verdict_options_hint=verdict_options_hint,
                    )

            ballot_tasks = [
                vote_one(jurors_by_id[s["juror_id"]], s["text"]) for s in statements
            ]
            ballots = await asyncio.gather(*ballot_tasks, return_exceptions=False)
            for b in ballots:
                self._record(run_id, "juror_ballot", b.get("tokens", 0))

            tally = dict(Counter(b["verdict"] for b in ballots))
            # Lock verdict-label namespace after first round so labels stay consistent
            if r_idx == 1 and not verdict_options_hint:
                verdict_options_hint = ", ".join(sorted(tally.keys()))

            round_obj = {
                "index": r_idx,
                "label": label,
                "statements": statements,
                "ballot": [{
                    "juror_id": b["juror_id"],
                    "verdict": b["verdict"],
                    "confidence": b["confidence"],
                    "reasoning": b["reasoning"],
                } for b in ballots],
                "tally": tally,
                "tokens": sum(s["tokens"] for s in statements) + sum(b.get("tokens", 0) for b in ballots),
            }
            rounds_data.append(round_obj)
            emit("round", status="done", index=r_idx, label=label, tally=tally)

        # 3. Final verdict
        emit("verdict", status="start")
        final_tally = rounds_data[-1]["tally"] if rounds_data else {}
        full_transcript = self._format_transcript(rounds_data, jurors_by_id)
        verdict_res = await self.foreman.run(
            case=case,
            jurors=jurors,
            transcript=full_transcript,
            final_tally=final_tally,
        )
        self._record(run_id, "foreman", verdict_res.get("tokens", 0))
        emit("verdict", status="done")

        # 4. Vote curve — series of {round, verdict, count} for charting
        all_verdicts: set[str] = set()
        for r in rounds_data:
            all_verdicts.update(r.get("tally", {}).keys())
        vote_curve = []
        for v in sorted(all_verdicts):
            vote_curve.append({
                "verdict": v,
                "series": [r.get("tally", {}).get(v, 0) for r in rounds_data],
            })

        # 5. Vote shifts — count per-juror flips between consecutive rounds
        flips = 0
        if len(rounds_data) >= 2:
            for r_prev, r_cur in zip(rounds_data, rounds_data[1:]):
                prev_map = {b["juror_id"]: b["verdict"] for b in r_prev["ballot"]}
                cur_map = {b["juror_id"]: b["verdict"] for b in r_cur["ballot"]}
                for jid, v in cur_map.items():
                    if prev_map.get(jid) and prev_map[jid] != v:
                        flips += 1

        elapsed = time.time() - start
        total_tokens = (
            empanel_res["tokens"]
            + sum(r["tokens"] for r in rounds_data)
            + verdict_res.get("tokens", 0)
        )

        return {
            "run_id": run_id,
            "case": case,
            "jurors": jurors,
            "rounds": rounds_data,
            "vote_curve": vote_curve,
            "flips": flips,
            "verdict": verdict_res.get("verdict") or {},
            "total_tokens": total_tokens,
            "elapsed_seconds": round(elapsed, 2),
            "errors": [
                e for e in [empanel_res.get("error"), verdict_res.get("error")] if e
            ],
        }
