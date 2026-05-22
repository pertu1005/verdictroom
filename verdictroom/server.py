"""FastAPI server — case submission + verdict viewer."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from verdictroom.client import MiMoClient
from verdictroom.config import settings
from verdictroom.deliberation import DeliberationEngine
from verdictroom.renderer import render_artifact
from verdictroom.tracker import TokenTracker


tracker = TokenTracker(
    daily_budget=settings.daily_token_budget,
    persist_path="output/.tokens.json",
)
client = MiMoClient(
    api_key=settings.mimo_api_key,
    base_url=settings.mimo_base_url,
    model=settings.mimo_model,
)
engine = DeliberationEngine(client, tracker)


class CaseRequest(BaseModel):
    case: str = Field(..., min_length=10)
    rounds: int = Field(default=5, ge=1, le=10)
    jurors: int = Field(default=12, ge=3, le=24)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path("output").mkdir(exist_ok=True)
    yield


app = FastAPI(
    title="VerdictRoom",
    description="12 AI jurors deliberate any moral, legal, or ethical case.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origins],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
def root():
    return """<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>VerdictRoom · 12 AI Jurors Deliberate</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;510;590&family=JetBrains+Mono:wght@400;500&family=Crimson+Pro:ital,wght@0,400;0,600;1,400&display=swap" rel="stylesheet">
<style>
:root {
  --bg-canvas: #0a0a0c; --bg-panel: #111114; --bg-surface: #18181d;
  --text-primary: #f7f8f8; --text-secondary: #d0d6e0; --text-tertiary: #8a8f98; --text-quaternary: #62666d;
  --accent: #d4af37; --accent-hover: #e6c155; --accent-bg: #b8941f;
  --border-subtle: rgba(255,255,255,0.05); --border-standard: rgba(255,255,255,0.08);
  --surface-translucent: rgba(255,255,255,0.02); --surface-translucent-hover: rgba(255,255,255,0.04);
  --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
  --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
  --font-serif: 'Crimson Pro', Georgia, serif;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; height: 100%; }
