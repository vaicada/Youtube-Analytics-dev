# 🎵 YouTube Music Data Analytics Platform

Xây dựng một hệ thống **end-to-end Data Analytics** cho phép thu thập dữ liệu từ YouTube (tập trung vào âm nhạc), xử lý, lưu trữ và trực quan hóa thông qua dashboard báo cáo chuyên nghiệp.

> [!NOTE]
> **Phiên bản cập nhật** — Đã tích hợp best practices từ: `data-scraper-agent`, `python-patterns`, `python-testing`, `database-migrations`, `tdd-workflow`, `verification-loop`, `api-connector-builder`, `dashboard-builder`, `coding-standards`.

---

## 🎯 Mục tiêu dự án

| Mục tiêu | Mô tả |
|-----------|-------|
| **Thu thập dữ liệu** | Crawl metadata từ YouTube: views, likes, comments, trending |
| **Xử lý & Làm sạch** | ETL pipeline, chuẩn hóa dữ liệu, phát hiện outlier |
| **Phân tích** | Trend analysis, sentiment analysis comments, artist ranking |
| **Báo cáo** | Dashboard tương tác, báo cáo tự động theo lịch |

---

## 📋 Open Questions

> [!IMPORTANT]
> Một số điểm cần xác nhận trước khi bắt đầu triển khai:

1. **Phạm vi crawl**: Crawl theo từ khoá (ví dụ "V-pop 2024"), theo channel cụ thể, hay theo playlist?
2. **Tần suất cập nhật**: Real-time, hàng giờ, hay batch hàng ngày?
3. **Quy mô dữ liệu**: Mục tiêu bao nhiêu video/bài hát? (vài trăm hay hàng triệu?)
4. **Lưu trữ**: Dùng SQLite (local) hay PostgreSQL/BigQuery (production)?
5. **Dashboard**: Web app riêng (FastAPI + React/HTML) hay dùng công cụ BI như Metabase/Streamlit?
6. **Comments**: Có cần phân tích cảm xúc (sentiment analysis) bình luận không?

> [!NOTE]
> Kế hoạch dưới đây sẽ sử dụng **Python + YouTube Data API v3 + SQLite + Streamlit** để phù hợp cho môi trường local development và dễ demo.

---

## 🏗️ Kiến trúc hệ thống

> [!TIP]
> **Cải thiện**: Thêm lớp **Retry/Rate Limit**, **Deduplication**, **Validation** và **Verification Loop** dựa trên skill `data-scraper-agent` và `verification-loop`.

```mermaid
graph TB
    subgraph COLLECT["🔍 Thu thập dữ liệu"]
        A[YouTube Data API v3] --> B[YouTubeClient Wrapper]
        B --> B1[Rate Limiter + Retry]
        B1 --> B2[Batch Request Handler]
        B2 --> C[Raw Data Layer - JSON]
    end

    subgraph VALIDATE["✅ Kiểm tra & Dedup"]
        C --> V1[Schema Validation]
        V1 --> V2[Deduplication Engine]
        V2 --> D[ETL Pipeline]
    end

    subgraph PROCESS["⚙️ Xử lý dữ liệu"]
        D --> E[Data Cleaning]
        E --> F[Feature Engineering]
    end

    subgraph STORE["🗄️ Lưu trữ"]
        F --> G[(SQLite / PostgreSQL)]
        G --> G1[Alembic Migrations]
        G --> H[Data Mart / Views]
    end

    subgraph ANALYZE["📊 Phân tích"]
        H --> I[Trend Analysis]
        H --> J[Sentiment Analysis]
        H --> K[Artist Ranking]
        H --> L[Virality Score]
    end

    subgraph REPORT["📈 Báo cáo"]
        I & J & K & L --> M[Streamlit Dashboard]
        M --> N[Auto Reports - PDF/Excel]
    end

    subgraph QUALITY["🔒 Quality Gates"]
        Q1[pytest + coverage 80%]
        Q2[ruff + black + isort]
        Q3[mypy type checking]
        Q4[bandit security scan]
    end
```

---

## 📂 Cấu trúc thư mục dự án

> [!TIP]
> **Cải thiện so với bản cũ:**
> - Thêm `__init__.py` cho proper Python package
> - Thêm `conftest.py` + tổ chức tests theo unit/integration
> - Thêm `alembic/` cho database migrations
> - Thêm `exceptions.py` cho custom exception hierarchy
> - Thêm `interfaces.py` cho Protocol-based interfaces
> - Dùng `pyproject.toml` thay cho `requirements.txt`
> - Thêm `Makefile` cho automation commands

