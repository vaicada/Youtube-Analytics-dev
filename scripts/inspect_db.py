"""Quick DB inspector — prints overview of the music_analytics.db."""

import sqlite3

con = sqlite3.connect("data/music_analytics.db")
con.row_factory = sqlite3.Row


def hr(title=""):
    print(f"\n{'='*62}")
    if title:
        print(f"  {title}")
        print(f"{'='*62}")


# ── Overview ───────────────────────────────────────────────────────────────────
hr("DATABASE OVERVIEW")
for table in ["videos", "channels", "comments", "video_snapshots", "crawl_jobs"]:
    n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
    print(f"  {table:<22}: {n:>7,} rows")

# ── Top 10 videos by views ────────────────────────────────────────────────────
hr("TOP 10 VIDEOS BY VIEW COUNT")
rows = con.execute("""
    SELECT title, channel_title, view_count, like_count, comment_count
    FROM videos ORDER BY view_count DESC LIMIT 10
""").fetchall()
for i, r in enumerate(rows, 1):
    title = r["title"][:45] + ".." if len(r["title"]) > 47 else r["title"]
    ch = (r["channel_title"] or "")[:28]
    print(f"  {i:>2}. {title}")
    print(
        f"      {ch:<30}  Views: {r['view_count']:>12,}  Likes: {r['like_count']:>9,}"
    )

# ── Top 10 channels by subs ───────────────────────────────────────────────────
hr("TOP 10 CHANNELS BY SUBSCRIBER COUNT")
rows = con.execute("""
    SELECT title, subscriber_count, video_count
    FROM channels ORDER BY subscriber_count DESC LIMIT 10
""").fetchall()
for i, r in enumerate(rows, 1):
    title = r["title"][:42] + ".." if len(r["title"]) > 44 else r["title"]
    print(f"  {i:>2}. {title:<44}  Subs: {r['subscriber_count']:>12,}")

# ── Video stats ───────────────────────────────────────────────────────────────
hr("VIDEO METRICS SUMMARY")
s = con.execute("""
    SELECT AVG(view_count) avg_v, MAX(view_count) max_v,
           MIN(view_count) min_v, AVG(like_count) avg_l,
           AVG(comment_count) avg_c, SUM(view_count) total_v
    FROM videos
""").fetchone()
print(f"  Total views (all videos) : {int(s['total_v']):>15,}")
print(f"  Avg  views  per video    : {int(s['avg_v']):>15,}")
print(f"  Max  views  (1 video)    : {int(s['max_v']):>15,}")
print(f"  Min  views               : {int(s['min_v']):>15,}")
print(f"  Avg  likes  per video    : {int(s['avg_l']):>15,}")
print(f"  Avg  comments per video  : {int(s['avg_c']):>15,}")

# ── Language distribution ─────────────────────────────────────────────────────
hr("LANGUAGE DISTRIBUTION")
rows = con.execute("""
    SELECT COALESCE(language, 'unknown') lang, COUNT(*) n
    FROM videos GROUP BY lang ORDER BY n DESC LIMIT 8
""").fetchall()
total = sum(r["n"] for r in rows)
for r in rows:
    bar = "█" * min(int(r["n"] / max(total / 30, 1)), 30)
    pct = r["n"] / total * 100
    print(f"  {r['lang']:<10}: {r['n']:>5}  ({pct:4.1f}%)  {bar}")

# ── Most commented ────────────────────────────────────────────────────────────
hr("TOP 5 MOST COMMENTED VIDEOS")
rows = con.execute("""
    SELECT v.title, COUNT(c.comment_id) n_comments
    FROM videos v JOIN comments c ON v.video_id = c.video_id
    GROUP BY v.video_id ORDER BY n_comments DESC LIMIT 5
""").fetchall()
for i, r in enumerate(rows, 1):
    title = r["title"][:50] + ".." if len(r["title"]) > 52 else r["title"]
    print(f"  {i}. {title}")
    print(f"     └─ {r['n_comments']} comments crawled")

# ── Crawl job history ─────────────────────────────────────────────────────────
hr("CRAWL JOB HISTORY (last 10)")
rows = con.execute("""
    SELECT job_type, status, items_fetched, items_new, api_units_used, started_at
    FROM crawl_jobs ORDER BY started_at DESC LIMIT 10
""").fetchall()
for r in rows:
    ts = r["started_at"][:19]
    print(
        f"  [{ts}] {r['job_type']:<16} {r['status']:<10} "
        f"fetched={r['items_fetched']:>4}  new={r['items_new']:>4}  units={r['api_units_used']:>3}"
    )

print("\n")
con.close()