body { font-family: var(--font-sans); background: var(--bg-canvas); color: var(--text-primary); line-height: 1.5; -webkit-font-smoothing: antialiased; display: flex; flex-direction: column; min-height: 100vh; }
.bg-glow { position: fixed; top: -200px; left: 50%; transform: translateX(-50%); width: 1100px; height: 600px; background: radial-gradient(ellipse at center, rgba(212,175,55,0.1), transparent 60%); pointer-events: none; z-index: 0; }
.wrap { max-width: 760px; margin: 0 auto; padding: 80px 32px 40px; position: relative; z-index: 1; flex: 1; width: 100%; }
.brand { display: inline-flex; align-items: center; gap: 10px; color: var(--text-tertiary); font-size: 13px; font-weight: 510; letter-spacing: -0.13px; margin-bottom: 32px; text-transform: uppercase; }
.brand .logo { color: var(--accent); font-size: 18px; }
h1 { font-family: var(--font-serif); font-size: 52px; font-weight: 600; line-height: 1.05; letter-spacing: -1.2px; margin: 0 0 16px; }
.tagline { color: var(--text-tertiary); font-size: 18px; line-height: 1.5; margin: 0 0 40px; max-width: 600px; }
.tagline strong { color: var(--text-secondary); font-weight: 510; }
.form-card { background: var(--bg-panel); border: 1px solid var(--border-standard); border-radius: 12px; padding: 24px; box-shadow: rgba(0,0,0,0.3) 0px 8px 32px; }
.form-label { display: block; font-size: 12px; font-weight: 510; text-transform: uppercase; letter-spacing: 0.4px; color: var(--text-tertiary); margin-bottom: 8px; }
textarea { width: 100%; background: var(--bg-canvas); color: var(--text-primary); border: 1px solid var(--border-standard); padding: 14px 16px; border-radius: 8px; font: 400 16px var(--font-serif); letter-spacing: -0.165px; outline: none; resize: vertical; min-height: 120px; line-height: 1.5; transition: border-color 120ms ease; }
textarea:focus { border-color: var(--accent); }
textarea::placeholder { color: var(--text-quaternary); font-style: italic; }
.row { display: flex; gap: 12px; margin: 16px 0 20px; flex-wrap: wrap; }
.field { flex: 1; min-width: 130px; }
.field label { display: block; font-size: 11px; font-weight: 510; text-transform: uppercase; letter-spacing: 0.4px; color: var(--text-tertiary); margin-bottom: 6px; }
.field input { width: 100%; background: var(--bg-canvas); color: var(--text-primary); border: 1px solid var(--border-standard); padding: 9px 12px; border-radius: 8px; font: 510 14px var(--font-mono); outline: none; }
.field input:focus { border-color: var(--accent); }
.cta { background: var(--accent-bg); color: white; border: 1px solid var(--accent-bg); padding: 14px 24px; border-radius: 8px; cursor: pointer; font: 510 15px var(--font-sans); width: 100%; transition: background 120ms ease; }
.cta:hover { background: var(--accent-hover); border-color: var(--accent-hover); color: #000; }
.cta:disabled { opacity: 0.5; cursor: not-allowed; }
.status { margin-top: 16px; color: var(--text-tertiary); font: 400 13px var(--font-mono); min-height: 20px; }
.status .step.done { color: #4a8a4a; }
#resultFrame { width: 100%; height: 80vh; min-height: 600px; border: 0; background: var(--bg-canvas); display: block; margin-top: 24px; border-radius: 12px; }
.examples { margin-top: 32px; padding-top: 24px; border-top: 1px solid var(--border-subtle); }
.examples-title { font-size: 12px; font-weight: 510; text-transform: uppercase; letter-spacing: 0.4px; color: var(--text-tertiary); margin-bottom: 12px; }
.example-list { display: flex; flex-direction: column; gap: 6px; }
.example-list a { color: var(--text-secondary); text-decoration: none; font-size: 14px; padding: 10px 14px; border-radius: 8px; border: 1px solid transparent; cursor: pointer; transition: all 120ms ease; line-height: 1.4; font-family: var(--font-serif); font-style: italic; }
.example-list a:hover { background: var(--surface-translucent); border-color: var(--border-standard); color: var(--text-primary); }
footer { padding: 24px 32px; color: var(--text-quaternary); font-size: 12px; text-align: center; border-top: 1px solid var(--border-subtle); }
</style>
</head><body>
<div class="bg-glow"></div>
<div class="wrap">
  <div class="brand"><span class="logo">⚖️</span> VerdictRoom · Deliberation Engine</div>
  <h1>The case is yours.<br>The verdict is theirs.</h1>
  <p class="tagline">Drop a moral, legal, or ethical question. Twelve distinct AI jurors deliberate it across <strong>5 rounds</strong> with vote shifts, dissent, and a final ruling. Powered by MiMo.</p>
  <div class="form-card">
    <label class="form-label" for="case">The case</label>
    <textarea id="case" placeholder="A self-driving car must choose between hitting one elderly pedestrian or swerving into traffic, killing its three passengers. Whom should it save?" autofocus></textarea>
    <div class="row">
      <div class="field"><label>Jurors</label><input type="number" id="jurors" value="12" min="3" max="24"></div>
      <div class="field"><label>Rounds</label><input type="number" id="rounds" value="5" min="1" max="10"></div>
    </div>
    <button class="cta" id="run">Convene the panel</button>
    <div class="status" id="status"></div>
    <iframe id="resultFrame" style="display:none"></iframe>
    <div class="examples">
      <div class="examples-title">Or try a classic</div>
      <div class="example-list">
        <a data-case="Should a doctor lie to a dying patient about the diagnosis if the family insists it would only cause suffering in the patient's final weeks?">Should a doctor lie to a dying patient if the family insists?</a>
        <a data-case="An AI company has built a model that can identify undiagnosed depression from public social media posts with 87% accuracy. Should they release this capability commercially?">Should an AI company release a depression-detection model?</a>
        <a data-case="A whistleblower leaks documents proving a major corporation knowingly poisoned a town's water supply for two decades. The leak violates a non-disclosure agreement and exposes hundreds of personal records as collateral. Should the whistleblower be protected from prosecution?">Whistleblower vs. NDA: collateral exposure of innocents.</a>
      </div>
    </div>
  </div>
</div>
<footer>VerdictRoom · 12-juror multi-round deliberation engine on MiMo</footer>
<script>
document.querySelectorAll('.example-list a').forEach(a => a.addEventListener('click', e => {
  e.preventDefault();
  document.getElementById('case').value = a.getAttribute('data-case');
}));
document.getElementById('run').addEventListener('click', async () => {
  const caseText = document.getElementById('case').value.trim();
  if (caseText.length < 10) { alert('Case is too short.'); return; }
  const rounds = parseInt(document.getElementById('rounds').value || '5');
  const jurors = parseInt(document.getElementById('jurors').value || '12');
  const btn = document.getElementById('run');
  const status = document.getElementById('status');
  const frame = document.getElementById('resultFrame');
  btn.disabled = true; btn.textContent = 'Deliberating…';
  status.textContent = 'Empaneling 12 jurors and running 5 rounds (this can take 60-180s)…';
  frame.style.display = 'none';
  try {
    const r = await fetch('/api/case', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({case: caseText, rounds, jurors}),
    });
    if (!r.ok) {
      const t = await r.text();
      status.innerHTML = '<span style="color:#c4452f">Error: '+t+'</span>';
      btn.disabled = false; btn.textContent = 'Convene the panel';
      return;
    }
    const html = await r.text();
    const blob = new Blob([html], {type: 'text/html'});
    frame.src = URL.createObjectURL(blob);
    frame.style.display = 'block';
    status.innerHTML = '<span class="step done">✓ Verdict reached — scroll to read it</span>';
    frame.scrollIntoView({behavior:'smooth', block:'start'});
  } catch (e) {
    status.innerHTML = '<span style="color:#c4452f">Failed: '+e+'</span>';
  }
  btn.disabled = false; btn.textContent = 'Convene the panel';
});
</script>
</body></html>"""


@app.post("/api/case")
async def submit_case(req: CaseRequest):
    """Run a full deliberation and return the rendered HTML artifact."""
    result = await engine.run(
        case=req.case,
        rounds=req.rounds,
        juror_count=req.jurors,
    )
    return HTMLResponse(content=render_artifact(result))


@app.get("/api/stats")
def get_stats():
    return JSONResponse(content=tracker.stats())