```
DA/
├── 📁 config/
│   ├── config.yaml              # Cấu hình crawl (keywords, filters, schedules)
│   └── logging.yaml             # Cấu hình logging
│
├── 📁 src/
│   ├── __init__.py
│   ├── exceptions.py            # [MỚI] Custom exception hierarchy
│   ├── interfaces.py            # [MỚI] Protocol-based interfaces
│   │
│   ├── 📁 crawler/
│   │   ├── __init__.py
│   │   ├── youtube_client.py    # YouTube API wrapper + retry + rate limit
│   │   ├── video_crawler.py     # Crawl video metadata (batch)
│   │   ├── comment_crawler.py   # Crawl comments
│   │   ├── channel_crawler.py   # Crawl channel info
│   │   └── filters.py           # [MỚI] Pre-filter trước khi lưu
│   │
│   ├── 📁 etl/
│   │   ├── __init__.py
│   │   ├── extractor.py         # Extract từ raw data
│   │   ├── transformer.py       # Làm sạch & transform
│   │   ├── loader.py            # Load vào database
│   │   └── validators.py        # [MỚI] Schema validation cho raw data
│   │
│   ├── 📁 database/
│   │   ├── __init__.py
│   │   ├── models.py            # SQLAlchemy models (dataclass-style)
│   │   ├── repository.py        # [MỚI] Repository pattern - abstract data access
│   │   ├── queries.py           # SQL queries
│   │   └── db_manager.py        # Context manager cho DB connections
│   │
│   ├── 📁 analysis/
│   │   ├── __init__.py
│   │   ├── trend_analyzer.py    # Phân tích xu hướng
│   │   ├── sentiment_analyzer.py # Phân tích cảm xúc
│   │   ├── ranking.py           # Xếp hạng nghệ sĩ/bài hát
│   │   └── virality.py          # Tính điểm viral
│   │
│   └── 📁 reporting/
│       ├── __init__.py
│       ├── report_generator.py  # Tạo báo cáo
│       └── scheduler.py         # Lên lịch báo cáo
│
├── 📁 dashboard/
│   ├── app.py                   # Streamlit main app
│   ├── 📁 pages/
│   │   ├── 01_overview.py       # "Hệ thống khỏe không? Có bao nhiêu data?"
│   │   ├── 02_trending.py       # "Bài nào đang viral? Trend thay đổi?"
│   │   ├── 03_artists.py        # "Nghệ sĩ nào phát triển nhanh nhất?"
│   │   ├── 04_comments.py       # "Fan đang nói gì? Sentiment ra sao?"
│   │   └── 05_reports.py        # "Cần export data gì? Cho ai?"
│   └── 📁 components/
│       ├── charts.py            # Plotly chart components
│       └── filters.py           # Filter widgets
│
├── 📁 alembic/                  # [MỚI] Database migrations
│   ├── alembic.ini
│   ├── env.py
│   └── 📁 versions/            # Migration files
│
├── 📁 data/
│   ├── 📁 raw/                  # Raw data từ API (JSON files)
│   ├── 📁 processed/            # Dữ liệu đã xử lý
│   └── music_analytics.db       # SQLite database
│
├── 📁 notebooks/
│   ├── 01_EDA.ipynb             # Khám phá dữ liệu
│   ├── 02_sentiment_model.ipynb # Train sentiment model
│   └── 03_trend_analysis.ipynb  # Phân tích xu hướng
│
├── 📁 tests/                    # [CẢI THIỆN] Tổ chức lại
│   ├── __init__.py
│   ├── conftest.py              # [MỚI] Shared fixtures (mock DB, mock API)
│   ├── 📁 unit/                 # [MỚI] Unit tests
│   │   ├── __init__.py
│   │   ├── test_youtube_client.py
│   │   ├── test_transformer.py
│   │   ├── test_validators.py
│   │   ├── test_virality.py
│   │   ├── test_ranking.py
│   │   └── test_sentiment.py
│   ├── 📁 integration/          # [MỚI] Integration tests
│   │   ├── __init__.py
│   │   ├── test_etl_pipeline.py
│   │   ├── test_db_operations.py
│   │   └── test_crawler_flow.py
│   └── 📁 fixtures/             # [MỚI] Test data samples
│       ├── sample_videos.json
│       ├── sample_comments.json
│       └── sample_channels.json
│
├── pyproject.toml               # [MỚI] Thay requirements.txt — config all tools
├── Makefile                     # [MỚI] Automation: make test, make lint, make crawl
├── .env.example
├── .gitignore
├── README.md
└── main.py                      # Entry point
```

---

## 🧩 Thiết kế Code — Patterns & Principles

> [!IMPORTANT]
> **Section mới** — Áp dụng từ skills: `python-patterns`, `coding-standards`, `api-connector-builder`, `backend-patterns`.

### Custom Exception Hierarchy

```python
# src/exceptions.py
class AppError(Exception):
    """Base exception cho toàn bộ ứng dụng."""

class CrawlerError(AppError):
    """Lỗi trong quá trình crawl."""

class APIQuotaExceededError(CrawlerError):
    """YouTube API quota đã hết (10,000 units/ngày)."""

class APIRateLimitError(CrawlerError):
    """Bị rate limit, cần retry sau backoff."""

class DataValidationError(AppError):
    """Dữ liệu từ API không đúng schema expected."""

class DatabaseError(AppError):
    """Lỗi database operations."""

class AnalysisError(AppError):
    """Lỗi trong quá trình phân tích."""
```

### Protocol-Based Interfaces

```python
# src/interfaces.py
from typing import Protocol

class DataStore(Protocol):
    """Interface cho data access — dễ swap SQLite ↔ PostgreSQL."""
    def save_videos(self, videos: list[dict]) -> int: ...
    def get_video_by_id(self, video_id: str) -> dict | None: ...
    def get_existing_video_ids(self) -> set[str]: ...

class Crawler(Protocol):
    """Interface cho crawler modules."""
    def fetch(self, query: str, max_results: int = 50) -> list[dict]: ...

class Analyzer(Protocol):
    """Interface cho analysis modules."""
    def analyze(self, data: list[dict]) -> dict: ...
```

