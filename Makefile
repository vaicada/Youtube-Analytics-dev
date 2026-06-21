# Makefile for YouTube Music Analytics
# Usage: make <target>

.PHONY: help install format lint test test-unit test-integration security verify crawl dashboard clean

# ─── Help ─────────────────────────────────────────────────────────────────────
help:
	@echo "YouTube Music Analytics — Available Commands"
	@echo "============================================"
	@echo "  make install          Install all dependencies"
	@echo "  make format           Auto-format code (black + isort)"
	@echo "  make lint             Check code quality (ruff + mypy)"
	@echo "  make test             Run all tests with coverage"
	@echo "  make test-unit        Run unit tests only (fast)"
	@echo "  make test-integration Run integration tests only"
	@echo "  make security         Run security scan (bandit)"
	@echo "  make verify           Run ALL checks (format+lint+test+security)"
	@echo "  make crawl            Start data crawling"
	@echo "  make dashboard        Launch Streamlit dashboard"
	@echo "  make clean            Remove cache and temp files"

# ─── Setup ────────────────────────────────────────────────────────────────────
install:
	pip install -e ".[dev]"

# ─── Code Quality ─────────────────────────────────────────────────────────────
format:
	@echo "[FORMAT] Running black..."
	black .
	@echo "[FORMAT] Running isort..."
	isort .
	@echo "[FORMAT] Done ✅"

lint:
	@echo "[LINT] Running ruff..."
	ruff check .
	@echo "[LINT] Running mypy..."
	mypy src/
	@echo "[LINT] Done ✅"

# ─── Testing ──────────────────────────────────────────────────────────────────
test:
	@echo "[TEST] Running all tests with coverage..."
	pytest --cov=src --cov-report=term-missing -v
	@echo "[TEST] Done ✅"

test-unit:
	@echo "[TEST] Running unit tests..."
	pytest tests/unit/ -v -m unit

test-integration:
	@echo "[TEST] Running integration tests..."
	pytest tests/integration/ -v -m integration

# ─── Security ─────────────────────────────────────────────────────────────────
security:
	@echo "[SECURITY] Running bandit scan..."
	bandit -r src/ -ll
	@echo "[SECURITY] Done ✅"

# ─── Verification Loop ────────────────────────────────────────────────────────
verify:
	@echo ""
	@echo "========================================"
	@echo "   VERIFICATION LOOP"
	@echo "========================================"
	@echo ""
	@echo "--- FORMAT ---"
	black . && isort . && echo "Format: [PASS]" || (echo "Format: [FAIL]" && exit 1)
	@echo ""
	@echo "--- LINT ---"
	ruff check . && mypy src/ && echo "Lint:   [PASS]" || (echo "Lint:   [FAIL]" && exit 1)
	@echo ""
	@echo "--- TESTS ---"
	pytest --cov=src --cov-report=term-missing && echo "Tests:  [PASS]" || (echo "Tests:  [FAIL]" && exit 1)
	@echo ""
	@echo "--- SECURITY ---"
	bandit -r src/ -ll && echo "Security: [PASS]" || (echo "Security: [FAIL]" && exit 1)
	@echo ""
	@echo "========================================"
	@echo "   Overall: [READY] ✅"
	@echo "========================================"

# ─── Run ──────────────────────────────────────────────────────────────────────
crawl:
	python main.py --mode crawl

dashboard:
	streamlit run dashboard/app.py

# ─── Clean ────────────────────────────────────────────────────────────────────
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	find . -name ".coverage" -delete 2>/dev/null || true
	@echo "[CLEAN] Done ✅"
