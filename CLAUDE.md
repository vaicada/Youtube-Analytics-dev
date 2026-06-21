# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

**YouTube Music Data Analytics Platform** — An end-to-end data analytics system that collects YouTube music data via the YouTube Data API v3, processes it through an ETL pipeline, stores it in SQLite, analyzes trends/sentiment/virality, and visualizes results in a Streamlit dashboard.

## Tech Stack

- **Language**: Python 3.11+
- **Crawling**: `google-api-python-client` (YouTube Data API v3)
- **ETL**: `pandas`, `numpy`
- **Database**: SQLite + SQLAlchemy + Alembic (migrations)
- **NLP**: `underthesea` (Vietnamese), `transformers` (English)
- **Dashboard**: Streamlit + Plotly + Altair
- **Testing**: pytest + pytest-cov (80%+ coverage required)
- **Config**: python-dotenv, pyyaml

## Project Structure

```
DA/
├── config/           # YAML configs (NO secrets here)
├── src/
│   ├── crawler/      # YouTube API wrapper, video/channel/comment crawlers
│   ├── etl/          # Extract, Transform, Load pipeline
│   ├── database/     # SQLAlchemy models, repository pattern, migrations
│   ├── analysis/     # Trend, sentiment, virality, ranking
│   └── reporting/    # Report generation, scheduling
├── dashboard/        # Streamlit multi-page app
├── alembic/          # Database migrations
├── tests/
│   ├── conftest.py   # Shared fixtures (mock DB, mock YouTube API)
│   ├── unit/         # Fast, isolated unit tests
│   ├── integration/  # DB + ETL pipeline tests
│   └── fixtures/     # Sample JSON data
├── notebooks/        # EDA and analysis Jupyter notebooks
└── data/             # Raw JSON + processed data + SQLite DB
```

## Running Commands

```bash
# Install dependencies
pip install -e ".[dev]"

# Format code
make format        # black + isort

# Lint
make lint          # ruff check + mypy

# Run tests
make test          # pytest with coverage
make test-unit     # unit tests only
make test-integration  # integration tests only

# Security scan
make security      # bandit -r src/

# Full verification (format + lint + test + security)
make verify

# Run crawler
python main.py --mode crawl

# Run dashboard
make dashboard     # streamlit run dashboard/app.py
```

## Coding Standards

### MANDATORY for all Python files:

- **PEP 8** conventions
- **Type annotations** on ALL function signatures
- **Immutable data**: Use `@dataclass(frozen=True)` where possible
- **No hardcoded secrets**: API keys in `.env` only, loaded via `python-dotenv`
- **Parameterized queries**: SQLAlchemy handles this; never use f-strings for SQL
- **Error handling**: Use custom exceptions from `src/exceptions.py`
- **Logging**: Use `logging` module, never `print()` in production code

### File Limits:
- Functions: < 50 lines
- Files: < 400 lines (recommended), 800 lines (max)
- Nesting: < 4 levels deep (use early returns)

### Naming:
- Variables/functions: `snake_case`
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE` (e.g., `YOUTUBE_API_QUOTA_LIMIT = 10_000`)
- Booleans: prefix with `is_`, `has_`, `should_`, `can_`

## Testing (TDD Required)

ALWAYS follow TDD for new features and bug fixes:

1. **RED**: Write test first → run → must FAIL
2. **GREEN**: Write minimal code → run → must PASS
3. **REFACTOR**: Improve while keeping tests green
4. **VERIFY**: Coverage must be >= 80%

```bash
pytest --cov=src --cov-report=term-missing
```

### Test Organization:
- `tests/unit/` — Mock external deps, test individual functions
- `tests/integration/` — Test DB operations, ETL pipeline flows
- `tests/conftest.py` — Shared fixtures: mock YouTube API, in-memory SQLite
- `tests/fixtures/` — Sample JSON data for reproducible tests

## Security Checklist

Before ANY commit:
- [ ] No hardcoded API keys, passwords, or tokens
- [ ] `.env` is in `.gitignore`
- [ ] All YouTube API responses validated before processing
- [ ] SQL injection prevention (SQLAlchemy parameterized queries)
- [ ] `bandit -r src/` passes with no HIGH/CRITICAL issues

## YouTube API Quota

**CRITICAL**: YouTube Data API v3 has a 10,000 units/day limit (free tier).

| Endpoint | Cost |
|----------|------|
| `search.list` | **100 units** (EXPENSIVE — use sparingly!) |
| `videos.list` | 1 unit (batch up to 50 IDs) |
| `channels.list` | 1 unit |
| `commentThreads.list` | 1 unit |

**Strategy**: Use `search.list` once → get video IDs → batch `videos.list` for metadata.

## Skills Reference

Use these skills when working on related areas:

| Area | Skill |
|------|-------|
| Crawling YouTube API | `data-scraper-agent`, `api-connector-builder` |
| Python code | `python-patterns`, `coding-standards` |
| Testing | `python-testing`, `tdd-workflow` |
| Database | `database-migrations` |
| Dashboard | `dashboard-builder` |
| Backend architecture | `backend-patterns` |
| Git | `git-workflow` |
| Quality verification | `verification-loop` |

## Key Patterns

### Batch API Calls (data-scraper-agent)
```python
# GOOD: 1 API call for 50 videos
response = youtube.videos().list(part="snippet,statistics", id=",".join(batch_ids)).execute()

# BAD: 50 separate API calls
for vid_id in video_ids:
    response = youtube.videos().list(part="snippet,statistics", id=vid_id).execute()
```

### Repository Pattern (backend-patterns)
```python
class VideoRepository:
    def save_videos(self, videos: list[dict]) -> int: ...
    def get_existing_video_ids(self) -> set[str]: ...
```

### Custom Exceptions (python-patterns)
```python
from src.exceptions import APIQuotaExceededError, CrawlerError
```

### Context Managers for DB (python-patterns)
```python
with db_manager.session() as session:
    session.add(video)
```