### YouTube Client với Retry & Rate Limiting

```python
# src/crawler/youtube_client.py — Pattern từ data-scraper-agent + api-connector-builder
import time
from dataclasses import dataclass

@dataclass(frozen=True)
class APIConfig:
    api_key: str
    max_retries: int = 3
    rate_limit_seconds: float = 1.0
    batch_size: int = 50  # YouTube cho phép max 50 IDs/request

class YouTubeClient:
    """YouTube Data API v3 wrapper với retry, rate limiting, và batch support."""

    def __init__(self, config: APIConfig) -> None:
        self._config = config
        self._last_call: float = 0.0
        self._daily_units: int = 0

    def _rate_limit(self) -> None:
        """Đảm bảo khoảng cách tối thiểu giữa các API calls."""
        elapsed = time.time() - self._last_call
        if elapsed < self._config.rate_limit_seconds:
            time.sleep(self._config.rate_limit_seconds - elapsed)
        self._last_call = time.time()

    def _retry_with_backoff(self, fn, *args, **kwargs):
        """Retry with exponential backoff khi gặp 429/503."""
        for attempt in range(self._config.max_retries):
            try:
                self._rate_limit()
                return fn(*args, **kwargs)
            except HttpError as e:
                if e.resp.status in (429, 503) and attempt < self._config.max_retries - 1:
                    delay = (2 ** attempt) * 1.0
                    time.sleep(delay)
                    continue
                raise APIRateLimitError(f"Failed after {attempt + 1} retries") from e

    def get_videos_batch(self, video_ids: list[str]) -> list[dict]:
        """Batch fetch video metadata — max 50 IDs mỗi request."""
        # GOOD: 1 API call for 50 videos (1 unit cost)
        # BAD:  50 API calls for 50 videos (50 unit cost)
        results = []
        for batch in _chunks(video_ids, self._config.batch_size):
            response = self._retry_with_backoff(
                self._service.videos().list,
                part="snippet,statistics,contentDetails",
                id=",".join(batch)
            ).execute()
            results.extend(response.get("items", []))
        return results
```

### Repository Pattern cho Database

```python
# src/database/repository.py — Pattern từ backend-patterns + common/patterns
from contextlib import contextmanager

class VideoRepository:
    """Abstract data access cho videos — dễ swap storage backend."""

    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory

    @contextmanager
    def _session(self):
        """Context manager đảm bảo session được đóng đúng cách."""
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def save_videos(self, videos: list[dict]) -> int:
        """Batch upsert videos với deduplication."""
        with self._session() as session:
            existing_ids = self.get_existing_video_ids()
            new_videos = [v for v in videos if v["video_id"] not in existing_ids]
            # Batch insert
            session.bulk_insert_mappings(Video, new_videos)
            return len(new_videos)

    def get_existing_video_ids(self) -> set[str]:
        """Lấy set video_id đã tồn tại — cho deduplication."""
        with self._session() as session:
            rows = session.query(Video.video_id).all()
            return {row[0] for row in rows}
```

---

## 🗄️ Schema Database

> [!TIP]
> **Cải thiện so với bản cũ:**
> - Thêm `updated_at`, `crawled_at` cho mọi bảng
> - Thêm INDEX trên các cột hay query
> - Thêm bảng `crawl_jobs` để track crawl history
> - Dùng Alembic cho migrations

### Bảng `videos`
| Cột | Kiểu | Mô tả | Index |
|-----|------|--------|-------|
| `video_id` | TEXT PK | YouTube video ID | PK |
| `title` | TEXT NOT NULL | Tên bài hát | |
| `channel_id` | TEXT FK NOT NULL | ID channel | ✅ |
| `published_at` | DATETIME | Ngày đăng | ✅ |
| `view_count` | INTEGER DEFAULT 0 | Lượt xem | |
| `like_count` | INTEGER DEFAULT 0 | Lượt thích | |
| `comment_count` | INTEGER DEFAULT 0 | Số bình luận | |
| `duration_seconds` | INTEGER | Thời lượng | |
| `tags` | TEXT | Tags (JSON array) | |
| `category_id` | INTEGER | ID danh mục YouTube | |
| `language` | TEXT | Ngôn ngữ phát hiện | |
| `thumbnail_url` | TEXT | URL thumbnail | |
| `created_at` | DATETIME DEFAULT NOW | Thời điểm tạo record | |
| `updated_at` | DATETIME | Thời điểm cập nhật cuối | |
| `crawled_at` | DATETIME NOT NULL | Thời điểm crawl | ✅ |

### Bảng `channels`
| Cột | Kiểu | Mô tả | Index |
|-----|------|--------|-------|
| `channel_id` | TEXT PK | YouTube channel ID | PK |
| `title` | TEXT NOT NULL | Tên kênh/nghệ sĩ | |
| `subscriber_count` | INTEGER DEFAULT 0 | Subscribers | |
| `total_view_count` | INTEGER DEFAULT 0 | Tổng lượt xem | |
| `video_count` | INTEGER DEFAULT 0 | Số video | |
| `country` | TEXT | Quốc gia | |
| `description` | TEXT | Mô tả kênh | |
| `created_at` | DATETIME DEFAULT NOW | Thời điểm tạo record | |
| `updated_at` | DATETIME | Thời điểm cập nhật cuối | |
| `crawled_at` | DATETIME NOT NULL | Thời điểm crawl | ✅ |

