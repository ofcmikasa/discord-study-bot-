"""
NEET 2027 Minimal Study & Revision Bot (Single-File Architecture)
=================================================================
A calm, aesthetic, single-user gamified NEET 2027 Discord study tracker built
with discord.py (v2.7+), sqlite3 (study_rpg.db), google-genai, and an HTTP
keep-alive server (HEAD & GET) for Render + UptimeRobot.

Key Features:
- Strictly locked to ALLOWED_USER_ID from .env across all slash commands,
  buttons, and select menus.
- Asia/Kolkata (IST) timekeeping for all daily goals, shields, and the
  23:55 IST daily recap task.
- Calm, minimal server setup (/setup_world) under one category (◈ grind core)
  with 5 private text channels (#status, #log, #chapters, #mistakes, #recap)
  and optional voice channel (🎧 focus room), clean message purging, optional
  reset_data flag, and #recap webhook persona support.
- In-place self-updating embeds for #status and #chapters (6 chapters/page,
  10-segment thin bars ▰/▱, 5-stage checklist: notes, topics, mcqs, mistakes,
  revised).
- Flexible daily goals (/goals) with proportional XP & Coins + daily goal
  completion bonus, /study, /mcq, /topic, /test, /shield (2/wk rolling),
  /mode (standard/exam), /check, /quiz, /analyze, and /recap.
"""

import os
import json
import asyncio
import sqlite3
import logging
import traceback
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from typing import Optional, Dict, Any, List, Tuple, Literal

import discord
from discord import app_commands
from discord.ext import commands, tasks
from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

try:
    from google import genai
    from google.genai import types as genai_types
    from google.genai import errors as genai_errors

    GENAI_AVAILABLE = True
except ImportError:
    genai = None
    genai_types = None
    genai_errors = None
    GENAI_AVAILABLE = False

# ==============================================================================
# 1. ENVIRONMENT, LOGGING & KEEP-ALIVE SERVER (RENDER + UPTIMEROBOT)
# ==============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("GrindCore")

DISCORD_TOKEN = (os.getenv("DISCORD_TOKEN") or "").strip()
ALLOWED_USER_ID_RAW = (os.getenv("ALLOWED_USER_ID") or "").strip()
GUILD_ID_RAW = (os.getenv("GUILD_ID") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
RECAP_WEBHOOK_NAME = (os.getenv("RECAP_WEBHOOK_NAME") or "").strip()
RECAP_WEBHOOK_AVATAR = (os.getenv("RECAP_WEBHOOK_AVATAR") or "").strip()

missing_env = [
    name
    for name, val in [
        ("DISCORD_TOKEN", DISCORD_TOKEN),
        ("ALLOWED_USER_ID", ALLOWED_USER_ID_RAW),
    ]
    if not val
]
if missing_env:
    raise RuntimeError(
        f"Missing required environment variables: {', '.join(missing_env)}. "
        "Please configure them in your .env file or hosting environment."
    )

ALLOWED_USER_ID = int(ALLOWED_USER_ID_RAW)
GUILD_ID: Optional[int] = int(GUILD_ID_RAW) if GUILD_ID_RAW.isdigit() else None

IST = ZoneInfo("Asia/Kolkata")
DB_PATH = "study_rpg.db"
ACCENT_COLOR = 0x7C9885  # Muted sage-slate calm aesthetic

# Rank Progression Tiers
RANK_TIERS: List[Tuple[int, str]] = [
    (1, "novice"),
    (5, "apprentice"),
    (12, "aspirant"),
    (22, "vanguard"),
    (35, "scholar"),
    (50, "sovereign"),
]

# Server Architecture Blueprint (Single Category)
CATEGORY_NAME = "◈ grind core"
MANAGED_TEXT_CHANNELS = ["status", "log", "chapters", "mistakes", "recap"]
VOICE_CHANNEL_NAME = "🎧 focus room"

# Pre-Seeded NEET 2027 Syllabus Chapters (Physics, Chemistry, Biology)
NEET_CHAPTERS: List[Tuple[str, int, str]] = [
    # Biology — Class 11 (19)
    ("Biology", 11, "the living world"),
    ("Biology", 11, "biological classification"),
    ("Biology", 11, "plant kingdom"),
    ("Biology", 11, "animal kingdom"),
    ("Biology", 11, "morphology of flowering plants"),
    ("Biology", 11, "anatomy of flowering plants"),
    ("Biology", 11, "structural organisation in animals"),
    ("Biology", 11, "cell: the unit of life"),
    ("Biology", 11, "biomolecules (biology)"),
    ("Biology", 11, "cell cycle and cell division"),
    ("Biology", 11, "photosynthesis in higher plants"),
    ("Biology", 11, "respiration in plants"),
    ("Biology", 11, "plant growth and development"),
    ("Biology", 11, "breathing and exchange of gases"),
    ("Biology", 11, "body fluids and circulation"),
    ("Biology", 11, "excretory products and their elimination"),
    ("Biology", 11, "locomotion and movement"),
    ("Biology", 11, "neural control and coordination"),
    ("Biology", 11, "chemical coordination and integration"),
    # Biology — Class 12 (13)
    ("Biology", 12, "sexual reproduction in flowering plants"),
    ("Biology", 12, "human reproduction"),
    ("Biology", 12, "reproductive health"),
    ("Biology", 12, "principles of inheritance and variation"),
    ("Biology", 12, "molecular basis of inheritance"),
    ("Biology", 12, "evolution"),
    ("Biology", 12, "human health and diseases"),
    ("Biology", 12, "microbes in human welfare"),
    ("Biology", 12, "biotechnology: principles and processes"),
    ("Biology", 12, "biotechnology and its applications"),
    ("Biology", 12, "organisms and populations"),
    ("Biology", 12, "ecosystem"),
    ("Biology", 12, "biodiversity and conservation"),
    # Physics — Class 11 (10)
    ("Physics", 11, "units and measurements"),
    ("Physics", 11, "kinematics"),
    ("Physics", 11, "laws of motion"),
    ("Physics", 11, "work, energy and power"),
    ("Physics", 11, "rotational motion"),
    ("Physics", 11, "gravitation"),
    ("Physics", 11, "properties of solids and liquids"),
    ("Physics", 11, "thermodynamics (physics)"),
    ("Physics", 11, "kinetic theory of gases"),
    ("Physics", 11, "oscillations and waves"),
    # Physics — Class 12 (10)
    ("Physics", 12, "electrostatics"),
    ("Physics", 12, "current electricity"),
    ("Physics", 12, "magnetic effects of current and magnetism"),
    ("Physics", 12, "electromagnetic induction and alternating currents"),
    ("Physics", 12, "electromagnetic waves"),
    ("Physics", 12, "optics (ray & wave)"),
    ("Physics", 12, "dual nature of matter and radiation"),
    ("Physics", 12, "atoms and nuclei"),
    ("Physics", 12, "electronic devices"),
    ("Physics", 12, "experimental skills"),
    # Chemistry — Class 11 (9)
    ("Chemistry", 11, "some basic concepts of chemistry"),
    ("Chemistry", 11, "structure of atom"),
    ("Chemistry", 11, "classification of elements and periodicity"),
    ("Chemistry", 11, "chemical bonding and molecular structure"),
    ("Chemistry", 11, "chemical thermodynamics"),
    ("Chemistry", 11, "equilibrium"),
    ("Chemistry", 11, "redox reactions"),
    ("Chemistry", 11, "organic chemistry: basic principles and techniques"),
    ("Chemistry", 11, "hydrocarbons"),
    # Chemistry — Class 12 (11)
    ("Chemistry", 12, "solutions"),
    ("Chemistry", 12, "electrochemistry"),
    ("Chemistry", 12, "chemical kinetics"),
    ("Chemistry", 12, "d- and f-block elements"),
    ("Chemistry", 12, "coordination compounds"),
    ("Chemistry", 12, "haloalkanes and haloarenes"),
    ("Chemistry", 12, "alcohols, phenols and ethers"),
    ("Chemistry", 12, "aldehydes, ketones and carboxylic acids"),
    ("Chemistry", 12, "amines"),
    ("Chemistry", 12, "biomolecules (chemistry)"),
    ("Chemistry", 12, "principles related to practical chemistry"),
]

STAGE_COLUMNS = ["notes", "topics", "mcqs", "mistakes", "revised"]


class KeepAliveHandler(BaseHTTPRequestHandler):
    """Lightweight HTTP endpoint supporting both GET and HEAD pings for Render + UptimeRobot."""

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"grind core neet 2027 bot is online.")

    def log_message(self, format: str, *args: Any) -> None:
        return


def start_keep_alive_server() -> None:
    """Starts the background HTTP server on PORT (default 8080) for Render health checks."""
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), KeepAliveHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Keep-alive HTTP server listening on 0.0.0.0:%d (GET & HEAD ready)", port)


# ==============================================================================
# 2. TIME & FORMATTING HELPERS
# ==============================================================================


def now_ist() -> datetime:
    """Returns timezone-aware current datetime in Asia/Kolkata (IST)."""
    return datetime.now(IST)


def today_ist_str() -> str:
    """Returns current IST date string (YYYY-MM-DD)."""
    return now_ist().date().isoformat()


def xp_for_next_level(level: int) -> int:
    """XP required to advance from `level` to `level + 1`."""
    return 400 + (max(1, level) - 1) * 150


def get_rank_title(level: int) -> str:
    """Returns the lowercase rank title corresponding to `level`."""
    title = RANK_TIERS[0][1]
    for req_lvl, rank_name in RANK_TIERS:
        if level >= req_lvl:
            title = rank_name
    return title


def render_thin_bar(current: int, maximum: int, length: int = 10) -> str:
    """Renders a 10-segment thin progress bar using ▰ and ▱."""
    if maximum <= 0:
        maximum = 1
    ratio = max(0.0, min(1.0, current / maximum))
    filled = int(round(ratio * length))
    empty = length - filled
    return f"{'▰' * filled}{'▱' * empty}"


def normalize_subject(raw: str) -> str:
    """Normalizes subject input to 'Biology', 'Physics', or 'Chemistry'."""
    s = raw.strip().lower()
    if s.startswith("bio"):
        return "Biology"
    if s.startswith("phy"):
        return "Physics"
    if s.startswith("chem"):
        return "Chemistry"
    return raw.strip().capitalize()


