"""HTML renderer — produce the courtroom transcript artifact."""

import json
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


_PALETTE = [
    "#7170ff", "#10b981", "#f59e0b", "#ef4444", "#06b6d4", "#a855f7",
    "#ec4899", "#84cc16", "#f97316", "#3b82f6", "#14b8a6", "#eab308",
]


def _juror_color(idx: int) -> str:
    return _PALETTE[idx % len(_PALETTE)]


def render_artifact(result: dict) -> str:
    """Render the deliberation result as a self-contained HTML page."""
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("artifact.html.j2")

    jurors = result.get("jurors") or []
    juror_index = {j["id"]: i for i, j in enumerate(jurors)}
    juror_meta = {
        j["id"]: {**j, "color": _juror_color(juror_index[j["id"]])}
        for j in jurors
    }

    # Convert ballots to a per-round dict for fast lookup in template
    rounds = result.get("rounds") or []
    for r in rounds:
        r["ballot_by_juror"] = {b["juror_id"]: b for b in r.get("ballot", [])}

    return template.render(
        case=result.get("case", "") or "",
        jurors=jurors,
        juror_meta=juror_meta,
        rounds=rounds,
        verdict=result.get("verdict") or {},
        vote_curve_json=json.dumps(result.get("vote_curve", [])),
        round_labels=[r.get("label", f"Round {r.get('index')}") for r in rounds],
        flips=result.get("flips", 0),
        run_id=result.get("run_id", ""),
        total_tokens=result.get("total_tokens", 0),
        elapsed_seconds=result.get("elapsed_seconds", 0),
        generated_at=datetime.now(timezone.utc).isoformat(),
    )