### Bảng `comments`
| Cột | Kiểu | Mô tả | Index |
|-----|------|--------|-------|
| `comment_id` | TEXT PK | Comment ID | PK |
| `video_id` | TEXT FK NOT NULL | Video ID | ✅ |
| `author` | TEXT | Tên người comment | |
| `text` | TEXT NOT NULL | Nội dung bình luận | |
| `like_count` | INTEGER DEFAULT 0 | Lượt thích comment | |
| `sentiment_score` | FLOAT | Điểm cảm xúc (-1 đến 1) | |
| `sentiment_label` | TEXT | positive/negative/neutral | ✅ |
| `published_at` | DATETIME | Ngày đăng | |
| `crawled_at` | DATETIME NOT NULL | Thời điểm crawl | |

### Bảng `video_snapshots` (Time-series)
| Cột | Kiểu | Mô tả | Index |
|-----|------|--------|-------|
| `snapshot_id` | INTEGER PK AUTOINCREMENT | | PK |
| `video_id` | TEXT FK NOT NULL | Video ID | ✅ |
| `snapshot_at` | DATETIME NOT NULL | Thời điểm snapshot | ✅ |
| `view_count` | INTEGER | Views tại thời điểm | |
| `like_count` | INTEGER | Likes tại thời điểm | |
| `comment_count` | INTEGER | Comments tại thời điểm | |
| `virality_score` | FLOAT | Điểm viral tính toán | |

**Composite index:** `(video_id, snapshot_at)` cho time-series queries

### Bảng `crawl_jobs` (Mới)
| Cột | Kiểu | Mô tả |
|-----|------|--------|
| `job_id` | INTEGER PK AUTOINCREMENT | |
| `job_type` | TEXT NOT NULL | video/channel/comment/snapshot |
| `query` | TEXT | Search query hoặc channel ID |
| `status` | TEXT NOT NULL | pending/running/completed/failed |
| `items_found` | INTEGER DEFAULT 0 | Số items tìm thấy |
| `items_new` | INTEGER DEFAULT 0 | Số items mới (sau dedup) |
| `error_message` | TEXT | Chi tiết lỗi nếu failed |
| `started_at` | DATETIME | Bắt đầu crawl |
| `completed_at` | DATETIME | Hoàn thành crawl |
| `api_units_used` | INTEGER DEFAULT 0 | Số API units đã dùng |

---

## 📊 Các chỉ số phân tích (KPIs & Metrics)

### 📈 Trend Analysis
- **Top trending songs**: Rank theo tốc độ tăng views trong 7/30 ngày
- **Emerging artists**: Kênh có tốc độ tăng subscriber nhanh nhất
- **Best posting time**: Giờ/ngày đăng bài có engagement cao nhất

### 🔥 Virality Score

> [!TIP]
> **Cải thiện**: Thêm normalization để tránh bias bởi video cũ có views cao.

```python
# Chuẩn hóa về thang 0-100
def calculate_virality(
    views_now: int,
    views_7d_ago: int,
    likes: int,
    comments: int,
    views: int,
) -> float:
    """Tính virality score (0-100) cho một video."""
    if views == 0:
        return 0.0

    view_velocity = (views_now - views_7d_ago) / max(7, 1)
    engagement_rate = (likes + comments) / views
    comment_rate = comments / views

    # Normalize view_velocity bằng log scale
    import math
    normalized_velocity = min(math.log1p(view_velocity) / 15, 1.0)

    raw_score = (
        normalized_velocity * 0.4
        + min(engagement_rate * 10, 1.0) * 0.3
        + min(comment_rate * 100, 1.0) * 0.3
    )
    return round(raw_score * 100, 2)
```

### 💬 Sentiment Analysis
- Phân tích cảm xúc comment theo ngôn ngữ (Tiếng Việt & Tiếng Anh)
- Correlation giữa sentiment và view growth
- Word cloud từ khoá phổ biến trong comment

### 🏆 Artist Rankings
- Top artists theo total views / subscriber growth
- Heatmap engagement theo thời gian
- So sánh performance giữa các nghệ sĩ

---

## 🛠️ Tech Stack

> [!TIP]
> **Cải thiện so với bản cũ**: Thêm tooling cho code quality, migrations, retry, coverage.

