# YouTube Music Data Analytics — Gemini Instructions

## Project Summary

End-to-end Python data analytics platform: YouTube Data API v3 → ETL → SQLite → Analysis → Streamlit Dashboard.

## Core Workflow

1. **Plan** before editing large features — read `implementation_plan.md`
2. **Test-first** (TDD) for all new code — RED → GREEN → REFACTOR
3. **Security review** before shipping — no hardcoded secrets, validate all API responses
4. **Verify** after each phase — `make verify` runs format + lint + test + security

## Coding Standards

- Python 3.11+, PEP 8, type annotations on ALL functions
- Immutable data: `@dataclass(frozen=True)` where possible
- Functions < 50 lines, files < 400 lines, nesting < 4 levels
- Named constants: `YOUTUBE_API_QUOTA_LIMIT = 10_000`
- Use `logging` module, never `print()` in production
- Custom exceptions in `src/exceptions.py`

## Security

- API keys ONLY in `.env` (loaded via `python-dotenv`)
- `.env` must be in `.gitignore`
- Validate all YouTube API responses before processing
- SQLAlchemy parameterized queries (built-in)
- Run `bandit -r src/` before commits

## YouTube API Quota (CRITICAL)

- **10,000 units/day** free tier limit
- `search.list` = 100 units (EXPENSIVE!)
- `videos.list` = 1 unit (batch up to 50 IDs)
- **Strategy**: search once → batch `videos.list` for metadata

## Testing

- pytest + pytest-cov, target 80%+ coverage
- `tests/unit/` — mock external deps
- `tests/integration/` — real DB operations
- `tests/conftest.py` — shared fixtures (mock YouTube API, in-memory SQLite)

## Key Commands

```bash
make format    # black + isort
make lint      # ruff + mypy
make test      # pytest with coverage
make security  # bandit scan
make verify    # all of the above
```

## Skills & Rules Available

This project includes curated skills and rules in:
- `.claude/rules/` — 13 always-follow guidelines (Python + Common)
- `.claude/skills/` — 11 workflow skills for deep guidance

Key skills to reference:
- `data-scraper-agent` — crawling architecture (COLLECT → ENRICH → STORE)
- `python-patterns` — idiomatic Python, type hints, async, generators
- `python-testing` — pytest fixtures, mocking, parametrization
- `tdd-workflow` — RED → GREEN → REFACTOR methodology
- `database-migrations` — Alembic migration best practices
- `dashboard-builder` — operator-question-driven dashboard design
- `verification-loop` — build/type/lint/test/security verification

## Delivery Standards

- Conventional commits: `feat(crawler):`, `fix(etl):`, `test(analysis):`
- Run `make verify` before every commit
- Coverage >= 80% on all new code
