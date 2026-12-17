# EngageMind AI

**Your audience has a memory. Now your AI does too.**

A social media engagement agent for any business. It measures how past posts performed, keeps what it
learned in [Hindsight](https://hindsight.ai) long-term memory, and recalls those experiences when it
recommends what to publish next.

## The problem
Small businesses post regularly but rarely carry lessons forward. Numbers sit in platform dashboards,
and what the team learned from customers lives in someone's head. A plain chatbot starts from zero
every time.

## Features
- Separate workspace per business, with custom industries
- Manual post entry, CSV import with row-level validation, edit and delete (Instagram and LinkedIn)
- Dashboard and analytics calculated in Python, with Plotly charts
- AI agent that separates cited facts, hypotheses and actions
- Content generator: ideas, captions, headlines, hashtags, calendars, campaigns, carousels, Reel scripts
- Hindsight Memory Center: Retain, Recall, Reflect, live memory listing, sync status
- Before vs after memory comparison
- Guided demo with **synthetic** data for four fictional businesses

EngageMind does **not** connect to Instagram or LinkedIn. All data is typed in or imported.

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Streamlit views]
    UI --> DB[(SQLite<br/>business records)]
    UI --> E[engagement.py<br/>deterministic metrics]
    DB --> E
    UI --> A[agent.py]
    E --> A
    A -->|recall| M[memory_service.py]
    M --> H[hindsight_service.py]
    H <-->|retain / recall / reflect| HS[(Hindsight<br/>one bank per business)]
    E --> M
    A -->|data + recalled memories| G[groq_service.py]
    G <--> GQ[Groq API]
    A --> UI
```

## How Hindsight is used
Code: `backend/hindsight_service.py` (SDK calls) and `backend/memory_service.py` (what gets stored).
It uses the official `hindsight-client` package.

**Isolation.** Every business gets a random key when created; its bank is `engagemind-<key>`.
The bank id is always derived from the selected business record.

**Retain** (`aretain_batch`, synchronous). Python picks meaningful experiences:
- posts 30% or more above or below the business's average rate
- format, topic and platform groups (2+ posts) that differ from the average by 10% or more
- lessons, recommendation outcomes and campaign results confirmed by the team

Each has a stable `document_id`, so changed items are replaced, not duplicated. Sync also deletes
documents that are no longer true (for example after a post is deleted).

**Recall** (`arecall`). Runs before every memory-enabled answer. Results are numbered M1, M2 ... and
added to the Groq prompt. The model reports which ones changed its answer; references to memories
that were not recalled are discarded. That report is the model's own account, not a proof of causation.

**Reflect** (`areflect`). In the Memory Center, Hindsight reasons over the bank and returns higher-level
patterns with the memories it used.

**SQLite is not memory.** It stores records and an audit log of Hindsight calls. If Hindsight is down or
not configured, the app says "Memory unavailable" and labels answers as generated without memory.

**How the agent improves.** Each retained outcome or lesson becomes something later requests can recall.
Lessons and campaign results reach the model only through Hindsight. Whether advice is *better* can only
be judged by publishing it and measuring.

## Technology
Python, Streamlit, SQLite, Pandas, Plotly, Groq (`openai/gpt-oss-120b`), Hindsight, python-dotenv, pytest.

Groq shut down `llama-3.3-70b-versatile` for free and developer tiers on 16 August 2026, so the default is
`openai/gpt-oss-120b`. Change `GROQ_MODEL` in `.env` if needed.

## Install on Windows
Needs Python 3.11 or newer (tick "Add python.exe to PATH" during install).

```bat
cd engagemind-ai
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
notepad .env
streamlit run app.py
```
Open http://localhost:8501. In PowerShell, if activation is blocked, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.

## API configuration
| Variable | Where to get it |
|---|---|
| `GROQ_API_KEY` | https://console.groq.com/keys |
| `HINDSIGHT_API_KEY` | https://ui.hindsight.ai (Hindsight Cloud) |
| `HINDSIGHT_BASE_URL` | `https://api.hindsight.ai` (default) |

Hindsight Cloud is usage-billed with starting credit; check your balance before demos. Restart the app
after editing `.env`. Without keys, profiles, posts and analytics still work.

## Sample data and the memory demo
1. Open **Guided demo** and press **Load demo data** (65 synthetic posts, four fictional businesses).
2. **Before vs after**, press **Run comparison**: recall returns nothing for a new bank.
3. **Guided demo**, press **Retain experiences now** (can take a few minutes).
4. **Before vs after**, run again and read the recalled memories.
5. **AI agent**, ask "What should I post next?", then record an outcome and retain it.
6. Press **Ask again**, and check **Memory center** (Recall, Reflect, records).

To reset the demo, stop the app and delete `data/engagemind.db`. New workspaces get new banks; delete
old workspaces in the app first if you also want their Hindsight banks removed.

## Tests
```bat
pytest
pytest tests/test_live.py -v
```
`test_memory.py` runs the real Hindsight SDK against a small **local stand-in server**. Only
`test_live.py` checks the real Hindsight and Groq services, and it is skipped without keys.
**Run it with your keys before you claim the integration works.**

## Project structure
```
app.py          entry point and navigation
views/          one file per screen
components/     theme, sidebar, cards, charts
backend/        database, metrics, CSV, Groq, Hindsight, agent
data/           synthetic sample CSV and import template
scripts/        sample data generator
tests/          test suite
docs/           demo script, submission text, content outlines
```
The screens are in `views/`, not `pages/`, because Streamlit treats a `pages/` folder specially and
opening a page link right after a restart then crashed.

## Known limitations
See [docs/features_and_limitations.md](docs/features_and_limitations.md).
