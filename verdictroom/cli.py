"""VerdictRoom CLI — `verdictroom case <prompt>` runs deliberation."""

import asyncio
import re
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from verdictroom.client import MiMoClient
from verdictroom.tracker import TokenTracker
from verdictroom.config import settings
from verdictroom.deliberation import DeliberationEngine
from verdictroom.renderer import render_artifact


app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


def _slug(text: str, max_len: int = 60) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:max_len] or "verdict"


@app.command()
def case(
    prompt: str = typer.Argument(..., help="The case to deliberate (moral, legal, or ethical question)."),
    output: Path = typer.Option(None, "--output", "-o", help="Output HTML path."),
    rounds: int = typer.Option(None, "--rounds", "-r", help="Deliberation rounds (default 5)."),
    jurors: int = typer.Option(None, "--jurors", "-j", help="Juror count (default 12)."),
    concurrency: int = typer.Option(6, "--concurrency", "-c", help="Parallel agent calls."),
):
    """Deliberate a case and emit a courtroom HTML artifact."""
    rounds_n = rounds or settings.rounds
    juror_n = jurors or settings.juror_count
    if output is None:
        Path("output").mkdir(exist_ok=True)
        output = Path("output") / f"{_slug(prompt)}.html"

    client = MiMoClient(
        api_key=settings.mimo_api_key,
        base_url=settings.mimo_base_url,
        model=settings.mimo_model,
    )
    tracker = TokenTracker(
        daily_budget=settings.daily_token_budget,
        persist_path=str(Path("output") / ".tokens.json"),
    )
    engine = DeliberationEngine(client, tracker)

    console.print(f"[bold gold1]VerdictRoom[/bold gold1] — case: [italic]{prompt[:120]}{'...' if len(prompt)>120 else ''}[/italic]")
    console.print(f"[dim]{juror_n} jurors · {rounds_n} rounds · output: {output}[/dim]\n")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        tasks = {}

        def cb(stage, status="", **kw):
            key = f"{stage}-{kw.get('index','')}" if stage == "round" else stage
            label = {
                "empanel": "Empaneling 12 jurors…",
                "round": f"Round {kw.get('index','?')} · {kw.get('label','…')}",
                "verdict": "Foreman synthesizing verdict…",
            }.get(stage, stage)
            if status == "start":
                tasks[key] = progress.add_task(label, total=None)
            elif status == "done":
                tid = tasks.get(key)
                if tid is not None:
                    detail = ""
                    if "tally" in kw:
                        detail = " · " + ", ".join(f"{k}={v}" for k, v in kw["tally"].items())
                    progress.update(
                        tid,
                        description=f"[green]✓[/green] {label}{detail}",
                        completed=1, total=1,
                    )

        result = asyncio.run(engine.run(
            case=prompt,
            rounds=rounds_n,
            juror_count=juror_n,
            progress_cb=cb,
            concurrency=concurrency,
        ))

    html = render_artifact(result)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")

    v = result.get("verdict", {})
    console.print()
    console.print(f"[bold gold1]VERDICT:[/bold gold1] [bold]{(v.get('majority_verdict') or 'hung').upper()}[/bold] "
                  f"({v.get('majority_count',0)} for · {v.get('minority_count',0)} against)")
    console.print(f"[green]✓[/green] Artifact written to [bold]{output}[/bold]")
    console.print(f"  · {result.get('total_tokens', 0)} tokens · {result.get('elapsed_seconds', 0)}s · {result.get('flips', 0)} vote shifts")


@app.command()
def stats():
    """Show token usage statistics."""
    tracker = TokenTracker(
        daily_budget=settings.daily_token_budget,
        persist_path=str(Path("output") / ".tokens.json"),
    )
    s = tracker.stats()
    console.print(s)


def main():
    app()


if __name__ == "__main__":
    main()
