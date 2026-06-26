"""
run_analysis.py — Chạy Sentiment Analysis + Virality Score cho toàn bộ DB

Chạy:
    python scripts/run_analysis.py
    python scripts/run_analysis.py --batch-size 200   # comment batch size
    python scripts/run_analysis.py --dry-run          # chi preview, khong save
"""

from __future__ import annotations

import argparse
import io
import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

# Fix UTF-8 output tren Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
else:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# Them src vao path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.analysis.sentiment_analyzer import SentimentAnalyzer, SentimentLabel
from src.analysis.virality import compute_virality_score

DB_PATH = Path("data/music_analytics.db")
_NORM = 8.5


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hr(title: str) -> None:
    print(f"\n{'='*66}\n  {title}\n{'='*66}")


# ─── PHASE 1: Sentiment Analysis tren Comments ───────────────────────────────

def run_sentiment(conn: sqlite3.Connection, batch_size: int, dry_run: bool) -> dict:
    hr("PHASE 1: SENTIMENT ANALYSIS (Comments)")

    # Lay cac comment chua phan tich
    rows = conn.execute("""
        SELECT comment_id, text FROM comments
        WHERE sentiment_label IS NULL AND text IS NOT NULL AND TRIM(text) != ''
        ORDER BY comment_id
    """).fetchall()

    total = len(rows)
    print(f"  Comments chua phan tich: {total:,}")

    if total == 0:
        print("  [SKIP] Tat ca comments da duoc phan tich roi.")
        return {"total": 0, "done": 0}

    analyzer = SentimentAnalyzer()
    done = 0
    errors = 0

    for i in range(0, total, batch_size):
        batch = rows[i : i + batch_size]
        updates = []

        for row in batch:
            try:
                result = analyzer.analyze(row["text"])
                updates.append((
                    result.label.value,
                    result.score,
                    row["comment_id"],
                ))
            except Exception as exc:
                errors += 1
                print(f"    [WARN] comment_id={row['comment_id']!r}: {exc}")
                updates.append(("neutral", 0.5, row["comment_id"]))

        if not dry_run:
            conn.executemany(
                "UPDATE comments SET sentiment_label=?, sentiment_score=? WHERE comment_id=?",
                updates,
            )
            conn.commit()

        done += len(batch)
        pct = done / total * 100
        bar = "#" * int(pct / 5)
        print(f"  [{bar:<20}] {done:>6,}/{total:,} ({pct:.1f}%) | errors: {errors}", end="\r")

    print(f"\n  Done: {done:,} comments | Errors: {errors}")

    # Phan phoi ket qua
    if not dry_run:
        dist = conn.execute("""
            SELECT COALESCE(sentiment_label,'null') AS lbl, COUNT(*) n
            FROM comments GROUP BY sentiment_label ORDER BY n DESC
        """).fetchall()
        print("\n  Phan phoi sentiment sau khi phan tich:")
        for r in dist:
            pct = r["n"] / total * 100
            print(f"    {r['lbl']:<15}: {r['n']:>6,}  ({pct:.1f}%)")

    return {"total": total, "done": done, "errors": errors}


# ─── PHASE 2: Virality Score cho Video Snapshots ─────────────────────────────

def run_virality_snapshots(conn: sqlite3.Connection, dry_run: bool) -> dict:
    hr("PHASE 2: VIRALITY SCORE (Video Snapshots)")

    rows = conn.execute("""
        SELECT vs.snapshot_id, vs.video_id,
               vs.view_count, vs.like_count, vs.comment_count,
               v.published_at
        FROM video_snapshots vs
        JOIN videos v ON vs.video_id = v.video_id
        WHERE vs.virality_score IS NULL
    """).fetchall()

    total = len(rows)
    print(f"  Snapshots chua co virality_score: {total:,}")

    if total == 0:
        print("  [SKIP] Tat ca snapshots da co virality_score.")
        return {"total": 0, "done": 0}

    now = datetime.now(tz=timezone.utc)
    updates = []

    for row in rows:
        try:
            pub = row["published_at"]
            if pub:
                pub_dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                days_old = max(0, (now - pub_dt).days)
            else:
                days_old = 365  # fallback

            score = compute_virality_score(
                view_count=row["view_count"] or 0,
                like_count=row["like_count"] or 0,
                comment_count=row["comment_count"] or 0,
                days_old=days_old,
            )
            updates.append((round(score, 4), row["snapshot_id"]))

        except Exception as exc:
            print(f"    [WARN] snapshot_id={row['snapshot_id']}: {exc}")
            updates.append((0.0, row["snapshot_id"]))

    if not dry_run:
        conn.executemany(
            "UPDATE video_snapshots SET virality_score=? WHERE snapshot_id=?",
            updates,
        )
        conn.commit()

    print(f"  Done: {len(updates):,} snapshots updated")

    # Top 10 sau khi cap nhat
    if not dry_run:
        top = conn.execute("""
            SELECT v.title, ROUND(vs.virality_score, 2) AS score,
                   v.view_count, SUBSTR(vs.snapshot_at, 1, 10) AS snap_date
            FROM video_snapshots vs JOIN videos v ON vs.video_id=v.video_id
            WHERE vs.virality_score IS NOT NULL
            ORDER BY vs.virality_score DESC LIMIT 10
        """).fetchall()
        print("\n  Top 10 Virality Score:")
        for i, r in enumerate(top, 1):
            title = (r["title"] or "")[:50]
            print(f"    {i:>2}. [{r['score']:>6.2f}] {title}")

    return {"total": total, "done": len(updates)}