| Layer | Công nghệ | Lý do |
|-------|-----------|-------|
| **Crawling** | `google-api-python-client` | Official YouTube Data API v3 |
| **Retry** | `tenacity` | Retry with exponential backoff, decorator-based |
| **ETL** | `pandas`, `numpy` | Xử lý dữ liệu mạnh mẽ |
| **Database** | `SQLite` + `SQLAlchemy` | Nhẹ, không cần server |
| **Migrations** | `alembic` | Schema versioning & rollback |
| **Sentiment NLP** | `underthesea` (VI), `transformers` | Hỗ trợ tiếng Việt |
| **Visualization** | `plotly`, `altair` | Charts đẹp, tương tác |
| **Dashboard** | `streamlit` | Nhanh, Python-native |
| **Scheduling** | `APScheduler` | Lên lịch crawl tự động |
| **Reporting** | `openpyxl`, `reportlab` | Export Excel & PDF |
| **Testing** | `pytest`, `pytest-cov` | Unit tests + coverage |
| **Config** | `python-dotenv`, `pyyaml` | Quản lý cấu hình |
| **Formatting** | `black`, `isort` | Code formatting tự động |
| **Linting** | `ruff` | Fast Python linter |
| **Type Check** | `mypy` | Static type checking |
| **Security** | `bandit` | Security vulnerability scanner |

---

## 📐 Quy tắc phát triển (Development Standards)

> [!IMPORTANT]
> **Section mới** — Áp dụng từ `python/coding-style`, `common/coding-style`, `tdd-workflow`, `common/security`.

### Code Style
- **PEP 8** conventions bắt buộc
- **Type annotations** trên tất cả function signatures
- Files < 400 lines (khuyến nghị), max 800 lines
- Functions < 50 lines
- No deep nesting > 4 levels → dùng early returns
- Named constants thay magic numbers

### Python Naming
- Variables/functions: `snake_case` (PEP 8)
- Classes: `PascalCase`
- Constants: `UPPER_SNAKE_CASE` (`YOUTUBE_API_QUOTA_LIMIT = 10_000`)
- Booleans: prefix `is_`, `has_`, `should_`, `can_`

### TDD Workflow — Bắt buộc cho mọi module

```
1. RED:      Viết test trước → chạy → FAIL ✗
2. GREEN:    Viết code tối thiểu → chạy test → PASS ✓
3. REFACTOR: Cải thiện code, giữ tests xanh
4. VERIFY:   Coverage >= 80%
```

### Verification Loop — Chạy sau mỗi phase

```
VERIFICATION REPORT — Phase X
==================
Build:     [PASS/FAIL] — python -m py_compile src/**/*.py
Types:     [PASS/FAIL] — mypy src/ (X errors)
Lint:      [PASS/FAIL] — ruff check . (X warnings)
Tests:     [PASS/FAIL] — pytest (X/Y passed, Z% coverage)
Security:  [PASS/FAIL] — bandit -r src/ (X issues)

Overall:   [READY/NOT READY] for next phase
```

### Security — Không thương lượng
- **KHÔNG BAO GIỜ** hardcode API keys trong code
- API keys chỉ trong `.env`, load bằng `python-dotenv`
- `.env` phải nằm trong `.gitignore`
- Validate tất cả input từ YouTube API responses
- SQLAlchemy parameterized queries (built-in)
- Chạy `bandit -r src/` trước mỗi commit

### Git Workflow
- Branch strategy: **GitHub Flow** (simple, phù hợp solo/small team)
- Conventional Commits: `feat(crawler):`, `fix(etl):`, `test(analysis):`
- PR kèm test evidence

---

## 🧪 Testing Strategy

> [!IMPORTANT]
> **Section mới** — Áp dụng từ `python-testing`, `tdd-workflow`.

### Test Organization

```
tests/
├── conftest.py              # Shared fixtures
├── unit/                    # Fast, isolated, mock external deps
│   ├── test_youtube_client.py    # Mock API responses
│   ├── test_transformer.py       # Test data cleaning logic
│   ├── test_validators.py        # Test schema validation
│   ├── test_virality.py          # Parametrized virality tests
│   ├── test_ranking.py           # Test ranking algorithms
│   └── test_sentiment.py         # Mock NLP models
├── integration/             # Test real DB operations
│   ├── test_etl_pipeline.py      # Full extract→transform→load
│   ├── test_db_operations.py     # SQLite CRUD operations
│   └── test_crawler_flow.py      # Mock API → ETL → DB
└── fixtures/                # Sample data
    ├── sample_videos.json
    ├── sample_comments.json
    └── sample_channels.json
```

### Key Fixtures (conftest.py)

```python
# tests/conftest.py
import pytest
from unittest.mock import patch, Mock
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

@pytest.fixture
def test_db():
    """In-memory SQLite cho testing — tự động cleanup."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(bind=engine)
    yield session
    session.close()

@pytest.fixture
def mock_youtube_api():
    """Mock YouTube Data API — không tốn quota."""
    with patch("src.crawler.youtube_client.build") as mock:
        service = Mock()
        mock.return_value = service
        # Mock videos().list().execute()
        service.videos.return_value.list.return_value.execute.return_value = {
            "items": [{
                "id": "test_video_123",
                "snippet": {"title": "Test Song", "channelId": "ch_123"},
                "statistics": {"viewCount": "1000", "likeCount": "100"},
            }]
        }
        yield service

@pytest.fixture
def sample_video_data():
    """Sample video data cho unit tests."""
    return {
        "video_id": "test_123",
        "title": "Bài hát test",
        "channel_id": "ch_456",
        "view_count": 10000,
        "like_count": 500,
        "comment_count": 100,
    }
```

### Parametrized Tests Example

