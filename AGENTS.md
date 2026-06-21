# YouTube Music Analytics — Agent Instructions

## Project

End-to-end Python data analytics: YouTube Data API v3 → ETL → SQLite → Streamlit Dashboard.
Stack: Python 3.11 · SQLAlchemy · Alembic · pandas · underthesea · transformers · Streamlit · pytest

## Core Principles

1. **TDD-First** — Write test before code. RED → GREEN → REFACTOR. Coverage ≥ 80%.
2. **Security-First** — Never hardcode secrets. Validate all external data. Run `bandit` before commit.
3. **Batch API calls** — YouTube `videos.list` can batch 50 IDs in 1 request (1 unit). `search.list` costs 100 units — use sparingly.
4. **Repository Pattern** — All DB access through `VideoRepository`, `ChannelRepository`, etc.
5. **Immutability** — Use `@dataclass(frozen=True)` for data models. Return new objects, never mutate.

## Available Skills (in `.claude/skills/`)

| Skill | When to use |
|-------|-------------|
| `data-scraper-agent` | Building/modifying any crawler module |
| `python-patterns` | Writing Python code — type hints, async, generators, dataclasses |
| `python-testing` | Writing tests — fixtures, mocking, parametrize |
| `tdd-workflow` | Starting any new feature or bug fix |
| `database-migrations` | Adding/modifying tables or columns (Alembic) |
| `api-connector-builder` | Modifying `YouTubeClient` wrapper |
| `dashboard-builder` | Adding/modifying Streamlit pages |
| `backend-patterns` | Repository pattern, caching, retry logic |
| `coding-standards` | Code quality review and refactoring |
| `verification-loop` | Running verification after completing a phase |
| `git-workflow` | Branching, commit messages, PR descriptions |

## Always-Follow Rules (in `.claude/rules/`)

| Rule file | Applies to |
|-----------|-----------|
| `python-coding-style.md` | All `*.py` files |
| `python-patterns.md` | All `*.py` files |
| `python-security.md` | All `*.py` files |
| `python-testing.md` | All `test_*.py` files |
| `python-hooks.md` | All `*.py` files |
| `common-coding-style.md` | All files |
| `common-security.md` | Before every commit |
| `common-testing.md` | All test files |
| `common-development-workflow.md` | Every feature/fix |
| `common-code-review.md` | After writing code |
| `common-git-workflow.md` | Commits and PRs |
| `common-patterns.md` | Architecture decisions |
| `common-performance.md` | Optimization tasks |

## Source Layout

```
src/
├── exceptions.py       # Custom exception hierarchy — use these, not bare Exception
├── interfaces.py       # Protocol interfaces — DataStore, Crawler, Analyzer
├── crawler/
│   ├── youtube_client.py   # Batch requests, retry, rate limit, quota tracking
│   ├── video_crawler.py    # Search → batch video IDs → videos.list
│   ├── comment_crawler.py  # commentThreads.list (1 unit each)
│   ├── channel_crawler.py  # channels.list
│   └── filters.py          # Pre-filter before ETL
├── etl/
│   ├── validators.py   # Validate raw API dicts before processing
│   ├── extractor.py    # Parse raw API response
│   ├── transformer.py  # Clean, normalize, detect outliers
│   └── loader.py       # Batch upsert with deduplication
├── database/
│   ├── models.py       # SQLAlchemy ORM models
│   ├── repository.py   # Repository pattern — abstract data access
│   ├── queries.py      # Named SQL queries
│   └── db_manager.py   # Context manager for sessions
└── analysis/
    ├── virality.py     # Virality score 0–100, log-normalized
    ├── trend_analyzer.py
    ├── sentiment_analyzer.py  # underthesea (VI) + transformers (EN)
    └── ranking.py
```

## Testing Strategy

```
tests/
├── conftest.py          # mock_youtube_api fixture, test_db (SQLite :memory:)
├── unit/                # Fast, mocked — pytest -m unit
│   ├── test_youtube_client.py
│   ├── test_transformer.py
│   ├── test_validators.py
│   ├── test_virality.py      # Parametrized with edge cases
│   ├── test_ranking.py
│   └── test_sentiment.py
├── integration/         # Real DB — pytest -m integration
│   ├── test_etl_pipeline.py
│   ├── test_db_operations.py
│   └── test_crawler_flow.py
└── fixtures/
    ├── sample_videos.json
    ├── sample_comments.json
    └── sample_channels.json
```

Run: `pytest --cov=src --cov-report=term-missing`  →  must reach **80%+**

## Verification Loop

Run after every completed phase:

```bash
make verify
# Runs: black + isort + ruff + mypy + pytest --cov + bandit
```

Expected output:
```
Build:     [PASS]
Types:     [PASS]
Lint:      [PASS]
Tests:     [PASS] (X/Y, Z% coverage)
Security:  [PASS]
Overall:   [READY]
```

## Security Rules

- YouTube API key: `.env` file only. Never in code, config.yaml, or commits.
- `.env` must be listed in `.gitignore`.
- Validate every YouTube API response dict with `src/etl/validators.py` before further processing.
- SQLAlchemy ORM handles parameterization — never use f-strings in SQL.
- Run `bandit -r src/ -ll` — no HIGH or CRITICAL issues allowed.

## YouTube API Quota Management

```python
# QUOTA TABLE
# search.list          = 100 units  ← USE SPARINGLY
# videos.list          = 1 unit     ← BATCH up to 50 IDs per call
# channels.list        = 1 unit
# commentThreads.list  = 1 unit

# CORRECT pattern — 1 unit for 50 videos:
batch_ids = ",".join(video_ids[:50])
resp = yt.videos().list(part="snippet,statistics,contentDetails", id=batch_ids).execute()

# WRONG pattern — 50 units for 50 videos:
for vid in video_ids:
    yt.videos().list(part="snippet,statistics", id=vid).execute()
```

## Commit Format

```
feat(crawler): add batch video metadata fetching
fix(etl): handle null view_count in transformer
test(analysis): add parametrized virality score tests
refactor(db): extract repository pattern
docs: update API quota notes in implementation_plan
```

## Git Workflow

- Branch: `feature/<name>`, `fix/<name>`
- Commit often at RED/GREEN/REFACTOR stages
- No commit without: `make verify` passing + coverage ≥ 80%
