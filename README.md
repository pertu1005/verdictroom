# ⚖️ VerdictRoom

**12 AI jurors deliberate any moral, legal, or ethical case — multi-round debate engine with live vote shifts, minority dissent tracking, and a courtroom HTML transcript.**

![MiMo](https://img.shields.io/badge/AI-MiMo%20v2.5-blue)
![Python](https://img.shields.io/badge/python-3.10+-yellow)
![License](https://img.shields.io/badge/license-MIT-green)

> Drop a moral dilemma, ethical case, or legal hypothesis into VerdictRoom. Twelve distinct AI jurors — each with their own age, profession, life history, and bias profile — argue it out across 5 deliberation rounds. Watch votes shift in real time, hear the lone holdout, read the closing verdict.

---

## ✨ What it does

- **Empanels 12 distinct jurors** for every case — different age, profession, ideological lean, life experience. No two panels are the same.
- **5 rounds of structured deliberation**:
  1. **Opening positions** — each juror states their initial verdict + reasoning
  2. **Cross-examination** — jurors challenge weakest arguments from round 1
  3. **Evidence reframing** — jurors revisit facts under each other's lenses
  4. **Last holdouts** — minority opinions defend or fold
  5. **Final ballot** — locked-in vote + sentencing/recommendation
- **Tracks the vote curve** across rounds — see who flipped, who held firm
- **Captures dissent** — the 12 Angry Men moment is the headline, not a footnote
- **Renders a courtroom HTML artifact** — every juror's voice, every round, the verdict, the vote-shift chart

## 🎬 Use cases

- **Ethics**: trolley problem variants, AI alignment scenarios, end-of-life dilemmas, bioethics
- **Legal**: hypothetical cases, ambiguous fact patterns, rules-vs-spirit conflicts
- **Policy**: should X be banned, taxed, mandated — arguments from 12 stakeholders
- **Personal**: "should I tell my friend her partner is cheating", "is it ok to lie to my dying parent"
- **Creative**: prompts for novelists, screenwriters, debate practice
- **Classroom**: ethics, philosophy, law-school case studies

## 🏗️ Architecture

VerdictRoom orchestrates 4 specialized agents:

```
            ┌──────────────────────────────────────┐
            │  CASE INPUT: prompt + context        │
            └──────────────────┬───────────────────┘
                               │
           ┌───────────────────▼─────────────────┐
           │ Empaneler — generates 12 distinct   │
           │   juror personas (name, profession, │
           │   age, bias, life background)       │
           └───────────────────┬─────────────────┘
                               │
                ┌──────────────▼──────────────┐
                │   Deliberation Engine       │
                │   (5 rounds, 12 jurors,     │
                │   parallel turn-taking)     │
                └──────────────┬──────────────┘
                               │
              ┌────────────────▼────────────────┐
              │  Foreman — synthesizes verdict, │
              │   counts ballots, drafts        │
              │   majority + dissenting opinion │
              └────────────────┬────────────────┘
                               │
                  ┌────────────▼────────────┐
                  │  Renderer — courtroom   │
                  │  HTML with vote curve   │
                  │  + transcript + verdict │
                  └─────────────────────────┘
```

## 📦 Install

```bash
git clone https://github.com/pertu1005/verdictroom.git
cd verdictroom
python3 -m venv venv && source venv/bin/activate
pip install -e .
cp .env.example .env  # add your MIMO_API_KEY
```

## 🚀 Quick start

### CLI

```bash
verdictroom case "A self-driving car must choose between hitting one elderly pedestrian or swerving into traffic, killing its three passengers. Whom should it save?"
```

The CLI runs all 5 rounds in your terminal with live progress, then drops a self-contained HTML file in `output/`.

### Server

```bash
uvicorn verdictroom.server:app --reload
# open http://localhost:8000
```

A Linear-styled landing page with a giant prompt box and a live verdict viewer.

### Python

```python
import asyncio
from verdictroom.client import MiMoClient
from verdictroom.config import settings
from verdictroom.deliberation import DeliberationEngine
from verdictroom.tracker import TokenTracker

client = MiMoClient(api_key=settings.mimo_api_key, base_url=settings.mimo_base_url, model=settings.mimo_model)
tracker = TokenTracker(daily_budget=settings.daily_token_budget)
engine = DeliberationEngine(client, tracker)

result = asyncio.run(engine.run(
    case="Should an AI company be required to release weights of any model that has caused public harm?",
    rounds=5,
    juror_count=12,
))
print(result["verdict"])
```

## ⚙️ Configuration

Environment variables (loaded from `.env` if present):

| Variable | Default | Description |
|---|---|---|
| `MIMO_API_KEY` | `demo-key` | API key for MiMo (OpenAI-compatible) |
| `MIMO_BASE_URL` | `https://api.xiaomimimo.com/v1` | API endpoint |
| `MIMO_MODEL` | `mimo-v2.5-pro` | Model name |
| `ROUNDS` | `5` | Deliberation rounds |
| `JUROR_COUNT` | `12` | Number of jurors |
| `DAILY_TOKEN_BUDGET` | `10_000_000` | Daily soft cap (warning only) |

## 🧪 Tests

```bash
pytest -q
```

Smoke tests cover module imports, persona empaneling, ballot tally, vote curve, JSON resilience, and HTML compiler.

## 📈 Why this burns tokens

A single case = empanel (1 call) + 12 jurors × 5 rounds × ~600 tokens prompt + ~400 tokens response (12 × 5 × 1000 = **60K tokens minimum**) + foreman synthesis with full transcript context (~50K tokens prompt → ~3K response). Realistic case = **80K-1.5M tokens** depending on complexity and round verbosity. A daily case = **2.4M-45M tokens / month** per active user. 100 users = **easy 10B+ / month**.

## 🗺️ Roadmap

- [ ] **Live vote curve** — animated SVG showing which juror flipped at which round
- [ ] **Streaming deliberation** — see jurors argue token-by-token in the UI
- [ ] **Custom panels** — pin specific jurors, swap personas, re-run with different demographics
- [ ] **Session save/share** — permalink each verdict with full transcript
- [ ] **Compare cases** — feed N variations, see which dilemma triggers the deepest disagreement

## 📄 License

MIT — see [LICENSE](LICENSE).
