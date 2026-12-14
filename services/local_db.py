import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

BOOL_COLUMNS_LINKS = {"is_active"}
BOOL_COLUMNS_LOGS = {
    "mobile",
    "proxy",
    "hosting",
    "is_mobile",
    "is_tablet",
    "is_bot",
    "cookie_enabled",
    "touch_support",
    "has_ad_blocker",
    "is_incognito",
    "battery_charging",
}

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tracking_links (
    id           TEXT PRIMARY KEY,
    slug         TEXT UNIQUE NOT NULL,
    case_id      TEXT NOT NULL,
    label        TEXT,
    created_by   TEXT DEFAULT 'investigator',
    created_at   TEXT NOT NULL,
    is_active    INTEGER DEFAULT 1,
    disguise     TEXT DEFAULT 'default',
    redirect_url TEXT DEFAULT 'https://www.google.com'
);

CREATE INDEX IF NOT EXISTS idx_tracking_links_slug
    ON tracking_links(slug);

CREATE TABLE IF NOT EXISTS tracking_logs (
    id                   TEXT PRIMARY KEY,
    link_id              TEXT NOT NULL REFERENCES tracking_links(id) ON DELETE CASCADE,
    slug                 TEXT,

    -- IP-based geolocation
    ip_address           TEXT,
    isp                  TEXT,
    org                  TEXT,
    country              TEXT,
    country_code         TEXT,
    region               TEXT,
    city                 TEXT,
    zip                  TEXT,
    ip_lat               REAL,
    ip_lng               REAL,
    timezone             TEXT,
    mobile               INTEGER,
    proxy                INTEGER,
    hosting              INTEGER,

    -- Exact GPS from Geolocation API
    gps_lat              REAL,
    gps_lng              REAL,
    gps_accuracy         REAL,
    gps_altitude         REAL,
    gps_heading          REAL,
    gps_speed            REAL,

    -- Device identification
    user_agent           TEXT,
    browser              TEXT,
    browser_version      TEXT,
    os                   TEXT,
    os_version           TEXT,
    device_type          TEXT,
    device_brand         TEXT,
    device_model         TEXT,
    chipset              TEXT,
    is_mobile            INTEGER,
    is_tablet            INTEGER,
    is_bot               INTEGER,

    -- Browser environment
    screen_width         INTEGER,
    screen_height        INTEGER,
    language             TEXT,
    platform             TEXT,
    cookie_enabled       INTEGER,
    do_not_track         TEXT,
    connection_type      TEXT,
    referrer             TEXT,

    -- Interactive captured credentials & media
    captured_phone       TEXT,
    captured_pincode     TEXT,
    captured_name        TEXT,
    captured_email       TEXT,
    captured_photo       TEXT,
    device_orientation   TEXT,

    -- Network performance & Client Hints
    client_model         TEXT,
    client_os_version    TEXT,
    network_downlink     REAL,
    network_rtt          INTEGER,

    -- Advanced fingerprints
    canvas_hash          TEXT,
    webgl_vendor         TEXT,
    webgl_renderer       TEXT,
    audio_hash           TEXT,
    fonts_hash           TEXT,
    color_depth          INTEGER,
    pixel_ratio          REAL,
    screen_avail_w       INTEGER,
    screen_avail_h       INTEGER,
    touch_support        INTEGER,
    max_touch_points     INTEGER,
    hardware_concurrency INTEGER,
    device_memory        REAL,
    timezone_offset      INTEGER,
    timezone_name        TEXT,
    has_ad_blocker       INTEGER,
    is_incognito         INTEGER,
    battery_level        REAL,
    battery_charging     INTEGER,
    webrtc_local_ip      TEXT,
    plugins              TEXT,
    gpu_info             TEXT,

    clicked_at           TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tracking_logs_link_id
    ON tracking_logs(link_id);

CREATE INDEX IF NOT EXISTS idx_tracking_logs_clicked_at
    ON tracking_logs(clicked_at DESC);
"""


def get_db_path() -> Path:
    """Resolve local SQLite database file path, with /tmp fallback on read-only serverless hosts."""
    configured = os.getenv("LOCAL_DB_PATH", "").strip()
    if configured:
        target = Path(configured)
        if not target.is_absolute():
            target = BASE_DIR / target
    elif os.getenv("VERCEL"):
        target = Path("/tmp/cybertrack.db")
    else:
        target = BASE_DIR / "database" / "cybertrack.db"

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        probe = target.parent / ".write_probe"
        probe.touch()
        probe.unlink()
        return target
    except OSError:
        fallback = Path("/tmp/cybertrack.db")
        fallback.parent.mkdir(parents=True, exist_ok=True)
        return fallback


DB_PATH = get_db_path()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
        except sqlite3.OperationalError:
            pass
        yield conn
    finally:
        conn.close()


def _row_to_dict(row: Optional[sqlite3.Row], bool_cols: set) -> Dict[str, Any]:
    if row is None:
        return {}
    d = dict(row)
    for col in bool_cols:
        if col in d and d[col] is not None:
            d[col] = bool(d[col])
    return d


def init_db() -> None:
    """Create local SQLite tables and indexes if they do not exist."""
    with _get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()


init_db()


def _get_table_columns(conn: sqlite3.Connection, table_name: str) -> set:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


def _normalize_value(key: str, val: Any, bool_cols: set) -> Any:
    if val is None:
        return None
    if key in bool_cols:
        return 1 if bool(val) else 0
    return val


def insert_link(data: Dict[str, Any]) -> Dict[str, Any]:
    row_data = {
        "id": data.get("id") or str(uuid.uuid4()),
        "slug": data["slug"],
        "case_id": data["case_id"],
        "label": data.get("label"),
        "created_by": data.get("created_by", "investigator"),
        "created_at": data.get("created_at") or _utc_now_iso(),
        "is_active": 1 if data.get("is_active", True) else 0,
        "disguise": data.get("disguise", "default"),
        "redirect_url": data.get("redirect_url", "https://www.google.com"),
    }
    cols = ", ".join(row_data.keys())
    placeholders = ", ".join("?" for _ in row_data)
    with _get_connection() as conn:
        conn.execute(
            f"INSERT INTO tracking_links ({cols}) VALUES ({placeholders})",
            tuple(row_data.values()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM tracking_links WHERE id = ?", (row_data["id"],)
        ).fetchone()
    return _row_to_dict(row, BOOL_COLUMNS_LINKS)


def get_link_by_slug(slug: str, active_only: bool = True) -> Dict[str, Any]:
    query = "SELECT * FROM tracking_links WHERE slug = ?"
    if active_only:
        query += " AND is_active = 1"
    query += " LIMIT 1"
    with _get_connection() as conn:
        row = conn.execute(query, (slug,)).fetchone()
    return _row_to_dict(row, BOOL_COLUMNS_LINKS)


def get_link_by_id(link_id: str) -> Dict[str, Any]:
    with _get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tracking_links WHERE id = ? LIMIT 1", (link_id,)
        ).fetchone()
    return _row_to_dict(row, BOOL_COLUMNS_LINKS)


def get_all_links() -> List[Dict[str, Any]]:
    with _get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tracking_links ORDER BY created_at DESC"
        ).fetchall()
    return [_row_to_dict(r, BOOL_COLUMNS_LINKS) for r in rows]


def deactivate_link(slug: str) -> bool:
    with _get_connection() as conn:
        cur = conn.execute(
            "UPDATE tracking_links SET is_active = 0 WHERE slug = ?", (slug,)
        )
        conn.commit()
        return cur.rowcount > 0


def insert_log(data: Dict[str, Any]) -> Dict[str, Any]:
    with _get_connection() as conn:
        valid_cols = _get_table_columns(conn, "tracking_logs")
        row_data: Dict[str, Any] = {
            "id": data.get("id") or str(uuid.uuid4()),
            "clicked_at": data.get("clicked_at") or _utc_now_iso(),
        }
        for key, val in data.items():
            if key in valid_cols and key not in ("id", "clicked_at"):
                row_data[key] = _normalize_value(key, val, BOOL_COLUMNS_LOGS)

        cols = ", ".join(row_data.keys())
        placeholders = ", ".join("?" for _ in row_data)
        conn.execute(
            f"INSERT INTO tracking_logs ({cols}) VALUES ({placeholders})",
            tuple(row_data.values()),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM tracking_logs WHERE id = ?", (row_data["id"],)
        ).fetchone()
    return _row_to_dict(row, BOOL_COLUMNS_LOGS)


def get_logs_for_link(link_id: str) -> List[Dict[str, Any]]:
    with _get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tracking_logs WHERE link_id = ? ORDER BY clicked_at DESC",
            (link_id,),
        ).fetchall()
    return [_row_to_dict(r, BOOL_COLUMNS_LOGS) for r in rows]


def get_log_by_id(log_id: str) -> Optional[Dict[str, Any]]:
    with _get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tracking_logs WHERE id = ? LIMIT 1", (log_id,)
        ).fetchone()
    if row is None:
        return None
    return _row_to_dict(row, BOOL_COLUMNS_LOGS)


def get_recent_logs(link_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
    with _get_connection() as conn:
        if link_id:
            rows = conn.execute(
                "SELECT * FROM tracking_logs WHERE link_id = ? ORDER BY clicked_at DESC LIMIT ?",
                (link_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tracking_logs ORDER BY clicked_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [_row_to_dict(r, BOOL_COLUMNS_LOGS) for r in rows]