# ==============================================================================
# 3. SQLITE DATABASE MANAGER (study_rpg.db)
# ==============================================================================


class StudyDatabase:
    """SQLite3 persistence layer for profile, goals, chapters, mistakes, shields, and UI state."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            cur = conn.cursor()

            # 1. Core Study Profile
            cur.execute("""
                CREATE TABLE IF NOT EXISTS profile (
                    user_id INTEGER PRIMARY KEY,
                    level INTEGER DEFAULT 1,
                    xp INTEGER DEFAULT 0,
                    coins INTEGER DEFAULT 0,
                    streak INTEGER DEFAULT 0,
                    stat_int INTEGER DEFAULT 10,
                    stat_end INTEGER DEFAULT 10,
                    stat_dex INTEGER DEFAULT 10,
                    stat_wis INTEGER DEFAULT 10,
                    mode TEXT DEFAULT 'standard',
                    active_shield_date TEXT,
                    last_active_date TEXT,
                    last_recap_date TEXT
                )
            """)

            # 2. Customizable Daily Goals & Current-Day Counters
            cur.execute("""
                CREATE TABLE IF NOT EXISTS daily_goals (
                    user_id INTEGER PRIMARY KEY,
                    target_minutes INTEGER DEFAULT 240,
                    target_bio_mcqs INTEGER DEFAULT 100,
                    target_phy_mcqs INTEGER DEFAULT 50,
                    target_chem_mcqs INTEGER DEFAULT 50,
                    target_topics INTEGER DEFAULT 2,
                    cur_minutes INTEGER DEFAULT 0,
                    cur_bio_mcqs INTEGER DEFAULT 0,
                    cur_phy_mcqs INTEGER DEFAULT 0,
                    cur_chem_mcqs INTEGER DEFAULT 0,
                    cur_topics INTEGER DEFAULT 0,
                    goal_bonus_claimed INTEGER DEFAULT 0
                )
            """)

            # 3. Chapters & 5-Stage Revision Checklist
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chapters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    class_level INTEGER NOT NULL,
                    name TEXT NOT NULL UNIQUE,
                    notes INTEGER DEFAULT 0,
                    topics INTEGER DEFAULT 0,
                    mcqs INTEGER DEFAULT 0,
                    mistakes INTEGER DEFAULT 0,
                    revised INTEGER DEFAULT 0,
                    updated_at TEXT
                )
            """)

            # 4. Mistakes Log
            cur.execute("""
                CREATE TABLE IF NOT EXISTS mistakes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    chapter TEXT NOT NULL,
                    note TEXT NOT NULL,
                    source TEXT DEFAULT 'manual',
                    resolved INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # 5. Rolling 7-Day Shield Usage Log
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shield_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    used_at_iso TEXT NOT NULL,
                    covered_date TEXT NOT NULL
                )
            """)

            # 6. Active Focus Timer
            cur.execute("""
                CREATE TABLE IF NOT EXISTS focus_timer (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    started_at_iso TEXT NOT NULL,
                    source TEXT NOT NULL
                )
            """)

            # 7. Interactive Quiz Sessions
            cur.execute("""
                CREATE TABLE IF NOT EXISTS quiz_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    chapter TEXT NOT NULL,
                    questions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            # 8. Channel & Message State Key-Value Store
            cur.execute("""
                CREATE TABLE IF NOT EXISTS bot_state (
                    key TEXT PRIMARY KEY,
                    val_text TEXT
                )
            """)

            self._seed_defaults(conn)
            conn.commit()

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        today_str = today_ist_str()
        now_iso = now_ist().isoformat()

        conn.execute(
            """
            INSERT INTO profile (user_id, last_active_date)
            VALUES (?, ?)
            ON CONFLICT(user_id) DO NOTHING
            """,
            (ALLOWED_USER_ID, today_str),
        )
        conn.execute(
            """
            INSERT INTO daily_goals (user_id)
            VALUES (?)
            ON CONFLICT(user_id) DO NOTHING
            """,
            (ALLOWED_USER_ID,),
        )

        for subj, cls_lvl, chap_name in NEET_CHAPTERS:
            conn.execute(
                """
                INSERT INTO chapters (subject, class_level, name, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(name) DO NOTHING
                """,
                (subj, cls_lvl, chap_name, now_iso),
            )

        defaults = {
            "chapters_subject": "Biology",
            "chapters_page": "0",
        }
        for k, v in defaults.items():
            conn.execute(
                "INSERT INTO bot_state (key, val_text) VALUES (?, ?) ON CONFLICT(key) DO NOTHING",
                (k, v),
            )

    def reset_all_progress(self) -> None:
        """Resets user progress, counters, mistakes, and chapter checkmarks when requested."""
        with self._connect() as conn:
            conn.execute("DELETE FROM profile")
            conn.execute("DELETE FROM daily_goals")
            conn.execute("DELETE FROM chapters")
            conn.execute("DELETE FROM mistakes")
            conn.execute("DELETE FROM shield_logs")
            conn.execute("DELETE FROM focus_timer")
            conn.execute("DELETE FROM quiz_sessions")
            self._seed_defaults(conn)
            conn.commit()

    # --- Bot State Helpers ---

    def set_state(self, key: str, value: Optional[str]) -> None:
        with self._connect() as conn:
            if value is None:
                conn.execute("DELETE FROM bot_state WHERE key = ?", (key,))
            else:
                conn.execute(
                    "INSERT INTO bot_state (key, val_text) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET val_text = excluded.val_text",
                    (key, str(value)),
                )
            conn.commit()

    def get_state(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute("SELECT val_text FROM bot_state WHERE key = ?", (key,)).fetchone()
            return str(row["val_text"]) if row and row["val_text"] is not None else default

    def get_int_state(self, key: str, default: Optional[int] = None) -> Optional[int]:
        raw = self.get_state(key)
        if raw is None:
            return default
        try:
            return int(raw)
        except ValueError:
            return default

    # --- Day Rollover Check (IST) ---

    def ensure_current_ist_day(self) -> None:
        """Rolls over daily goal counters automatically when the IST calendar date advances."""
        today_str = today_ist_str()
        with self._connect() as conn:
            prof = conn.execute(
                "SELECT * FROM profile WHERE user_id = ?", (ALLOWED_USER_ID,)
            ).fetchone()
            if not prof:
                return

            last_date = prof["last_active_date"]
            if last_date == today_str:
                return

            # Evaluate streak continuity across day boundary
            yesterday_str = (now_ist().date() - timedelta(days=1)).isoformat()
            goals = conn.execute(
                "SELECT * FROM daily_goals WHERE user_id = ?", (ALLOWED_USER_ID,)
            ).fetchone()

            was_shielded = prof["active_shield_date"] == last_date
            met_prev_goals = False
            if goals:
                met_prev_goals = (
                    goals["cur_minutes"] >= goals["target_minutes"]
                    and goals["cur_bio_mcqs"] >= goals["target_bio_mcqs"]
                    and goals["cur_phy_mcqs"] >= goals["target_phy_mcqs"]
                    and goals["cur_chem_mcqs"] >= goals["target_chem_mcqs"]
                    and goals["cur_topics"] >= goals["target_topics"]
                )

            new_streak = prof["streak"]
            if last_date == yesterday_str and (was_shielded or met_prev_goals):
                # Streak preserved (incremented at 23:55 recap if not already incremented)
                pass
            elif last_date != yesterday_str and not was_shielded:
                new_streak = 0

            conn.execute(
                """
                UPDATE profile
                SET streak = ?,
                    active_shield_date = CASE WHEN active_shield_date = ? THEN active_shield_date ELSE NULL END,
                    last_active_date = ?
                WHERE user_id = ?
                """,
                (new_streak, today_str, today_str, ALLOWED_USER_ID),
            )
            conn.execute(
                """
                UPDATE daily_goals
                SET cur_minutes = 0,
                    cur_bio_mcqs = 0,
                    cur_phy_mcqs = 0,
                    cur_chem_mcqs = 0,
                    cur_topics = 0,
                    goal_bonus_claimed = 0
                WHERE user_id = ?
                """,
                (ALLOWED_USER_ID,),
            )
            conn.commit()

    # --- Profile, Goals & Proportional Rewards ---

    def get_profile(self) -> Dict[str, Any]:
        self.ensure_current_ist_day()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM profile WHERE user_id = ?", (ALLOWED_USER_ID,)
            ).fetchone()
            return dict(row)

    def get_goals(self) -> Dict[str, Any]:
        self.ensure_current_ist_day()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM daily_goals WHERE user_id = ?", (ALLOWED_USER_ID,)
            ).fetchone()
            return dict(row)

    def update_daily_targets(
        self,
        minutes: Optional[int] = None,
        bio_mcqs: Optional[int] = None,
        phy_mcqs: Optional[int] = None,
        chem_mcqs: Optional[int] = None,
        topics: Optional[int] = None,
    ) -> Dict[str, Any]:
        self.ensure_current_ist_day()
        cur = self.get_goals()
        new_mins = minutes if minutes is not None else cur["target_minutes"]
        new_bio = bio_mcqs if bio_mcqs is not None else cur["target_bio_mcqs"]
        new_phy = phy_mcqs if phy_mcqs is not None else cur["target_phy_mcqs"]
        new_chem = chem_mcqs if chem_mcqs is not None else cur["target_chem_mcqs"]
        new_topics = topics if topics is not None else cur["target_topics"]

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE daily_goals
                SET target_minutes = ?,
                    target_bio_mcqs = ?,
                    target_phy_mcqs = ?,
                    target_chem_mcqs = ?,
                    target_topics = ?
                WHERE user_id = ?
                """,
                (new_mins, new_bio, new_phy, new_chem, new_topics, ALLOWED_USER_ID),
            )
            conn.commit()
        return self.get_goals()

    def set_mode(self, mode: str) -> str:
        clean = "exam" if mode.strip().lower() == "exam" else "standard"
        with self._connect() as conn:
            conn.execute(
                "UPDATE profile SET mode = ? WHERE user_id = ?",
                (clean, ALLOWED_USER_ID),
            )
            conn.commit()
        return clean

    def are_all_goals_met(self, goals_row: Dict[str, Any]) -> bool:
        return (
            goals_row["cur_minutes"] >= goals_row["target_minutes"]
            and goals_row["cur_bio_mcqs"] >= goals_row["target_bio_mcqs"]
            and goals_row["cur_phy_mcqs"] >= goals_row["target_phy_mcqs"]
            and goals_row["cur_chem_mcqs"] >= goals_row["target_chem_mcqs"]
            and goals_row["cur_topics"] >= goals_row["target_topics"]
        )

    def apply_progress(
        self,
        xp_gain: int = 0,
        coins_gain: int = 0,
        d_int: int = 0,
        d_end: int = 0,
        d_dex: int = 0,
        d_wis: int = 0,
        d_minutes: int = 0,
        d_bio: int = 0,
        d_phy: int = 0,
        d_chem: int = 0,
        d_topics: int = 0,
    ) -> Dict[str, Any]:
        """
        Atomically adds proportional XP, Coins, Stats, and Daily Goal counters.
        Awards a one-time daily completion bonus (+150 XP, +75 Coins) when all
        daily goals are reached.
        """
        self.ensure_current_ist_day()
        prof = self.get_profile()
        goals = self.get_goals()

        new_cur_mins = max(0, goals["cur_minutes"] + d_minutes)
        new_cur_bio = max(0, goals["cur_bio_mcqs"] + d_bio)
        new_cur_phy = max(0, goals["cur_phy_mcqs"] + d_phy)
        new_cur_chem = max(0, goals["cur_chem_mcqs"] + d_chem)
        new_cur_topics = max(0, goals["cur_topics"] + d_topics)

        updated_goals = dict(goals)
        updated_goals.update(
            {
                "cur_minutes": new_cur_mins,
                "cur_bio_mcqs": new_cur_bio,
                "cur_phy_mcqs": new_cur_phy,
                "cur_chem_mcqs": new_cur_chem,
                "cur_topics": new_cur_topics,
            }
        )

        goal_bonus_triggered = False
        bonus_xp = 0
        bonus_coins = 0
        new_bonus_claimed = int(goals["goal_bonus_claimed"])

        if not new_bonus_claimed and self.are_all_goals_met(updated_goals):
            goal_bonus_triggered = True
            new_bonus_claimed = 1
            bonus_xp = 150
            bonus_coins = 75

        total_xp_added = max(0, xp_gain + bonus_xp)
        total_coins_added = max(0, coins_gain + bonus_coins)

        new_xp = prof["xp"] + total_xp_added
        new_level = prof["level"]
        leveled_up = False

        while new_xp >= xp_for_next_level(new_level):
            new_xp -= xp_for_next_level(new_level)
            new_level += 1
            leveled_up = True

        new_coins = prof["coins"] + total_coins_added

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE profile
                SET level = ?,
                    xp = ?,
                    coins = ?,
                    stat_int = MAX(1, stat_int + ?),
                    stat_end = MAX(1, stat_end + ?),
                    stat_dex = MAX(1, stat_dex + ?),
                    stat_wis = MAX(1, stat_wis + ?)
                WHERE user_id = ?
                """,
                (
                    new_level,
                    new_xp,
                    new_coins,
                    d_int,
                    d_end,
                    d_dex,
                    d_wis,
                    ALLOWED_USER_ID,
                ),
            )
            conn.execute(
                """
                UPDATE daily_goals
                SET cur_minutes = ?,
                    cur_bio_mcqs = ?,
                    cur_phy_mcqs = ?,
                    cur_chem_mcqs = ?,
                    cur_topics = ?,
                    goal_bonus_claimed = ?
                WHERE user_id = ?
                """,
                (
                    new_cur_mins,
                    new_cur_bio,
                    new_cur_phy,
                    new_cur_chem,
                    new_cur_topics,
                    new_bonus_claimed,
                    ALLOWED_USER_ID,
                ),
            )
            conn.commit()

        return {
            "xp_added": total_xp_added,
            "coins_added": total_coins_added,
            "leveled_up": leveled_up,
            "new_level": new_level,
            "goal_bonus_triggered": goal_bonus_triggered,
        }

    # --- Shields (2/wk Rolling Limit) ---

    def get_shields_used_7d(self) -> int:
        cutoff = (now_ist() - timedelta(days=7)).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM shield_logs WHERE used_at_iso >= ?",
                (cutoff,),
            ).fetchone()
            return int(row["cnt"])

    def activate_shield(self) -> Tuple[bool, str]:
        self.ensure_current_ist_day()
        prof = self.get_profile()
        today_str = today_ist_str()

        if prof.get("active_shield_date") == today_str:
            return False, "shield is already active for today."

        used_7d = self.get_shields_used_7d()
        if used_7d >= 2:
            return False, "rolling 7-day shield limit reached (`2/2` used in the past 7 days)."

        with self._connect() as conn:
            conn.execute(
                "UPDATE profile SET active_shield_date = ? WHERE user_id = ?",
                (today_str, ALLOWED_USER_ID),
            )
            conn.execute(
                "INSERT INTO shield_logs (used_at_iso, covered_date) VALUES (?, ?)",
                (now_ist().isoformat(), today_str),
            )
            conn.commit()

        remaining = max(0, 2 - (used_7d + 1))
        return True, f"24h rest/test shield activated for `{today_str}` · `{remaining}/2` shields remaining this week."

    # --- Focus Timer (Voice or Command) ---

    def get_active_focus(self) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM focus_timer WHERE id = 1").fetchone()
            return dict(row) if row else None

    def start_focus(self, source: str = "voice") -> Tuple[bool, str]:
        existing = self.get_active_focus()
        if existing:
            return False, existing["started_at_iso"]
        iso_now = now_ist().isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO focus_timer (id, started_at_iso, source) VALUES (1, ?, ?)",
                (iso_now, source),
            )
            conn.commit()
        return True, iso_now

    def stop_focus(self) -> Optional[Tuple[int, str]]:
        existing = self.get_active_focus()
        if not existing:
            return None
        started_dt = datetime.fromisoformat(existing["started_at_iso"])
        mins = max(0, int((now_ist() - started_dt).total_seconds() // 60))
        src = existing["source"]
        with self._connect() as conn:
            conn.execute("DELETE FROM focus_timer WHERE id = 1")
            conn.commit()
        return mins, src

    # --- Chapters & 5-Stage Checklist ---

    def get_chapters_by_subject(self, subject: str) -> List[Dict[str, Any]]:
        canon = normalize_subject(subject)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chapters WHERE LOWER(subject) = LOWER(?) ORDER BY id ASC",
                (canon,),
            ).fetchall()
            return [dict(r) for r in rows]

    def search_chapters(self, query: str) -> List[Dict[str, Any]]:
        q = f"%{query.strip().lower()}%"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chapters WHERE LOWER(name) LIKE ? OR LOWER(subject) LIKE ? ORDER BY id ASC LIMIT 25",
                (q, q),
            ).fetchall()
            return [dict(r) for r in rows]

    def resolve_chapter(self, query: str) -> Optional[Dict[str, Any]]:
        clean = query.strip()
        with self._connect() as conn:
            exact = conn.execute(
                "SELECT * FROM chapters WHERE LOWER(name) = LOWER(?)",
                (clean,),
            ).fetchone()
            if exact:
                return dict(exact)
            partial = conn.execute(
                "SELECT * FROM chapters WHERE LOWER(name) LIKE ? ORDER BY id ASC LIMIT 1",
                (f"%{clean.lower()}%",),
            ).fetchone()
            return dict(partial) if partial else None

    def toggle_chapter_stage(
        self, chapter_query: str, stage: str
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        if stage not in STAGE_COLUMNS:
            return False, f"invalid stage `{stage}`.", None

        chap = self.resolve_chapter(chapter_query)
        if not chap:
            return False, f"chapter `{chapter_query}` not found.", None

        with self._connect() as conn:
            fresh = dict(
                conn.execute("SELECT * FROM chapters WHERE id = ?", (chap["id"],)).fetchone()
            )
            new_val = 0 if int(fresh[stage]) else 1
            conn.execute(
                f"UPDATE chapters SET {stage} = ?, updated_at = ? WHERE id = ?",
                (new_val, now_ist().isoformat(), fresh["id"]),
            )
            conn.commit()
            updated = dict(
                conn.execute("SELECT * FROM chapters WHERE id = ?", (fresh["id"],)).fetchone()
            )

        done_count = sum(int(updated[k]) for k in STAGE_COLUMNS)
        pct = done_count * 20
        return (
            True,
            f"`{updated['name']}` · `{stage}` → `{'✓' if new_val else ' '}` (`{pct}%`)",
            {
                "chapter": updated,
                "turned_on": bool(new_val),
                "stage": stage,
                "pct": pct,
            },
        )

    # --- Mistakes & Quiz Sessions ---

    def add_mistake(
        self, subject: str, chapter: str, note: str, source: str = "manual"
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO mistakes (subject, chapter, note, source, resolved, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (
                    normalize_subject(subject),
                    chapter.strip().lower(),
                    note.strip(),
                    source.strip(),
                    now_ist().isoformat(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_open_mistake_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM mistakes WHERE resolved = 0").fetchone()
            return int(row["cnt"])

    def save_quiz_session(
        self, subject: str, chapter: str, questions: List[Dict[str, Any]]
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO quiz_sessions (subject, chapter, questions_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    normalize_subject(subject),
                    chapter.strip().lower(),
                    json.dumps(questions, ensure_ascii=False),
                    now_ist().isoformat(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_quiz_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM quiz_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not row:
                return None
            data = dict(row)
            data["questions"] = json.loads(data.pop("questions_json"))
            return data

    def answer_quiz_question(
        self, session_id: int, q_idx: int, selected: str
    ) -> Tuple[Optional[Dict[str, Any]], bool, bool]:
        """Returns `(session_dict, is_first_answer, is_correct)`."""
        sess = self.get_quiz_session(session_id)
        if not sess:
            return None, False, False
        qs = sess["questions"]
        if q_idx < 0 or q_idx >= len(qs):
            return sess, False, False

        q = qs[q_idx]
        first_attempt = q.get("user_answer") is None
        is_correct = selected == q.get("correct_option")
        q["user_answer"] = selected
        q["is_correct"] = is_correct

        with self._connect() as conn:
            conn.execute(
                "UPDATE quiz_sessions SET questions_json = ? WHERE id = ?",
                (json.dumps(qs, ensure_ascii=False), session_id),
            )
            conn.commit()

        sess["questions"] = qs
        return sess, first_attempt, is_correct

    # --- 23:55 IST Daily Recap & Streak Finalization ---

    def finalize_daily_recap(self, mark_recap_sent: bool = True) -> Dict[str, Any]:
        """Evaluates today's progress, updates streak if scheduled, and returns recap summary."""
        self.ensure_current_ist_day()
        prof = self.get_profile()
        goals = self.get_goals()
        today_str = today_ist_str()

        shielded = prof.get("active_shield_date") == today_str
        all_met = self.are_all_goals_met(goals)
        already_recapped = prof.get("last_recap_date") == today_str

        new_streak = prof["streak"]
        if mark_recap_sent and not already_recapped:
            if all_met or shielded:
                new_streak = prof["streak"] + 1
            else:
                new_streak = 0

            with self._connect() as conn:
                conn.execute(
                    "UPDATE profile SET streak = ?, last_recap_date = ? WHERE user_id = ?",
                    (new_streak, today_str, ALLOWED_USER_ID),
                )
                conn.commit()

        return {
            "date_str": today_str,
            "profile": self.get_profile(),
            "goals": self.get_goals(),
            "all_met": all_met,
            "shielded": shielded,
            "streak": new_streak,
            "open_mistakes": self.get_open_mistake_count(),
        }


# ==============================================================================
# 4. GEMINI AI HELPER (STRUCTURED JSON OUTPUT)
# ==============================================================================


class QuizQuestionSchema(BaseModel):
    question: str = Field(..., description="Concise NEET 2027 single-choice question aligned with NCERT")
    options: List[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Four options formatted strictly as 'A) ...', 'B) ...', 'C) ...', 'D) ...'",
    )
    correct_option: Literal["A", "B", "C", "D"] = Field(
        ..., description="Correct option letter: A, B, C, or D"
    )
    subtopic: str = Field(..., description="Specific NCERT/NEET subtopic tag")
    explanation: str = Field(..., description="Brief, clear explanation referencing NCERT logic")


class QuizPayloadSchema(BaseModel):
    questions: List[QuizQuestionSchema]


class AnalysisPayloadSchema(BaseModel):
    strength_areas: List[str] = Field(
        ..., description="Concepts or subtopics demonstrated accurately"
    )
    focus_areas: List[str] = Field(
        ..., description="Weak subtopics, NCERT traps, or error patterns needing attention"
    )
    revision_tips: List[str] = Field(
        ..., description="2-3 concise, actionable next-step revision actions"
    )


class GeminiAssistant:
    """Wrapper around `google-genai` SDK using structured Pydantic JSON schemas."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash"):
        self.api_key = api_key
        self.model_name = model_name
        self._client = None
        if GENAI_AVAILABLE and self.api_key:
            try:
                self._client = genai.Client(
                    api_key=self.api_key,
                    http_options={"api_version": "v1beta"},
                )
            except TypeError:
                self._client = genai.Client(api_key=self.api_key)

    async def _generate_json(
        self, prompt: str, schema_cls: type[BaseModel]
    ) -> Tuple[Optional[BaseModel], Optional[str]]:
        if not GENAI_AVAILABLE:
            return None, "`google-genai` package is not installed."
        if not self._client:
            return None, "`GEMINI_API_KEY` is missing in `.env`."

        def _sync_call() -> BaseModel:
            config = genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema_cls,
                temperature=0.4,
            )
            resp = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config,
            )
            if getattr(resp, "parsed", None) is not None:
                return resp.parsed
            return schema_cls.model_validate_json((resp.text or "").strip())

        for attempt in range(2):
            try:
                result = await asyncio.to_thread(_sync_call)
                return result, None
            except Exception as exc:
                err_txt = str(exc)
                is_rate = "429" in err_txt or "RESOURCE_EXHAUSTED" in err_txt.upper()
                if genai_errors is not None and isinstance(exc, genai_errors.APIError):
                    if getattr(exc, "code", None) == 429:
                        is_rate = True
                if is_rate and attempt == 0:
                    await asyncio.sleep(2.0)
                    continue
                if is_rate:
                    return None, "gemini rate limit reached. wait a moment and try again."
                logger.error("Gemini API error: %s", exc)
                return None, f"gemini request failed: `{err_txt[:180]}`"

        return None, "gemini request failed."

    async def generate_quiz(
        self, subject: str, chapter: str, count: int
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        prompt = (
            "You are a NEET 2027 question setter. Generate strictly NCERT-aligned single-choice "
            f"MCQs for {subject} — chapter: '{chapter}'. Generate exactly {count} questions. "
            "Prefix each option strictly with 'A) ', 'B) ', 'C) ', 'D) '. Keep questions crisp and NEET-authentic."
        )
        parsed, err = await self._generate_json(prompt, QuizPayloadSchema)
        if err or not isinstance(parsed, QuizPayloadSchema):
            return None, err or "failed to generate quiz."
        return [q.model_dump() for q in parsed.questions[:count]], None

    async def analyze_chapter(
        self, chapter: str, details: str
    ) -> Tuple[Optional[AnalysisPayloadSchema], Optional[str]]:
        prompt = (
            "You are a calm, direct NEET 2027 mentor. Analyze the student's practice/test notes "
            f"for chapter '{chapter}':\n{details}\n\n"
            "Return concise strength_areas, focus_areas, and 2-3 practical revision_tips."
        )
        parsed, err = await self._generate_json(prompt, AnalysisPayloadSchema)
        if err or not isinstance(parsed, AnalysisPayloadSchema):
            return None, err or "failed to analyze performance."
        return parsed, None


# ==============================================================================
# 5. MINIMAL EMBED BUILDERS (#status, #chapters, #recap, #mistakes, #quiz)
# ==============================================================================


def build_status_embed(db: StudyDatabase) -> discord.Embed:
    """
    Constructs the exact #status embed layout:
      - Header line: ◈  study profile · lv. <level>  [<rank>]
      - Summary line: xp <10-char bar> <xp> / <next_xp>   ·   coins <coins>   ·   streak <days>d
      - Stats block in 2x2 layout: int, end, dex, wis
      - Today's goals block using customizable daily targets with ✓ when reached
      - Footer line showing mode (standard or exam) and shield availability (2/wk rolling)
    """
    prof = db.get_profile()
    goals = db.get_goals()

    level = int(prof["level"])
    rank = get_rank_title(level)
    xp = int(prof["xp"])
    next_xp = xp_for_next_level(level)
    coins = int(prof["coins"])
    streak = int(prof["streak"])

    xp_bar = render_thin_bar(xp, next_xp, length=10)

    # Today's goals metrics
    m_cur, m_tgt = int(goals["cur_minutes"]), int(goals["target_minutes"])
    b_cur, b_tgt = int(goals["cur_bio_mcqs"]), int(goals["target_bio_mcqs"])
    p_cur, p_tgt = int(goals["cur_phy_mcqs"]), int(goals["target_phy_mcqs"])
    c_cur, c_tgt = int(goals["cur_chem_mcqs"]), int(goals["target_chem_mcqs"])
    t_cur, t_tgt = int(goals["cur_topics"]), int(goals["target_topics"])

    def goal_line(label: str, cur: int, tgt: int, unit: str = "") -> str:
        check = " ✓" if cur >= tgt else ""
        suffix = f" {unit}" if unit else ""
        return f"`{label:<9}` {render_thin_bar(cur, tgt, 10)}  `{cur}/{tgt}{suffix}`{check}"

    goals_block = "\n".join(
        [
            goal_line("study", m_cur, m_tgt, "m"),
            goal_line("bio mcqs", b_cur, b_tgt),
            goal_line("phy mcqs", p_cur, p_tgt),
            goal_line("chem mcqs", c_cur, c_tgt),
            goal_line("topics", t_cur, t_tgt),
        ]
    )

    active_focus = db.get_active_focus()
    focus_note = ""
    if active_focus:
        started_dt = datetime.fromisoformat(active_focus["started_at_iso"])
        elapsed = int((now_ist() - started_dt).total_seconds() // 60)
        focus_note = f"\n\n`focus active`  ·  `{elapsed}m` elapsed"

    shield_active = prof.get("active_shield_date") == today_ist_str()
    shield_tag = " · shield active today" if shield_active else ""

    embed = discord.Embed(
        description=(
            f"**◈  study profile · lv. {level}  [{rank}]**\n\n"
            f"`xp` {xp_bar} `{xp} / {next_xp}`   ·   `coins` `{coins}`   ·   `streak` `{streak}d`"
            f"{focus_note}"
        ),
        color=ACCENT_COLOR,
    )

    # Neat 2x2 Stats Grid (Row 1: int & end | Row 2: dex & wis)
    embed.add_field(
        name="int",
        value=f"`{prof['stat_int']}` · concepts & short notes",
        inline=True,
    )
    embed.add_field(
        name="end",
        value=f"`{prof['stat_end']}` · study time",
        inline=True,
    )
    embed.add_field(name="\u200b", value="\u200b", inline=True)

    embed.add_field(
        name="dex",
        value=f"`{prof['stat_dex']}` · mcq practice",
        inline=True,
    )
    embed.add_field(
        name="wis",
        value=f"`{prof['stat_wis']}` · revision & tests",
        inline=True,
    )
    embed.add_field(name="\u200b", value="\u200b", inline=True)

    embed.add_field(
        name="today's goals",
        value=goals_block,
        inline=False,
    )

    shields_used = db.get_shields_used_7d()
    shields_avail = max(0, 2 - shields_used)
    mode_val = prof.get("mode") or "standard"
    embed.set_footer(
        text=f"mode: {mode_val}  ·  shields: {shields_avail}/2 (7d rolling){shield_tag}"
    )
    return embed


def build_chapters_embed(
    db: StudyDatabase, subject: str = "Biology", page: int = 0, per_page: int = 6
) -> Tuple[discord.Embed, str, int, int]:
    """
    Constructs the exact #chapters embed layout (6 chapters per page):
      - Header: ◈  revision tracker · <subject>  (page <x>/<y>)
      - Subject bar: overall subject progress <10-char bar> <pct>%
      - Per-chapter card (with blank line separator):
        <chapter name in lowercase/clean style>   <pct>%
        <10-char bar>  notes [✓] · topics [✓] · mcqs [✓] · mistakes [✓] · revised [✓]
    """
    canon_subj = normalize_subject(subject)
    chapters = db.get_chapters_by_subject(canon_subj)

    total_chaps = len(chapters)
    total_pages = max(1, (total_chaps + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))

    total_stages = max(1, total_chaps * 5)
    done_stages = sum(
        sum(int(ch[col]) for col in STAGE_COLUMNS) for ch in chapters
    )
    subj_pct = int(round((done_stages / total_stages) * 100)) if total_chaps else 0
    subj_bar = render_thin_bar(done_stages, total_stages, length=10)

    start_idx = safe_page * per_page
    page_slice = chapters[start_idx : start_idx + per_page]

    cards: List[str] = []
    for ch in page_slice:
        ch_done = sum(int(ch[col]) for col in STAGE_COLUMNS)
        ch_pct = ch_done * 20
        ch_bar = render_thin_bar(ch_done, 5, length=10)

        def mark(val: int) -> str:
            return "✓" if int(val) else " "

        line_1 = f"**{ch['name'].lower()}**   `{ch_pct}%`"
        line_2 = (
            f"{ch_bar}  "
            f"notes `[{mark(ch['notes'])}]` · "
            f"topics `[{mark(ch['topics'])}]` · "
            f"mcqs `[{mark(ch['mcqs'])}]` · "
            f"mistakes `[{mark(ch['mistakes'])}]` · "
            f"revised `[{mark(ch['revised'])}]`"
        )
        cards.append(f"{line_1}\n{line_2}")

    cards_block = "\n\n".join(cards) if cards else "*no chapters found for this subject.*"

    header = f"**◈  revision tracker · {canon_subj.lower()}  (page {safe_page + 1}/{total_pages})**"
    subj_line = f"overall subject progress  {subj_bar}  `{subj_pct}%`"

    embed = discord.Embed(
        description=f"{header}\n{subj_line}\n\n{cards_block}",
        color=ACCENT_COLOR,
    )
    embed.set_footer(text="toggle stages with /check · 6 chapters per page")
    return embed, canon_subj, safe_page, total_pages


def build_recap_embed(recap_data: Dict[str, Any]) -> discord.Embed:
    """Constructs a calm, spacious daily recap embed for #recap."""
    prof = recap_data["profile"]
    goals = recap_data["goals"]
    date_str = recap_data["date_str"]

    m_cur, m_tgt = goals["cur_minutes"], goals["target_minutes"]
    b_cur, b_tgt = goals["cur_bio_mcqs"], goals["target_bio_mcqs"]
    p_cur, p_tgt = goals["cur_phy_mcqs"], goals["target_phy_mcqs"]
    c_cur, c_tgt = goals["cur_chem_mcqs"], goals["target_chem_mcqs"]
    t_cur, t_tgt = goals["cur_topics"], goals["target_topics"]

    total_mcqs = b_cur + p_cur + c_cur
    total_mcq_tgt = b_tgt + p_tgt + c_tgt

    if recap_data["shielded"]:
        outcome = "shielded · streak preserved"
    elif recap_data["all_met"]:
        outcome = "all daily goals complete"
    else:
        outcome = "partial day · reset for tomorrow"

    lines = [
        f"**◈  daily recap · {date_str} (ist)**",
        f"`{outcome}`   ·   `streak {recap_data['streak']}d`   ·   `lv. {prof['level']}`",
        "",
        f"`study`     {render_thin_bar(m_cur, m_tgt, 10)}  `{m_cur}/{m_tgt}m`{' ✓' if m_cur >= m_tgt else ''}",
        f"`mcqs`      {render_thin_bar(total_mcqs, total_mcq_tgt, 10)}  `{total_mcqs}/{total_mcq_tgt}` (bio `{b_cur}/{b_tgt}` · phy `{p_cur}/{p_tgt}` · chem `{c_cur}/{c_tgt}`)",
        f"`topics`    {render_thin_bar(t_cur, t_tgt, 10)}  `{t_cur}/{t_tgt}`{' ✓' if t_cur >= t_tgt else ''}",
        "",
        f"`open mistakes` `{recap_data['open_mistakes']}`   ·   `coins` `{prof['coins']}`",
    ]

    return discord.Embed(
        description="\n".join(lines),
        color=ACCENT_COLOR,
        timestamp=now_ist(),
    )


def build_quiz_embed(sess: Dict[str, Any], q_idx: int) -> discord.Embed:
    """Constructs the interactive /quiz question embed."""
    qs = sess["questions"]
    total = len(qs)
    idx = max(0, min(q_idx, total - 1))
    q = qs[idx]

    answered = sum(1 for item in qs if item.get("user_answer") is not None)
    correct = sum(1 for item in qs if item.get("is_correct") is True)

    opts = "\n".join(q["options"])
    feedback = ""
    if q.get("user_answer"):
        if q.get("is_correct"):
            feedback = f"\n\n`✓ correct` · {q['explanation']}"
        else:
            feedback = (
                f"\n\n`✗ incorrect` (answer: `{q['correct_option']}`) · {q['explanation']}\n"
                f"*logged to #mistakes*"
            )

    embed = discord.Embed(
        description=(
            f"**◈  neet practice · {sess['subject'].lower()} · {sess['chapter']}**\n"
            f"`q {idx + 1}/{total}`   ·   `subtopic: {q['subtopic'].lower()}`   ·   `score {correct}/{answered}`\n\n"
            f"**{idx + 1}. {q['question']}**\n\n"
            f"{opts}"
            f"{feedback}"
        ),
        color=ACCENT_COLOR,
    )
    embed.set_footer(text="dex xp awarded on each answer · missed questions auto-log to #mistakes")
    return embed


# ==============================================================================
# 6. PERSISTENT DISCORD UI VIEWS (STRICTLY LOCKED TO ALLOWED_USER_ID)
# ==============================================================================


class SubjectSelect(discord.ui.Select):
    """Subject dropdown for #chapters (Biology, Physics, Chemistry)."""

    def __init__(self, parent_view: "ChaptersView"):
        options = [
            discord.SelectOption(label="biology", value="Biology", description="class 11 & 12 biology chapters"),
            discord.SelectOption(label="physics", value="Physics", description="class 11 & 12 physics chapters"),
            discord.SelectOption(label="chemistry", value="Chemistry", description="class 11 & 12 chemistry chapters"),
        ]
        super().__init__(
            placeholder="select subject...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="grindcore_chapters_subject_select",
        )
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction) -> None:
        chosen_subject = self.values[0]
        self.parent_view.bot.db.set_state("chapters_subject", chosen_subject)
        self.parent_view.bot.db.set_state("chapters_page", "0")
        embed, _, _, _ = build_chapters_embed(
            self.parent_view.bot.db, subject=chosen_subject, page=0
        )
        await interaction.response.edit_message(embed=embed, view=self.parent_view)