# ─── PHASE 3: Compute Virality cho Videos hien tai (snapshot moi) ───────────

def run_virality_current(conn: sqlite3.Connection, dry_run: bool) -> dict:
    hr("PHASE 3: TAO SNAPSHOT VIRALITY CHO VIDEOS HIEN TAI")

    # Kiem tra videos nao chua co snapshot nao
    rows = conn.execute("""
        SELECT v.video_id, v.view_count, v.like_count, v.comment_count,
               v.published_at,
               (SELECT COUNT(*) FROM video_snapshots vs WHERE vs.video_id=v.video_id) AS snap_count
        FROM videos v
        WHERE v.view_count > 0
        ORDER BY v.view_count DESC
    """).fetchall()

    now = datetime.now(tz=timezone.utc)
    no_snap = [r for r in rows if r["snap_count"] == 0]
    print(f"  Tong videos: {len(rows):,}")
    print(f"  Videos chua co snapshot nao: {len(no_snap):,}")

    if not no_snap:
        print("  [SKIP] Tat ca videos da co snapshot.")
        return {"total": 0, "done": 0}

    inserts = []
    for row in no_snap:
        try:
            pub = row["published_at"]
            if pub:
                pub_dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                days_old = max(0, (now - pub_dt).days)
            else:
                days_old = 365

            score = compute_virality_score(
                view_count=row["view_count"] or 0,
                like_count=row["like_count"] or 0,
                comment_count=row["comment_count"] or 0,
                days_old=days_old,
            )
            inserts.append((
                row["video_id"],
                now.isoformat(),
                row["view_count"] or 0,
                row["like_count"] or 0,
                row["comment_count"] or 0,
                round(score, 4),
            ))
        except Exception as exc:
            print(f"    [WARN] {row['video_id']}: {exc}")

    if not dry_run:
        conn.executemany("""
            INSERT INTO video_snapshots
                (video_id, snapshot_at, view_count, like_count, comment_count, virality_score)
            VALUES (?, ?, ?, ?, ?, ?)
        """, inserts)
        conn.commit()
        print(f"  Inserted {len(inserts):,} new snapshots.")
    else:
        print(f"  [DRY RUN] Would insert {len(inserts):,} new snapshots.")

    return {"total": len(no_snap), "done": len(inserts)}


# ─── Main ────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Run Sentiment + Virality Analysis")
    parser.add_argument("--batch-size", type=int, default=100,
                        help="Comment batch size (default: 100)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview only, do not write to DB")
    args = parser.parse_args()

    print("\n" + "ANALYSIS PIPELINE".center(66))
    print(f"  Database: {DB_PATH.resolve()}")
    if args.dry_run:
        print("  [DRY RUN MODE — khong ghi vao DB]")

    conn = get_conn()

    r1 = run_sentiment(conn, args.batch_size, args.dry_run)
    r2 = run_virality_snapshots(conn, args.dry_run)
    r3 = run_virality_current(conn, args.dry_run)

    hr("TONG KET")
    print(f"  Sentiment:          {r1.get('done',0):>6,} / {r1.get('total',0):,} comments")
    print(f"  Virality (update):  {r2.get('done',0):>6,} / {r2.get('total',0):,} snapshots")
    print(f"  Virality (insert):  {r3.get('done',0):>6,} / {r3.get('total',0):,} videos")
    print("\n  HOAN THANH!\n")

    conn.close()


if __name__ == "__main__":
    main()