```python
# tests/unit/test_virality.py
import pytest
from src.analysis.virality import calculate_virality

@pytest.mark.parametrize("views_now,views_7d,likes,comments,views,expected_min,expected_max", [
    (100000, 10000, 5000, 1000, 100000, 40, 80),    # Viral
    (1000, 900, 50, 10, 1000, 5, 25),                # Bình thường
    (0, 0, 0, 0, 0, 0, 0),                           # Edge case: zero
    (1000000, 0, 100000, 50000, 1000000, 60, 100),   # Mới xuất hiện, siêu viral
])
def test_virality_score_ranges(views_now, views_7d, likes, comments, views, expected_min, expected_max):
    score = calculate_virality(views_now, views_7d, likes, comments, views)
    assert expected_min <= score <= expected_max, f"Score {score} not in [{expected_min}, {expected_max}]"

def test_virality_score_returns_float():
    score = calculate_virality(1000, 500, 100, 50, 1000)
    assert isinstance(score, float)

def test_virality_score_bounded_0_100():
    score = calculate_virality(999999999, 0, 999999, 999999, 999999999)
    assert 0 <= score <= 100
```

### Coverage Target

```toml
# pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
markers = [
    "slow: tests that call external APIs or take > 5s",
    "integration: tests that use real database",
    "unit: fast isolated tests",
]
addopts = "--strict-markers --cov=src --cov-report=term-missing"

[tool.coverage.run]
source = ["src"]

[tool.coverage.report]
fail_under = 80
show_missing = true
exclude_lines = [
    "pragma: no cover",
    "if __name__ == .__main__.",
    "raise NotImplementedError",
]
```

---

## 🚀 Các Phase triển khai

> [!TIP]
> **Cải thiện so với bản cũ:**
> - Thêm **Phase 0**: Dev tooling setup
> - Mỗi phase có **TDD steps** rõ ràng
> - Mỗi phase kết thúc bằng **Verification checkpoint**
> - Tasks cụ thể hơn, có acceptance criteria

### ✅ Phase 0: Dev Tooling & Project Setup (Ngày 1-2) — MỚI

**Mục tiêu**: Setup foundation cho code quality từ đầu.

- [ ] Tạo project structure với tất cả `__init__.py`
- [ ] Setup `pyproject.toml` với cấu hình:
  - black (line-length=88)
  - isort (profile="black")
  - ruff (select=["E","F","I","N","W"])
  - mypy (python_version="3.11", disallow_untyped_defs=true)
  - pytest (testpaths, markers, coverage)
- [ ] Tạo `Makefile` với commands:
  - `make format` → black + isort
  - `make lint` → ruff check + mypy
  - `make test` → pytest with coverage
  - `make security` → bandit -r src/
  - `make verify` → tất cả trên (verification loop)
- [ ] Tạo `.env.example` + `.gitignore`
- [ ] Setup `config/config.yaml` (KHÔNG chứa secrets)
- [ ] Setup `config/logging.yaml` (structured logging)
- [ ] Tạo `src/exceptions.py` — custom exception hierarchy
- [ ] Tạo `src/interfaces.py` — Protocol interfaces
- [ ] Git init + conventional commits
- [ ] Tạo `tests/conftest.py` với shared fixtures cơ bản

**Verification**: `make verify` → tất cả PASS (0 code, 0 tests, nhưng tools work)

---

### ✅ Phase 1: Foundation — Database & YouTubeClient (Tuần 1)

**Mục tiêu**: Có thể gọi YouTube API và lưu data vào DB.

**TDD Flow:**
```
1. Viết test_youtube_client.py (mock API) → RED
2. Implement YouTubeClient với retry + rate limit → GREEN
3. Viết test_db_operations.py (in-memory SQLite) → RED
4. Implement SQLAlchemy models + Repository → GREEN
5. Refactor → IMPROVE
```

**Tasks:**
- [ ] Setup SQLAlchemy models cho 5 bảng (videos, channels, comments, snapshots, crawl_jobs)
- [ ] Setup Alembic + initial migration
- [ ] Implement `db_manager.py` với context manager
- [ ] Implement `repository.py` với Repository pattern
- [ ] Implement `YouTubeClient` wrapper:
  - Rate limiting (1 req/sec)
  - Retry with exponential backoff (max 3)
  - Batch requests (50 IDs/request)
  - API quota tracking
- [ ] Implement `validators.py` — validate API responses
- [ ] Implement basic `video_crawler.py` — crawl by search query
- [ ] Viết unit tests (mock YouTube API) — target 80%
- [ ] Viết integration test (YouTubeClient → ETL → SQLite)

**Verification checkpoint:**
```
Build:     [?] — python -m py_compile src/**/*.py
Types:     [?] — mypy src/
Lint:      [?] — ruff check .
Tests:     [?] — pytest (target: 15+ tests, 80%+ coverage)
Security:  [?] — bandit -r src/
```

---

### ✅ Phase 2: Data Collection Pipeline (Tuần 2)

**Mục tiêu**: ETL pipeline hoàn chỉnh, crawl tự động theo lịch.

**TDD Flow:**
```
1. Viết test_transformer.py (data cleaning) → RED
2. Implement transformer.py → GREEN
3. Viết test_etl_pipeline.py (full flow) → RED
4. Implement extractor + loader → GREEN
5. Viết test_crawler_flow.py → RED
6. Implement channel + comment crawlers → GREEN
```

