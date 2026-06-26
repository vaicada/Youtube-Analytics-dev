"""
analytics_report.py — Tạo các bảng thống kê từ music_analytics.db

Chạy:
    python scripts/analytics_report.py
    python scripts/analytics_report.py --export   # xuất CSV vào data/processed/
"""

from __future__ import annotations

import argparse
import io
import sqlite3
import sys
from pathlib import Path

import pandas as pd

# Fix Unicode output trên Windows terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

DB_PATH = Path("data/music_analytics.db")
EXPORT_DIR = Path("data/processed")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hr(title: str = "") -> None:
    print(f"\n{'='*70}")
    if title:
        print(f"  {title}")
        print(f"{'='*70}")


def show(df: pd.DataFrame, title: str, export: bool = False, filename: str = "") -> None:
    hr(title)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)
    pd.set_option("display.max_colwidth", 60)
    pd.set_option("display.float_format", "{:,.2f}".format)
    print(df.to_string(index=False))
    if export and filename:
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        out = EXPORT_DIR / f"{filename}.csv"
        df.to_csv(out, index=False, encoding="utf-8-sig")
        print(f"\n  Saved: {out}")


def table_overview(conn: sqlite3.Connection) -> pd.DataFrame:
    rows = []
    for tbl in ["videos", "channels", "comments", "video_snapshots", "crawl_jobs"]:
        n = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        rows.append({"Bang": tbl, "So dong": f"{n:,}"})
    return pd.DataFrame(rows)


def table_engagement_summary(conn: sqlite3.Connection) -> pd.DataFrame:
    r = conn.execute("""
        SELECT COUNT(*) tv, SUM(view_count) sv, SUM(like_count) sl,
               SUM(comment_count) sc,
               CAST(AVG(view_count) AS INTEGER) av, CAST(AVG(like_count) AS INTEGER) al,
               ROUND(AVG(CAST(like_count AS FLOAT)/NULLIF(view_count,0)*100),3) lr,
               ROUND(AVG(CAST(comment_count AS FLOAT)/NULLIF(view_count,0)*100),4) cr,
               MAX(view_count) mx, MIN(view_count) mn
        FROM videos""").fetchone()
    labels = ["Tong so videos","Tong luot xem","Tong likes","Tong comments",
              "TB views/video","TB likes/video","TB Like Rate %","TB Comment Rate %",
              "Video nhieu view nhat","Video it view nhat"]
    values = [f"{r[0]:,}", f"{r[1]:,}", f"{r[2]:,}", f"{r[3]:,}",
              f"{r[4]:,}", f"{r[5]:,}", f"{r[6]:.3f}%", f"{r[7]:.4f}%",
              f"{r[8]:,}", f"{r[9]:,}"]
    return pd.DataFrame({"Chi so": labels, "Gia tri": values})


def table_top_videos(conn: sqlite3.Connection, n: int = 20) -> pd.DataFrame:
    return pd.read_sql(f"""
        SELECT ROW_NUMBER() OVER (ORDER BY v.view_count DESC) AS rank,
               SUBSTR(v.title,1,55) AS ten_video,
               SUBSTR(COALESCE(c.title,'N/A'),1,25) AS kenh,
               v.view_count AS luot_xem, v.like_count AS likes,
               v.comment_count AS comments,
               ROUND(CAST(v.like_count AS FLOAT)/NULLIF(v.view_count,0)*100,2) AS like_pct,
               SUBSTR(v.published_at,1,10) AS ngay_dang
        FROM videos v LEFT JOIN channels c ON v.channel_id=c.channel_id
        ORDER BY v.view_count DESC LIMIT {n}""", conn)


def table_top_channels(conn: sqlite3.Connection, n: int = 15) -> pd.DataFrame:
    return pd.read_sql(f"""
        SELECT ROW_NUMBER() OVER (ORDER BY c.subscriber_count DESC) AS rank,
               SUBSTR(c.title,1,35) AS kenh,
               c.subscriber_count AS subscribers, c.total_view_count AS tong_views,
               c.video_count AS so_video, COALESCE(c.country,'N/A') AS quoc_gia,
               COUNT(v.video_id) AS video_trong_db
        FROM channels c LEFT JOIN videos v ON v.channel_id=c.channel_id
        GROUP BY c.channel_id,c.title,c.subscriber_count,c.total_view_count,c.video_count,c.country
        ORDER BY c.subscriber_count DESC LIMIT {n}""", conn)