class ChaptersView(discord.ui.View):
    """Persistent paginated view for #chapters with Subject Select + Prev/Next buttons."""

    def __init__(self, bot: "GrindCoreBot"):
        super().__init__(timeout=None)
        self.bot = bot
        self.add_item(SubjectSelect(self))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != ALLOWED_USER_ID:
            await interaction.response.send_message(
                "locked to owner.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(
        label="prev",
        style=discord.ButtonStyle.secondary,
        custom_id="grindcore_chapters_prev",
        row=1,
    )
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        subj = self.bot.db.get_state("chapters_subject", "Biology") or "Biology"
        cur_page = self.bot.db.get_int_state("chapters_page", 0) or 0
        chapters = self.bot.db.get_chapters_by_subject(subj)
        total_pages = max(1, (len(chapters) + 5) // 6)
        new_page = (cur_page - 1) % total_pages

        self.bot.db.set_state("chapters_page", str(new_page))
        embed, _, safe_page, _ = build_chapters_embed(self.bot.db, subject=subj, page=new_page)
        self.bot.db.set_state("chapters_page", str(safe_page))
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="next",
        style=discord.ButtonStyle.secondary,
        custom_id="grindcore_chapters_next",
        row=1,
    )
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        subj = self.bot.db.get_state("chapters_subject", "Biology") or "Biology"
        cur_page = self.bot.db.get_int_state("chapters_page", 0) or 0
        chapters = self.bot.db.get_chapters_by_subject(subj)
        total_pages = max(1, (len(chapters) + 5) // 6)
        new_page = (cur_page + 1) % total_pages

        self.bot.db.set_state("chapters_page", str(new_page))
        embed, _, safe_page, _ = build_chapters_embed(self.bot.db, subject=subj, page=new_page)
        self.bot.db.set_state("chapters_page", str(safe_page))
        await interaction.response.edit_message(embed=embed, view=self)


class QuizView(discord.ui.View):
    """Interactive A/B/C/D and navigation controls for /quiz."""

    def __init__(self, bot: "GrindCoreBot", session_id: int, q_idx: int = 0):
        super().__init__(timeout=900)
        self.bot = bot
        self.session_id = session_id
        self.q_idx = q_idx

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != ALLOWED_USER_ID:
            await interaction.response.send_message("locked to owner.", ephemeral=True)
            return False
        return True

    async def _submit_choice(self, interaction: discord.Interaction, letter: str) -> None:
        await interaction.response.defer()
        sess, first_attempt, is_correct = self.bot.db.answer_quiz_question(
            self.session_id, self.q_idx, letter
        )
        if not sess:
            return

        if first_attempt:
            subj = sess["subject"]
            d_bio = 1 if subj == "Biology" else 0
            d_phy = 1 if subj == "Physics" else 0
            d_chem = 1 if subj == "Chemistry" else 0
            xp_add = 4 if is_correct else 2
            self.bot.db.apply_progress(
                xp_gain=xp_add,
                coins_gain=1,
                d_dex=1,
                d_bio=d_bio,
                d_phy=d_phy,
                d_chem=d_chem,
            )

            if not is_correct:
                q_obj = sess["questions"][self.q_idx]
                mistake_note = (
                    f"[{q_obj['subtopic']}] {q_obj['question'][:140]} "
                    f"(chose {letter}, ans {q_obj['correct_option']})"
                )
                mid = self.bot.db.add_mistake(
                    subject=subj,
                    chapter=sess["chapter"],
                    note=mistake_note,
                    source=f"quiz #{self.session_id}",
                )
                await self.bot.post_mistake(
                    mid, subj, sess["chapter"], mistake_note, f"quiz #{self.session_id}"
                )

            await self.bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

        embed = build_quiz_embed(sess, self.q_idx)
        await interaction.edit_original_response(embed=embed, view=self)

    @discord.ui.button(label="A", style=discord.ButtonStyle.secondary, row=0)
    async def btn_a(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._submit_choice(interaction, "A")

    @discord.ui.button(label="B", style=discord.ButtonStyle.secondary, row=0)
    async def btn_b(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._submit_choice(interaction, "B")

    @discord.ui.button(label="C", style=discord.ButtonStyle.secondary, row=0)
    async def btn_c(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._submit_choice(interaction, "C")

    @discord.ui.button(label="D", style=discord.ButtonStyle.secondary, row=0)
    async def btn_d(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._submit_choice(interaction, "D")

    @discord.ui.button(label="prev", style=discord.ButtonStyle.primary, row=1)
    async def btn_prev(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        sess = self.bot.db.get_quiz_session(self.session_id)
        if not sess:
            return
        self.q_idx = max(0, self.q_idx - 1)
        await interaction.response.edit_message(
            embed=build_quiz_embed(sess, self.q_idx), view=self
        )

    @discord.ui.button(label="next", style=discord.ButtonStyle.primary, row=1)
    async def btn_next(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        sess = self.bot.db.get_quiz_session(self.session_id)
        if not sess:
            return
        self.q_idx = min(len(sess["questions"]) - 1, self.q_idx + 1)
        await interaction.response.edit_message(
            embed=build_quiz_embed(sess, self.q_idx), view=self
        )


# ==============================================================================
# 7. BOT CORE, STATE SYNCHRONIZATION & SCHEDULED TASKS
# ==============================================================================


class GrindCoreBot(commands.Bot):
    """Main single-user Discord bot managing channels, embeds, tasks, and Gemini tools."""

    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.voice_states = True
        intents.guilds = True

        super().__init__(command_prefix="!", intents=intents)
        self.db = StudyDatabase(DB_PATH)
        self.gemini = GeminiAssistant(GEMINI_API_KEY, GEMINI_MODEL)

    async def setup_hook(self) -> None:
        # Register persistent views so #chapters controls survive bot restarts
        self.add_view(ChaptersView(self))

        # Global single-user lock across all app commands
        async def owner_only_check(interaction: discord.Interaction) -> bool:
            if interaction.user.id != ALLOWED_USER_ID:
                if not interaction.response.is_done():
                    await interaction.response.send_message(
                        "access denied · locked to owner.", ephemeral=True
                    )
                return False
            return True

        self.tree.interaction_check = owner_only_check

        # Sync slash commands cleanly
        if GUILD_ID:
            guild_obj = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild_obj)
            synced = await self.tree.sync(guild=guild_obj)
            logger.info("Synced %d commands to guild %s", len(synced), GUILD_ID)
            if self.user:
                try:
                    await self.http.bulk_upsert_global_commands(self.user.id, [])
                except discord.HTTPException:
                    pass
        else:
            synced = await self.tree.sync()
            logger.info("Synced %d global commands", len(synced))

        if not self.daily_recap_task.is_running():
            self.daily_recap_task.start()

    async def on_ready(self) -> None:
        logger.info(
            "Online as %s (%s) | IST: %s",
            self.user,
            self.user.id if self.user else "?",
            now_ist().strftime("%Y-%m-%d %H:%M:%S"),
        )

    def _get_target_guild(self) -> Optional[discord.Guild]:
        if GUILD_ID:
            g = self.get_guild(GUILD_ID)
            if g:
                return g
        saved_gid = self.db.get_int_state("guild_id")
        if saved_gid:
            g = self.get_guild(saved_gid)
            if g:
                return g
        return self.guilds[0] if self.guilds else None

    async def sync_dashboards(
        self, refresh_status: bool = True, refresh_chapters: bool = True
    ) -> None:
        """
        Single-pipeline state sync: edits #status and #chapters embeds in place
        so dashboards always reflect the latest SQLite state without channel clutter.
        """
        guild = self._get_target_guild()
        if not guild:
            return

        if refresh_status:
            ch_id = self.db.get_int_state("ch_status")
            msg_id = self.db.get_int_state("msg_status")
            if ch_id:
                ch = guild.get_channel(ch_id)
                if isinstance(ch, discord.TextChannel):
                    embed = build_status_embed(self.db)
                    edited = False
                    if msg_id:
                        try:
                            msg = await ch.fetch_message(msg_id)
                            await msg.edit(embed=embed)
                            edited = True
                        except discord.NotFound:
                            pass
                        except discord.HTTPException as exc:
                            logger.warning("Failed editing #status: %s", exc)
                    if not edited:
                        new_msg = await ch.send(embed=embed)
                        self.db.set_state("msg_status", str(new_msg.id))

        if refresh_chapters:
            ch_id = self.db.get_int_state("ch_chapters")
            msg_id = self.db.get_int_state("msg_chapters")
            if ch_id:
                ch = guild.get_channel(ch_id)
                if isinstance(ch, discord.TextChannel):
                    subj = self.db.get_state("chapters_subject", "Biology") or "Biology"
                    page = self.db.get_int_state("chapters_page", 0) or 0
                    embed, _, safe_page, _ = build_chapters_embed(
                        self.db, subject=subj, page=page
                    )
                    self.db.set_state("chapters_page", str(safe_page))
                    view = ChaptersView(self)
                    edited = False
                    if msg_id:
                        try:
                            msg = await ch.fetch_message(msg_id)
                            await msg.edit(embed=embed, view=view)
                            edited = True
                        except discord.NotFound:
                            pass
                        except discord.HTTPException as exc:
                            logger.warning("Failed editing #chapters: %s", exc)
                    if not edited:
                        new_msg = await ch.send(embed=embed, view=view)
                        self.db.set_state("msg_chapters", str(new_msg.id))

    async def post_log(self, text: str) -> None:
        """Posts a concise, calm activity entry into #log."""
        guild = self._get_target_guild()
        if not guild:
            return
        ch_id = self.db.get_int_state("ch_log")
        if not ch_id:
            return
        ch = guild.get_channel(ch_id)
        if isinstance(ch, discord.TextChannel):
            stamp = now_ist().strftime("%H:%M ist")
            embed = discord.Embed(
                description=f"{text}\n`{stamp}`",
                color=ACCENT_COLOR,
            )
            await ch.send(embed=embed)

    async def post_mistake(
        self, mistake_id: int, subject: str, chapter: str, note: str, source: str
    ) -> None:
        """Posts a clean entry into #mistakes."""
        guild = self._get_target_guild()
        if not guild:
            return
        ch_id = self.db.get_int_state("ch_mistakes")
        if not ch_id:
            return
        ch = guild.get_channel(ch_id)
        if isinstance(ch, discord.TextChannel):
            embed = discord.Embed(
                description=(
                    f"**◈  mistake #{mistake_id} · {subject.lower()} · {chapter.lower()}**\n"
                    f"{note}\n"
                    f"`source: {source}` · `{now_ist().strftime('%d %b %H:%M ist')}`"
                ),
                color=ACCENT_COLOR,
            )
            await ch.send(embed=embed)

    async def post_recap_message(
        self, guild: discord.Guild, embed: discord.Embed
    ) -> bool:
        """
        Posts the daily recap into #recap using the configured webhook persona
        (display name + avatar URL) when available, falling back cleanly to bot embed.
        """
        ch_id = self.db.get_int_state("ch_recap")
        if not ch_id:
            return False
        ch = guild.get_channel(ch_id)
        if not isinstance(ch, discord.TextChannel):
            return False

        # Resolve persona display name and avatar URL
        persona_name = RECAP_WEBHOOK_NAME
        persona_avatar = RECAP_WEBHOOK_AVATAR
        owner = guild.get_member(ALLOWED_USER_ID)
        if not owner:
            try:
                owner = await guild.fetch_member(ALLOWED_USER_ID)
            except discord.HTTPException:
                owner = None

        if owner:
            if not persona_name:
                persona_name = owner.display_name
            if not persona_avatar:
                persona_avatar = owner.display_avatar.url
        if not persona_name:
            persona_name = "study recap"

        webhook_url = self.db.get_state("recap_webhook_url")
        if not webhook_url:
            try:
                hooks = await ch.webhooks()
                existing = next((h for h in hooks if h.name == "grind-core-recap"), None)
                if not existing:
                    existing = await ch.create_webhook(
                        name="grind-core-recap",
                        reason="Grind Core daily recap persona",
                    )
                webhook_url = existing.url
                self.db.set_state("recap_webhook_url", webhook_url)
            except (discord.Forbidden, discord.HTTPException) as exc:
                logger.warning("Webhook creation skipped in #recap: %s", exc)
                webhook_url = None

        if webhook_url:
            try:
                webhook = discord.Webhook.from_url(webhook_url, client=self)
                send_kwargs: Dict[str, Any] = {
                    "embed": embed,
                    "username": persona_name[:80],
                }
                if persona_avatar:
                    send_kwargs["avatar_url"] = persona_avatar
                await webhook.send(**send_kwargs)
                return True
            except (discord.NotFound, discord.HTTPException) as exc:
                logger.warning("Webhook post failed, falling back to channel.send: %s", exc)
                self.db.set_state("recap_webhook_url", None)

        await ch.send(embed=embed)
        return True

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        """Auto-tracks study time when joining/leaving 🎧 focus room."""
        if member.id != ALLOWED_USER_ID:
            return
        focus_vc_id = self.db.get_int_state("ch_focus_room")
        if not focus_vc_id:
            return

        joined = (after.channel is not None and after.channel.id == focus_vc_id) and (
            before.channel is None or before.channel.id != focus_vc_id
        )
        left = (before.channel is not None and before.channel.id == focus_vc_id) and (
            after.channel is None or after.channel.id != focus_vc_id
        )

        if joined:
            started, _ = self.db.start_focus(source="focus room")
            if started:
                await self.sync_dashboards(refresh_status=True, refresh_chapters=False)
        elif left:
            stopped = self.db.stop_focus()
            if stopped:
                mins, src = stopped
                if mins >= 1:
                    xp_gain = mins * 2
                    coins_gain = mins
                    end_gain = max(1, mins // 30)
                    res = self.db.apply_progress(
                        xp_gain=xp_gain,
                        coins_gain=coins_gain,
                        d_end=end_gain,
                        d_minutes=mins,
                    )
                    bonus_txt = " · `daily goals bonus!`" if res["goal_bonus_triggered"] else ""
                    await self.post_log(
                        f"**study** · `{mins}m` ({src}) · `+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{end_gain} end`{bonus_txt}"
                    )
                await self.sync_dashboards(refresh_status=True, refresh_chapters=False)

    @tasks.loop(time=time(hour=23, minute=55, second=0, tzinfo=IST))
    async def daily_recap_task(self) -> None:
        """Scheduled 23:55 IST daily recap post in #recap."""
        logger.info("Running scheduled 23:55 IST daily recap")
        recap_data = self.db.finalize_daily_recap(mark_recap_sent=True)
        guild = self._get_target_guild()
        if guild:
            embed = build_recap_embed(recap_data)
            await self.post_recap_message(guild, embed)
            await self.sync_dashboards(refresh_status=True, refresh_chapters=False)

    @daily_recap_task.before_loop
    async def before_daily_recap(self) -> None:
        await self.wait_until_ready()


bot = GrindCoreBot()


async def chapter_autocomplete(
    interaction: discord.Interaction, current: str
) -> List[app_commands.Choice[str]]:
    rows = bot.db.search_chapters(current)
    return [
        app_commands.Choice(
            name=f"{r['name']} ({r['subject'][:3].lower()} · cl {r['class_level']})"[:100],
            value=r["name"][:100],
        )
        for r in rows[:25]
    ]


# ==============================================================================
# 8. SLASH COMMANDS
# ==============================================================================


async def purge_channel_cleanly(channel: discord.TextChannel) -> None:
    """
    Deletes old messages in a managed channel cleanly:
    uses bulk purge for messages under 14 days old and falls back to individual
    deletion for any older messages.
    """
    try:
        await channel.purge(limit=100, bulk=True)
    except discord.HTTPException:
        pass

    async for msg in channel.history(limit=100):
        try:
            await msg.delete()
            await asyncio.sleep(0.35)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            continue


@bot.tree.command(
    name="setup_world",
    description="Set up the calm '◈ grind core' category, private channels, and live embeds.",
)
@app_commands.describe(
    reset_data="Optional: reset all SQLite study progress, chapters, and mistakes to zero (default: False)",
    include_voice="Optional: create the private '🎧 focus room' voice channel (default: True)",
)
async def setup_world_command(
    interaction: discord.Interaction,
    reset_data: Optional[bool] = False,
    include_voice: Optional[bool] = True,
):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    if not guild:
        await interaction.followup.send("run this command inside your server.", ephemeral=True)
        return

    owner = guild.get_member(ALLOWED_USER_ID)
    if not owner:
        try:
            owner = await guild.fetch_member(ALLOWED_USER_ID)
        except discord.HTTPException:
            owner = None

    if not owner:
        await interaction.followup.send(
            f"could not find `ALLOWED_USER_ID` (`{ALLOWED_USER_ID}`) in this server.",
            ephemeral=True,
        )
        return

    if reset_data:
        bot.db.reset_all_progress()

    bot.db.set_state("guild_id", str(guild.id))

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        owner: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            connect=True,
            speak=True,
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_messages=True,
            manage_channels=True,
            manage_webhooks=True,
            embed_links=True,
            connect=True,
        ),
    }

    category = discord.utils.get(guild.categories, name=CATEGORY_NAME)
    if not category:
        category = await guild.create_category(
            name=CATEGORY_NAME,
            overwrites=overwrites,
            reason="Grind Core setup",
        )
    else:
        await category.edit(overwrites=overwrites)

    channels_map: Dict[str, discord.TextChannel] = {}
    for ch_name in MANAGED_TEXT_CHANNELS:
        ch = discord.utils.get(category.text_channels, name=ch_name)
        if not ch:
            ch = await guild.create_text_channel(
                name=ch_name,
                category=category,
                overwrites=overwrites,
                reason="Grind Core setup",
            )
        else:
            await ch.edit(overwrites=overwrites)

        await purge_channel_cleanly(ch)
        bot.db.set_state(f"ch_{ch_name}", str(ch.id))
        channels_map[ch_name] = ch

    if include_voice:
        vc = discord.utils.get(category.voice_channels, name=VOICE_CHANNEL_NAME)
        if not vc:
            vc = await guild.create_voice_channel(
                name=VOICE_CHANNEL_NAME,
                category=category,
                overwrites=overwrites,
                reason="Grind Core setup",
            )
        else:
            await vc.edit(overwrites=overwrites)
        bot.db.set_state("ch_focus_room", str(vc.id))

    # Post fresh #status embed
    status_msg = await channels_map["status"].send(embed=build_status_embed(bot.db))
    bot.db.set_state("msg_status", str(status_msg.id))

    # Post fresh #chapters embed with persistent view
    subj = bot.db.get_state("chapters_subject", "Biology") or "Biology"
    page = bot.db.get_int_state("chapters_page", 0) or 0
    chap_embed, _, safe_page, _ = build_chapters_embed(bot.db, subject=subj, page=page)
    bot.db.set_state("chapters_page", str(safe_page))
    chap_msg = await channels_map["chapters"].send(
        embed=chap_embed, view=ChaptersView(bot)
    )
    bot.db.set_state("msg_chapters", str(chap_msg.id))

    # Prepare #recap webhook persona
    bot.db.set_state("recap_webhook_url", None)
    try:
        hooks = await channels_map["recap"].webhooks()
        existing_hook = next((h for h in hooks if h.name == "grind-core-recap"), None)
        if not existing_hook:
            existing_hook = await channels_map["recap"].create_webhook(
                name="grind-core-recap",
                reason="Grind Core daily recap persona",
            )
        bot.db.set_state("recap_webhook_url", existing_hook.url)
    except (discord.Forbidden, discord.HTTPException):
        pass

    reset_note = " · database reset to clean slate" if reset_data else ""
    await interaction.followup.send(
        f"**◈ grind core ready**{reset_note}\n"
        f"channels configured: `#status`, `#log`, `#chapters`, `#mistakes`, `#recap`"
        + (f", `{VOICE_CHANNEL_NAME}`" if include_voice else ""),
        ephemeral=True,
    )


@bot.tree.command(
    name="goals",
    description="Set custom daily study targets (minutes, Bio/Physics/Chem MCQs, topics).",
)
@app_commands.describe(
    minutes="Daily study minutes target",
    bio_mcqs="Daily Biology MCQ target",
    physics_mcqs="Daily Physics MCQ target",
    chem_mcqs="Daily Chemistry MCQ target",
    topics="Daily topics/revisions target",
)
async def goals_command(
    interaction: discord.Interaction,
    minutes: Optional[app_commands.Range[int, 10, 1440]] = None,
    bio_mcqs: Optional[app_commands.Range[int, 0, 2000]] = None,
    physics_mcqs: Optional[app_commands.Range[int, 0, 2000]] = None,
    chem_mcqs: Optional[app_commands.Range[int, 0, 2000]] = None,
    topics: Optional[app_commands.Range[int, 1, 50]] = None,
):
    await interaction.response.defer(ephemeral=True)
    g = bot.db.update_daily_targets(
        minutes=int(minutes) if minutes is not None else None,
        bio_mcqs=int(bio_mcqs) if bio_mcqs is not None else None,
        phy_mcqs=int(physics_mcqs) if physics_mcqs is not None else None,
        chem_mcqs=int(chem_mcqs) if chem_mcqs is not None else None,
        topics=int(topics) if topics is not None else None,
    )
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)
    await interaction.followup.send(
        "**daily targets updated**\n"
        f"`study` `{g['target_minutes']}m` · "
        f"`bio` `{g['target_bio_mcqs']}` · "
        f"`phy` `{g['target_phy_mcqs']}` · "
        f"`chem` `{g['target_chem_mcqs']}` · "
        f"`topics` `{g['target_topics']}`",
        ephemeral=True,
    )


@bot.tree.command(
    name="check",
    description="Toggle a revision stage (notes, topics, mcqs, mistakes, revised) on a chapter.",
)
@app_commands.describe(
    chapter="Chapter name",
    stage="Stage to toggle",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    stage=[
        app_commands.Choice(name="notes", value="notes"),
        app_commands.Choice(name="topics", value="topics"),
        app_commands.Choice(name="mcqs", value="mcqs"),
        app_commands.Choice(name="mistakes", value="mistakes"),
        app_commands.Choice(name="revised", value="revised"),
    ]
)
async def check_command(
    interaction: discord.Interaction,
    chapter: str,
    stage: app_commands.Choice[str],
):
    await interaction.response.defer(ephemeral=True)
    ok, summary, meta = bot.db.toggle_chapter_stage(chapter, stage.value)
    if not ok or not meta:
        await interaction.followup.send(summary, ephemeral=True)
        return

    turned_on = meta["turned_on"]
    st = meta["stage"]
    chap_row = meta["chapter"]

    if turned_on:
        d_int = 2 if st in ("notes", "topics") else 0
        d_dex = 2 if st == "mcqs" else 0
        d_wis = 2 if st in ("mistakes", "revised") else 0
        res = bot.db.apply_progress(
            xp_gain=60,
            coins_gain=25,
            d_int=d_int,
            d_dex=d_dex,
            d_wis=d_wis,
        )
        reward_str = f" · `+{res['xp_added']} xp` · `+{res['coins_added']} coins`"
    else:
        reward_str = ""

    # Jump #chapters view to the updated chapter's subject and page
    subj = chap_row["subject"]
    all_subj_chaps = bot.db.get_chapters_by_subject(subj)
    idx = next((i for i, c in enumerate(all_subj_chaps) if c["id"] == chap_row["id"]), 0)
    target_page = idx // 6
    bot.db.set_state("chapters_subject", subj)
    bot.db.set_state("chapters_page", str(target_page))

    await bot.sync_dashboards(refresh_status=True, refresh_chapters=True)
    await bot.post_log(f"**check** · {summary}{reward_str}")
    await interaction.followup.send(f"{summary}{reward_str}", ephemeral=True)


@bot.tree.command(
    name="study",
    description="Log focused study minutes (+END, proportional XP & Coins).",
)
@app_commands.describe(
    minutes="Minutes studied",
    note="Optional subject or focus note",
)
async def study_command(
    interaction: discord.Interaction,
    minutes: app_commands.Range[int, 1, 1200],
    note: Optional[str] = None,
):
    await interaction.response.defer(ephemeral=True)
    mins = int(minutes)
    xp_gain = mins * 2
    coins_gain = mins
    end_gain = max(1, mins // 30)

    res = bot.db.apply_progress(
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_end=end_gain,
        d_minutes=mins,
    )
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

    note_tag = f" ({note.strip()})" if note else ""
    bonus_tag = " · `daily goals bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**study** · `{mins}m`{note_tag} · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{end_gain} end`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_log(msg)
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(
    name="mcq",
    description="Log solved MCQs for Biology, Physics, or Chemistry (+DEX, proportional XP & Coins).",
)
@app_commands.describe(
    subject="Biology, Physics, or Chemistry",
    count="Number of MCQs solved",
    chapter="Optional chapter name",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology", value="Biology"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ]
)
async def mcq_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    count: app_commands.Range[int, 1, 2000],
    chapter: Optional[str] = None,
):
    await interaction.response.defer(ephemeral=True)
    subj = subject.value
    n = int(count)

    # Proportional XP weighted by problem complexity
    xp_rate = 1.0 if subj == "Biology" else (2.0 if subj == "Physics" else 1.5)
    xp_gain = max(1, int(round(n * xp_rate)))
    coins_gain = max(1, n // 2)
    dex_gain = max(1, n // 20)

    res = bot.db.apply_progress(
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_dex=dex_gain,
        d_bio=n if subj == "Biology" else 0,
        d_phy=n if subj == "Physics" else 0,
        d_chem=n if subj == "Chemistry" else 0,
    )
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

    chap_tag = f" · `{chapter.strip().lower()}`" if chapter else ""
    bonus_tag = " · `daily goals bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**mcq** · `{subj.lower()}` (`+{n}`){chap_tag} · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{dex_gain} dex`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_log(msg)
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(
    name="topic",
    description="Log a completed concept, short note, or revision topic (+INT or +WIS).",
)
@app_commands.describe(
    subject="Biology, Physics, or Chemistry",
    chapter="Chapter name",
    topic="Topic or subtopic covered",
    kind="Concept/short notes (+INT) or revision (+WIS)",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology", value="Biology"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ],
    kind=[
        app_commands.Choice(name="concept / short notes (+int)", value="concept"),
        app_commands.Choice(name="revision (+wis)", value="revision"),
    ],
)
async def topic_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
    topic: str,
    kind: app_commands.Choice[str],
):
    await interaction.response.defer(ephemeral=True)
    is_concept = kind.value == "concept"
    d_int = 2 if is_concept else 0
    d_wis = 0 if is_concept else 2
    stat_txt = "+2 int" if is_concept else "+2 wis"

    res = bot.db.apply_progress(
        xp_gain=90 if is_concept else 80,
        coins_gain=40,
        d_int=d_int,
        d_wis=d_wis,
        d_topics=1,
    )
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

    bonus_tag = " · `daily goals bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**topic** · `{subject.value.lower()}` · `{chapter.strip().lower()}` — `{topic.strip()}` · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `{stat_txt}`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_log(msg)
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(
    name="test",
    description="Log test results (+WIS) and record wrong topics into #mistakes.",
)
@app_commands.describe(
    name="Test name",
    score="Marks scored",
    max_score="Total marks",
    wrong_topics="Comma-separated wrong topics/subtopics (or 'none')",
)
async def test_command(
    interaction: discord.Interaction,
    name: str,
    score: int,
    max_score: app_commands.Range[int, 1, 2000],
    wrong_topics: str,
):
    await interaction.response.defer(ephemeral=True)
    pct = round((score / max_score) * 100, 1)
    prof = bot.db.get_profile()
    is_exam = prof.get("mode") == "exam"

    xp_gain = max(100, int(round(pct * (4.0 if is_exam else 3.0))))
    coins_gain = max(50, int(round(pct * 1.5)))
    wis_gain = 4 if is_exam else 2

    res = bot.db.apply_progress(
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_wis=wis_gain,
        d_int=1,
    )

    wrong_items = [
        w.strip()
        for w in wrong_topics.split(",")
        if w.strip() and w.strip().lower() not in ("none", "nil", "-")
    ]
    for item in wrong_items:
        mid = bot.db.add_mistake(
            subject="Mixed",
            chapter=name.strip().lower(),
            note=item,
            source=f"test: {name.strip()}",
        )
        await bot.post_mistake(mid, "Mixed", name.strip().lower(), item, f"test: {name.strip()}")

    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**test** · `{name.strip()}` (`{score}/{max_score}` · `{pct}%`) · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{wis_gain} wis` · "
        f"`{len(wrong_items)}` logged to `#mistakes`{lvl_tag}"
    )
    await bot.post_log(msg)
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(
    name="shield",
    description="Activate a 24h rest/test shield for today (max 2 per rolling 7 days).",
)
async def shield_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    ok, msg = bot.db.activate_shield()
    if ok:
        await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)
        await bot.post_log(f"**shield** · {msg}")
    await interaction.followup.send(msg, ephemeral=True)


@bot.tree.command(
    name="mode",
    description="Switch profile mode between standard prep and exam mode.",
)
@app_commands.choices(
    mode=[
        app_commands.Choice(name="standard", value="standard"),
        app_commands.Choice(name="exam", value="exam"),
    ]
)
async def mode_command(interaction: discord.Interaction, mode: app_commands.Choice[str]):
    await interaction.response.defer(ephemeral=True)
    new_mode = bot.db.set_mode(mode.value)
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)
    await bot.post_log(f"**mode** · switched to `{new_mode}`")
    await interaction.followup.send(f"mode set to `{new_mode}`.", ephemeral=True)


@bot.tree.command(
    name="quiz",
    description="Generate 10-20 NEET-level MCQs via Gemini, earn DEX XP, and auto-log misses.",
)
@app_commands.describe(
    subject="Bio, Physics, or Chem",
    chapter="NEET chapter name",
    count="Number of MCQs (10 to 20)",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Bio", value="Bio"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chem", value="Chem"),
    ]
)
async def quiz_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
    count: app_commands.Range[int, 10, 20],
):
    await interaction.response.defer(ephemeral=True)
    canon_subj = normalize_subject(subject.value)
    matched = bot.db.resolve_chapter(chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()

    questions, err = await bot.gemini.generate_quiz(canon_subj, chap_name, int(count))
    if err or not questions:
        await interaction.followup.send(err or "failed to generate quiz.", ephemeral=True)
        return

    session_id = bot.db.save_quiz_session(canon_subj, chap_name, questions)
    sess = bot.db.get_quiz_session(session_id)
    embed = build_quiz_embed(sess, 0)
    view = QuizView(bot, session_id=session_id, q_idx=0)
    await interaction.followup.send(embed=embed, view=view, ephemeral=True)


@bot.tree.command(
    name="analyze",
    description="Analyze practice or test mistakes via Gemini for Strength & Focus areas (+WIS XP).",
)
@app_commands.describe(
    chapter="Chapter name",
    details="Summary of mistakes, weak subtopics, or practice performance",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
async def analyze_command(
    interaction: discord.Interaction,
    chapter: str,
    details: str,
):
    await interaction.response.defer(ephemeral=True)
    matched = bot.db.resolve_chapter(chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()

    report, err = await bot.gemini.analyze_chapter(chap_name, details)
    if err or not report:
        await interaction.followup.send(err or "analysis failed.", ephemeral=True)
        return

    prof = bot.db.get_profile()
    is_exam = prof.get("mode") == "exam"
    wis_gain = 3 if is_exam else 2
    res = bot.db.apply_progress(
        xp_gain=100 if is_exam else 75,
        coins_gain=35,
        d_wis=wis_gain,
    )
    await bot.sync_dashboards(refresh_status=True, refresh_chapters=False)

    strengths = "\n".join(f"· {s}" for s in report.strength_areas) or "· none noted"
    focus = "\n".join(f"· {f}" for f in report.focus_areas) or "· none noted"
    tips = "\n".join(f"· {t}" for t in report.revision_tips) or "· review ncert examples"

    embed = discord.Embed(
        description=(
            f"**◈  analysis · {chap_name}**\n"
            f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{wis_gain} wis`"
        ),
        color=ACCENT_COLOR,
    )
    embed.add_field(name="strength areas", value=strengths, inline=False)
    embed.add_field(name="focus areas", value=focus, inline=False)
    embed.add_field(name="next revision steps", value=tips, inline=False)

    await bot.post_log(f"**analyze** · `{chap_name}` · `+{res['xp_added']} xp` · `+{wis_gain} wis`")
    await interaction.followup.send(embed=embed, ephemeral=True)


@bot.tree.command(
    name="recap",
    description="Post an on-demand daily recap summary into #recap.",
)
async def recap_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    recap_data = bot.db.finalize_daily_recap(mark_recap_sent=False)
    embed = build_recap_embed(recap_data)

    posted = False
    if interaction.guild:
        posted = await bot.post_recap_message(interaction.guild, embed)

    status_note = "posted to `#recap`." if posted else "previewed below (run `/setup_world` to link `#recap`)."
    await interaction.followup.send(content=status_note, embed=embed, ephemeral=True)


@bot.tree.error
async def on_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    if isinstance(error, app_commands.CheckFailure):
        return
    logger.error("Slash command error: %s\n%s", error, traceback.format_exc())
    text = f"error: `{error}`"
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.send_message(text, ephemeral=True)


# ==============================================================================
# 9. ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    start_keep_alive_server()
    bot.run(DISCORD_TOKEN)