**Tasks:**
- [ ] Implement `channel_crawler.py` — crawl channel metadata
- [ ] Implement `comment_crawler.py` — crawl top 100 comments/video
- [ ] Implement `filters.py` — pre-filter irrelevant results:
  - Keyword matching
  - Language filter
  - Category filter (Music = 10)
- [ ] Implement ETL pipeline:
  - `extractor.py` — parse raw API responses
  - `transformer.py` — clean, normalize, detect outliers
  - `loader.py` — batch upsert với deduplication
- [ ] Implement snapshot system (periodic view/like snapshots)
- [ ] Implement `scheduler.py` — APScheduler cron jobs
- [ ] Track crawl jobs trong bảng `crawl_jobs`
- [ ] Unit tests cho mỗi component
- [ ] Integration test: Search → Crawl → Clean → Load → Verify

**Verification checkpoint:**
```
Tests:     [?] — pytest (target: 30+ tests, 80%+ coverage)
Data:      [?] — Crawl thành công 100+ videos vào SQLite
Quota:     [?] — API units tracking hoạt động
```

---

### ✅ Phase 3: Analysis Engine (Tuần 3)

**Mục tiêu**: Tất cả metrics và analysis modules hoạt động.

**TDD Flow:**
```
1. Viết test_virality.py (parametrized, edge cases) → RED
2. Implement virality.py → GREEN
3. Viết test_ranking.py → RED
4. Implement ranking.py → GREEN
5. Viết test_sentiment.py (mock NLP) → RED
6. Implement sentiment_analyzer.py → GREEN
```

**Tasks:**
- [ ] Implement `virality.py`:
  - Virality score (0-100) với log normalization
  - Edge cases: zero views, new videos, old videos
- [ ] Implement `trend_analyzer.py`:
  - Top trending by view velocity (7d/30d)
  - Emerging artists detection
  - Best posting time analysis
- [ ] Implement `sentiment_analyzer.py`:
  - Vietnamese: `underthesea` sentiment
  - English: `transformers` pipeline
  - Batch processing cho efficiency
  - Word cloud generation
- [ ] Implement `ranking.py`:
  - Multi-criteria ranking (views, engagement, growth)
  - Artist comparison
- [ ] Tạo EDA notebooks:
  - `01_EDA.ipynb` — dữ liệu tổng quan
  - `02_sentiment_model.ipynb` — sentiment model evaluation
  - `03_trend_analysis.ipynb` — visualize trends
- [ ] Parametrized unit tests cho tất cả analysis functions
- [ ] Integration test: DB data → Analysis → Verify results

**Verification checkpoint:**
```
Tests:     [?] — pytest (target: 50+ tests, 80%+ coverage)
Analysis:  [?] — Virality scores computed cho 100+ videos
Sentiment: [?] — 90%+ accuracy trên sample dataset
```

---

### ✅ Phase 4: Dashboard & Reporting (Tuần 4)

**Mục tiêu**: Dashboard hoàn chỉnh, báo cáo tự động.

> [!TIP]
> **Nguyên tắc từ `dashboard-builder`**: Mỗi page phải trả lời câu hỏi cụ thể. Không thêm metric chỉ vì có data.

**Tasks:**
- [ ] Streamlit multi-page dashboard:
  - `01_overview.py` — **"Hệ thống khỏe không?"**
    - Total videos crawled, last crawl time
    - API quota usage (units used / 10,000)
    - Data freshness indicator
    - Top-level KPIs: total views, avg engagement
  - `02_trending.py` — **"Bài nào đang viral?"**
    - Top 20 trending songs (7d view velocity)
    - Virality score heatmap
    - View growth timeline
    - Filtering: by genre, by date range
  - `03_artists.py` — **"Nghệ sĩ nào phát triển nhanh?"**
    - Artist ranking table (sortable)
    - Subscriber growth chart
    - Artist comparison tool (side-by-side)
    - Engagement rate per artist
  - `04_comments.py` — **"Fan đang nói gì?"**
    - Sentiment distribution (pie chart)
    - Sentiment trend over time
    - Word cloud (positive vs negative)
    - Top comments by engagement
  - `05_reports.py` — **"Export gì, cho ai?"**
    - Export filters (date range, artists, metrics)
    - Excel export (openpyxl)
    - PDF report (reportlab)
    - Schedule auto-report

- [ ] Reusable components:
  - `charts.py` — Plotly chart wrappers
  - `filters.py` — Date range, genre, artist selectors

- [ ] Report generation:
  - `report_generator.py` — Template-based PDF/Excel
  - Scheduler integration — auto-generate weekly

**Verification checkpoint:**
```
Dashboard: [?] — Streamlit chạy local, 5 pages hoạt động
Export:    [?] — PDF + Excel export thành công
Tests:     [?] — pytest (target: 60+ tests, 80%+ coverage)
Security:  [?] — bandit clean
Overall:   [?] — READY for demo
```

---

## 🔑 Yêu cầu & Lưu ý

> [!IMPORTANT]
> **YouTube Data API v3** có quota giới hạn **10,000 units/ngày** (free tier).
> - `search.list` = **100 units** (đắt nhất!)
> - `videos.list` = **1 unit** per request (batch 50 IDs)
> - `commentThreads.list` = **1 unit**
> - `channels.list` = **1 unit**
> - **Chiến lược**: Dùng `search.list` 1 lần → lấy video IDs → batch `videos.list` cho metadata

