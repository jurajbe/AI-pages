"""
SQLite database layer for Plex Comments plugin.
Handles comments, threaded replies, and per-user likes.
"""

import sqlite3
from datetime import datetime
from contextlib import contextmanager

DB_PATH = "plex_comments.db"


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create tables and indexes if they don't exist."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS comments (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id    TEXT    NOT NULL,
                video_title TEXT    NOT NULL,
                parent_id   INTEGER DEFAULT NULL,
                username    TEXT    NOT NULL,
                content     TEXT    NOT NULL,
                created_at  TEXT    NOT NULL,
                likes       INTEGER DEFAULT 0,
                FOREIGN KEY (parent_id) REFERENCES comments(id)
            );

            CREATE TABLE IF NOT EXISTS comment_likes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                comment_id INTEGER NOT NULL,
                username   TEXT    NOT NULL,
                UNIQUE(comment_id, username),
                FOREIGN KEY (comment_id) REFERENCES comments(id)
            );

            CREATE INDEX IF NOT EXISTS idx_comments_video
                ON comments(video_id);
            CREATE INDEX IF NOT EXISTS idx_comments_parent
                ON comments(parent_id);
        """)


# ---------------------------------------------------------------------------
# Comments
# ---------------------------------------------------------------------------

def add_comment(video_id: str, video_title: str, username: str,
                content: str, parent_id: int | None = None) -> int:
    """Insert a new comment or reply. Returns the new row id."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO comments
               (video_id, video_title, parent_id, username, content, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (video_id, video_title, parent_id, username, content, now),
        )
        return cur.lastrowid


def get_comments(video_id: str) -> list[dict]:
    """Return all comments for a video, oldest first."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM comments WHERE video_id = ? ORDER BY created_at ASC",
            (video_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_comment(comment_id: int, username: str) -> None:
    """
    Delete a comment (only if owned by username).
    Cascades to all replies and their likes.
    """
    with get_db() as conn:
        # Verify ownership
        row = conn.execute(
            "SELECT id FROM comments WHERE id = ? AND username = ?",
            (comment_id, username),
        ).fetchone()
        if not row:
            return

        # Collect all reply ids
        reply_ids = [
            r["id"]
            for r in conn.execute(
                "SELECT id FROM comments WHERE parent_id = ?", (comment_id,)
            ).fetchall()
        ]

        # Delete likes for replies
        for rid in reply_ids:
            conn.execute("DELETE FROM comment_likes WHERE comment_id = ?", (rid,))

        # Delete replies
        conn.execute("DELETE FROM comments WHERE parent_id = ?", (comment_id,))

        # Delete likes for the comment itself
        conn.execute("DELETE FROM comment_likes WHERE comment_id = ?", (comment_id,))

        # Delete the comment
        conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))


def get_comment_count(video_id: str) -> int:
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM comments WHERE video_id = ?", (video_id,)
        ).fetchone()
        return row["cnt"]


# ---------------------------------------------------------------------------
# Likes
# ---------------------------------------------------------------------------

def toggle_like(comment_id: int, username: str) -> bool:
    """
    Toggle like on a comment for a user.
    Returns True if liked, False if unliked.
    """
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM comment_likes WHERE comment_id = ? AND username = ?",
            (comment_id, username),
        ).fetchone()

        if existing:
            conn.execute(
                "DELETE FROM comment_likes WHERE comment_id = ? AND username = ?",
                (comment_id, username),
            )
            conn.execute(
                "UPDATE comments SET likes = MAX(0, likes - 1) WHERE id = ?",
                (comment_id,),
            )
            return False
        else:
            conn.execute(
                "INSERT INTO comment_likes (comment_id, username) VALUES (?, ?)",
                (comment_id, username),
            )
            conn.execute(
                "UPDATE comments SET likes = likes + 1 WHERE id = ?",
                (comment_id,),
            )
            return True


def get_liked_comment_ids(username: str) -> set[int]:
    """Return the set of comment ids liked by this user."""
    if not username:
        return set()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT comment_id FROM comment_likes WHERE username = ?",
            (username,),
        ).fetchall()
        return {r["comment_id"] for r in rows}
