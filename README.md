# 🎵 YouTube Music Analytics Platform

Hệ thống **end-to-end Data Analytics** thu thập, xử lý và trực quan hóa dữ liệu âm nhạc từ YouTube thông qua YouTube Data API v3.

[![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)](https://python.org)
[![Coverage: 95%](https://img.shields.io/badge/Coverage-95%25-brightgreen.svg)](https://pytest.org)
[![Tests: 458](https://img.shields.io/badge/Tests-458%20passed-brightgreen.svg)](https://pytest.org)
[![Ruff](https://img.shields.io/badge/Linting-Ruff-green.svg)](https://docs.astral.sh/ruff/)

---

## 🏗️ Kiến trúc

```
YouTube API v3 → YouTubeClient (retry + batch) → ETL Pipeline → SQLite → Streamlit Dashboard
                         ↓                              ↓
                  Validators + Filters          Analysis Engine
                                                (Virality · Trending · Sentiment · Ranking)
```

### Tech Stack

| Layer | Công nghệ |
|-------|-----------|
| **Crawling** | `google-api-python-client` + `tenacity` |
| **ETL** | `pandas`, `numpy`, `SQLAlchemy` |
| **Database** | SQLite + Alembic migrations |
| **NLP** | `underthesea` (VI) + `transformers` (EN) |
| **Dashboard** | `Streamlit` + `Plotly` |
| **Reporting** | `openpyxl` (Excel) + `reportlab` (PDF) |
| **Scheduling** | `APScheduler` |
| **Testing** | `pytest` + `pytest-cov` (95% coverage) |
| **Quality** | `ruff` + `black` + `isort` + `mypy` + `bandit` |

---

## 📂 Cấu trúc dự án

```
DA/
├── src/
│   ├── exceptions.py           # Custom exception hierarchy
│   ├── interfaces.py           # Protocol-based interfaces
│   ├── crawler/
│   │   ├── youtube_client.py   # API wrapper (retry + rate limit + batch 50 IDs)
│   │   ├── video_crawler.py    # Crawl video metadata
│   │   ├── comment_crawler.py  # Crawl comments
│   │   ├── channel_crawler.py  # Crawl channel info
│   │   └── filters.py          # Pre-filter (category, language, keyword)
│   ├── etl/
│   │   ├── validators.py       # Schema validation cho raw API responses
│   │   ├── extractor.py        # Parse raw data
│   │   ├── transformer.py      # Clean & normalize
│   │   └── loader.py           # Batch upsert với deduplication
│   ├── database/
│   │   ├── models.py           # SQLAlchemy ORM (5 tables)
│   │   ├── repository.py       # Repository pattern
│   │   ├── queries.py          # Named queries
│   │   └── db_manager.py       # Session context manager
│   ├── analysis/
│   │   ├── virality.py         # Virality score (0-100, log-normalized)
│   │   ├── trend_analyzer.py   # Top trending, emerging artists
│   │   ├── sentiment_analyzer.py # VI + EN sentiment
│   │   └── ranking.py          # Multi-criteria artist ranking
│   └── reporting/
│       ├── report_generator.py # PDF + Excel export
│       └── scheduler.py        # APScheduler cron jobs
├── dashboard/
│   ├── app.py                  # Streamlit main app
│   ├── pages/
│   │   ├── 01_overview.py      # System health & KPIs
│   │   ├── 02_trending.py      # Viral songs & trends
│   │   ├── 03_artists.py       # Artist rankings
│   │   ├── 04_comments.py      # Sentiment analysis
│   │   └── 05_reports.py       # Export & scheduling
│   └── components/
│       ├── charts.py           # Plotly chart wrappers
│       ├── filters.py          # UI filter widgets
│       └── data_loader.py      # Dashboard data loading
├── tests/
│   ├── conftest.py             # Shared fixtures (mock API, in-memory DB)
│   ├── unit/                   # 17 test files, fast & isolated
│   ├── integration/            # 5 test files, real SQLite
│   └── fixtures/               # Sample JSON data
├── alembic/                    # Database migrations
├── config/
│   ├── config.yaml             # Crawl config (keywords, filters, schedules)
│   └── logging.yaml            # Structured logging config
├── main.py                     # Entry point (crawl / analyze / schedule)
├── Makefile                    # Automation commands
└── pyproject.toml              # All tool configs (black, ruff, mypy, pytest)
```

---

## 🚀 Cài đặt & Khởi động

### 1. Prerequisites

- Python 3.11+
- YouTube Data API v3 key ([Hướng dẫn lấy API key](https://developers.google.com/youtube/v3/getting-started))

### 2. Cài đặt dependencies

```bash
# Tạo virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

# Cài đặt dependencies (bao gồm dev tools)
pip install -e ".[dev]"
```

### 3. Cấu hình API key

```bash
# Copy file mẫu
cp .env.example .env

# Mở .env và điền API key của bạn
YOUTUBE_API_KEY=your_actual_api_key_here
```

### 4. Khởi tạo database

```bash
# Chạy Alembic migrations
alembic upgrade head
```

### 5. Crawl dữ liệu

```bash
# Crawl theo từ khóa (cấu hình trong config/config.yaml)
python main.py --mode crawl

# Hoặc dùng make
make crawl
```

### 6. Chạy Dashboard

```bash
streamlit run dashboard/app.py

# Hoặc
make dashboard
```

---

## 🛠️ Development Commands

```bash
# Format code
make format        # black + isort

# Lint & type check
make lint          # ruff + mypy

# Chạy tests
make test          # pytest với coverage

# Unit tests only (nhanh hơn)
make test-unit

# Integration tests
make test-integration

# Security scan
make security      # bandit -r src/

# Verification loop đầy đủ (chạy trước commit)
make verify        # format + lint + test + security
```

---

## 🗄️ Schema Database

| Bảng | Mô tả |
|------|-------|
| `videos` | Metadata video (title, views, likes, duration, tags…) |
| `channels` | Thông tin kênh/nghệ sĩ (subscribers, total_views…) |
| `comments` | Comments với sentiment score |
| `video_snapshots` | Time-series data (views/likes tại các thời điểm) |
| `crawl_jobs` | Lịch sử crawl jobs (status, API units used…) |

---

## 📊 Phân tích & KPIs

### Virality Score (0–100)
```python
# Log-normalized formula
view_velocity = (views_now - views_7d_ago) / 7
normalized_velocity = min(log1p(view_velocity) / 15, 1.0)
engagement_rate = (likes + comments) / views

virality = (normalized_velocity * 0.4
          + min(engagement_rate * 10, 1.0) * 0.3
          + min(comment_rate * 100, 1.0) * 0.3) * 100
```

### Sentiment Analysis
- **Tiếng Việt**: `underthesea` library
- **Tiếng Anh**: `transformers` pipeline (multilingual-sentiment)
- Batch processing để tối ưu tốc độ

### Artist Ranking
Multi-criteria: tổng views · subscriber growth · engagement rate · virality score

---

## 🔑 YouTube API Quota

| Endpoint | Cost | Ghi chú |
|----------|------|---------|
| `search.list` | **100 units** | Dùng để lấy video IDs |
| `videos.list` | **1 unit** | Batch **50 IDs** / request |
| `channels.list` | **1 unit** | |
| `commentThreads.list` | **1 unit** | |
| **Daily limit** | **10,000 units** | Free tier |

**Chiến lược tối ưu**: Dùng `search.list` 1 lần → lấy video IDs → `videos.list` batch 50 IDs.

---

## 🧪 Testing

```bash
# Chạy tất cả tests
pytest

# Kết quả hiện tại
# 458 tests passed
# Coverage: 95.25% (target: 80%)
```

### Cấu trúc tests
- **Unit tests** (17 files): Mock API, isolated, chạy nhanh
- **Integration tests** (5 files): Real in-memory SQLite
- **Fixtures**: `sample_videos.json`, `sample_comments.json`, `sample_channels.json`

---

## 🔒 Security

- API keys chỉ trong `.env` (không commit)
- `.env` trong `.gitignore`
- Bandit scan: **No issues identified**
- SQLAlchemy parameterized queries (no SQL injection)
- Validate tất cả YouTube API responses trước khi xử lý

---

## 📊 Power BI Dashboard

Dự án đi kèm với một Dashboard tương tác trên Power BI, giúp phân tích:
- **Top 20 Videos** có lượt xem và độ tương tác cao nhất.
- **Xu hướng đăng video và lượt xem** thay đổi theo từng tháng.
- **Phân bố tỷ lệ ngôn ngữ** của các bài hát/video.

![Power BI Dashboard Overview](docs/dashboard.png)

### 🌍 Xem Dashboard Tương Tác Online
Trải nghiệm dashboard trực tiếp trên trình duyệt mà không cần cài đặt phần mềm:
👉 **[Bấm vào đây để xem Live Dashboard](https://app.powerbi.com/groups/me/reports/badede18-db01-4432-b9e0-25ff6e2e63cb/519f75418515bd7963d6?experience=power-bi)**

### 📥 Tải về và Tương tác (Dành cho Developer)
Bạn có thể tự mở file Dashboard trên máy để xem các DAX measure và model:
👉 Tải file `youtube_analytics.pbix` trong thư mục dự án (Yêu cầu Power BI Desktop).

---

## 🛠️ Hướng dẫn tích hợp Python Script vào Power BI

> **Phương án nhanh**: Dùng Python Script làm Data Source — paste code → Power BI tự tạo table.

### Yêu cầu
- Power BI Desktop (miễn phí)
- Python 3.11 với `pandas` và `sqlite3` đã cài

### Các bước kết nối

**1.** Mở Power BI Desktop → **Home** → **Get Data** → tìm **Python script** → **Connect**

**2.** Paste đoạn code sau vào cửa sổ script:

```python
import sqlite3
import pandas as pd

DB_PATH = r"C:\Users\Admin\.gemini\antigravity\scratch\DA\data\music_analytics.db"
conn = sqlite3.connect(DB_PATH)

# ── Bảng Videos + Channel name ──────────────────────────────────────────────
videos = pd.read_sql("""
    SELECT
        v.video_id,
        v.title,
        c.title          AS channel_name,
        v.published_at,
        v.view_count,
        v.like_count,
        v.comment_count,
        v.duration_seconds,
        ROUND(CAST(v.like_count  AS FLOAT) / NULLIF(v.view_count, 0) * 100, 2) AS like_rate_pct,
        ROUND(CAST(v.comment_count AS FLOAT) / NULLIF(v.view_count, 0) * 100, 2) AS comment_rate_pct,
        v.language,
        v.crawled_at
    FROM videos v
    LEFT JOIN channels c ON v.channel_id = c.channel_id
""", conn)

# ── Bảng Channels ────────────────────────────────────────────────────────────
channels = pd.read_sql("""
    SELECT channel_id, title AS channel_name,
           subscriber_count, total_view_count,
           video_count, country, crawled_at
    FROM channels
""", conn)

# ── Bảng Comments + Sentiment ────────────────────────────────────────────────
comments = pd.read_sql("""
    SELECT cm.comment_id, cm.video_id, cm.text,
           cm.like_count, cm.author_name, cm.published_at,
           s.label  AS sentiment,
           s.score  AS sentiment_score
    FROM comments cm
    LEFT JOIN sentiment_results s ON cm.comment_id = s.comment_id
""", conn)

# ── Bảng Video Snapshots (time-series) ───────────────────────────────────────
snapshots = pd.read_sql("""
    SELECT vs.video_id, v.title, vs.snapshot_at,
           vs.view_count, vs.like_count, vs.comment_count
    FROM video_snapshots vs
    JOIN videos v ON vs.video_id = v.video_id
""", conn)

conn.close()
```

**3.** Nhấn **OK** → Navigator hiện ra 4 tables → tick chọn → **Load**

**4.** Power BI tự tạo 4 tables: `videos`, `channels`, `comments`, `snapshots`

### Thiết lập Relationships (Data Model)

Sau khi load xong, vào tab **Model view** và kéo nối:

```
videos.video_id     ──→ comments.video_id  (1:Many)
videos.channel_id   ──→ channels.channel_id (Many:1)  ← cần load channel_id vào videos
videos.video_id     ──→ snapshots.video_id  (1:Many)
```

### Suggested DAX Measures

```dax
// Tổng lượt xem
Total Views = SUM(videos[view_count])

// Like Rate trung bình
Avg Like Rate % = AVERAGE(videos[like_rate_pct])

// Top Videos by Views
Top 10 Videos = TOPN(10, videos, videos[view_count], DESC)

// Sentiment Positive Rate
Positive Rate % =
    DIVIDE(
        COUNTROWS(FILTER(comments, comments[sentiment] = "positive")),
        COUNTROWS(comments)
    ) * 100
```

### Dashboard Pages gợi ý trong Power BI

| Page | Visuals |
|------|---------|
| **Overview** | Card KPIs (total videos, views, channels) · Bar chart top channels |
| **Trending** | Line chart views over time · Scatter (views vs likes) |
| **Artists** | Stacked bar subscriber growth · Treemap total views by channel |
| **Sentiment** | Donut chart positive/negative/neutral · Word cloud comments |
| **Time-Series** | Line chart snapshot views per video |



## 📈 Dashboard Pages

| Page | Câu hỏi cần trả lời |
|------|---------------------|
| **01 Overview** | "Hệ thống khỏe không? Có bao nhiêu data?" |
| **02 Trending** | "Bài nào đang viral? Trend thay đổi thế nào?" |
| **03 Artists** | "Nghệ sĩ nào phát triển nhanh nhất?" |
| **04 Comments** | "Fan đang nói gì? Sentiment ra sao?" |
| **05 Reports** | "Cần export data gì? Cho ai?" |

---

## 🤝 Contributing

1. Branch: `feature/<name>` hoặc `fix/<name>`
2. Commit theo [Conventional Commits](https://conventionalcommits.org): `feat(crawler): ...`
3. Chạy `make verify` trước khi push
4. Coverage phải ≥ 80%

---

## 📄 License

MIT License — xem [LICENSE](LICENSE) để biết thêm chi tiết.
