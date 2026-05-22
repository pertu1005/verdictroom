"""Smoke tests — verify all modules import + compiler runs end-to-end + agents work in mock mode."""

import asyncio


def test_imports():
    """All modules should import without errors."""
    import verdictroom
    import verdictroom.client
    import verdictroom.config
    import verdictroom.tracker
    import verdictroom.models
    import verdictroom.jsonutil
    import verdictroom.deliberation
    import verdictroom.cli
    import verdictroom.server
    import verdictroom.agents.empaneler
    import verdictroom.agents.juror_speaker
    import verdictroom.agents.juror_ballot
    import verdictroom.agents.foreman
    import verdictroom.renderer
    import verdictroom.renderer.compiler
    assert verdictroom.__version__ == "0.1.0"


def test_jsonutil_resilience():
    from verdictroom.jsonutil import parse_json
    assert parse_json('{"a": 1}') == {"a": 1}
    assert parse_json('```json\n{"a": 2}\n```') == {"a": 2}
    assert parse_json('Some preamble\n{"a": 3}\nTrailing.') == {"a": 3}
    assert parse_json('Junk [1,2,3] more.') == [1, 2, 3]
    assert parse_json('completely garbage') == {}


def test_models_validate():
    from verdictroom.models import Juror, Vote, Statement, Round, Verdict
    j = Juror(id="J01", name="Alice", age=42, profession="nurse")
    assert j.id == "J01"
    v = Vote(juror_id="J01", verdict="guilty", confidence=0.7)
    assert 0 <= v.confidence <= 1
    s = Statement(juror_id="J01", text="I think...")
    r = Round(index=1, label="Opening", statements=[s], ballot=[v], tally={"guilty": 1})
    assert r.tally["guilty"] == 1
    Verdict(majority_verdict="guilty", majority_count=8, minority_count=4,
            majority_opinion="...", dissenting_opinion="...")


def test_empaneler_mock_mode():
    """In mock mode, empaneler should still produce 12 jurors with valid IDs."""
    from verdictroom.client import MiMoClient
    from verdictroom.agents.empaneler import Empaneler

    client = MiMoClient(api_key="demo-key", base_url="http://noop", model="mock", mock=True)
    res = asyncio.run(Empaneler(client).run(
        case="Should the trolley swerve to kill 1 instead of 5?",
        juror_count=12,
    ))
    jurors = res["jurors"]
    assert len(jurors) == 12
    assert {j["id"] for j in jurors} == {f"J{i+1:02d}" for i in range(12)}
    assert all(j["age"] >= 22 for j in jurors)


def test_full_pipeline_mock():
    """Full deliberation should run end-to-end in mock mode and emit a renderable result."""
    from verdictroom.client import MiMoClient
    from verdictroom.tracker import TokenTracker
    from verdictroom.deliberation import DeliberationEngine
    from verdictroom.renderer import render_artifact

    client = MiMoClient(api_key="demo-key", base_url="http://noop", model="mock", mock=True)
    tracker = TokenTracker(daily_budget=1_000_000)
    engine = DeliberationEngine(client, tracker)
    result = asyncio.run(engine.run(
        case="Is it acceptable to lie to spare someone's feelings if no harm follows?",
        rounds=3,
        juror_count=12,
        concurrency=4,
    ))

    assert len(result["jurors"]) == 12
    assert len(result["rounds"]) == 3
    for r in result["rounds"]:
        assert len(r["statements"]) == 12
        assert len(r["ballot"]) == 12
        assert sum(r["tally"].values()) == 12
    assert "verdict" in result
    assert result["total_tokens"] > 0

    html = render_artifact(result)
    assert "<!DOCTYPE html>" in html
    assert "VERDICT" in html.upper()
    assert "Vote curve" in html
    # Each juror's name appears at least once
    for j in result["jurors"]:
        assert j["name"] in html


def test_compiler_minimal_synthetic():
    """Renderer should not crash on a minimal synthetic result."""
    from verdictroom.renderer import render_artifact
    fake = {
        "run_id": "test123",
        "case": "Tiny test case",
        "jurors": [
            {"id": "J01", "name": "Alice Test", "age": 30, "profession": "x", "ideology": "y", "background": "", "bias_note": ""},
            {"id": "J02", "name": "Bob Test", "age": 50, "profession": "x", "ideology": "y", "background": "", "bias_note": ""},
        ],
        "rounds": [
            {
                "index": 1, "label": "Opening Positions",
                "statements": [
                    {"juror_id": "J01", "text": "I think yes.", "tokens": 100},
                    {"juror_id": "J02", "text": "I think no.", "tokens": 100},
                ],
                "ballot": [
                    {"juror_id": "J01", "verdict": "yes", "confidence": 0.8, "reasoning": "..."},
                    {"juror_id": "J02", "verdict": "no", "confidence": 0.7, "reasoning": "..."},
                ],
                "tally": {"yes": 1, "no": 1},
                "tokens": 200,
            }
        ],
        "vote_curve": [
            {"verdict": "yes", "series": [1]},
            {"verdict": "no", "series": [1]},
        ],
        "flips": 0,
        "verdict": {
            "majority_verdict": "split",
            "majority_count": 1, "minority_count": 1,
            "majority_opinion": "Hung — equal arguments.",
            "dissenting_opinion": "",
            "key_turning_point": "",
            "sentence_or_recommendation": "Re-deliberate with more evidence.",
        },
        "total_tokens": 200,
        "elapsed_seconds": 0.5,
    }
    html = render_artifact(fake)
    assert "Alice Test" in html
    assert "Bob Test" in html
    assert "Tiny test case" in html
    assert "Opening Positions" in html