> [!WARNING]
> **Quota cost mới chính xác hơn** — `search.list` tốn 100 units, không phải 1 unit. Cần optimize bằng cách cache search results và ưu tiên `videos.list` (1 unit cho 50 videos).

> [!WARNING]
> **Tuân thủ Terms of Service**: Chỉ thu thập dữ liệu public theo đúng YouTube API ToS. Không crawl bypass API limits.

> [!TIP]
> **Mở rộng miễn phí**: Có thể đăng ký nhiều Google accounts để có nhiều API keys, hoặc apply cho quota tăng lên với Google.

---

## 📦 Cấu hình dự án (pyproject.toml)

> [!TIP]
> **Thay thế requirements.txt** — Tập trung mọi config vào 1 file.

```toml
[project]
name = "youtube-music-analytics"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    # Crawling
    "google-api-python-client>=2.100.0",
    "google-auth-oauthlib>=1.1.0",
    "tenacity>=8.2.0",
    # ETL
    "pandas>=2.1.0",
    "numpy>=1.26.0",
    "sqlalchemy>=2.0.0",
    # Migrations
    "alembic>=1.13.0",
    # NLP
    "underthesea>=6.8.0",
    "transformers>=4.35.0",
    # Dashboard
    "streamlit>=1.28.0",
    "plotly>=5.18.0",
    "altair>=5.2.0",
    # Reporting
    "openpyxl>=3.1.0",
    "reportlab>=4.0.0",
    "wordcloud>=1.9.0",
    # Scheduling
    "apscheduler>=3.10.0",
    # Config
    "python-dotenv>=1.0.0",
    "pyyaml>=6.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.4.0",
    "pytest-cov>=4.1.0",
    "pytest-asyncio>=0.23.0",
    "black>=23.12.0",
    "isort>=5.13.0",
    "ruff>=0.1.0",
    "mypy>=1.8.0",
    "bandit>=1.7.0",
]

[tool.black]
line-length = 88
target-version = ["py311"]

[tool.isort]
profile = "black"

[tool.ruff]
line-length = 88
select = ["E", "F", "I", "N", "W", "UP", "B", "SIM"]

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
check_untyped_defs = true

[tool.pytest.ini_options]
testpaths = ["tests"]
markers = [
    "slow: tests that call external APIs",
    "integration: tests with real database",
    "unit: fast isolated tests",
]
addopts = "--strict-markers --cov=src --cov-report=term-missing"

[tool.coverage.run]
source = ["src"]

[tool.coverage.report]
fail_under = 80
show_missing = true
```

---

## 📋 Makefile

```makefile
.PHONY: format lint test security verify crawl dashboard

format:
	black .
	isort .

lint:
	ruff check .
	mypy src/

test:
	pytest --cov=src --cov-report=term-missing

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v -m integration

security:
	bandit -r src/ -ll

verify: format lint test security
	@echo "✅ All verification checks passed!"

crawl:
	python main.py --mode crawl

dashboard:
	streamlit run dashboard/app.py
```

---

## 🎓 Giá trị học thuật & Portfolio

Dự án này sẽ demonstrate được:
- **Data Engineering**: API integration, ETL pipeline, database design, migrations
- **Data Analysis**: Statistical analysis, time-series, KPI design
- **NLP**: Sentiment analysis đa ngôn ngữ (Việt & Anh)
- **Data Visualization**: Interactive dashboards (Streamlit + Plotly)
- **Software Engineering**: TDD, type safety, CI-ready code quality
- **Best Practices**: Repository pattern, Protocol interfaces, structured logging, retry patterns

---

## 📝 Tóm tắt các cải thiện so với bản gốc

| Hạng mục | Bản gốc | Bản cải thiện |
|----------|---------|---------------|
| **Project structure** | Thiếu `__init__.py`, flat tests | Proper Python package, tests unit/integration |
| **Code quality tools** | Chỉ có pytest | black + isort + ruff + mypy + bandit + pytest-cov |
| **Exception handling** | Không có | Custom exception hierarchy |
| **Interfaces** | Không có | Protocol-based (dễ swap SQLite ↔ PostgreSQL) |
| **API calls** | Không nói rõ pattern | Batch (50 IDs/req) + retry + rate limit + quota tracking |
| **Deduplication** | Không đề cập | Kiểm tra existing IDs trước khi insert |
| **Database** | Thiếu indexes, migrations | Indexes, Alembic, crawl_jobs tracking |
| **search.list quota** | Ghi sai (1 unit) | Sửa đúng (100 units) — cần optimize |
| **Testing** | 3 file test flat | conftest + fixtures + unit/integration + parametrized |
| **TDD** | Không đề cập | RED → GREEN → REFACTOR bắt buộc mỗi module |
| **Verification** | Không có | Verification loop sau mỗi phase |
| **Dashboard** | Chỉ liệt kê pages | Mỗi page có câu hỏi vận hành cụ thể |
| **Config** | requirements.txt | pyproject.toml tập trung mọi tool config |
| **Automation** | Không có | Makefile: format, lint, test, security, verify |
| **Virality formula** | Không normalize | Log normalization, bounded 0-100 |