def table_sentiment_dist(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql("""
        SELECT COALESCE(sentiment_label,'chua phan tich') AS cam_xuc,
               COUNT(*) AS so_comments,
               ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER(),1) AS ti_le_pct,
               ROUND(AVG(sentiment_score),3) AS avg_score
        FROM comments GROUP BY sentiment_label ORDER BY COUNT(*) DESC""", conn)


def table_sentiment_by_video(conn: sqlite3.Connection, n: int = 15) -> pd.DataFrame:
    return pd.read_sql(f"""
        SELECT SUBSTR(v.title,1,50) AS ten_video,
               COUNT(c.comment_id) AS tong_cmts,
               SUM(CASE WHEN c.sentiment_label='positive' THEN 1 ELSE 0 END) AS tich_cuc,
               SUM(CASE WHEN c.sentiment_label='negative' THEN 1 ELSE 0 END) AS tieu_cuc,
               SUM(CASE WHEN c.sentiment_label='neutral'  THEN 1 ELSE 0 END) AS trung_lap,
               ROUND(SUM(CASE WHEN c.sentiment_label='positive' THEN 1 ELSE 0 END)
                     *100.0/NULLIF(COUNT(c.comment_id),0),1) AS pct_tich_cuc,
               ROUND(AVG(c.sentiment_score),3) AS avg_score
        FROM videos v JOIN comments c ON v.video_id=c.video_id
        WHERE c.sentiment_label IS NOT NULL
        GROUP BY v.video_id,v.title HAVING COUNT(c.comment_id)>=5
        ORDER BY COUNT(c.comment_id) DESC LIMIT {n}""", conn)


def table_top_virality(conn: sqlite3.Connection, n: int = 20) -> pd.DataFrame:
    return pd.read_sql(f"""
        SELECT ROW_NUMBER() OVER (ORDER BY vs.virality_score DESC) AS rank,
               SUBSTR(v.title,1,50) AS ten_video,
               SUBSTR(COALESCE(c.title,'N/A'),1,22) AS kenh,
               ROUND(vs.virality_score,2) AS virality,
               v.view_count AS views,
               ROUND(CAST(v.like_count AS FLOAT)/NULLIF(v.view_count,0)*100,2) AS like_pct,
               SUBSTR(vs.snapshot_at,1,10) AS snapshot_ngay
        FROM video_snapshots vs JOIN videos v ON vs.video_id=v.video_id
        LEFT JOIN channels c ON v.channel_id=c.channel_id
        WHERE vs.virality_score IS NOT NULL AND vs.virality_score>0
        ORDER BY vs.virality_score DESC LIMIT {n}""", conn)


def table_language_dist(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql("""
        SELECT COALESCE(language,'unknown') AS ngon_ngu,
               COUNT(*) AS so_videos,
               ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER(),1) AS ti_le_pct,
               SUM(view_count) AS tong_views,
               CAST(AVG(view_count) AS INTEGER) AS tb_views
        FROM videos GROUP BY language ORDER BY COUNT(*) DESC""", conn)


def table_top_comments(conn: sqlite3.Connection, n: int = 15) -> pd.DataFrame:
    return pd.read_sql(f"""
        SELECT SUBSTR(c.text,1,65) AS comment, c.author AS tac_gia,
               c.like_count AS likes, COALESCE(c.sentiment_label,'—') AS cam_xuc,
               ROUND(c.sentiment_score,2) AS score,
               SUBSTR(v.title,1,40) AS video
        FROM comments c JOIN videos v ON c.video_id=v.video_id
        WHERE c.like_count>0 ORDER BY c.like_count DESC LIMIT {n}""", conn)


def table_monthly_trend(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql("""
        SELECT SUBSTR(published_at,1,7) AS thang,
               COUNT(*) AS videos_moi, SUM(view_count) AS tong_views,
               CAST(AVG(view_count) AS INTEGER) AS tb_views
        FROM videos WHERE published_at IS NOT NULL
        GROUP BY SUBSTR(published_at,1,7)
        ORDER BY SUBSTR(published_at,1,7) DESC LIMIT 24""", conn)


def main() -> None:
    parser = argparse.ArgumentParser(description="YouTube Music Analytics Report")
    parser.add_argument("--export", action="store_true", help="Export CSV to data/processed/")
    args = parser.parse_args()
    export = args.export
    conn = get_conn()

    print("\n" + "YOUTUBE MUSIC ANALYTICS — BANG THONG KE".center(70))
    print(f"   Database: {DB_PATH.resolve()}\n")

    show(table_overview(conn),           "1. TONG QUAN DATABASE",                 export, "00_overview")
    show(table_engagement_summary(conn), "2. ENGAGEMENT METRICS TONG HOP",        export, "01_engagement_summary")
    show(table_top_videos(conn),         "3. TOP 20 VIDEOS NHIEU LUOT XEM NHAT",  export, "02_top_videos_by_views")
    show(table_top_channels(conn),       "4. TOP 15 KENH THEO SUBSCRIBERS",       export, "03_top_channels")
    show(table_sentiment_dist(conn),     "5. PHAN PHOI SENTIMENT COMMENTS",       export, "04_sentiment_distribution")
    show(table_sentiment_by_video(conn), "6. SENTIMENT THEO TUNG VIDEO (top 15)", export, "05_sentiment_by_video")
    show(table_top_virality(conn),       "7. TOP 20 VIDEOS VIRALITY SCORE",       export, "06_top_virality")
    show(table_language_dist(conn),      "8. PHAN PHOI NGON NGU VIDEOS",          export, "07_language_distribution")
    show(table_top_comments(conn),       "9. TOP 15 COMMENTS DUOC LIKE NHIEU",    export, "08_top_comments")
    show(table_monthly_trend(conn),      "10. TREND THEO THANG",                  export, "09_monthly_trend")

    conn.close()
    print("\n" + "HOAN THANH!".center(70) + "\n")


if __name__ == "__main__":
    main()
