"""YouTube Music Analytics — Entry Point.

Usage:
    python main.py --mode crawl [--query "V-pop 2024"] [--max 50]
    python main.py --mode snapshot
    python main.py --mode dashboard   (launches Streamlit)
"""

from __future__ import annotations

import argparse
import logging
import logging.config
import os
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv


def setup_logging() -> None:
    """Load logging configuration from config/logging.yaml."""
    log_config_path = Path("config/logging.yaml")
    Path("logs").mkdir(exist_ok=True)
    if log_config_path.exists():
        with open(log_config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        logging.config.dictConfig(config)
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )


def load_config() -> dict:
    """Load application config from config/config.yaml."""
    config_path = Path("config/config.yaml")
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_environment() -> None:
    """Validate that required environment variables are present at startup."""
    required_vars = ["YOUTUBE_API_KEY"]
    missing = [var for var in required_vars if not os.environ.get(var)]
    if missing:
        print(f"[ERROR] Missing required environment variables: {', '.join(missing)}")
        print("[HINT]  Copy .env.example to .env and fill in your API key.")
        sys.exit(1)


def main() -> None:
    """Application entry point."""
    # Load environment variables from .env
    load_dotenv()

    # Setup logging
    setup_logging()
    logger = logging.getLogger(__name__)

    # Parse CLI arguments
    parser = argparse.ArgumentParser(
        description="YouTube Music Analytics Platform",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --mode crawl
  python main.py --mode crawl --query "V-pop 2024" --max 100
  python main.py --mode snapshot
  python main.py --mode dashboard
        """,
    )
    parser.add_argument(
        "--mode",
        choices=["crawl", "snapshot", "dashboard"],
        required=True,
        help="Operation mode",
    )
    parser.add_argument(
        "--query",
        type=str,
        default=None,
        help="Search query (overrides config.yaml keywords)",
    )
    parser.add_argument(
        "--max",
        type=int,
        default=50,
        help="Maximum results per query (default: 50)",
    )
    args = parser.parse_args()

    # Validate environment (except for dashboard mode)
    if args.mode != "dashboard":
        validate_environment()

    # Load app config
    try:
        config = load_config()
    except FileNotFoundError as e:
        logger.error("Config error: %s", e)
        sys.exit(1)

    logger.info("Starting YouTube Music Analytics — mode: %s", args.mode)

    if args.mode == "crawl":
        _run_crawl(config=config, query=args.query, max_results=args.max)
    elif args.mode == "snapshot":
        _run_snapshot(config=config)
    elif args.mode == "dashboard":
        _run_dashboard()


def _run_crawl(config: dict, query: str | None, max_results: int) -> None:
    """Run the full crawl pipeline: search → videos → channels → comments."""
    import os

    from src.crawler.channel_crawler import ChannelCrawler
    from src.crawler.comment_crawler import CommentCrawler
    from src.crawler.filters import FilterConfig, VideoFilter
    from src.crawler.video_crawler import VideoCrawler
    from src.crawler.youtube_client import APIConfig, YouTubeClient
    from src.database.db_manager import DatabaseManager
    from src.database.repository import (
        ChannelRepository,
        CommentRepository,
        CrawlJobRepository,
        VideoRepository,
        VideoSnapshotRepository,
    )

    logger = logging.getLogger(__name__)

    # ── Setup ──────────────────────────────────────────────────────────────────
    api_key = os.environ["YOUTUBE_API_KEY"]
    db_url = os.environ.get(
        "DATABASE_URL",
        config.get("database", {}).get("url", "sqlite:///data/music_analytics.db"),
    )

    crawl_cfg = config.get("crawl", {})
    keywords = [query] if query else crawl_cfg.get("keywords", ["V-pop 2024"])
    max_comments = crawl_cfg.get("max_comments_per_video", 100)
    allowed_langs = set(crawl_cfg.get("allowed_languages", []))

    logger.info(
        "Keywords: %s | max_results=%d | max_comments=%d",
        keywords,
        max_results,
        max_comments,
    )

    # ── DB & Repositories ──────────────────────────────────────────────────────
    db = DatabaseManager(url=db_url)
    db.create_tables()

    video_repo = VideoRepository(db.session_factory)
    channel_repo = ChannelRepository(db.session_factory)
    comment_repo = CommentRepository(db.session_factory)
    job_repo = CrawlJobRepository(db.session_factory)
    snapshot_repo = VideoSnapshotRepository(db.session_factory)

    # ── YouTube Client ─────────────────────────────────────────────────────────
    api_cfg = APIConfig(
        api_key=api_key,
        rate_limit_seconds=crawl_cfg.get("rate_limit_seconds", 1.0),
        max_retries=crawl_cfg.get("max_retries", 3),
        batch_size=crawl_cfg.get("batch_size", 50),
        daily_quota_limit=config.get("quota", {}).get("daily_limit", 10_000),
    )
    client = YouTubeClient(api_cfg)

    # ── Filter ─────────────────────────────────────────────────────────────────
    filter_cfg = FilterConfig(
        required_categories=frozenset({crawl_cfg.get("category_id", 10)}),
        allowed_languages=frozenset(allowed_langs),
    )
    video_filter = VideoFilter(filter_cfg)  # noqa: F841  # available for future pre-filtering

    # ── Crawlers ───────────────────────────────────────────────────────────────
    video_crawler = VideoCrawler(
        client=client, video_repo=video_repo, job_repo=job_repo
    )
    channel_crawler = ChannelCrawler(
        client=client, channel_repo=channel_repo, job_repo=job_repo
    )
    comment_crawler = CommentCrawler(
        client=client, comment_repo=comment_repo, job_repo=job_repo
    )

    total_new_videos = 0
    all_channel_ids: set[str] = set()
    all_video_ids: list[str] = []

    # ── Step 1: Crawl Videos per keyword ──────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  STEP 1 — Video Crawl ({len(keywords)} queries)")
    print(f"{'='*60}")
    for kw in keywords:
        print(f"\n  🔍 Query: {kw!r}")
        result = video_crawler.crawl(query=kw, max_results=max_results)
        print(
            f"     Found: {result.found} | New: {result.new} "
            f"| Skipped: {result.skipped} | Units: {result.api_units_used}"
        )
        total_new_videos += result.new

        # Collect channel_ids from newly crawled videos for enrichment
        for vid_id in video_repo.get_existing_video_ids():
            video = video_repo.get_video_by_id(vid_id)
            if video and video.channel_id:
                all_channel_ids.add(video.channel_id)
                all_video_ids.append(vid_id)

    print(f"\n  ✅ Total new videos: {total_new_videos}")
    print(f"  📊 Quota used so far: {client.units_used} / {api_cfg.daily_quota_limit}")

    # ── Step 2: Crawl Channels ─────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  STEP 2 — Channel Enrichment ({len(all_channel_ids)} channels)")
    print(f"{'='*60}")
    if all_channel_ids:
        ch_result = channel_crawler.crawl(channel_ids=list(all_channel_ids))
        print(
            f"  Found: {ch_result.found} | New: {ch_result.new} "
            f"| Units: {ch_result.api_units_used}"
        )
    else:
        print("  No channels to crawl.")

    # ── Step 3: Crawl Comments for new videos ─────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  STEP 3 — Comment Crawl (top {max_comments} per video)")
    print(f"{'='*60}")
    video_ids_for_comments = list(video_repo.get_existing_video_ids())[
        :50
    ]  # cap at 50 to save quota
    if video_ids_for_comments:
        cm_result = comment_crawler.crawl(
            video_ids=video_ids_for_comments,
            max_comments_per_video=max_comments,
        )
        print(
            f"  Videos processed: {cm_result.videos_processed} "
            f"| New comments: {cm_result.new} | Units: {cm_result.api_units_used}"
        )
    else:
        print("  No videos in DB yet for comment crawl.")

    # ── Step 4: Snapshot current metrics ──────────────────────────────────────
    print(f"\n{'='*60}")
    print("  STEP 4 — Metric Snapshot")
    print(f"{'='*60}")
    snap_data = []
    for vid_id in video_repo.get_existing_video_ids():
        v = video_repo.get_video_by_id(vid_id)
        if v:
            snap_data.append(
                {
                    "video_id": v.video_id,
                    "view_count": v.view_count,
                    "like_count": v.like_count,
                    "comment_count": v.comment_count,
                }
            )
    snap_count = snapshot_repo.save_snapshots_bulk(snap_data)
    print(f"  Snapshots saved: {snap_count}")

    # ── Summary ────────────────────────────────────────────────────────────────
    quota_used = client.units_used
    print(f"\n{'='*60}")
    print("  📈 CRAWL COMPLETE")
    print(f"{'='*60}")
    print(f"  Videos in DB   : {video_repo.count()}")
    print(f"  Channels in DB : {channel_repo.count()}")
    print(f"  Snapshots saved: {snap_count}")
    print(f"  API units used : {quota_used} / {api_cfg.daily_quota_limit}")
    print(f"  Units remaining: {api_cfg.daily_quota_limit - quota_used}")
    print()


def _run_snapshot(config: dict) -> None:
    """Take a snapshot of all current video metrics."""
    import os

    from src.database.db_manager import DatabaseManager
    from src.database.repository import VideoRepository, VideoSnapshotRepository

    logger = logging.getLogger(__name__)
    db_url = os.environ.get(
        "DATABASE_URL",
        config.get("database", {}).get("url", "sqlite:///data/music_analytics.db"),
    )

    db = DatabaseManager(url=db_url)
    db.create_tables()
    video_repo = VideoRepository(db.session_factory)
    snapshot_repo = VideoSnapshotRepository(db.session_factory)

    snap_data = []
    for vid_id in video_repo.get_existing_video_ids():
        v = video_repo.get_video_by_id(vid_id)
        if v:
            snap_data.append(
                {
                    "video_id": v.video_id,
                    "view_count": v.view_count,
                    "like_count": v.like_count,
                    "comment_count": v.comment_count,
                }
            )

    count = snapshot_repo.save_snapshots_bulk(snap_data)
    logger.info("Snapshot complete: %d records saved", count)
    print(f"✅ Snapshot saved: {count} records for {video_repo.count()} videos")


def _run_dashboard() -> None:
    """Launch the Streamlit dashboard."""
    import subprocess  # noqa: S603

    subprocess.run(  # noqa: S603, S607
        ["streamlit", "run", "dashboard/app.py"],
        check=True,
    )


if __name__ == "__main__":
    main()
