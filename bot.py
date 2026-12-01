"""
NEET & JEE 2027 Aesthetic Study & Revision Bot (Multi-User Single-File Architecture)
===================================================================================
A calm, aesthetic, multi-user gamified NEET & JEE study tracker built with
discord.py (v2.7+), sqlite3 (study_rpg.db), google-genai, and an HTTP keep-alive
server (HEAD & GET) for Render + UptimeRobot.

Key Features:
1. Open Multi-Account & Study Buddy Support:
   - Works for all human members in your private Discord server (no user ID lock).
   - Each user runs `/setup_world` (choosing `exam: NEET` or `exam: JEE`) to
     generate their own private aesthetic category (`✦・<name>・neet/jee`),
     plus a shared `✧・study-lounge` (`✦・buddy-feed`, `⚔️・battle-arena`,
     `📝・quiz-arena`, `🤖・gemini-chat`, and `🎧・focus-room`).
   - Auto-recovers existing personal & shared channels/messages across Render
     container restarts so dashboards always stay in sync.
2. Channel-Visible Quizzes, Flashcards, Notes, Analysis & Live Gemini Chat:
   - `/quiz` launches directly in your quiz arena (`#📝・quiz-arena` or
     `#📝・quiz-arena-2`) with customizable batch size, focus (`All topics` /
     `Growth areas`), difficulty (`Easier` / `Standard` / `Harder`),
     `+ add questions`, `🃏 flashcards`, and `📖 study guide`.
   - `#🤖・gemini-chat` (and `@mentioning` the bot anywhere) answers NEET/JEE
     doubts and problem photos directly without slash commands.
3. Plain-English Stats, Separated Boards & 1-Tap Focus Toggle:
   - Clear stats: `concepts`, `stamina`, `accuracy`, and `mastery`.
   - Separated `#⸝⸝・<name>-profile` and `#⸝⸝・<name>-quests` with a 1-tap
     `⏱️ start / stop focus` toggle button right on the quest board.
4. 04:55 AM IST Reset & Automated Reports + 1v1 Study Battles:
   - Daily day-rollover & rest/shield check runs automatically at 04:55 AM IST.
   - Automated Daily, Weekly, Monthly, and Yearly reports post to `#⸝⸝・<name>-reports`.
   - `/battle` lets you and your study buddy race in focus minutes or solved MCQs.
"""

import os
import json
import asyncio
import sqlite3
import logging
import calendar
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
logger = logging.getLogger("StudySanctuary")

DISCORD_TOKEN = (os.getenv("DISCORD_TOKEN") or "").strip()
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash").strip()
GUILD_ID_RAW = (os.getenv("GUILD_ID") or "").strip()

if not DISCORD_TOKEN:
    raise RuntimeError(
        "Missing required environment variable: DISCORD_TOKEN. "
        "Please configure it in your .env file or hosting environment."
    )

GUILD_ID: Optional[int] = int(GUILD_ID_RAW) if GUILD_ID_RAW.isdigit() else None

IST = ZoneInfo("Asia/Kolkata")
DB_PATH = "study_rpg.db"
ACCENT_COLOR = 0x8BA89A  # Calm sage-mist aesthetic (NEET)
JEE_ACCENT_COLOR = 0x899BB5  # Calm slate-blue aesthetic (JEE)

RANK_TIERS: List[Tuple[int, str]] = [
    (1, "beginner"),
    (5, "consistent"),
    (12, "aspirant"),
    (22, "contender"),
    (35, "scholar"),
    (50, "top ranker"),
]

# Aesthetic channel names per student workspace
MANAGED_TEXT_CHANNELS = [
    "profile",
    "quests",
    "chapters",
    "mistakes",
    "study-log",
    "reports",
]
AESTHETIC_CHANNEL_LABELS = {
    "profile": "profile",
    "quests": "quests",
    "chapters": "chapters",
    "mistakes": "mistakes",
    "study-log": "logs",
    "reports": "reports",
}
SHARED_CATEGORY_NAME = "✧・study-lounge"
SHARED_VOICE_NAME = "🎧・focus-room"
SHARED_FEED_NAME = "✦・buddy-feed"
SHARED_ARENA_NAME = "⚔️・battle-arena"
SHARED_QUIZ_NAME = "📝・quiz-arena"
SHARED_GEMINI_CHAT_NAME = "🤖・gemini-chat"

# Pre-Seeded NEET & JEE Syllabus Chapters
# Tuple format: (exam_scope: 'BOTH'|'NEET'|'JEE', subject, class_level, chapter_name)
SYLLABUS_CHAPTERS: List[Tuple[str, str, int, str]] = [
    # --- BIOLOGY (NEET ONLY) — Class 11 (19) ---
    ("NEET", "Biology", 11, "the living world"),
    ("NEET", "Biology", 11, "biological classification"),
    ("NEET", "Biology", 11, "plant kingdom"),
    ("NEET", "Biology", 11, "animal kingdom"),
    ("NEET", "Biology", 11, "morphology of flowering plants"),
    ("NEET", "Biology", 11, "anatomy of flowering plants"),
    ("NEET", "Biology", 11, "structural organisation in animals"),
    ("NEET", "Biology", 11, "cell: the unit of life"),
    ("NEET", "Biology", 11, "biomolecules (biology)"),
    ("NEET", "Biology", 11, "cell cycle and cell division"),
    ("NEET", "Biology", 11, "photosynthesis in higher plants"),
    ("NEET", "Biology", 11, "respiration in plants"),
    ("NEET", "Biology", 11, "plant growth and development"),
    ("NEET", "Biology", 11, "breathing and exchange of gases"),
    ("NEET", "Biology", 11, "body fluids and circulation"),
    ("NEET", "Biology", 11, "excretory products and their elimination"),
    ("NEET", "Biology", 11, "locomotion and movement"),
    ("NEET", "Biology", 11, "neural control and coordination"),
    ("NEET", "Biology", 11, "chemical coordination and integration"),
    # --- BIOLOGY (NEET ONLY) — Class 12 (13) ---
    ("NEET", "Biology", 12, "sexual reproduction in flowering plants"),
    ("NEET", "Biology", 12, "human reproduction"),
    ("NEET", "Biology", 12, "reproductive health"),
    ("NEET", "Biology", 12, "principles of inheritance and variation"),
    ("NEET", "Biology", 12, "molecular basis of inheritance"),
    ("NEET", "Biology", 12, "evolution"),
    ("NEET", "Biology", 12, "human health and diseases"),
    ("NEET", "Biology", 12, "microbes in human welfare"),
    ("NEET", "Biology", 12, "biotechnology: principles and processes"),
    ("NEET", "Biology", 12, "biotechnology and its applications"),
    ("NEET", "Biology", 12, "organisms and populations"),
    ("NEET", "Biology", 12, "ecosystem"),
    ("NEET", "Biology", 12, "biodiversity and conservation"),
    # --- MATHEMATICS (JEE ONLY) — Class 11 (11) ---
    ("JEE", "Mathematics", 11, "sets, relations and functions"),
    ("JEE", "Mathematics", 11, "trigonometric functions"),
    ("JEE", "Mathematics", 11, "complex numbers and quadratic equations"),
    ("JEE", "Mathematics", 11, "linear inequalities"),
    ("JEE", "Mathematics", 11, "permutations and combinations"),
    ("JEE", "Mathematics", 11, "binomial theorem"),
    ("JEE", "Mathematics", 11, "sequences and series"),
    ("JEE", "Mathematics", 11, "straight lines"),
    ("JEE", "Mathematics", 11, "conic sections"),
    ("JEE", "Mathematics", 11, "limits and derivatives"),
    ("JEE", "Mathematics", 11, "statistics and probability (class 11)"),
    # --- MATHEMATICS (JEE ONLY) — Class 12 (12) ---
    ("JEE", "Mathematics", 12, "relations and functions (class 12)"),
    ("JEE", "Mathematics", 12, "inverse trigonometric functions"),
    ("JEE", "Mathematics", 12, "matrices"),
    ("JEE", "Mathematics", 12, "determinants"),
    ("JEE", "Mathematics", 12, "continuity and differentiability"),
    ("JEE", "Mathematics", 12, "applications of derivatives"),
    ("JEE", "Mathematics", 12, "integrals"),
    ("JEE", "Mathematics", 12, "applications of integrals"),
    ("JEE", "Mathematics", 12, "differential equations"),
    ("JEE", "Mathematics", 12, "vector algebra"),
    ("JEE", "Mathematics", 12, "three dimensional geometry"),
    ("JEE", "Mathematics", 12, "probability (class 12)"),
    # --- PHYSICS (BOTH NEET & JEE) — Class 11 (10) ---
    ("BOTH", "Physics", 11, "units and measurements"),
    ("BOTH", "Physics", 11, "kinematics"),
    ("BOTH", "Physics", 11, "laws of motion"),
    ("BOTH", "Physics", 11, "work, energy and power"),
    ("BOTH", "Physics", 11, "rotational motion"),
    ("BOTH", "Physics", 11, "gravitation"),
    ("BOTH", "Physics", 11, "properties of solids and liquids"),
    ("BOTH", "Physics", 11, "thermodynamics (physics)"),
    ("BOTH", "Physics", 11, "kinetic theory of gases"),
    ("BOTH", "Physics", 11, "oscillations and waves"),
    # --- PHYSICS (BOTH NEET & JEE) — Class 12 (10) ---
    ("BOTH", "Physics", 12, "electrostatics"),
    ("BOTH", "Physics", 12, "current electricity"),
    ("BOTH", "Physics", 12, "magnetic effects of current and magnetism"),
    ("BOTH", "Physics", 12, "electromagnetic induction and alternating currents"),
    ("BOTH", "Physics", 12, "electromagnetic waves"),
    ("BOTH", "Physics", 12, "optics (ray & wave)"),
    ("BOTH", "Physics", 12, "dual nature of matter and radiation"),
    ("BOTH", "Physics", 12, "atoms and nuclei"),
    ("BOTH", "Physics", 12, "electronic devices"),
    ("BOTH", "Physics", 12, "experimental skills"),
    # --- CHEMISTRY (BOTH NEET & JEE) — Class 11 (9) ---
    ("BOTH", "Chemistry", 11, "some basic concepts of chemistry"),
    ("BOTH", "Chemistry", 11, "structure of atom"),
    ("BOTH", "Chemistry", 11, "classification of elements and periodicity"),
    ("BOTH", "Chemistry", 11, "chemical bonding and molecular structure"),
    ("BOTH", "Chemistry", 11, "chemical thermodynamics"),
    ("BOTH", "Chemistry", 11, "equilibrium"),
    ("BOTH", "Chemistry", 11, "redox reactions"),
    ("BOTH", "Chemistry", 11, "organic chemistry: basic principles and techniques"),
    ("BOTH", "Chemistry", 11, "hydrocarbons"),
    # --- CHEMISTRY (BOTH NEET & JEE) — Class 12 (11) ---
    ("BOTH", "Chemistry", 12, "solutions"),
    ("BOTH", "Chemistry", 12, "electrochemistry"),
    ("BOTH", "Chemistry", 12, "chemical kinetics"),
    ("BOTH", "Chemistry", 12, "d- and f-block elements"),
    ("BOTH", "Chemistry", 12, "coordination compounds"),
    ("BOTH", "Chemistry", 12, "haloalkanes and haloarenes"),
    ("BOTH", "Chemistry", 12, "alcohols, phenols and ethers"),
    ("BOTH", "Chemistry", 12, "aldehydes, ketones and carboxylic acids"),
    ("BOTH", "Chemistry", 12, "amines"),
    ("BOTH", "Chemistry", 12, "biomolecules (chemistry)"),
    ("BOTH", "Chemistry", 12, "principles related to practical chemistry"),
]

STAGE_COLUMNS = ["notes", "topics", "mcqs", "mistakes", "revised"]


class KeepAliveHandler(BaseHTTPRequestHandler):
    """Lightweight HTTP endpoint supporting both GET and HEAD pings for Render + UptimeRobot."""

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"neet & jee study sanctuary bot is online.")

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


def study_day_ist_str(dt: Optional[datetime] = None) -> str:
    """
    Returns the logical study date in IST where the day resets at 04:55 AM IST.
    Any study done between 00:00 and 04:54 IST counts toward the previous night's
    late-night study session until the 04:55 AM IST rest/reset check.
    """
    current = dt or now_ist()
    shifted = current - timedelta(hours=4, minutes=55)
    return shifted.date().isoformat()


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


def normalize_subject(raw: str, exam_track: str = "NEET") -> str:
    """Normalizes subject input to canonical subject names."""
    s = raw.strip().lower()
    if s.startswith("bio"):
        return "Biology"
    if s.startswith("math"):
        return "Mathematics"
    if s.startswith("phy"):
        return "Physics"
    if s.startswith("chem"):
        return "Chemistry"
    if s in ("core", "primary"):
        return "Mathematics" if exam_track == "JEE" else "Biology"
    return raw.strip().capitalize()


def get_core_subject(exam_track: str) -> str:
    """Returns 'Biology' for NEET and 'Mathematics' for JEE."""
    return "Mathematics" if exam_track.upper() == "JEE" else "Biology"


def sanitize_channel_slug(name: str) -> str:
    """Converts a Discord display name into a clean, aesthetic lowercase slug."""
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in name)
    parts = [p for p in cleaned.split("-") if p]
    slug = "-".join(parts)[:18]
    return slug or "student"


# ==============================================================================
# 3. MULTI-USER SQLITE DATABASE MANAGER (study_rpg.db)
# ==============================================================================


class StudyDatabase:
    """Multi-user SQLite3 persistence layer for profiles, quests, chapters, logs, and reports."""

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

            cols = [
                r["name"]
                for r in cur.execute("PRAGMA table_info(chapters)").fetchall()
            ]
            if cols and "user_id" not in cols:
                logger.info("Migrating legacy single-user tables to multi-user schema...")
                for tbl in (
                    "chapters",
                    "mistakes",
                    "shield_logs",
                    "focus_timer",
                    "quiz_sessions",
                ):
                    cur.execute(f"DROP TABLE IF EXISTS {tbl}")

            # 1. Multi-User Study Profile
            cur.execute("""
                CREATE TABLE IF NOT EXISTS profile (
                    user_id INTEGER PRIMARY KEY,
                    exam_track TEXT DEFAULT 'NEET',
                    display_name TEXT DEFAULT 'student',
                    level INTEGER DEFAULT 1,
                    xp INTEGER DEFAULT 0,
                    coins INTEGER DEFAULT 0,
                    streak INTEGER DEFAULT 0,
                    stat_concepts INTEGER DEFAULT 10,
                    stat_stamina INTEGER DEFAULT 10,
                    stat_accuracy INTEGER DEFAULT 10,
                    stat_mastery INTEGER DEFAULT 10,
                    mode TEXT DEFAULT 'standard',
                    active_shield_date TEXT,
                    last_active_date TEXT,
                    last_recap_date TEXT
                )
            """)

            prof_cols = [
                r["name"]
                for r in cur.execute("PRAGMA table_info(profile)").fetchall()
            ]
            if "exam_track" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN exam_track TEXT DEFAULT 'NEET'")
            if "display_name" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN display_name TEXT DEFAULT 'student'")
            if "stat_concepts" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN stat_concepts INTEGER DEFAULT 10")
            if "stat_stamina" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN stat_stamina INTEGER DEFAULT 10")
            if "stat_accuracy" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN stat_accuracy INTEGER DEFAULT 10")
            if "stat_mastery" not in prof_cols:
                cur.execute("ALTER TABLE profile ADD COLUMN stat_mastery INTEGER DEFAULT 10")

            # 2. Customizable Daily Quests & Current-Day Counters
            cur.execute("""
                CREATE TABLE IF NOT EXISTS daily_goals (
                    user_id INTEGER PRIMARY KEY,
                    target_minutes INTEGER DEFAULT 240,
                    target_core_qs INTEGER DEFAULT 100,
                    target_phy_qs INTEGER DEFAULT 50,
                    target_chem_qs INTEGER DEFAULT 50,
                    target_topics INTEGER DEFAULT 2,
                    cur_minutes INTEGER DEFAULT 0,
                    cur_core_qs INTEGER DEFAULT 0,
                    cur_phy_qs INTEGER DEFAULT 0,
                    cur_chem_qs INTEGER DEFAULT 0,
                    cur_topics INTEGER DEFAULT 0,
                    goal_bonus_claimed INTEGER DEFAULT 0
                )
            """)

            dg_cols = [
                r["name"]
                for r in cur.execute("PRAGMA table_info(daily_goals)").fetchall()
            ]
            if "target_core_qs" not in dg_cols:
                cur.execute("ALTER TABLE daily_goals ADD COLUMN target_core_qs INTEGER DEFAULT 100")
                cur.execute("ALTER TABLE daily_goals ADD COLUMN target_phy_qs INTEGER DEFAULT 50")
                cur.execute("ALTER TABLE daily_goals ADD COLUMN target_chem_qs INTEGER DEFAULT 50")
                cur.execute("ALTER TABLE daily_goals ADD COLUMN cur_core_qs INTEGER DEFAULT 0")
                cur.execute("ALTER TABLE daily_goals ADD COLUMN cur_phy_qs INTEGER DEFAULT 0")
                cur.execute("ALTER TABLE daily_goals ADD COLUMN cur_chem_qs INTEGER DEFAULT 0")

            # 3. Per-User Chapters & 5-Stage Checklist
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chapters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    subject TEXT NOT NULL,
                    class_level INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    notes INTEGER DEFAULT 0,
                    topics INTEGER DEFAULT 0,
                    mcqs INTEGER DEFAULT 0,
                    mistakes INTEGER DEFAULT 0,
                    revised INTEGER DEFAULT 0,
                    updated_at TEXT,
                    UNIQUE(user_id, name)
                )
            """)

            # 4. Per-User Mistakes Log
            cur.execute("""
                CREATE TABLE IF NOT EXISTS mistakes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    subject TEXT NOT NULL,
                    chapter TEXT NOT NULL,
                    note TEXT NOT NULL,
                    source TEXT DEFAULT 'manual',
                    resolved INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # 5. Per-User Rolling 7-Day Shield Usage Log
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shield_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    used_at_iso TEXT NOT NULL,
                    covered_date TEXT NOT NULL
                )
            """)

            # 6. Per-User Active Focus Timer
            cur.execute("""
                CREATE TABLE IF NOT EXISTS focus_timer (
                    user_id INTEGER PRIMARY KEY,
                    started_at_iso TEXT NOT NULL,
                    source TEXT NOT NULL
                )
            """)

            # 7. Per-User Interactive Quiz Sessions
            cur.execute("""
                CREATE TABLE IF NOT EXISTS quiz_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    subject TEXT NOT NULL,
                    chapter TEXT NOT NULL,
                    questions_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            # 8. Historical Activity Ledger (Powers Daily, Weekly, Monthly, Yearly Reports)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    study_date TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    subject TEXT DEFAULT 'General',
                    minutes INTEGER DEFAULT 0,
                    questions INTEGER DEFAULT 0,
                    topics INTEGER DEFAULT 0,
                    tests INTEGER DEFAULT 0,
                    xp_earned INTEGER DEFAULT 0,
                    coins_earned INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # 9. Gamified 1v1 Study Battles (Challenger vs Opponent)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS battles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    challenger_id INTEGER NOT NULL,
                    opponent_id INTEGER NOT NULL,
                    battle_type TEXT NOT NULL,
                    target_amount INTEGER NOT NULL,
                    wager_coins INTEGER DEFAULT 50,
                    challenger_progress INTEGER DEFAULT 0,
                    opponent_progress INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'pending',
                    winner_id INTEGER,
                    channel_id INTEGER,
                    message_id INTEGER,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """)

            # 10. Channel & Message State Key-Value Store
            cur.execute("""
                CREATE TABLE IF NOT EXISTS bot_state (
                    key TEXT PRIMARY KEY,
                    val_text TEXT
                )
            """)

            conn.commit()

    def ensure_user(
        self,
        user_id: int,
        exam_track: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> None:
        """Creates a user profile, quest targets, and syllabus chapters if not present."""
        today_str = study_day_ist_str()
        now_iso = now_ist().isoformat()

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM profile WHERE user_id = ?", (user_id,)
            ).fetchone()

            if not existing:
                track = (exam_track or "NEET").upper()
                if track not in ("NEET", "JEE"):
                    track = "NEET"
                dname = (display_name or "student").strip()[:32]
                conn.execute(
                    """
                    INSERT INTO profile (
                        user_id, exam_track, display_name, level, xp, coins, streak,
                        stat_concepts, stat_stamina, stat_accuracy, stat_mastery,
                        mode, last_active_date
                    )
                    VALUES (?, ?, ?, 1, 0, 0, 0, 10, 10, 10, 10, 'standard', ?)
                    """,
                    (user_id, track, dname, today_str),
                )
                default_core = 60 if track == "JEE" else 100
                conn.execute(
                    """
                    INSERT INTO daily_goals (
                        user_id, target_minutes, target_core_qs, target_phy_qs, target_chem_qs, target_topics
                    )
                    VALUES (?, 240, ?, 50, 50, 2)
                    """,
                    (user_id, default_core),
                )
                self._seed_chapters_for_user(conn, user_id, track, now_iso)
                conn.commit()
            else:
                updates = []
                params: List[Any] = []
                if exam_track and exam_track.upper() in ("NEET", "JEE"):
                    updates.append("exam_track = ?")
                    params.append(exam_track.upper())
                if display_name:
                    updates.append("display_name = ?")
                    params.append(display_name.strip()[:32])
                if updates:
                    params.append(user_id)
                    conn.execute(
                        f"UPDATE profile SET {', '.join(updates)} WHERE user_id = ?",
                        params,
                    )
                    conn.commit()

                cnt = conn.execute(
                    "SELECT COUNT(*) AS c FROM chapters WHERE user_id = ?", (user_id,)
                ).fetchone()["c"]
                if cnt == 0:
                    track = (exam_track or existing["exam_track"] or "NEET").upper()
                    self._seed_chapters_for_user(conn, user_id, track, now_iso)
                    conn.commit()

    def _seed_chapters_for_user(
        self, conn: sqlite3.Connection, user_id: int, exam_track: str, now_iso: str
    ) -> None:
        track = exam_track.upper()
        for scope, subj, cls_lvl, chap_name in SYLLABUS_CHAPTERS:
            if scope == "BOTH" or scope == track:
                conn.execute(
                    """
                    INSERT INTO chapters (user_id, subject, class_level, name, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, name) DO NOTHING
                    """,
                    (user_id, subj, cls_lvl, chap_name, now_iso),
                )

    def reset_user_progress(
        self, user_id: int, exam_track: str = "NEET", display_name: str = "student"
    ) -> None:
        """Completely wipes a user's progress, logs, mistakes, and chapters, starting fresh from 0."""
        track = exam_track.upper() if exam_track.upper() in ("NEET", "JEE") else "NEET"
        with self._connect() as conn:
            conn.execute("DELETE FROM profile WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM daily_goals WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM chapters WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM mistakes WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM shield_logs WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM focus_timer WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM quiz_sessions WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM activity_logs WHERE user_id = ?", (user_id,))
            conn.execute(
                "DELETE FROM battles WHERE challenger_id = ? OR opponent_id = ?",
                (user_id, user_id),
            )
            conn.commit()

        self.ensure_user(user_id, exam_track=track, display_name=display_name)
        self.set_user_state(user_id, "chapters_subject", get_core_subject(track))
        self.set_user_state(user_id, "chapters_page", "0")

    def get_all_registered_users(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM profile ORDER BY user_id ASC").fetchall()
            return [dict(r) for r in rows]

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
            row = conn.execute(
                "SELECT val_text FROM bot_state WHERE key = ?", (key,)
            ).fetchone()
            return str(row["val_text"]) if row and row["val_text"] is not None else default

    def get_int_state(self, key: str, default: Optional[int] = None) -> Optional[int]:
        raw = self.get_state(key)
        if raw is None:
            return default
        try:
            return int(raw)
        except ValueError:
            return default

    def set_user_state(self, user_id: int, key: str, value: Optional[str]) -> None:
        self.set_state(f"u_{user_id}_{key}", value)

    def get_user_state(
        self, user_id: int, key: str, default: Optional[str] = None
    ) -> Optional[str]:
        return self.get_state(f"u_{user_id}_{key}", default)

    def get_user_int_state(
        self, user_id: int, key: str, default: Optional[int] = None
    ) -> Optional[int]:
        return self.get_int_state(f"u_{user_id}_{key}", default)

    # --- 04:55 AM IST Day Rollover & Rest Check ---

    def ensure_current_study_day(self, user_id: int) -> bool:
        """
        Rolls over daily quest counters automatically after the 04:55 AM IST reset boundary.
        Returns True if a rollover occurred during this check.
        """
        self.ensure_user(user_id)
        today_str = study_day_ist_str()

        with self._connect() as conn:
            prof = conn.execute(
                "SELECT * FROM profile WHERE user_id = ?", (user_id,)
            ).fetchone()
            if not prof:
                return False

            last_date = prof["last_active_date"]
            if last_date == today_str:
                return False

            prev_date_obj = datetime.fromisoformat(today_str).date() - timedelta(days=1)
            yesterday_str = prev_date_obj.isoformat()

            goals = conn.execute(
                "SELECT * FROM daily_goals WHERE user_id = ?", (user_id,)
            ).fetchone()

            was_shielded = prof["active_shield_date"] == last_date
            met_prev_goals = False
            if goals:
                met_prev_goals = (
                    goals["cur_minutes"] >= goals["target_minutes"]
                    and goals["cur_core_qs"] >= goals["target_core_qs"]
                    and goals["cur_phy_qs"] >= goals["target_phy_qs"]
                    and goals["cur_chem_qs"] >= goals["target_chem_qs"]
                    and goals["cur_topics"] >= goals["target_topics"]
                )

            new_streak = int(prof["streak"])
            if last_date == yesterday_str and (was_shielded or met_prev_goals):
                if prof["last_recap_date"] != last_date:
                    new_streak += 1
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
                (new_streak, today_str, today_str, user_id),
            )
            conn.execute(
                """
                UPDATE daily_goals
                SET cur_minutes = 0,
                    cur_core_qs = 0,
                    cur_phy_qs = 0,
                    cur_chem_qs = 0,
                    cur_topics = 0,
                    goal_bonus_claimed = 0
                WHERE user_id = ?
                """,
                (user_id,),
            )
            conn.commit()
            return True

    # --- Profile, Quests & Proportional Rewards ---

    def get_profile(self, user_id: int) -> Dict[str, Any]:
        self.ensure_current_study_day(user_id)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM profile WHERE user_id = ?", (user_id,)
            ).fetchone()
            return dict(row)

    def get_goals(self, user_id: int) -> Dict[str, Any]:
        self.ensure_current_study_day(user_id)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM daily_goals WHERE user_id = ?", (user_id,)
            ).fetchone()
            return dict(row)

    def update_daily_targets(
        self,
        user_id: int,
        minutes: Optional[int] = None,
        core_qs: Optional[int] = None,
        phy_qs: Optional[int] = None,
        chem_qs: Optional[int] = None,
        topics: Optional[int] = None,
    ) -> Dict[str, Any]:
        self.ensure_current_study_day(user_id)
        cur = self.get_goals(user_id)
        new_mins = minutes if minutes is not None else cur["target_minutes"]
        new_core = core_qs if core_qs is not None else cur["target_core_qs"]
        new_phy = phy_qs if phy_qs is not None else cur["target_phy_qs"]
        new_chem = chem_qs if chem_qs is not None else cur["target_chem_qs"]
        new_topics = topics if topics is not None else cur["target_topics"]

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE daily_goals
                SET target_minutes = ?,
                    target_core_qs = ?,
                    target_phy_qs = ?,
                    target_chem_qs = ?,
                    target_topics = ?
                WHERE user_id = ?
                """,
                (new_mins, new_core, new_phy, new_chem, new_topics, user_id),
            )
            conn.commit()
        return self.get_goals(user_id)

    def set_mode(self, user_id: int, mode: str) -> str:
        self.ensure_user(user_id)
        clean = "exam" if mode.strip().lower() == "exam" else "standard"
        with self._connect() as conn:
            conn.execute(
                "UPDATE profile SET mode = ? WHERE user_id = ?",
                (clean, user_id),
            )
            conn.commit()
        return clean

    def are_all_goals_met(self, goals_row: Dict[str, Any]) -> bool:
        return (
            goals_row["cur_minutes"] >= goals_row["target_minutes"]
            and goals_row["cur_core_qs"] >= goals_row["target_core_qs"]
            and goals_row["cur_phy_qs"] >= goals_row["target_phy_qs"]
            and goals_row["cur_chem_qs"] >= goals_row["target_chem_qs"]
            and goals_row["cur_topics"] >= goals_row["target_topics"]
        )

    def record_activity(
        self,
        user_id: int,
        action_type: str,
        subject: str = "General",
        minutes: int = 0,
        questions: int = 0,
        topics: int = 0,
        tests: int = 0,
        xp_earned: int = 0,
        coins_earned: int = 0,
    ) -> None:
        """Logs every study action for Daily, Weekly, Monthly, and Yearly reports."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO activity_logs (
                    user_id, study_date, action_type, subject, minutes,
                    questions, topics, tests, xp_earned, coins_earned, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    study_day_ist_str(),
                    action_type,
                    subject,
                    minutes,
                    questions,
                    topics,
                    tests,
                    xp_earned,
                    coins_earned,
                    now_ist().isoformat(),
                ),
            )
            conn.commit()

    def apply_progress(
        self,
        user_id: int,
        xp_gain: int = 0,
        coins_gain: int = 0,
        d_concepts: int = 0,
        d_stamina: int = 0,
        d_accuracy: int = 0,
        d_mastery: int = 0,
        d_minutes: int = 0,
        d_core: int = 0,
        d_phy: int = 0,
        d_chem: int = 0,
        d_topics: int = 0,
        action_type: str = "study",
        subject: str = "General",
        tests_count: int = 0,
    ) -> Dict[str, Any]:
        """
        Atomically adds proportional XP, Coins, plain-English skills, and Daily Quest counters,
        and records the activity into `activity_logs` for reports.
        """
        self.ensure_current_study_day(user_id)
        prof = self.get_profile(user_id)
        goals = self.get_goals(user_id)

        new_cur_mins = max(0, goals["cur_minutes"] + d_minutes)
        new_cur_core = max(0, goals["cur_core_qs"] + d_core)
        new_cur_phy = max(0, goals["cur_phy_qs"] + d_phy)
        new_cur_chem = max(0, goals["cur_chem_qs"] + d_chem)
        new_cur_topics = max(0, goals["cur_topics"] + d_topics)

        updated_goals = dict(goals)
        updated_goals.update(
            {
                "cur_minutes": new_cur_mins,
                "cur_core_qs": new_cur_core,
                "cur_phy_qs": new_cur_phy,
                "cur_chem_qs": new_cur_chem,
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

        new_xp = int(prof["xp"]) + total_xp_added
        new_level = int(prof["level"])
        leveled_up = False

        while new_xp >= xp_for_next_level(new_level):
            new_xp -= xp_for_next_level(new_level)
            new_level += 1
            leveled_up = True

        new_coins = int(prof["coins"]) + total_coins_added

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE profile
                SET level = ?,
                    xp = ?,
                    coins = ?,
                    stat_concepts = MAX(1, stat_concepts + ?),
                    stat_stamina = MAX(1, stat_stamina + ?),
                    stat_accuracy = MAX(1, stat_accuracy + ?),
                    stat_mastery = MAX(1, stat_mastery + ?)
                WHERE user_id = ?
                """,
                (
                    new_level,
                    new_xp,
                    new_coins,
                    d_concepts,
                    d_stamina,
                    d_accuracy,
                    d_mastery,
                    user_id,
                ),
            )
            conn.execute(
                """
                UPDATE daily_goals
                SET cur_minutes = ?,
                    cur_core_qs = ?,
                    cur_phy_qs = ?,
                    cur_chem_qs = ?,
                    cur_topics = ?,
                    goal_bonus_claimed = ?
                WHERE user_id = ?
                """,
                (
                    new_cur_mins,
                    new_cur_core,
                    new_cur_phy,
                    new_cur_chem,
                    new_cur_topics,
                    new_bonus_claimed,
                    user_id,
                ),
            )
            conn.commit()

        total_qs = d_core + d_phy + d_chem
        if any([d_minutes, total_qs, d_topics, tests_count, total_xp_added]):
            self.record_activity(
                user_id=user_id,
                action_type=action_type,
                subject=subject,
                minutes=d_minutes,
                questions=total_qs,
                topics=d_topics,
                tests=tests_count,
                xp_earned=total_xp_added,
                coins_earned=total_coins_added,
            )

        battle_updates = self.advance_user_battles(
            user_id=user_id,
            add_minutes=d_minutes,
            add_questions=total_qs,
        )

        return {
            "xp_added": total_xp_added,
            "coins_added": total_coins_added,
            "leveled_up": leveled_up,
            "new_level": new_level,
            "goal_bonus_triggered": goal_bonus_triggered,
            "battle_updates": battle_updates,
        }

    # --- Gamified 1v1 Study Battles (With Coin Escrow) ---

    def create_battle(
        self,
        challenger_id: int,
        opponent_id: int,
        battle_type: str,
        target_amount: int,
        wager_coins: int = 50,
        duration_hours: int = 24,
    ) -> Tuple[Optional[int], Optional[str]]:
        """Creates a pending battle and escrows the challenger's coin stake if wager > 0."""
        c_prof = self.get_profile(challenger_id)
        if int(c_prof["coins"]) < wager_coins:
            return (
                None,
                f"you need `{wager_coins} coins` to place this wager (you currently have `{c_prof['coins']} coins`).",
            )

        now = now_ist()
        expires = now + timedelta(hours=duration_hours)
        with self._connect() as conn:
            if wager_coins > 0:
                conn.execute(
                    "UPDATE profile SET coins = coins - ? WHERE user_id = ?",
                    (wager_coins, challenger_id),
                )
            cur = conn.execute(
                """
                INSERT INTO battles (
                    challenger_id, opponent_id, battle_type, target_amount,
                    wager_coins, status, created_at, expires_at
                )
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    challenger_id,
                    opponent_id,
                    battle_type,
                    target_amount,
                    wager_coins,
                    now.isoformat(),
                    expires.isoformat(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid), None

    def get_battle(self, battle_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM battles WHERE id = ?", (battle_id,)
            ).fetchone()
            return dict(row) if row else None

    def accept_battle(
        self, battle_id: int, opponent_id: int
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        battle = self.get_battle(battle_id)
        if not battle:
            return None, "battle not found."
        if battle["status"] != "pending":
            return None, "this duel is no longer pending."
        if int(battle["opponent_id"]) != opponent_id:
            return None, "only the challenged player can accept this duel."

        wager = int(battle["wager_coins"])
        o_prof = self.get_profile(opponent_id)
        if int(o_prof["coins"]) < wager:
            return (
                None,
                f"you need `{wager} coins` to match this wager (you currently have `{o_prof['coins']} coins`).",
            )

        with self._connect() as conn:
            if wager > 0:
                conn.execute(
                    "UPDATE profile SET coins = coins - ? WHERE user_id = ?",
                    (wager, opponent_id),
                )
            conn.execute(
                "UPDATE battles SET status = 'active' WHERE id = ?",
                (battle_id,),
            )
            conn.commit()
        return self.get_battle(battle_id), None

    def decline_battle(self, battle_id: int) -> Optional[Dict[str, Any]]:
        battle = self.get_battle(battle_id)
        if not battle or battle["status"] != "pending":
            return None
        wager = int(battle["wager_coins"])
        c_id = int(battle["challenger_id"])
        with self._connect() as conn:
            if wager > 0:
                conn.execute(
                    "UPDATE profile SET coins = coins + ? WHERE user_id = ?",
                    (wager, c_id),
                )
            conn.execute(
                "UPDATE battles SET status = 'declined' WHERE id = ?",
                (battle_id,),
            )
            conn.commit()
        return self.get_battle(battle_id)

    def set_battle_message(
        self, battle_id: int, channel_id: int, message_id: int
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE battles SET channel_id = ?, message_id = ? WHERE id = ?",
                (channel_id, message_id, battle_id),
            )
            conn.commit()

    def get_user_battle_record(self, user_id: int) -> Tuple[int, int]:
        """Returns `(wins, losses)` from completed 1v1 study battles."""
        with self._connect() as conn:
            wins = conn.execute(
                "SELECT COUNT(*) AS c FROM battles WHERE status = 'completed' AND winner_id = ?",
                (user_id,),
            ).fetchone()["c"]
            losses = conn.execute(
                """
                SELECT COUNT(*) AS c FROM battles
                WHERE status = 'completed'
                  AND (challenger_id = ? OR opponent_id = ?)
                  AND winner_id IS NOT NULL
                  AND winner_id != ?
                """,
                (user_id, user_id, user_id),
            ).fetchone()["c"]
            return int(wins), int(losses)

    def advance_user_battles(
        self, user_id: int, add_minutes: int = 0, add_questions: int = 0
    ) -> List[Dict[str, Any]]:
        """Updates all active battles involving `user_id` and resolves victory if target is reached."""
        if add_minutes <= 0 and add_questions <= 0:
            return []

        now = now_ist()
        updated_battles: List[Dict[str, Any]] = []

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM battles
                WHERE status = 'active' AND (challenger_id = ? OR opponent_id = ?)
                """,
                (user_id, user_id),
            ).fetchall()

            for row in rows:
                b = dict(row)
                exp_dt = datetime.fromisoformat(b["expires_at"])
                if now > exp_dt:
                    c_prog = int(b["challenger_progress"])
                    o_prog = int(b["opponent_progress"])
                    win_id = None
                    if c_prog > o_prog:
                        win_id = int(b["challenger_id"])
                    elif o_prog > c_prog:
                        win_id = int(b["opponent_id"])
                    conn.execute(
                        "UPDATE battles SET status = 'completed', winner_id = ? WHERE id = ?",
                        (win_id, b["id"]),
                    )
                    conn.commit()
                    done_b = self.get_battle(int(b["id"]))
                    if done_b:
                        updated_battles.append(done_b)
                    continue

                delta = add_minutes if b["battle_type"] == "minutes" else add_questions
                if delta <= 0:
                    continue

                is_challenger = int(b["challenger_id"]) == user_id
                c_prog = int(b["challenger_progress"]) + (delta if is_challenger else 0)
                o_prog = int(b["opponent_progress"]) + (0 if is_challenger else delta)
                target = int(b["target_amount"])

                winner_id: Optional[int] = None
                new_status = "active"
                if c_prog >= target or o_prog >= target:
                    new_status = "completed"
                    winner_id = user_id

                conn.execute(
                    """
                    UPDATE battles
                    SET challenger_progress = ?,
                        opponent_progress = ?,
                        status = ?,
                        winner_id = ?
                    WHERE id = ?
                    """,
                    (c_prog, o_prog, new_status, winner_id, b["id"]),
                )

                if new_status == "completed" and winner_id is not None:
                    prize_xp = 200
                    prize_coins = int(b["wager_coins"]) * 2
                    w_prof = conn.execute(
                        "SELECT level, xp, coins FROM profile WHERE user_id = ?",
                        (winner_id,),
                    ).fetchone()
                    if w_prof:
                        w_xp = int(w_prof["xp"]) + prize_xp
                        w_lvl = int(w_prof["level"])
                        while w_xp >= xp_for_next_level(w_lvl):
                            w_xp -= xp_for_next_level(w_lvl)
                            w_lvl += 1
                        conn.execute(
                            "UPDATE profile SET level = ?, xp = ?, coins = ? WHERE user_id = ?",
                            (w_lvl, w_xp, int(w_prof["coins"]) + prize_coins, winner_id),
                        )

                conn.commit()
                refreshed = self.get_battle(int(b["id"]))
                if refreshed:
                    updated_battles.append(refreshed)

        return updated_battles

    # --- Shields (2/wk Rolling Limit) ---

    def get_shields_used_7d(self, user_id: int) -> int:
        cutoff = (now_ist() - timedelta(days=7)).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM shield_logs WHERE user_id = ? AND used_at_iso >= ?",
                (user_id, cutoff),
            ).fetchone()
            return int(row["cnt"])

    def activate_shield(self, user_id: int) -> Tuple[bool, str]:
        self.ensure_current_study_day(user_id)
        prof = self.get_profile(user_id)
        today_str = study_day_ist_str()

        if prof.get("active_shield_date") == today_str:
            return False, "rest shield is already active for today."

        used_7d = self.get_shields_used_7d(user_id)
        if used_7d >= 2:
            return False, "rolling 7-day shield limit reached (`2/2` used in the past 7 days)."

        with self._connect() as conn:
            conn.execute(
                "UPDATE profile SET active_shield_date = ? WHERE user_id = ?",
                (today_str, user_id),
            )
            conn.execute(
                "INSERT INTO shield_logs (user_id, used_at_iso, covered_date) VALUES (?, ?, ?)",
                (user_id, now_ist().isoformat(), today_str),
            )
            conn.commit()

        remaining = max(0, 2 - (used_7d + 1))
        return (
            True,
            f"rest / test shield activated for `{today_str}` (valid until 04:55 am ist) · `{remaining}/2` shields left this week.",
        )

    # --- Focus Timer (Quest Board Toggle Button OR Voice Channel) ---

    def get_active_focus(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM focus_timer WHERE user_id = ?", (user_id,)
            ).fetchone()
            return dict(row) if row else None

    def start_focus(self, user_id: int, source: str = "quest timer") -> Tuple[bool, str]:
        self.ensure_user(user_id)
        existing = self.get_active_focus(user_id)
        if existing:
            return False, existing["started_at_iso"]
        iso_now = now_ist().isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO focus_timer (user_id, started_at_iso, source) VALUES (?, ?, ?)",
                (user_id, iso_now, source),
            )
            conn.commit()
        return True, iso_now

    def stop_focus(self, user_id: int) -> Optional[Tuple[int, str]]:
        existing = self.get_active_focus(user_id)
        if not existing:
            return None
        started_dt = datetime.fromisoformat(existing["started_at_iso"])
        mins = max(0, int((now_ist() - started_dt).total_seconds() // 60))
        src = existing["source"]
        with self._connect() as conn:
            conn.execute("DELETE FROM focus_timer WHERE user_id = ?", (user_id,))
            conn.commit()
        return mins, src

    # --- Chapters & 5-Stage Checklist ---

    def get_chapters_by_subject(self, user_id: int, subject: str) -> List[Dict[str, Any]]:
        prof = self.get_profile(user_id)
        canon = normalize_subject(subject, prof.get("exam_track", "NEET"))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chapters WHERE user_id = ? AND LOWER(subject) = LOWER(?) ORDER BY id ASC",
                (user_id, canon),
            ).fetchall()
            return [dict(r) for r in rows]

    def search_chapters(self, user_id: int, query: str) -> List[Dict[str, Any]]:
        self.ensure_user(user_id)
        q = f"%{query.strip().lower()}%"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM chapters WHERE user_id = ? AND (LOWER(name) LIKE ? OR LOWER(subject) LIKE ?) ORDER BY id ASC LIMIT 25",
                (user_id, q, q),
            ).fetchall()
            return [dict(r) for r in rows]

    def resolve_chapter(self, user_id: int, query: str) -> Optional[Dict[str, Any]]:
        self.ensure_user(user_id)
        clean = query.strip()
        with self._connect() as conn:
            exact = conn.execute(
                "SELECT * FROM chapters WHERE user_id = ? AND LOWER(name) = LOWER(?)",
                (user_id, clean),
            ).fetchone()
            if exact:
                return dict(exact)
            partial = conn.execute(
                "SELECT * FROM chapters WHERE user_id = ? AND LOWER(name) LIKE ? ORDER BY id ASC LIMIT 1",
                (user_id, f"%{clean.lower()}%"),
            ).fetchone()
            return dict(partial) if partial else None

    def toggle_chapter_stage(
        self, user_id: int, chapter_query: str, stage: str
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        if stage not in STAGE_COLUMNS:
            return False, f"invalid stage `{stage}`.", None

        chap = self.resolve_chapter(user_id, chapter_query)
        if not chap:
            return False, f"chapter `{chapter_query}` not found in your syllabus.", None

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
        self, user_id: int, subject: str, chapter: str, note: str, source: str = "manual"
    ) -> int:
        prof = self.get_profile(user_id)
        canon = normalize_subject(subject, prof.get("exam_track", "NEET"))
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO mistakes (user_id, subject, chapter, note, source, resolved, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    user_id,
                    canon,
                    chapter.strip().lower(),
                    note.strip(),
                    source.strip(),
                    now_ist().isoformat(),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def get_open_mistake_count(self, user_id: int) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM mistakes WHERE user_id = ? AND resolved = 0",
                (user_id,),
            ).fetchone()
            return int(row["cnt"])

    def get_chapter_mistakes(self, user_id: int, chapter: str, limit: int = 8) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT note FROM mistakes
                WHERE user_id = ? AND LOWER(chapter) LIKE ?
                ORDER BY id DESC LIMIT ?
                """,
                (user_id, f"%{chapter.strip().lower()}%", limit),
            ).fetchall()
            return [r["note"] for r in rows]

    def save_quiz_session(
        self, user_id: int, subject: str, chapter: str, questions: List[Dict[str, Any]]
    ) -> int:
        prof = self.get_profile(user_id)
        canon = normalize_subject(subject, prof.get("exam_track", "NEET"))
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO quiz_sessions (user_id, subject, chapter, questions_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    canon,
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

    def append_quiz_questions(
        self, session_id: int, new_questions: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """Appends a newly generated batch of questions onto an existing quiz session."""
        sess = self.get_quiz_session(session_id)
        if not sess:
            return None
        combined = sess["questions"] + new_questions
        with self._connect() as conn:
            conn.execute(
                "UPDATE quiz_sessions SET questions_json = ? WHERE id = ?",
                (json.dumps(combined, ensure_ascii=False), session_id),
            )
            conn.commit()
        sess["questions"] = combined
        return sess

    # --- Automated Reports (Daily, Weekly, Monthly, Yearly) ---

    def build_period_report_data(
        self, user_id: int, period: Literal["daily", "weekly", "monthly", "yearly"]
    ) -> Dict[str, Any]:
        """Aggregates study minutes, questions, topics, tests, XP, and syllabus completion for any period."""
        self.ensure_current_study_day(user_id)
        prof = self.get_profile(user_id)
        goals = self.get_goals(user_id)
        today_date = datetime.fromisoformat(study_day_ist_str()).date()

        if period == "daily":
            start_date = today_date
            label = f"daily report · {today_date.isoformat()}"
        elif period == "weekly":
            start_date = today_date - timedelta(days=6)
            label = f"weekly report · {start_date.isoformat()} to {today_date.isoformat()}"
        elif period == "monthly":
            start_date = today_date.replace(day=1)
            label = f"monthly report · {today_date.strftime('%B %Y').lower()}"
        else:
            start_date = today_date.replace(month=1, day=1)
            label = f"yearly report · {today_date.year}"

        start_str = start_date.isoformat()
        end_str = today_date.isoformat()

        with self._connect() as conn:
            agg = conn.execute(
                """
                SELECT
                    COALESCE(SUM(minutes), 0) AS total_mins,
                    COALESCE(SUM(questions), 0) AS total_qs,
                    COALESCE(SUM(topics), 0) AS total_topics,
                    COALESCE(SUM(tests), 0) AS total_tests,
                    COALESCE(SUM(xp_earned), 0) AS total_xp,
                    COALESCE(SUM(coins_earned), 0) AS total_coins,
                    COUNT(DISTINCT study_date) AS active_days
                FROM activity_logs
                WHERE user_id = ? AND study_date >= ? AND study_date <= ?
                """,
                (user_id, start_str, end_str),
            ).fetchone()

            subj_rows = conn.execute(
                """
                SELECT subject,
                       COALESCE(SUM(minutes), 0) AS mins,
                       COALESCE(SUM(questions), 0) AS qs,
                       COALESCE(SUM(topics), 0) AS tops
                FROM activity_logs
                WHERE user_id = ? AND study_date >= ? AND study_date <= ?
                GROUP BY subject
                """,
                (user_id, start_str, end_str),
            ).fetchall()

            chap_rows = conn.execute(
                "SELECT subject, notes, topics, mcqs, mistakes, revised FROM chapters WHERE user_id = ?",
                (user_id,),
            ).fetchall()

        total_stages = max(1, len(chap_rows) * 5)
        done_stages = sum(sum(int(r[col]) for col in STAGE_COLUMNS) for r in chap_rows)
        syllabus_pct = int(round((done_stages / total_stages) * 100)) if chap_rows else 0

        return {
            "period": period,
            "label": label,
            "profile": prof,
            "goals": goals,
            "total_mins": int(agg["total_mins"]),
            "total_qs": int(agg["total_qs"]),
            "total_topics": int(agg["total_topics"]),
            "total_tests": int(agg["total_tests"]),
            "total_xp": int(agg["total_xp"]),
            "total_coins": int(agg["total_coins"]),
            "active_days": int(agg["active_days"]),
            "by_subject": [dict(r) for r in subj_rows],
            "syllabus_pct": syllabus_pct,
            "open_mistakes": self.get_open_mistake_count(user_id),
        }

    def finalize_daily_recap(
        self, user_id: int, mark_recap_sent: bool = True
    ) -> Dict[str, Any]:
        """Evaluates today's progress, updates streak if scheduled, and returns recap summary."""
        self.ensure_current_study_day(user_id)
        prof = self.get_profile(user_id)
        goals = self.get_goals(user_id)
        today_str = study_day_ist_str()

        shielded = prof.get("active_shield_date") == today_str
        all_met = self.are_all_goals_met(goals)
        already_recapped = prof.get("last_recap_date") == today_str

        new_streak = int(prof["streak"])
        if mark_recap_sent and not already_recapped:
            if all_met or shielded:
                new_streak = int(prof["streak"]) + 1
            else:
                new_streak = 0

            with self._connect() as conn:
                conn.execute(
                    "UPDATE profile SET streak = ?, last_recap_date = ? WHERE user_id = ?",
                    (new_streak, today_str, user_id),
                )
                conn.commit()

        return {
            "date_str": today_str,
            "profile": self.get_profile(user_id),
            "goals": self.get_goals(user_id),
            "all_met": all_met,
            "shielded": shielded,
            "streak": new_streak,
            "open_mistakes": self.get_open_mistake_count(user_id),
        }


# ==============================================================================
# 4. GEMINI AI HELPER (CONTEXT-AWARE STRUCTURED JSON OUTPUT & CHAT)
# ==============================================================================


class QuizQuestionSchema(BaseModel):
    question: str = Field(..., description="Concise exam-grade single-choice question")
    options: List[str] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Four options formatted strictly as 'A) ...', 'B) ...', 'C) ...', 'D) ...'",
    )
    correct_option: Literal["A", "B", "C", "D"] = Field(
        ..., description="Correct option letter: A, B, C, or D"
    )
    subtopic: str = Field(..., description="Specific subtopic tag")
    explanation: str = Field(..., description="Brief, clear explanation")


class QuizPayloadSchema(BaseModel):
    questions: List[QuizQuestionSchema]


class AnalysisPayloadSchema(BaseModel):
    strength_areas: List[str] = Field(
        ..., description="Specific concepts or subtopics the student demonstrated well"
    )
    focus_areas: List[str] = Field(
        ..., description="Specific weak subtopics, traps, or error patterns from the student's input"
    )
    revision_tips: List[str] = Field(
        ..., description="2-3 concrete, tailored next-step actions based directly on the student's details"
    )


class FlashcardItemSchema(BaseModel):
    front: str = Field(..., description="Concise question, term, or prompt on the front of the card")
    back: str = Field(..., description="Crisp, accurate answer, formula, or NCERT fact on the back")
    tag: str = Field(..., description="Short subtopic tag")


class FlashcardsPayloadSchema(BaseModel):
    cards: List[FlashcardItemSchema] = Field(
        ..., min_length=6, max_length=12, description="8-10 high-yield revision flashcards"
    )


class StudyGuidePayloadSchema(BaseModel):
    core_concepts: List[str] = Field(
        ..., description="4-6 high-yield core principles, reactions, or formulas"
    )
    exam_traps: List[str] = Field(
        ..., description="3-4 common NCERT exceptions, tricky signs, or frequent student mistakes"
    )
    quick_summary: List[str] = Field(
        ..., description="3-4 rapid last-minute bullet points for exam day recall"
    )


class GeminiAssistant:
    """Wrapper around `google-genai` SDK using structured Pydantic JSON schemas & multi-model fallback."""

    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash"):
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

    def _get_candidate_models(self) -> List[str]:
        """Returns prioritized active Gemini models, auto-skipping deprecated ones."""
        deprecated = {"gemini-2.5-flash-lite", "gemini-2.0-flash", "gemini-1.5-flash"}
        ordered: List[str] = []
        if self.model_name and self.model_name not in deprecated:
            ordered.append(self.model_name)
        for fallback in (
            "gemini-3.5-flash",
            "gemini-3-flash-preview",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
        ):
            if fallback not in ordered:
                ordered.append(fallback)
        return ordered

    async def _generate_json(
        self, prompt: str, schema_cls: type[BaseModel], temperature: float = 0.55
    ) -> Tuple[Optional[BaseModel], Optional[str]]:
        if not GENAI_AVAILABLE:
            return None, "`google-genai` package is not installed."
        if not self._client:
            return None, "`GEMINI_API_KEY` is missing in `.env`."

        candidate_models = self._get_candidate_models()

        def _sync_call(model_id: str) -> BaseModel:
            config = genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=schema_cls,
                temperature=temperature,
            )
            resp = self._client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=config,
            )
            if getattr(resp, "parsed", None) is not None:
                return resp.parsed
            return schema_cls.model_validate_json((resp.text or "").strip())

        last_err = "gemini request failed."
        for model_id in candidate_models:
            for attempt in range(2):
                try:
                    result = await asyncio.to_thread(_sync_call, model_id)
                    return result, None
                except Exception as exc:
                    err_txt = str(exc)
                    upper_err = err_txt.upper()
                    is_not_found = (
                        "404" in err_txt
                        or "NOT_FOUND" in upper_err
                        or "NO LONGER AVAILABLE" in upper_err
                    )
                    is_transient = (
                        is_not_found
                        or "503" in err_txt
                        or "UNAVAILABLE" in upper_err
                        or "429" in err_txt
                        or "RESOURCE_EXHAUSTED" in upper_err
                    )
                    if genai_errors is not None and isinstance(exc, genai_errors.APIError):
                        code = getattr(exc, "code", None)
                        if code in (404, 429, 503):
                            is_transient = True

                    if is_not_found:
                        last_err = err_txt[:160]
                        logger.warning("Model %s unavailable (404), switching to next model...", model_id)
                        break

                    if is_transient and attempt == 0 and "PERDAY" not in upper_err:
                        await asyncio.sleep(1.5)
                        continue

                    if is_transient:
                        last_err = err_txt[:160]
                        logger.warning("Model %s hit quota/load (%s), trying next model...", model_id, last_err)
                        break

                    logger.error("Gemini API error (%s): %s", model_id, exc)
                    return None, f"gemini request failed: `{err_txt[:180]}`"

        return (
            None,
            f"all gemini models hit quota/load (`{last_err}`). "
            "wait ~1 minute or check your API key in Google AI Studio.",
        )

    async def generate_quiz(
        self,
        exam_track: str,
        subject: str,
        chapter: str,
        count: int,
        focus_mode: str = "all",
        difficulty: str = "standard",
        weak_subtopics: Optional[List[str]] = None,
    ) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
        exam_style = (
            "JEE Main / Advanced conceptual and numerical"
            if exam_track.upper() == "JEE"
            else "NEET 2027 NCERT-aligned"
        )
        diff_instruction = {
            "easier": "Keep the questions foundational, direct, and confidence-building (straightforward recall and 1-step application).",
            "standard": "Match authentic exam difficulty (balanced conceptual, assertion-reason style, and standard numericals).",
            "harder": "Make the questions challenging, multi-concept, statement-based, or tricky numericals that test deep mastery.",
        }.get(difficulty.lower(), "Match authentic exam difficulty.")

        focus_instruction = ""
        if focus_mode.lower() == "growth":
            if weak_subtopics:
                topics_list = "; ".join(weak_subtopics[:8])
                focus_instruction = (
                    f"FOCUS ON GROWTH AREAS: Prioritize questions targeting these specific weak subtopics/mistakes: {topics_list}. "
                )
            else:
                focus_instruction = (
                    "FOCUS ON GROWTH AREAS: Prioritize commonly missed NCERT traps, exceptions, and tricky subtopics in this chapter. "
                )

        prompt = (
            f"You are an expert {exam_style} question setter. Generate single-choice "
            f"MCQs for {subject} — chapter: '{chapter}'. Generate exactly {count} unique questions.\n"
            f"Difficulty: {diff_instruction}\n"
            f"{focus_instruction}"
            "Prefix each option strictly with 'A) ', 'B) ', 'C) ', 'D) '. Keep questions crisp and exam-authentic."
        )
        parsed, err = await self._generate_json(prompt, QuizPayloadSchema, temperature=0.65)
        if err or not isinstance(parsed, QuizPayloadSchema):
            return None, err or "failed to generate quiz."
        return [q.model_dump() for q in parsed.questions[:count]], None

    async def generate_flashcards(
        self,
        exam_track: str,
        subject: str,
        chapter: str,
        focus_notes: Optional[str] = None,
    ) -> Tuple[Optional[List[Dict[str, str]]], Optional[str]]:
        ctx = f"\nPrioritize concepts related to: {focus_notes}" if focus_notes else ""
        prompt = (
            f"You are a {exam_track.upper()} 2027 revision coach. Create 8 crisp, high-yield active-recall "
            f"flashcards for {subject} — chapter '{chapter}'.{ctx}\n"
            "Keep each front prompt concise and each back answer clear, accurate, and memorable."
        )
        parsed, err = await self._generate_json(prompt, FlashcardsPayloadSchema, temperature=0.55)
        if err or not isinstance(parsed, FlashcardsPayloadSchema):
            return None, err or "failed to generate flashcards."
        return [c.model_dump() for c in parsed.cards], None

    async def generate_study_guide(
        self,
        exam_track: str,
        subject: str,
        chapter: str,
        weak_notes: Optional[List[str]] = None,
    ) -> Tuple[Optional[StudyGuidePayloadSchema], Optional[str]]:
        weak_ctx = (
            f"\nStudent's logged mistakes in this chapter to address: {'; '.join(weak_notes[:6])}"
            if weak_notes
            else ""
        )
        prompt = (
            f"You are an expert {exam_track.upper()} 2027 educator. Create a crisp, structured revision study guide "
            f"for {subject} — chapter '{chapter}'.{weak_ctx}\n"
            "Include core_concepts, exam_traps (common NCERT/exam pitfalls), and quick_summary."
        )
        parsed, err = await self._generate_json(prompt, StudyGuidePayloadSchema, temperature=0.5)
        if err or not isinstance(parsed, StudyGuidePayloadSchema):
            return None, err or "failed to generate study guide."
        return parsed, None

    async def answer_study_doubt(
        self,
        student_name: str,
        exam_track: str,
        question_text: str,
        recent_history: List[str],
        image_parts: Optional[List[Tuple[bytes, str]]] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        if not GENAI_AVAILABLE:
            return None, "`google-genai` package is not installed."
        if not self._client:
            return None, "`GEMINI_API_KEY` is missing in `.env`."

        history_block = (
            "\n".join(recent_history[-8:])
            if recent_history
            else "No prior messages in this chat session."
        )
        system_prompt = (
            f"You are a warm, crystal-clear {exam_track.upper()} 2027 study tutor in a shared Discord study room. "
            f"Student asking: {student_name} (preparing for {exam_track.upper()} 2027).\n"
            "Explain concepts step-by-step, show formulas clearly, highlight NCERT/exam traps, and keep replies concise "
            "and readable for Discord (under 1800 characters unless solving a multi-step problem).\n\n"
            f"Recent chat context:\n{history_block}\n\n"
            f"Student's question: {question_text or 'Please solve and explain the attached problem image.'}"
        )

        def _sync_chat(model_id: str) -> str:
            contents: List[Any] = [system_prompt]
            if image_parts:
                for img_bytes, mime_type in image_parts:
                    contents.append(
                        genai_types.Part.from_bytes(data=img_bytes, mime_type=mime_type)
                    )
            config = genai_types.GenerateContentConfig(temperature=0.5)
            resp = self._client.models.generate_content(
                model=model_id,
                contents=contents,
                config=config,
            )
            return (resp.text or "").strip()

        candidate_models = self._get_candidate_models()

        last_err = "rate limit"
        for model_id in candidate_models:
            for attempt in range(2):
                try:
                    reply = await asyncio.to_thread(_sync_chat, model_id)
                    return reply or "could not generate an answer right now.", None
                except Exception as exc:
                    err_txt = str(exc)
                    upper_err = err_txt.upper()
                    is_not_found = (
                        "404" in err_txt
                        or "NOT_FOUND" in upper_err
                        or "NO LONGER AVAILABLE" in upper_err
                    )
                    is_transient = (
                        is_not_found
                        or "429" in err_txt
                        or "RESOURCE_EXHAUSTED" in upper_err
                        or "503" in err_txt
                        or "UNAVAILABLE" in upper_err
                    )
                    if is_not_found:
                        last_err = err_txt[:160]
                        logger.warning("Chat model %s unavailable (404), switching model...", model_id)
                        break
                    if is_transient and attempt == 0 and "PERDAY" not in upper_err:
                        await asyncio.sleep(1.5)
                        continue
                    if is_transient:
                        last_err = err_txt[:160]
                        logger.warning("Chat model %s hit quota/load, switching model...", model_id)
                        break
                    logger.error("Gemini chat error (%s): %s", model_id, exc)
                    return None, f"gemini chat error: `{err_txt[:160]}`"

        return (
            None,
            f"gemini quota/rate limit reached across models (`{last_err}`). "
            "wait ~1 minute or check your API key in Google AI Studio!",
        )

    async def analyze_chapter(
        self,
        exam_track: str,
        chapter: str,
        details: str,
        chapter_stage_summary: str,
        logged_mistakes: List[str],
    ) -> Tuple[Optional[AnalysisPayloadSchema], Optional[str]]:
        mistakes_ctx = (
            "\n".join(f"- {m}" for m in logged_mistakes)
            if logged_mistakes
            else "No prior mistakes recorded in database for this chapter."
        )
        prompt = (
            f"You are a sharp, personalized {exam_track.upper()} 2027 study mentor. "
            f"Analyze this specific student's performance for chapter '{chapter}'.\n\n"
            f"1. Student's exact notes/report right now:\n\"{details}\"\n\n"
            f"2. Student's current revision checklist status for '{chapter}':\n{chapter_stage_summary}\n\n"
            f"3. Recent mistakes logged by this student in '{chapter}':\n{mistakes_ctx}\n\n"
            "CRITICAL INSTRUCTIONS:\n"
            "- Tailor every single bullet point specifically to what the student wrote in (1) and their logged mistakes in (3).\n"
            "- Do NOT give generic textbook summaries or repeat boilerplate advice.\n"
            "- If the student mentions specific subtopics, scores, or silly errors, address those directly."
        )
        parsed, err = await self._generate_json(prompt, AnalysisPayloadSchema, temperature=0.7)
        if err or not isinstance(parsed, AnalysisPayloadSchema):
            return None, err or "failed to analyze performance."
        return parsed, None


# ==============================================================================
# 5. AESTHETIC EMBED BUILDERS (#profile, #quests, #chapters, #reports, #quiz)
# ==============================================================================


def get_track_color(exam_track: str) -> int:
    return JEE_ACCENT_COLOR if exam_track.upper() == "JEE" else ACCENT_COLOR


def build_profile_embed(db: StudyDatabase, user_id: int) -> discord.Embed:
    """
    Constructs the clean, separated Student Profile embed (#profile)
    with plain-English skill labels (Concepts, Stamina, Accuracy, Mastery).
    """
    prof = db.get_profile(user_id)
    track = (prof.get("exam_track") or "NEET").upper()
    dname = (prof.get("display_name") or "student").lower()

    level = int(prof["level"])
    rank = get_rank_title(level)
    xp = int(prof["xp"])
    next_xp = xp_for_next_level(level)
    coins = int(prof["coins"])
    streak = int(prof["streak"])
    xp_bar = render_thin_bar(xp, next_xp, length=10)

    shield_active = prof.get("active_shield_date") == study_day_ist_str()
    shields_avail = max(0, 2 - db.get_shields_used_7d(user_id))
    shield_tag = " · rest shield active" if shield_active else ""
    wins, losses = db.get_user_battle_record(user_id)

    embed = discord.Embed(
        description=(
            f"**◈  student profile · {dname}  [{track} 2027]**\n"
            f"`lv. {level}` · `{rank}`   ·   `streak {streak}d`   ·   `coins {coins}`   ·   `battles {wins}W-{losses}L`\n\n"
            f"`level xp`  {xp_bar}  `{xp} / {next_xp}`"
        ),
        color=get_track_color(track),
    )

    embed.add_field(
        name="concepts",
        value=f"`{prof['stat_concepts']}` · theory & notes",
        inline=True,
    )
    embed.add_field(
        name="stamina",
        value=f"`{prof['stat_stamina']}` · deep study hours",
        inline=True,
    )
    embed.add_field(name="\u200b", value="\u200b", inline=True)

    embed.add_field(
        name="accuracy",
        value=f"`{prof['stat_accuracy']}` · mcq solving",
        inline=True,
    )
    embed.add_field(
        name="mastery",
        value=f"`{prof['stat_mastery']}` · tests & revision",
        inline=True,
    )
    embed.add_field(name="\u200b", value="\u200b", inline=True)

    mode_val = prof.get("mode") or "standard"
    embed.set_footer(
        text=f"mode: {mode_val}  ·  rest shields: {shields_avail}/2 (7d rolling){shield_tag}"
    )
    return embed


def build_quests_embed(db: StudyDatabase, user_id: int) -> discord.Embed:
    """
    Constructs the separated Daily Quest Board embed (#quests) with live bars
    and active focus timer indicator.
    """
    prof = db.get_profile(user_id)
    goals = db.get_goals(user_id)
    track = (prof.get("exam_track") or "NEET").upper()
    core_label = "math qs" if track == "JEE" else "bio mcqs"

    m_cur, m_tgt = int(goals["cur_minutes"]), int(goals["target_minutes"])
    c_cur, c_tgt = int(goals["cur_core_qs"]), int(goals["target_core_qs"])
    p_cur, p_tgt = int(goals["cur_phy_qs"]), int(goals["target_phy_qs"])
    ch_cur, ch_tgt = int(goals["cur_chem_qs"]), int(goals["target_chem_qs"])
    t_cur, t_tgt = int(goals["cur_topics"]), int(goals["target_topics"])

    def quest_line(label: str, cur: int, tgt: int, unit: str = "") -> str:
        if tgt <= 0:
            return f"`{label:<10}` `off` (done today: `{cur}{unit}`)"
        check = " ✓" if cur >= tgt else ""
        suffix = f" {unit}" if unit else ""
        return f"`{label:<10}` {render_thin_bar(cur, tgt, 10)}  `{cur}/{tgt}{suffix}`{check}"

    quest_lines = [
        quest_line("focus time", m_cur, m_tgt, "m"),
        quest_line(core_label, c_cur, c_tgt),
        quest_line("phy qs", p_cur, p_tgt),
        quest_line("chem qs", ch_cur, ch_tgt),
        quest_line("topics", t_cur, t_tgt),
    ]

    active_focus = db.get_active_focus(user_id)
    if active_focus:
        started_dt = datetime.fromisoformat(active_focus["started_at_iso"])
        elapsed = max(0, int((now_ist() - started_dt).total_seconds() // 60))
        focus_banner = (
            f"\n\n`● focus timer running` · `{elapsed}m` elapsed ({active_focus['source']})\n"
            f"*tap **stop focus** below when you finish to log minutes & earn xp*"
        )
    else:
        focus_banner = (
            "\n\n`○ focus timer idle`\n"
            "*tap **start focus** below to count study time without joining voice*"
        )

    bonus_status = (
        "`✓ daily completion bonus claimed (+150 xp)`"
        if int(goals["goal_bonus_claimed"])
        else "`complete all active quests for +150 xp & +75 coins bonus`"
    )

    embed = discord.Embed(
        description=(
            f"**✦  daily quest board · {study_day_ist_str()}**\n"
            f"{bonus_status}\n\n"
            + "\n".join(quest_lines)
            + focus_banner
        ),
        color=get_track_color(track),
    )
    embed.set_footer(text="resets daily at 04:55 am ist · customize targets with /goals")
    return embed


def build_chapters_embed(
    db: StudyDatabase, user_id: int, subject: str = "Biology", page: int = 0, per_page: int = 6
) -> Tuple[discord.Embed, str, int, int]:
    """Constructs the #chapters syllabus progress embed (6 chapters per page)."""
    prof = db.get_profile(user_id)
    track = (prof.get("exam_track") or "NEET").upper()
    canon_subj = normalize_subject(subject, track)
    chapters = db.get_chapters_by_subject(user_id, canon_subj)

    total_chaps = len(chapters)
    total_pages = max(1, (total_chaps + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))

    total_stages = max(1, total_chaps * 5)
    done_stages = sum(sum(int(ch[col]) for col in STAGE_COLUMNS) for ch in chapters)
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

    header = f"**◈  syllabus tracker · {canon_subj.lower()}  (page {safe_page + 1}/{total_pages})**"
    subj_line = f"overall subject progress  {subj_bar}  `{subj_pct}%`"

    embed = discord.Embed(
        description=f"{header}\n{subj_line}\n\n{cards_block}",
        color=get_track_color(track),
    )
    embed.set_footer(text="toggle stages with /check · 6 chapters per page")
    return embed, canon_subj, safe_page, total_pages


def build_report_embed(report_data: Dict[str, Any]) -> discord.Embed:
    """Constructs a calm, structured Daily, Weekly, Monthly, or Yearly progress report embed."""
    prof = report_data["profile"]
    track = (prof.get("exam_track") or "NEET").upper()
    dname = (prof.get("display_name") or "student").lower()

    mins = report_data["total_mins"]
    hrs = round(mins / 60, 1)
    qs = report_data["total_qs"]
    tops = report_data["total_topics"]
    tests = report_data["total_tests"]
    xp = report_data["total_xp"]
    days = report_data["active_days"]
    syl_pct = report_data["syllabus_pct"]

    subj_lines = []
    for row in report_data["by_subject"]:
        s_name = str(row["subject"]).lower()
        subj_lines.append(
            f"`{s_name:<12}` · `{row['mins']}m` · `{row['qs']} qs` · `{row['tops']} topics`"
        )
    subj_block = "\n".join(subj_lines) if subj_lines else "*no subject logs recorded in this window yet.*"

    embed = discord.Embed(
        description=(
            f"**◈  {report_data['label']} · {dname} [{track}]**\n"
            f"`lv. {prof['level']}` · `streak {prof['streak']}d` · `active days {days}`\n\n"
            f"**summary**\n"
            f"`study time`   `{mins}m` (`{hrs} hrs`)\n"
            f"`questions`    `{qs}` solved\n"
            f"`topics`       `{tops}` completed\n"
            f"`mock tests`   `{tests}` logged\n"
            f"`xp earned`    `+{xp} xp`\n"
            f"`syllabus`     {render_thin_bar(syl_pct, 100, 10)} `{syl_pct}%`\n\n"
            f"**subject breakdown**\n"
            f"{subj_block}"
        ),
        color=get_track_color(track),
        timestamp=now_ist(),
    )
    embed.set_footer(text=f"open mistakes to review: {report_data['open_mistakes']}")
    return embed


def build_quiz_embed(sess: Dict[str, Any], q_idx: int) -> discord.Embed:
    """Constructs the public interactive /quiz question embed."""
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

    growth_note = ""
    missed_topics = list(
        dict.fromkeys(
            item["subtopic"].lower()
            for item in qs
            if item.get("user_answer") is not None and not item.get("is_correct")
        )
    )
    if missed_topics:
        growth_note = f"\n`growth areas:` {', '.join(missed_topics[:4])}"

    embed = discord.Embed(
        description=(
            f"**◈  practice quiz · {sess['subject'].lower()} · {sess['chapter']}**\n"
            f"`q {idx + 1}/{total}`   ·   `subtopic: {q['subtopic'].lower()}`   ·   `score {correct}/{answered}`"
            f"{growth_note}\n\n"
            f"**{idx + 1}. {q['question']}**\n\n"
            f"{opts}"
            f"{feedback}"
        ),
        color=ACCENT_COLOR,
    )
    embed.set_footer(text="use buttons below to answer, add more questions, or launch flashcards & study notes")
    return embed


def build_flashcard_embed(
    subject: str,
    chapter: str,
    cards: List[Dict[str, str]],
    idx: int,
    revealed: bool = False,
) -> discord.Embed:
    """Constructs an interactive flip-card embed for /flashcards and post-quiz revision."""
    total = len(cards)
    safe_idx = max(0, min(idx, total - 1))
    card = cards[safe_idx]

    body = (
        f"**🃏  flashcards · {subject.lower()} · {chapter}**\n"
        f"`card {safe_idx + 1}/{total}`   ·   `topic: {card['tag'].lower()}`\n\n"
        f"**front**\n{card['front']}"
    )
    if revealed:
        body += f"\n\n**back (answer)**\n{card['back']}"
    else:
        body += "\n\n*tap **flip card** below to reveal the answer*"

    embed = discord.Embed(description=body, color=ACCENT_COLOR)
    embed.set_footer(text="active recall · tap prev / flip card / next")
    return embed


def build_study_guide_embed(
    exam_track: str,
    subject: str,
    chapter: str,
    guide: StudyGuidePayloadSchema,
) -> discord.Embed:
    """Constructs a crisp revision notes / study guide embed."""
    core_txt = "\n".join(f"· {x}" for x in guide.core_concepts) or "· review key formulas"
    traps_txt = "\n".join(f"· {x}" for x in guide.exam_traps) or "· watch units and exceptions"
    summary_txt = "\n".join(f"· {x}" for x in guide.quick_summary) or "· revise NCERT examples"

    embed = discord.Embed(
        description=(
            f"**📖  revision notes · {subject.lower()} · {chapter}  [{exam_track.upper()}]**"
        ),
        color=get_track_color(exam_track),
    )
    embed.add_field(name="core concepts & formulas", value=core_txt, inline=False)
    embed.add_field(name="common exam traps", value=traps_txt, inline=False)
    embed.add_field(name="rapid recall summary", value=summary_txt, inline=False)
    embed.set_footer(text="generated for active revision · +mastery xp awarded")
    return embed


def build_battle_embed(db: StudyDatabase, battle: Dict[str, Any]) -> discord.Embed:
    """Constructs the live 1v1 Study Battle scoreboard embed."""
    c_id = int(battle["challenger_id"])
    o_id = int(battle["opponent_id"])
    c_prof = db.get_profile(c_id)
    o_prof = db.get_profile(o_id)

    c_name = (c_prof.get("display_name") or "player 1").lower()
    o_name = (o_prof.get("display_name") or "player 2").lower()
    c_track = (c_prof.get("exam_track") or "NEET").upper()
    o_track = (o_prof.get("exam_track") or "JEE").upper()

    target = int(battle["target_amount"])
    c_prog = int(battle["challenger_progress"])
    o_prog = int(battle["opponent_progress"])
    unit = "mins" if battle["battle_type"] == "minutes" else "qs"
    wager = int(battle["wager_coins"])
    status = battle["status"]

    if status == "pending":
        banner = f"`⏳ awaiting {o_name} to accept` · pot: `{wager * 2} coins + 200 xp`"
    elif status == "active":
        banner = f"`⚔️ battle live` · first to `{target} {unit}` wins `{wager * 2} coins + 200 xp`"
    elif status == "declined":
        banner = "`✕ challenge declined (stake refunded)`"
    else:
        win_id = battle.get("winner_id")
        if win_id == c_id:
            banner = f"`👑 winner: {c_name}` · claimed `+{wager * 2} coins` & `+200 xp`!"
        elif win_id == o_id:
            banner = f"`👑 winner: {o_name}` · claimed `+{wager * 2} coins` & `+200 xp`!"
        else:
            banner = "`⚖️ battle ended in a draw`"

    c_bar = render_thin_bar(c_prog, target, 10)
    o_bar = render_thin_bar(o_prog, target, 10)

    embed = discord.Embed(
        description=(
            f"**⚔️  study duel #{battle['id']} · {c_name} vs {o_name}**\n"
            f"{banner}\n\n"
            f"**{c_name}** `[{c_track}]`\n"
            f"{c_bar}  `{c_prog} / {target} {unit}`\n\n"
            f"**{o_name}** `[{o_track}]`\n"
            f"{o_bar}  `{o_prog} / {target} {unit}`"
        ),
        color=0xC29B61 if status in ("pending", "active") else ACCENT_COLOR,
    )
    embed.set_footer(text="progress updates automatically whenever either player logs focus time or mcqs!")
    return embed


# ==============================================================================
# 6. PERSISTENT DISCORD UI VIEWS (QUEST FOCUS TOGGLE, CHAPTERS, QUIZ, BATTLES)
# ==============================================================================


class QuestBoardView(discord.ui.View):
    """Persistent Focus Timer toggle button right on the #quests board."""

    def __init__(self, bot: "StudySanctuaryBot"):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(
        label="start / stop focus",
        emoji="⏱️",
        style=discord.ButtonStyle.secondary,
        custom_id="sanctuary_quest_focus_toggle",
    )
    async def toggle_focus_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        uid = interaction.user.id
        owner_id = self.bot.db.get_int_state(f"ch_owner_{interaction.channel_id}")
        if owner_id and uid != owner_id:
            await interaction.response.send_message(
                "this belongs to another account's quest board — use your own `#quests` channel!",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        self.bot.db.ensure_user(uid, display_name=interaction.user.display_name)
        if interaction.channel_id:
            self.bot.db.set_user_state(uid, "ch_quests", str(interaction.channel_id))
            if interaction.message:
                self.bot.db.set_user_state(uid, "msg_quests", str(interaction.message.id))

        active = self.bot.db.get_active_focus(uid)

        if not active:
            self.bot.db.start_focus(uid, source="quest timer")
            await self.bot.sync_user_dashboards(
                uid, refresh_profile=False, refresh_quests=True, refresh_chapters=False
            )
            await interaction.followup.send(
                "⏱️ **focus timer started** — study calmly and tap **start / stop focus** again when you finish!",
                ephemeral=True,
            )
        else:
            stopped = self.bot.db.stop_focus(uid)
            mins, src = stopped if stopped else (0, "quest timer")
            if mins >= 1:
                xp_gain = mins * 2
                coins_gain = mins
                stamina_gain = max(1, mins // 30)
                res = self.bot.db.apply_progress(
                    user_id=uid,
                    xp_gain=xp_gain,
                    coins_gain=coins_gain,
                    d_stamina=stamina_gain,
                    d_minutes=mins,
                    action_type="study",
                    subject="General",
                )
                bonus_txt = " · `daily quest bonus!`" if res["goal_bonus_triggered"] else ""
                lvl_txt = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
                summary = (
                    f"**focus session** · `{mins}m` ({src}) · "
                    f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{stamina_gain} stamina`"
                    f"{bonus_txt}{lvl_txt}"
                )
                await self.bot.post_user_log(uid, summary)
                await self.bot.post_buddy_feed(interaction.guild, uid, summary)
                await self.bot.sync_user_dashboards(
                    uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False
                )
                await self.bot.sync_battle_cards(interaction.guild, res.get("battle_updates", []))
                await interaction.followup.send(summary, ephemeral=True)
            else:
                await self.bot.sync_user_dashboards(
                    uid, refresh_profile=False, refresh_quests=True, refresh_chapters=False
                )
                await interaction.followup.send(
                    "focus timer stopped (`< 1m` elapsed, so nothing logged).",
                    ephemeral=True,
                )


class SubjectSelect(discord.ui.Select):
    """Subject dropdown for #chapters (supports NEET Bio/Phy/Chem & JEE Math/Phy/Chem)."""

    def __init__(self, parent_view: "ChaptersView"):
        options = [
            discord.SelectOption(label="biology (neet)", value="Biology", description="class 11 & 12 biology chapters"),
            discord.SelectOption(label="mathematics (jee)", value="Mathematics", description="class 11 & 12 mathematics chapters"),
            discord.SelectOption(label="physics", value="Physics", description="class 11 & 12 physics chapters"),
            discord.SelectOption(label="chemistry", value="Chemistry", description="class 11 & 12 chemistry chapters"),
        ]
        super().__init__(
            placeholder="switch subject...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="sanctuary_chapters_subject_select",
        )
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction) -> None:
        uid = interaction.user.id
        owner_id = self.parent_view.bot.db.get_int_state(f"ch_owner_{interaction.channel_id}")
        if owner_id and uid != owner_id:
            await interaction.response.send_message(
                "this belongs to another account's workspace.", ephemeral=True
            )
            return

        if interaction.channel_id:
            self.parent_view.bot.db.set_user_state(uid, "ch_chapters", str(interaction.channel_id))
            if interaction.message:
                self.parent_view.bot.db.set_user_state(uid, "msg_chapters", str(interaction.message.id))

        chosen_subject = self.values[0]
        self.parent_view.bot.db.set_user_state(uid, "chapters_subject", chosen_subject)
        self.parent_view.bot.db.set_user_state(uid, "chapters_page", "0")
        embed, _, _, _ = build_chapters_embed(
            self.parent_view.bot.db, user_id=uid, subject=chosen_subject, page=0
        )
        await interaction.response.edit_message(embed=embed, view=self.parent_view)


class ChaptersView(discord.ui.View):
    """Persistent paginated view for #chapters with Subject Select + Prev/Next buttons."""

    def __init__(self, bot: "StudySanctuaryBot"):
        super().__init__(timeout=None)
        self.bot = bot
        self.add_item(SubjectSelect(self))

    @discord.ui.button(
        label="prev",
        style=discord.ButtonStyle.secondary,
        custom_id="sanctuary_chapters_prev",
        row=1,
    )
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        uid = interaction.user.id
        owner_id = self.bot.db.get_int_state(f"ch_owner_{interaction.channel_id}")
        if owner_id and uid != owner_id:
            await interaction.response.send_message("locked to channel owner.", ephemeral=True)
            return

        if interaction.channel_id:
            self.bot.db.set_user_state(uid, "ch_chapters", str(interaction.channel_id))
            if interaction.message:
                self.bot.db.set_user_state(uid, "msg_chapters", str(interaction.message.id))

        prof = self.bot.db.get_profile(uid)
        default_subj = get_core_subject(prof.get("exam_track", "NEET"))
        subj = self.bot.db.get_user_state(uid, "chapters_subject", default_subj) or default_subj
        cur_page = self.bot.db.get_user_int_state(uid, "chapters_page", 0) or 0
        chapters = self.bot.db.get_chapters_by_subject(uid, subj)
        total_pages = max(1, (len(chapters) + 5) // 6)
        new_page = (cur_page - 1) % total_pages

        embed, _, safe_page, _ = build_chapters_embed(
            self.bot.db, user_id=uid, subject=subj, page=new_page
        )
        self.bot.db.set_user_state(uid, "chapters_page", str(safe_page))
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="next",
        style=discord.ButtonStyle.secondary,
        custom_id="sanctuary_chapters_next",
        row=1,
    )
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        uid = interaction.user.id
        owner_id = self.bot.db.get_int_state(f"ch_owner_{interaction.channel_id}")
        if owner_id and uid != owner_id:
            await interaction.response.send_message("locked to channel owner.", ephemeral=True)
            return

        if interaction.channel_id:
            self.bot.db.set_user_state(uid, "ch_chapters", str(interaction.channel_id))
            if interaction.message:
                self.bot.db.set_user_state(uid, "msg_chapters", str(interaction.message.id))

        prof = self.bot.db.get_profile(uid)
        default_subj = get_core_subject(prof.get("exam_track", "NEET"))
        subj = self.bot.db.get_user_state(uid, "chapters_subject", default_subj) or default_subj
        cur_page = self.bot.db.get_user_int_state(uid, "chapters_page", 0) or 0
        chapters = self.bot.db.get_chapters_by_subject(uid, subj)
        total_pages = max(1, (len(chapters) + 5) // 6)
        new_page = (cur_page + 1) % total_pages

        embed, _, safe_page, _ = build_chapters_embed(
            self.bot.db, user_id=uid, subject=subj, page=new_page
        )
        self.bot.db.set_user_state(uid, "chapters_page", str(safe_page))
        await interaction.response.edit_message(embed=embed, view=self)


class QuizView(discord.ui.View):
    """Channel-visible interactive A/B/C/D, navigation, Add Questions, Flashcards & Study Guide controls."""

    def __init__(self, bot: "StudySanctuaryBot", session_id: int, owner_id: int, q_idx: int = 0):
        super().__init__(timeout=1800)
        self.bot = bot
        self.session_id = session_id
        self.owner_id = owner_id
        self.q_idx = q_idx

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "this quiz belongs to the person who started it — run `/quiz` to start your own!",
                ephemeral=True,
            )
            return False
        return True

    async def _submit_choice(self, interaction: discord.Interaction, letter: str) -> None:
        await interaction.response.defer()
        sess, first_attempt, is_correct = self.bot.db.answer_quiz_question(
            self.session_id, self.q_idx, letter
        )
        if not sess:
            return

        uid = self.owner_id
        if first_attempt:
            prof = self.bot.db.get_profile(uid)
            track = (prof.get("exam_track") or "NEET").upper()
            core_subj = get_core_subject(track)
            subj = sess["subject"]

            d_core = 1 if subj == core_subj else 0
            d_phy = 1 if subj == "Physics" else 0
            d_chem = 1 if subj == "Chemistry" else 0
            xp_add = 5 if is_correct else 2

            res = self.bot.db.apply_progress(
                user_id=uid,
                xp_gain=xp_add,
                coins_gain=1,
                d_accuracy=1,
                d_core=d_core,
                d_phy=d_phy,
                d_chem=d_chem,
                action_type="quiz",
                subject=subj,
            )

            if not is_correct:
                q_obj = sess["questions"][self.q_idx]
                mistake_note = (
                    f"[{q_obj['subtopic']}] {q_obj['question'][:140]} "
                    f"(chose {letter}, ans {q_obj['correct_option']})"
                )
                mid = self.bot.db.add_mistake(
                    user_id=uid,
                    subject=subj,
                    chapter=sess["chapter"],
                    note=mistake_note,
                    source=f"quiz #{self.session_id}",
                )
                await self.bot.post_user_mistake(
                    uid, mid, subj, sess["chapter"], mistake_note, f"quiz #{self.session_id}"
                )

            await self.bot.sync_user_dashboards(
                uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False
            )
            await self.bot.sync_battle_cards(interaction.guild, res.get("battle_updates", []))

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

    @discord.ui.button(label="+ add questions", style=discord.ButtonStyle.success, row=1)
    async def btn_add_more(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        sess = self.bot.db.get_quiz_session(self.session_id)
        if not sess:
            return
        builder = AddMoreQuestionsView(self.bot, parent_quiz_view=self)
        await interaction.response.send_message(
            content=(
                f"**add more questions · {sess['chapter']}**\n"
                "pick **focus**, **batch size**, and **difficulty**, then tap **generate & append**:"
            ),
            view=builder,
            ephemeral=True,
        )

    @discord.ui.button(label="flashcards", emoji="🃏", style=discord.ButtonStyle.secondary, row=2)
    async def btn_flashcards(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=False)
        sess = self.bot.db.get_quiz_session(self.session_id)
        if not sess:
            return
        prof = self.bot.db.get_profile(self.owner_id)
        track = (prof.get("exam_track") or "NEET").upper()
        missed = [
            q["subtopic"]
            for q in sess["questions"]
            if q.get("user_answer") is not None and not q.get("is_correct")
        ]
        focus_str = ", ".join(dict.fromkeys(missed)) if missed else None
        cards, err = await self.bot.gemini.generate_flashcards(
            exam_track=track,
            subject=sess["subject"],
            chapter=sess["chapter"],
            focus_notes=focus_str,
        )
        if err or not cards:
            await interaction.followup.send(err or "could not generate flashcards.")
            return

        fc_view = FlashcardsView(
            owner_id=self.owner_id,
            subject=sess["subject"],
            chapter=sess["chapter"],
            cards=cards,
        )
        await interaction.followup.send(
            embed=build_flashcard_embed(sess["subject"], sess["chapter"], cards, 0, revealed=False),
            view=fc_view,
        )

    @discord.ui.button(label="study guide", emoji="📖", style=discord.ButtonStyle.secondary, row=2)
    async def btn_study_guide(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer(ephemeral=False)
        sess = self.bot.db.get_quiz_session(self.session_id)
        if not sess:
            return
        prof = self.bot.db.get_profile(self.owner_id)
        track = (prof.get("exam_track") or "NEET").upper()
        missed = [
            f"{q['subtopic']}: {q['question'][:90]}"
            for q in sess["questions"]
            if q.get("user_answer") is not None and not q.get("is_correct")
        ]
        guide, err = await self.bot.gemini.generate_study_guide(
            exam_track=track,
            subject=sess["subject"],
            chapter=sess["chapter"],
            weak_notes=missed,
        )
        if err or not guide:
            await interaction.followup.send(err or "could not generate study guide.")
            return

        res = self.bot.db.apply_progress(
            user_id=self.owner_id,
            xp_gain=50,
            coins_gain=20,
            d_concepts=1,
            d_mastery=1,
            action_type="notes",
            subject=sess["subject"],
        )
        await self.bot.sync_user_dashboards(
            self.owner_id, refresh_profile=True, refresh_quests=False, refresh_chapters=False
        )
        embed = build_study_guide_embed(track, sess["subject"], sess["chapter"], guide)
        await interaction.followup.send(
            content=f"`+{res['xp_added']} xp` · `+1 concepts` · `+1 mastery`",
            embed=embed,
        )


class AddMoreQuestionsView(discord.ui.View):
    """Interactive selector matching Focus (All topics / Growth areas), Count (5/10/20), and Difficulty."""

    def __init__(self, bot: "StudySanctuaryBot", parent_quiz_view: QuizView):
        super().__init__(timeout=300)
        self.bot = bot
        self.parent_quiz_view = parent_quiz_view
        self.focus_mode = "all"
        self.batch_count = 10
        self.difficulty = "standard"

    @discord.ui.select(
        placeholder="focus: all topics (default)",
        options=[
            discord.SelectOption(label="focus: all topics", value="all", description="balanced questions across the entire chapter"),
            discord.SelectOption(label="focus: growth areas", value="growth", description="target missed subtopics & tricky NCERT traps"),
        ],
        row=0,
    )
    async def select_focus(self, interaction: discord.Interaction, select: discord.ui.Select) -> None:
        self.focus_mode = select.values[0]
        await interaction.response.defer()

    @discord.ui.select(
        placeholder="batch size: 10 questions (default)",
        options=[
            discord.SelectOption(label="5 questions (quick sprint)", value="5"),
            discord.SelectOption(label="10 questions (standard batch)", value="10"),
            discord.SelectOption(label="20 questions (deep drill)", value="20"),
        ],
        row=1,
    )
    async def select_count(self, interaction: discord.Interaction, select: discord.ui.Select) -> None:
        self.batch_count = int(select.values[0])
        await interaction.response.defer()

    @discord.ui.select(
        placeholder="difficulty: standard (default)",
        options=[
            discord.SelectOption(label="difficulty: easier", value="easier", description="foundational & direct recall"),
            discord.SelectOption(label="difficulty: standard", value="standard", description="authentic NEET/JEE exam level"),
            discord.SelectOption(label="difficulty: harder", value="harder", description="multi-concept & statement-based traps"),
        ],
        row=2,
    )
    async def select_diff(self, interaction: discord.Interaction, select: discord.ui.Select) -> None:
        self.difficulty = select.values[0]
        await interaction.response.defer()

    @discord.ui.button(label="generate & append", style=discord.ButtonStyle.success, row=3)
    async def confirm_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.edit_message(
            content=f"generating `+{self.batch_count}` `{self.difficulty}` questions (`focus: {self.focus_mode}`)...",
            view=None,
        )
        sess = self.bot.db.get_quiz_session(self.parent_quiz_view.session_id)
        if not sess:
            return

        uid = self.parent_quiz_view.owner_id
        prof = self.bot.db.get_profile(uid)
        track = (prof.get("exam_track") or "NEET").upper()

        weak_subtopics = [
            q["subtopic"]
            for q in sess["questions"]
            if q.get("user_answer") is not None and not q.get("is_correct")
        ]
        new_qs, err = await self.bot.gemini.generate_quiz(
            exam_track=track,
            subject=sess["subject"],
            chapter=sess["chapter"],
            count=self.batch_count,
            focus_mode=self.focus_mode,
            difficulty=self.difficulty,
            weak_subtopics=weak_subtopics,
        )
        if err or not new_qs:
            await interaction.edit_original_response(content=err or "failed to add questions.")
            return

        old_len = len(sess["questions"])
        updated_sess = self.bot.db.append_quiz_questions(self.parent_quiz_view.session_id, new_qs)
        if not updated_sess:
            return

        self.parent_quiz_view.q_idx = old_len
        if interaction.channel and isinstance(interaction.channel, discord.TextChannel):
            await interaction.channel.send(
                content=f"**+{len(new_qs)} questions added** (`{self.difficulty}` · `focus: {self.focus_mode}`):",
                embed=build_quiz_embed(updated_sess, old_len),
                view=self.parent_quiz_view,
            )
        await interaction.edit_original_response(
            content=f"✓ added `+{len(new_qs)}` questions to your quiz!"
        )


class FlashcardsView(discord.ui.View):
    """Interactive Prev / Flip Card / Next controls for active-recall flashcards."""

    def __init__(
        self,
        owner_id: int,
        subject: str,
        chapter: str,
        cards: List[Dict[str, str]],
    ):
        super().__init__(timeout=1800)
        self.owner_id = owner_id
        self.subject = subject
        self.chapter = chapter
        self.cards = cards
        self.idx = 0
        self.revealed = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "run `/flashcards` to generate your own interactive deck!", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="prev", style=discord.ButtonStyle.secondary)
    async def prev_card(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.idx = (self.idx - 1) % len(self.cards)
        self.revealed = False
        await interaction.response.edit_message(
            embed=build_flashcard_embed(self.subject, self.chapter, self.cards, self.idx, self.revealed),
            view=self,
        )

    @discord.ui.button(label="flip card", emoji="🔄", style=discord.ButtonStyle.primary)
    async def flip_card(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.revealed = not self.revealed
        await interaction.response.edit_message(
            embed=build_flashcard_embed(self.subject, self.chapter, self.cards, self.idx, self.revealed),
            view=self,
        )

    @discord.ui.button(label="next", style=discord.ButtonStyle.secondary)
    async def next_card(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.idx = (self.idx + 1) % len(self.cards)
        self.revealed = False
        await interaction.response.edit_message(
            embed=build_flashcard_embed(self.subject, self.chapter, self.cards, self.idx, self.revealed),
            view=self,
        )


class BattleChallengeView(discord.ui.View):
    """Persistent Accept / Decline buttons for a 1v1 Study Duel (survives bot restarts)."""

    def __init__(self, bot: "StudySanctuaryBot", battle_id: int = 0):
        super().__init__(timeout=None)
        self.bot = bot
        self.battle_id = battle_id

        accept_button = discord.ui.Button(
            label="accept duel",
            emoji="⚔️",
            style=discord.ButtonStyle.success,
            custom_id=f"sanctuary_battle_accept:{battle_id}",
        )
        accept_button.callback = self._on_accept

        decline_button = discord.ui.Button(
            label="decline",
            style=discord.ButtonStyle.secondary,
            custom_id=f"sanctuary_battle_decline:{battle_id}",
        )
        decline_button.callback = self._on_decline

        self.add_item(accept_button)
        self.add_item(decline_button)

    @staticmethod
    def _extract_battle_id(interaction: discord.Interaction) -> int:
        data = interaction.data or {}
        cid = str(data.get("custom_id", ""))
        if ":" in cid:
            try:
                return int(cid.split(":", 1)[1])
            except ValueError:
                pass
        return 0

    async def _on_accept(self, interaction: discord.Interaction) -> None:
        bid = self.battle_id or self._extract_battle_id(interaction)
        self.bot.db.ensure_user(interaction.user.id, display_name=interaction.user.display_name)
        updated, err = self.bot.db.accept_battle(bid, interaction.user.id)
        if err or not updated:
            await interaction.response.send_message(err or "could not accept duel.", ephemeral=True)
            return

        await self.bot.sync_user_dashboards(
            interaction.user.id, refresh_profile=True, refresh_quests=False, refresh_chapters=False
        )
        disabled_view = discord.ui.View()
        await interaction.response.edit_message(
            embed=build_battle_embed(self.bot.db, updated), view=disabled_view
        )

    async def _on_decline(self, interaction: discord.Interaction) -> None:
        bid = self.battle_id or self._extract_battle_id(interaction)
        battle = self.bot.db.get_battle(bid)
        if not battle:
            await interaction.response.send_message("battle not found.", ephemeral=True)
            return
        if interaction.user.id not in (int(battle["opponent_id"]), int(battle["challenger_id"])):
            await interaction.response.send_message("not your duel.", ephemeral=True)
            return
        if battle["status"] != "pending":
            await interaction.response.send_message("already resolved.", ephemeral=True)
            return

        updated = self.bot.db.decline_battle(bid)
        if updated:
            await self.bot.sync_user_dashboards(
                int(battle["challenger_id"]),
                refresh_profile=True,
                refresh_quests=False,
                refresh_chapters=False,
            )
            disabled_view = discord.ui.View()
            await interaction.response.edit_message(
                embed=build_battle_embed(self.bot.db, updated), view=disabled_view
            )


# ==============================================================================
# 7. BOT CORE, MULTI-USER SYNC & SCHEDULED IST REPORTS
# ==============================================================================


class StudySanctuaryBot(commands.Bot):
    """Multi-user Discord bot managing private NEET/JEE workspaces, shared lounge, and scheduled reports."""

    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.voice_states = True
        intents.guilds = True
        intents.message_content = True

        super().__init__(command_prefix="!", intents=intents)
        self.db = StudyDatabase(DB_PATH)
        self.gemini = GeminiAssistant(GEMINI_API_KEY, GEMINI_MODEL)
        self.chat_memory: List[str] = []

    async def setup_hook(self) -> None:
        # Register persistent views so #quests and #chapters controls survive restarts
        self.add_view(QuestBoardView(self))
        self.add_view(ChaptersView(self))

        # Ignore bots globally; open to all members in your private Discord server
        async def human_only_check(interaction: discord.Interaction) -> bool:
            return not interaction.user.bot

        self.tree.interaction_check = human_only_check

        if GUILD_ID:
            guild_obj = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild_obj)
            synced = await self.tree.sync(guild=guild_obj)
            logger.info("Synced %d commands to guild %s", len(synced), GUILD_ID)
        else:
            synced = await self.tree.sync()
            logger.info("Synced %d global slash commands", len(synced))

        if not self.morning_reset_task.is_running():
            self.morning_reset_task.start()
        if not self.nightly_reports_task.is_running():
            self.nightly_reports_task.start()

    async def on_interaction(self, interaction: discord.Interaction) -> None:
        """Handles dynamic persistent battle buttons even after a bot restart."""
        if interaction.type == discord.InteractionType.component:
            data = interaction.data or {}
            cid = str(data.get("custom_id", ""))
            if cid.startswith(("sanctuary_battle_accept:", "sanctuary_battle_decline:")):
                try:
                    bid = int(cid.split(":", 1)[1])
                except ValueError:
                    bid = 0
                view = BattleChallengeView(self, battle_id=bid)
                if cid.startswith("sanctuary_battle_accept:"):
                    await view._on_accept(interaction)
                else:
                    await view._on_decline(interaction)
                return

    async def on_ready(self) -> None:
        logger.info(
            "Online as %s (%s) | IST: %s",
            self.user,
            self.user.id if self.user else "?",
            now_ist().strftime("%Y-%m-%d %H:%M:%S"),
        )
        # Re-link existing channels & dashboard messages across Render container restarts
        for guild in self.guilds:
            await self.recover_workspace_links(guild)

    async def recover_workspace_links(self, guild: discord.Guild) -> None:
        """
        Re-discovers existing personal categories (`✦・<slug>・neet/jee`), channels,
        and bot dashboard embeds if Render restarted and wiped `study_rpg.db`.
        """
        self.db.set_state("guild_id", str(guild.id))

        # Recover shared lounge channels
        for ch in guild.text_channels:
            lname = ch.name.lower()
            if "buddy-feed" in lname:
                self.db.set_state("ch_shared_feed", str(ch.id))
            elif "battle-arena" in lname:
                self.db.set_state("ch_shared_arena", str(ch.id))
            elif lname.endswith("quiz-arena"):
                self.db.set_state("ch_shared_quiz", str(ch.id))
            elif "gemini-chat" in lname:
                self.db.set_state("ch_shared_gemini", str(ch.id))

        for vc in guild.voice_channels:
            if "focus-room" in vc.name.lower():
                self.db.set_state("ch_shared_vc", str(vc.id))

        # Recover each member's personal workspace (`✦・<slug>・neet` or `✦・<slug>・jee`)
        for cat in guild.categories:
            cname = cat.name.lower()
            if not (cname.startswith("✦・") and (cname.endswith("・neet") or cname.endswith("・jee"))):
                continue
            track = "JEE" if cname.endswith("・jee") else "NEET"

            owner_member: Optional[discord.Member] = None
            for target, overwrite in cat.overwrites.items():
                if isinstance(target, discord.Member) and not target.bot and overwrite.view_channel is True:
                    owner_member = target
                    break

            if not owner_member:
                continue

            uid = owner_member.id
            self.db.ensure_user(uid, exam_track=track, display_name=owner_member.display_name)
            self.db.set_user_state(uid, "category_id", str(cat.id))

            for ch in cat.text_channels:
                ch_low = ch.name.lower()
                matched_key: Optional[str] = None
                for key, label in AESTHETIC_CHANNEL_LABELS.items():
                    if ch_low.endswith(f"-{label}"):
                        matched_key = key
                        break
                if not matched_key:
                    continue

                self.db.set_user_state(uid, f"ch_{matched_key}", str(ch.id))
                self.db.set_state(f"ch_owner_{ch.id}", str(uid))

                # Find existing dashboard embed message in profile/quests/chapters
                if matched_key in ("profile", "quests", "chapters") and self.user:
                    try:
                        async for m in ch.history(limit=10):
                            if m.author.id == self.user.id and m.embeds:
                                self.db.set_user_state(uid, f"msg_{matched_key}", str(m.id))
                                break
                    except (discord.Forbidden, discord.HTTPException):
                        pass

            await self.sync_user_dashboards(
                uid, refresh_profile=True, refresh_quests=True, refresh_chapters=True
            )

    def _resolve_user_channel(
        self, guild: discord.Guild, user_id: int, ch_key: str
    ) -> Optional[discord.TextChannel]:
        """Finds a user's channel by saved state ID, falling back to channel suffix matching."""
        saved_id = self.db.get_user_int_state(user_id, f"ch_{ch_key}")
        if saved_id:
            ch = guild.get_channel(saved_id)
            if isinstance(ch, discord.TextChannel):
                return ch

        label = AESTHETIC_CHANNEL_LABELS.get(ch_key, ch_key)
        member = guild.get_member(user_id)
        slug = sanitize_channel_slug(member.display_name) if member else None

        for ch in guild.text_channels:
            low = ch.name.lower()
            if slug and low == f"⸝⸝・{slug}-{label}":
                self.db.set_user_state(user_id, f"ch_{ch_key}", str(ch.id))
                self.db.set_state(f"ch_owner_{ch.id}", str(user_id))
                return ch

        for ch in guild.text_channels:
            if ch.name.lower().endswith(f"-{label}") and member:
                if ch.permissions_for(member).view_channel and not ch.permissions_for(guild.default_role).view_channel:
                    self.db.set_user_state(user_id, f"ch_{ch_key}", str(ch.id))
                    self.db.set_state(f"ch_owner_{ch.id}", str(user_id))
                    return ch
        return None

    async def on_message(self, message: discord.Message) -> None:
        """
        Handles conversational NEET/JEE doubts typed directly in #🤖・gemini-chat
        (auto-detected by saved ID OR channel name containing 'gemini-chat') or when
        @mentioning the bot anywhere.
        """
        if message.author.bot or not message.guild:
            return

        if not isinstance(message.channel, (discord.TextChannel, discord.Thread)):
            return

        gemini_ch_id = self.db.get_int_state("ch_shared_gemini")
        ch_name_lower = message.channel.name.lower()
        is_gemini_channel = (
            (gemini_ch_id is not None and message.channel.id == gemini_ch_id)
            or ("gemini-chat" in ch_name_lower)
        )
        is_mentioned = self.user is not None and self.user in message.mentions

        if not is_gemini_channel and not is_mentioned:
            return

        if is_gemini_channel and gemini_ch_id != message.channel.id:
            self.db.set_state("ch_shared_gemini", str(message.channel.id))

        content = (message.content or "").strip()
        if self.user:
            content = (
                content.replace(f"<@{self.user.id}>", "")
                .replace(f"<@!{self.user.id}>", "")
                .strip()
            )

        if content.startswith(("//", "..")):
            return

        image_parts: List[Tuple[bytes, str]] = []
        for att in message.attachments[:2]:
            if att.content_type and att.content_type.startswith("image/"):
                try:
                    raw = await att.read()
                    image_parts.append((raw, att.content_type))
                except (discord.HTTPException, discord.NotFound):
                    pass

        if not content and not image_parts:
            return

        uid = message.author.id
        self.db.ensure_user(uid, display_name=message.author.display_name)
        prof = self.db.get_profile(uid)
        track = (prof.get("exam_track") or "NEET").upper()
        student_name = message.author.display_name

        async with message.channel.typing():
            reply, err = await self.gemini.answer_study_doubt(
                student_name=student_name,
                exam_track=track,
                question_text=content,
                recent_history=self.chat_memory,
                image_parts=image_parts,
            )

        if err:
            await message.reply(err, mention_author=False)
            return

        if reply:
            self.chat_memory.append(f"{student_name} [{track}]: {content or '[image]'}")
            self.chat_memory.append(f"Tutor: {reply[:400]}")
            if len(self.chat_memory) > 16:
                self.chat_memory = self.chat_memory[-16:]

            chunks = [reply[i : i + 1900] for i in range(0, len(reply), 1900)]
            for idx, chunk in enumerate(chunks):
                if idx == 0:
                    await message.reply(chunk, mention_author=False)
                else:
                    await message.channel.send(chunk)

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

    async def _find_or_edit_dashboard_msg(
        self,
        ch: discord.TextChannel,
        user_id: int,
        state_key: str,
        embed: discord.Embed,
        view: Optional[discord.ui.View] = None,
    ) -> None:
        msg_id = self.db.get_user_int_state(user_id, state_key)
        if msg_id:
            try:
                msg = await ch.fetch_message(msg_id)
                if view is not None:
                    await msg.edit(embed=embed, view=view)
                else:
                    await msg.edit(embed=embed)
                return
            except (discord.NotFound, discord.HTTPException):
                pass

        # Fallback: scan last 10 messages in the channel for the bot's existing dashboard message
        if self.user:
            try:
                async for m in ch.history(limit=10):
                    if m.author.id == self.user.id and m.embeds:
                        self.db.set_user_state(user_id, state_key, str(m.id))
                        if view is not None:
                            await m.edit(embed=embed, view=view)
                        else:
                            await m.edit(embed=embed)
                        return
            except (discord.Forbidden, discord.HTTPException):
                pass

        if view is not None:
            new_msg = await ch.send(embed=embed, view=view)
        else:
            new_msg = await ch.send(embed=embed)
        self.db.set_user_state(user_id, state_key, str(new_msg.id))

    async def sync_user_dashboards(
        self,
        user_id: int,
        refresh_profile: bool = True,
        refresh_quests: bool = True,
        refresh_chapters: bool = True,
    ) -> None:
        """Edits a student's #profile, #quests, and #chapters embeds in place (with auto-recovery)."""
        guild = self._get_target_guild()
        if not guild:
            return

        if refresh_profile:
            ch = self._resolve_user_channel(guild, user_id, "profile")
            if ch:
                embed = build_profile_embed(self.db, user_id)
                await self._find_or_edit_dashboard_msg(ch, user_id, "msg_profile", embed)

        if refresh_quests:
            ch = self._resolve_user_channel(guild, user_id, "quests")
            if ch:
                embed = build_quests_embed(self.db, user_id)
                await self._find_or_edit_dashboard_msg(
                    ch, user_id, "msg_quests", embed, view=QuestBoardView(self)
                )

        if refresh_chapters:
            ch = self._resolve_user_channel(guild, user_id, "chapters")
            if ch:
                prof = self.db.get_profile(user_id)
                default_subj = get_core_subject(prof.get("exam_track", "NEET"))
                subj = self.db.get_user_state(user_id, "chapters_subject", default_subj) or default_subj
                page = self.db.get_user_int_state(user_id, "chapters_page", 0) or 0
                embed, _, safe_page, _ = build_chapters_embed(
                    self.db, user_id=user_id, subject=subj, page=page
                )
                self.db.set_user_state(user_id, "chapters_page", str(safe_page))
                await self._find_or_edit_dashboard_msg(
                    ch, user_id, "msg_chapters", embed, view=ChaptersView(self)
                )

    async def post_user_log(self, user_id: int, text: str) -> None:
        """Posts a calm, timestamped update into the student's #study-log channel."""
        guild = self._get_target_guild()
        if not guild:
            return
        ch = self._resolve_user_channel(guild, user_id, "study-log")
        if ch:
            prof = self.db.get_profile(user_id)
            stamp = now_ist().strftime("%H:%M ist")
            embed = discord.Embed(
                description=f"{text}\n`{stamp}`",
                color=get_track_color(prof.get("exam_track", "NEET")),
            )
            await ch.send(embed=embed)

    async def post_buddy_feed(
        self, guild: Optional[discord.Guild], user_id: int, text: str
    ) -> None:
        """Shares a clean milestone summary into the shared #buddy-feed channel."""
        target_guild = guild or self._get_target_guild()
        if not target_guild:
            return
        feed_id = self.db.get_int_state("ch_shared_feed")
        ch = target_guild.get_channel(feed_id) if feed_id else None
        if not isinstance(ch, discord.TextChannel):
            ch = discord.utils.get(target_guild.text_channels, name=SHARED_FEED_NAME)
        if isinstance(ch, discord.TextChannel):
            prof = self.db.get_profile(user_id)
            dname = (prof.get("display_name") or "student").lower()
            track = (prof.get("exam_track") or "NEET").upper()
            embed = discord.Embed(
                description=f"**{dname}** `[{track}]` · {text}",
                color=get_track_color(track),
            )
            await ch.send(embed=embed)

    async def post_user_mistake(
        self,
        user_id: int,
        mistake_id: int,
        subject: str,
        chapter: str,
        note: str,
        source: str,
    ) -> None:
        """Posts a clean entry into the student's #mistakes channel."""
        guild = self._get_target_guild()
        if not guild:
            return
        ch = self._resolve_user_channel(guild, user_id, "mistakes")
        if ch:
            prof = self.db.get_profile(user_id)
            embed = discord.Embed(
                description=(
                    f"**◈  mistake #{mistake_id} · {subject.lower()} · {chapter.lower()}**\n"
                    f"{note}\n"
                    f"`source: {source}` · `{now_ist().strftime('%d %b %H:%M ist')}`"
                ),
                color=get_track_color(prof.get("exam_track", "NEET")),
            )
            await ch.send(embed=embed)

    async def post_user_report(
        self, guild: discord.Guild, user_id: int, embed: discord.Embed
    ) -> bool:
        """Posts a scheduled or on-demand report into the student's #reports channel."""
        ch = self._resolve_user_channel(guild, user_id, "reports")
        if not ch:
            return False
        await ch.send(embed=embed)
        return True

    async def sync_battle_cards(
        self, guild: Optional[discord.Guild], battles: List[Dict[str, Any]]
    ) -> None:
        """Updates live 1v1 study duel scoreboards and announces victory when finished."""
        if not battles:
            return
        target_guild = guild or self._get_target_guild()
        if not target_guild:
            return

        for b in battles:
            ch_id = b.get("channel_id")
            msg_id = b.get("message_id")
            embed = build_battle_embed(self.db, b)
            if ch_id and msg_id:
                ch = target_guild.get_channel(int(ch_id))
                if isinstance(ch, discord.TextChannel):
                    try:
                        msg = await ch.fetch_message(int(msg_id))
                        await msg.edit(embed=embed)
                    except (discord.NotFound, discord.HTTPException):
                        pass

            if b.get("status") == "completed":
                win_id = b.get("winner_id")
                if win_id:
                    await self.sync_user_dashboards(
                        int(win_id), refresh_profile=True, refresh_quests=False, refresh_chapters=False
                    )
                    w_prof = self.db.get_profile(int(win_id))
                    w_name = (w_prof.get("display_name") or "winner").lower()
                    await self.post_buddy_feed(
                        target_guild,
                        int(win_id),
                        f"👑 **won study duel #{b['id']}** (`{w_name}`) and claimed `+{int(b['wager_coins']) * 2} coins` & `+200 xp`!",
                    )

    @staticmethod
    def _is_focus_vc(channel: Optional[discord.abc.GuildChannel], saved_vc_id: Optional[int]) -> bool:
        if channel is None:
            return False
        if saved_vc_id is not None and channel.id == saved_vc_id:
            return True
        return "focus-room" in channel.name.lower()

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        """Auto-tracks study time for any member joining/leaving 🎧・focus-room."""
        if member.bot:
            return

        focus_vc_id = self.db.get_int_state("ch_shared_vc")
        in_before = self._is_focus_vc(before.channel, focus_vc_id)
        in_after = self._is_focus_vc(after.channel, focus_vc_id)

        uid = member.id
        if in_after and not in_before:
            if after.channel and focus_vc_id != after.channel.id:
                self.db.set_state("ch_shared_vc", str(after.channel.id))
            self.db.ensure_user(uid, display_name=member.display_name)
            started, _ = self.db.start_focus(uid, source="focus room")
            if started:
                await self.sync_user_dashboards(
                    uid, refresh_profile=False, refresh_quests=True, refresh_chapters=False
                )
        elif in_before and not in_after:
            stopped = self.db.stop_focus(uid)
            if stopped:
                mins, src = stopped
                if mins >= 1:
                    xp_gain = mins * 2
                    coins_gain = mins
                    stamina_gain = max(1, mins // 30)
                    res = self.db.apply_progress(
                        user_id=uid,
                        xp_gain=xp_gain,
                        coins_gain=coins_gain,
                        d_stamina=stamina_gain,
                        d_minutes=mins,
                        action_type="study",
                        subject="General",
                    )
                    bonus_txt = " · `daily quest bonus!`" if res["goal_bonus_triggered"] else ""
                    summary = (
                        f"**study** · `{mins}m` ({src}) · "
                        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{stamina_gain} stamina`{bonus_txt}"
                    )
                    await self.post_user_log(uid, summary)
                    await self.post_buddy_feed(member.guild, uid, summary)
                    await self.sync_battle_cards(member.guild, res.get("battle_updates", []))
                await self.sync_user_dashboards(
                    uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False
                )

    @tasks.loop(time=time(hour=4, minute=55, second=0, tzinfo=IST))
    async def morning_reset_task(self) -> None:
        """
        Scheduled 04:55 AM IST rest & day-rollover check for all students:
        evaluates yesterday's quests/rest shields and resets Daily Quests for the new day.
        """
        logger.info("Running scheduled 04:55 AM IST rest & daily quest rollover")
        guild = self._get_target_guild()
        for prof in self.db.get_all_registered_users():
            uid = int(prof["user_id"])
            rolled = self.db.ensure_current_study_day(uid)
            if rolled and guild:
                await self.sync_user_dashboards(
                    uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False
                )
                await self.post_user_log(
                    uid,
                    "**04:55 am ist reset** · rest & streak check complete · daily quests refreshed for today",
                )

    @morning_reset_task.before_loop
    async def before_morning_reset(self) -> None:
        await self.wait_until_ready()

    @tasks.loop(time=time(hour=23, minute=55, second=0, tzinfo=IST))
    async def nightly_reports_task(self) -> None:
        """
        Scheduled 23:55 IST automated report dispatcher:
        - Every day: posts Daily Report to #reports
        - Every Sunday: posts Weekly Report to #reports
        - Last day of month: posts Monthly Report to #reports
        - December 31: posts Yearly Report to #reports
        """
        current = now_ist()
        today_date = current.date()
        is_sunday = today_date.weekday() == 6
        last_day_of_month = calendar.monthrange(today_date.year, today_date.month)[1]
        is_month_end = today_date.day == last_day_of_month
        is_year_end = today_date.month == 12 and today_date.day == 31

        logger.info(
            "Running 23:55 IST reports (daily=True, weekly=%s, monthly=%s, yearly=%s)",
            is_sunday,
            is_month_end,
            is_year_end,
        )

        guild = self._get_target_guild()
        if not guild:
            return

        for prof in self.db.get_all_registered_users():
            uid = int(prof["user_id"])
            self.db.finalize_daily_recap(uid, mark_recap_sent=True)

            daily_data = self.db.build_period_report_data(uid, "daily")
            await self.post_user_report(guild, uid, build_report_embed(daily_data))

            if is_sunday:
                weekly_data = self.db.build_period_report_data(uid, "weekly")
                await self.post_user_report(guild, uid, build_report_embed(weekly_data))

            if is_month_end:
                monthly_data = self.db.build_period_report_data(uid, "monthly")
                await self.post_user_report(guild, uid, build_report_embed(monthly_data))

            if is_year_end:
                yearly_data = self.db.build_period_report_data(uid, "yearly")
                await self.post_user_report(guild, uid, build_report_embed(yearly_data))

            await self.sync_user_dashboards(
                uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False
            )

    @nightly_reports_task.before_loop
    async def before_nightly_reports(self) -> None:
        await self.wait_until_ready()


bot = StudySanctuaryBot()


async def chapter_autocomplete(
    interaction: discord.Interaction, current: str
) -> List[app_commands.Choice[str]]:
    rows = bot.db.search_chapters(interaction.user.id, current)
    return [
        app_commands.Choice(
            name=f"{r['name']} ({r['subject'][:3].lower()} · cl {r['class_level']})"[:100],
            value=r["name"][:100],
        )
        for r in rows[:25]
    ]


# ==============================================================================
# 8. SLASH COMMANDS (PUBLIC / CHANNEL-VISIBLE & MULTI-USER READY)
# ==============================================================================


async def purge_channel_cleanly(channel: discord.TextChannel) -> None:
    """Deletes old messages in a managed channel cleanly."""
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
    description="Create your personal aesthetic study workspace (NEET or JEE) with separated boards.",
)
@app_commands.describe(
    exam="Choose your exam track: NEET (Bio/Phy/Chem) or JEE (Math/Phy/Chem)",
    reset_data="Wipe all your previous XP, levels, chapters, and logs to start fresh from 0 (default: True)",
)
@app_commands.choices(
    exam=[
        app_commands.Choice(name="NEET (Biology · Physics · Chemistry)", value="NEET"),
        app_commands.Choice(name="JEE (Mathematics · Physics · Chemistry)", value="JEE"),
    ]
)
async def setup_world_command(
    interaction: discord.Interaction,
    exam: app_commands.Choice[str],
    reset_data: Optional[bool] = True,
):
    await interaction.response.defer(ephemeral=False)
    guild = interaction.guild
    if not guild:
        await interaction.followup.send("run this command inside your server.")
        return

    member = interaction.user
    uid = member.id
    track = exam.value.upper()
    slug = sanitize_channel_slug(member.display_name)

    if reset_data:
        bot.db.reset_user_progress(uid, exam_track=track, display_name=member.display_name)
    else:
        bot.db.ensure_user(uid, exam_track=track, display_name=member.display_name)

    bot.db.set_state("guild_id", str(guild.id))

    # 1. Shared Study Lounge (open to everyone in your private server)
    shared_overwrites = {
        guild.default_role: discord.PermissionOverwrite(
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
            embed_links=True,
            connect=True,
        ),
    }

    shared_cat = discord.utils.get(guild.categories, name=SHARED_CATEGORY_NAME)
    if not shared_cat:
        shared_cat = await guild.create_category(
            name=SHARED_CATEGORY_NAME,
            overwrites=shared_overwrites,
            reason="Shared Study Lounge setup",
        )
    else:
        await shared_cat.edit(overwrites=shared_overwrites)

    feed_ch = (
        discord.utils.get(shared_cat.text_channels, name=SHARED_FEED_NAME)
        or discord.utils.get(guild.text_channels, name=SHARED_FEED_NAME)
    )
    if not feed_ch:
        feed_ch = await guild.create_text_channel(
            name=SHARED_FEED_NAME,
            category=shared_cat,
            overwrites=shared_overwrites,
            reason="Shared Buddy Feed",
        )
    elif feed_ch.category != shared_cat:
        await feed_ch.edit(category=shared_cat, overwrites=shared_overwrites)
    bot.db.set_state("ch_shared_feed", str(feed_ch.id))

    vc_ch = (
        discord.utils.get(shared_cat.voice_channels, name=SHARED_VOICE_NAME)
        or discord.utils.get(guild.voice_channels, name=SHARED_VOICE_NAME)
    )
    if not vc_ch:
        vc_ch = await guild.create_voice_channel(
            name=SHARED_VOICE_NAME,
            category=shared_cat,
            overwrites=shared_overwrites,
            reason="Shared Focus Voice Room",
        )
    elif vc_ch.category != shared_cat:
        await vc_ch.edit(category=shared_cat, overwrites=shared_overwrites)
    bot.db.set_state("ch_shared_vc", str(vc_ch.id))

    arena_ch = (
        discord.utils.get(shared_cat.text_channels, name=SHARED_ARENA_NAME)
        or discord.utils.get(guild.text_channels, name=SHARED_ARENA_NAME)
    )
    if not arena_ch:
        arena_ch = await guild.create_text_channel(
            name=SHARED_ARENA_NAME,
            category=shared_cat,
            overwrites=shared_overwrites,
            reason="Shared 1v1 Study Battle Arena",
        )
    elif arena_ch.category != shared_cat:
        await arena_ch.edit(category=shared_cat, overwrites=shared_overwrites)
    bot.db.set_state("ch_shared_arena", str(arena_ch.id))

    quiz_ch = (
        discord.utils.get(shared_cat.text_channels, name=SHARED_QUIZ_NAME)
        or discord.utils.get(guild.text_channels, name=SHARED_QUIZ_NAME)
    )
    if not quiz_ch:
        quiz_ch = await guild.create_text_channel(
            name=SHARED_QUIZ_NAME,
            category=shared_cat,
            overwrites=shared_overwrites,
            reason="Dedicated Quiz & Flashcards Arena",
        )
    elif quiz_ch.category != shared_cat:
        await quiz_ch.edit(category=shared_cat, overwrites=shared_overwrites)
    bot.db.set_state("ch_shared_quiz", str(quiz_ch.id))

    gemini_ch = (
        discord.utils.get(shared_cat.text_channels, name=SHARED_GEMINI_CHAT_NAME)
        or discord.utils.get(guild.text_channels, name=SHARED_GEMINI_CHAT_NAME)
    )
    if not gemini_ch:
        gemini_ch = await guild.create_text_channel(
            name=SHARED_GEMINI_CHAT_NAME,
            category=shared_cat,
            topic="Ask any NEET or JEE doubt directly here — supports text & problem screenshots! (Prefix with // to chat without AI)",
            overwrites=shared_overwrites,
            reason="Shared Gemini Study Doubt Chat",
        )
        await gemini_ch.send(
            embed=discord.Embed(
                description=(
                    "**🤖  gemini study chat · neet & jee 2027**\n"
                    "type any physics, chemistry, biology, or math doubt right here (or upload a photo of a question) "
                    "and i'll walk you through it step-by-step.\n\n"
                    "*tip: start a message with `//` if you and your study buddy want to chat without triggering a reply.*"
                ),
                color=ACCENT_COLOR,
            )
        )
    elif gemini_ch.category != shared_cat:
        await gemini_ch.edit(category=shared_cat, overwrites=shared_overwrites)
    bot.db.set_state("ch_shared_gemini", str(gemini_ch.id))

    # 2. Create/Update Personal Aesthetic Category for this student
    personal_cat_name = f"✦・{slug}・{track.lower()}"
    personal_overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_messages=True,
            manage_channels=True,
            embed_links=True,
        ),
    }

    old_cat_id = bot.db.get_user_int_state(uid, "category_id")
    personal_cat = guild.get_channel(old_cat_id) if old_cat_id else None
    if not isinstance(personal_cat, discord.CategoryChannel):
        personal_cat = discord.utils.get(guild.categories, name=personal_cat_name)

    if not personal_cat:
        personal_cat = await guild.create_category(
            name=personal_cat_name,
            overwrites=personal_overwrites,
            reason=f"Personal {track} workspace for {member.display_name}",
        )
    else:
        await personal_cat.edit(name=personal_cat_name, overwrites=personal_overwrites)

    bot.db.set_user_state(uid, "category_id", str(personal_cat.id))

    # Aesthetic channel naming: `⸝⸝・<slug>-profile`, `⸝⸝・<slug>-quests`, etc.
    channels_map: Dict[str, discord.TextChannel] = {}
    for ch_key in MANAGED_TEXT_CHANNELS:
        label = AESTHETIC_CHANNEL_LABELS.get(ch_key, ch_key)
        aesthetic_name = f"⸝⸝・{slug}-{label}"
        saved_ch_id = bot.db.get_user_int_state(uid, f"ch_{ch_key}")
        ch = guild.get_channel(saved_ch_id) if saved_ch_id else None
        if not isinstance(ch, discord.TextChannel):
            ch = discord.utils.get(personal_cat.text_channels, name=aesthetic_name)

        if not ch:
            ch = await guild.create_text_channel(
                name=aesthetic_name,
                category=personal_cat,
                overwrites=personal_overwrites,
                reason=f"Personal {ch_key} channel",
            )
        else:
            await ch.edit(name=aesthetic_name, category=personal_cat, overwrites=personal_overwrites)

        await purge_channel_cleanly(ch)
        bot.db.set_user_state(uid, f"ch_{ch_key}", str(ch.id))
        bot.db.set_state(f"ch_owner_{ch.id}", str(uid))
        channels_map[ch_key] = ch

    # Post separated Student Profile (#<slug>-profile)
    prof_msg = await channels_map["profile"].send(embed=build_profile_embed(bot.db, uid))
    bot.db.set_user_state(uid, "msg_profile", str(prof_msg.id))

    # Post separated Daily Quest Board with Focus Toggle Button (#<slug>-quests)
    quest_msg = await channels_map["quests"].send(
        embed=build_quests_embed(bot.db, uid),
        view=QuestBoardView(bot),
    )
    bot.db.set_user_state(uid, "msg_quests", str(quest_msg.id))

    # Post Syllabus Tracker (#<slug>-chapters)
    default_subj = get_core_subject(track)
    bot.db.set_user_state(uid, "chapters_subject", default_subj)
    bot.db.set_user_state(uid, "chapters_page", "0")
    chap_embed, _, safe_page, _ = build_chapters_embed(
        bot.db, user_id=uid, subject=default_subj, page=0
    )
    bot.db.set_user_state(uid, "chapters_page", str(safe_page))
    chap_msg = await channels_map["chapters"].send(
        embed=chap_embed, view=ChaptersView(bot)
    )
    bot.db.set_user_state(uid, "msg_chapters", str(chap_msg.id))

    reset_note = " (wiped clean and started fresh from **lv. 1 · 0 xp**)" if reset_data else ""
    await interaction.followup.send(
        f"**◈ {member.display_name.lower()}'s {track} sanctuary is ready**{reset_note}\n"
        f"• profile: {channels_map['profile'].mention}\n"
        f"• daily quests & focus button: {channels_map['quests'].mention}\n"
        f"• syllabus chapters: {channels_map['chapters'].mention}\n"
        f"• mistakes & logs: {channels_map['mistakes'].mention} · {channels_map['study-log'].mention}\n"
        f"• automated reports: {channels_map['reports'].mention}\n"
        f"• shared lounge: {feed_ch.mention} · {arena_ch.mention} · {quiz_ch.mention} · {gemini_ch.mention} · {vc_ch.mention}"
    )


@bot.tree.command(
    name="goals",
    description="Set your custom daily study quest targets (minutes, core subject Qs, Physics, Chem, topics).",
)
@app_commands.describe(
    minutes="Daily study minutes target",
    core_questions="Daily Biology MCQs (NEET) or Mathematics Qs (JEE) target",
    physics_questions="Daily Physics questions target",
    chem_questions="Daily Chemistry questions target",
    topics="Daily topics/revisions target",
)
async def goals_command(
    interaction: discord.Interaction,
    minutes: Optional[app_commands.Range[int, 10, 1440]] = None,
    core_questions: Optional[app_commands.Range[int, 0, 2000]] = None,
    physics_questions: Optional[app_commands.Range[int, 0, 2000]] = None,
    chem_questions: Optional[app_commands.Range[int, 0, 2000]] = None,
    topics: Optional[app_commands.Range[int, 1, 50]] = None,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()
    core_lbl = "math" if track == "JEE" else "bio"

    g = bot.db.update_daily_targets(
        user_id=uid,
        minutes=int(minutes) if minutes is not None else None,
        core_qs=int(core_questions) if core_questions is not None else None,
        phy_qs=int(physics_questions) if physics_questions is not None else None,
        chem_qs=int(chem_questions) if chem_questions is not None else None,
        topics=int(topics) if topics is not None else None,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=False, refresh_quests=True, refresh_chapters=False)
    await interaction.followup.send(
        f"**daily quest targets updated for {interaction.user.display_name.lower()}**\n"
        f"`focus` `{g['target_minutes']}m` · "
        f"`{core_lbl}` `{g['target_core_qs']}` · "
        f"`phy` `{g['target_phy_qs']}` · "
        f"`chem` `{g['target_chem_qs']}` · "
        f"`topics` `{g['target_topics']}`"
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
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)

    ok, summary, meta = bot.db.toggle_chapter_stage(uid, chapter, stage.value)
    if not ok or not meta:
        await interaction.followup.send(summary)
        return

    turned_on = meta["turned_on"]
    st = meta["stage"]
    chap_row = meta["chapter"]

    if turned_on:
        d_concepts = 2 if st in ("notes", "topics") else 0
        d_accuracy = 2 if st == "mcqs" else 0
        d_mastery = 2 if st in ("mistakes", "revised") else 0
        res = bot.db.apply_progress(
            user_id=uid,
            xp_gain=60,
            coins_gain=25,
            d_concepts=d_concepts,
            d_accuracy=d_accuracy,
            d_mastery=d_mastery,
            action_type="check",
            subject=chap_row["subject"],
        )
        reward_str = f" · `+{res['xp_added']} xp` · `+{res['coins_added']} coins`"
    else:
        reward_str = ""

    subj = chap_row["subject"]
    all_subj_chaps = bot.db.get_chapters_by_subject(uid, subj)
    idx = next((i for i, c in enumerate(all_subj_chaps) if c["id"] == chap_row["id"]), 0)
    target_page = idx // 6
    bot.db.set_user_state(uid, "chapters_subject", subj)
    bot.db.set_user_state(uid, "chapters_page", str(target_page))

    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=True)
    log_msg = f"**check** · {summary}{reward_str}"
    await bot.post_user_log(uid, log_msg)
    await interaction.followup.send(log_msg)


@bot.tree.command(
    name="study",
    description="Log focused study minutes (+Stamina, proportional XP & Coins).",
)
@app_commands.describe(
    minutes="Minutes studied",
    subject="Optional subject (Biology, Mathematics, Physics, Chemistry)",
    note="Optional study note",
)
async def study_command(
    interaction: discord.Interaction,
    minutes: app_commands.Range[int, 1, 1200],
    subject: Optional[str] = None,
    note: Optional[str] = None,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    canon_subj = normalize_subject(subject, prof.get("exam_track", "NEET")) if subject else "General"

    mins = int(minutes)
    xp_gain = mins * 2
    coins_gain = mins
    stamina_gain = max(1, mins // 30)

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_stamina=stamina_gain,
        d_minutes=mins,
        action_type="study",
        subject=canon_subj,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False)

    note_tag = f" ({note.strip()})" if note else ""
    bonus_tag = " · `daily quest bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**study** · `{mins}m`{note_tag} · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{stamina_gain} stamina`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_user_log(uid, msg)
    await bot.post_buddy_feed(interaction.guild, uid, msg)
    await bot.sync_battle_cards(interaction.guild, res.get("battle_updates", []))
    await interaction.followup.send(msg)


@bot.tree.command(
    name="mcq",
    description="Log solved questions/MCQs (+Accuracy, proportional XP & Coins).",
)
@app_commands.describe(
    subject="Biology (NEET), Mathematics (JEE), Physics, or Chemistry",
    count="Number of questions solved",
    chapter="Optional chapter name",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology (NEET)", value="Biology"),
        app_commands.Choice(name="Mathematics (JEE)", value="Mathematics"),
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
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()
    core_subj = get_core_subject(track)

    subj = subject.value
    n = int(count)

    xp_rate = 1.0 if subj == "Biology" else (2.0 if subj in ("Physics", "Mathematics") else 1.5)
    xp_gain = max(1, int(round(n * xp_rate)))
    coins_gain = max(1, n // 2)
    acc_gain = max(1, n // 20)

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_accuracy=acc_gain,
        d_core=n if subj == core_subj else 0,
        d_phy=n if subj == "Physics" else 0,
        d_chem=n if subj == "Chemistry" else 0,
        action_type="mcq",
        subject=subj,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False)

    chap_tag = f" · `{chapter.strip().lower()}`" if chapter else ""
    bonus_tag = " · `daily quest bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**practice** · `{subj.lower()}` (`+{n} qs`){chap_tag} · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{acc_gain} accuracy`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_user_log(uid, msg)
    await bot.post_buddy_feed(interaction.guild, uid, msg)
    await bot.sync_battle_cards(interaction.guild, res.get("battle_updates", []))
    await interaction.followup.send(msg)


@bot.tree.command(
    name="topic",
    description="Log a completed concept/short note (+Concepts) or revision topic (+Mastery).",
)
@app_commands.describe(
    subject="Biology, Mathematics, Physics, or Chemistry",
    chapter="Chapter name",
    topic="Topic or subtopic covered",
    kind="Concept/short notes (+Concepts) or revision (+Mastery)",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology (NEET)", value="Biology"),
        app_commands.Choice(name="Mathematics (JEE)", value="Mathematics"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ],
    kind=[
        app_commands.Choice(name="concept / short notes (+concepts)", value="concept"),
        app_commands.Choice(name="revision (+mastery)", value="revision"),
    ],
)
async def topic_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
    topic: str,
    kind: app_commands.Choice[str],
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)

    is_concept = kind.value == "concept"
    d_concepts = 2 if is_concept else 0
    d_mastery = 0 if is_concept else 2
    stat_txt = "+2 concepts" if is_concept else "+2 mastery"

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=90 if is_concept else 80,
        coins_gain=40,
        d_concepts=d_concepts,
        d_mastery=d_mastery,
        d_topics=1,
        action_type="topic",
        subject=subject.value,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=True, refresh_chapters=False)

    bonus_tag = " · `daily quest bonus!`" if res["goal_bonus_triggered"] else ""
    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**topic** · `{subject.value.lower()}` · `{chapter.strip().lower()}` — `{topic.strip()}` · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `{stat_txt}`"
        f"{bonus_tag}{lvl_tag}"
    )
    await bot.post_user_log(uid, msg)
    await bot.post_buddy_feed(interaction.guild, uid, msg)
    await interaction.followup.send(msg)


@bot.tree.command(
    name="test",
    description="Log mock test results (+Mastery) and record wrong topics into #mistakes.",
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
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)

    pct = round((score / max_score) * 100, 1)
    prof = bot.db.get_profile(uid)
    is_exam = prof.get("mode") == "exam"

    xp_gain = max(100, int(round(pct * (4.0 if is_exam else 3.0))))
    coins_gain = max(50, int(round(pct * 1.5)))
    mastery_gain = 4 if is_exam else 2

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=xp_gain,
        coins_gain=coins_gain,
        d_mastery=mastery_gain,
        d_concepts=1,
        action_type="test",
        subject="Mock Test",
        tests_count=1,
    )

    wrong_items = [
        w.strip()
        for w in wrong_topics.split(",")
        if w.strip() and w.strip().lower() not in ("none", "nil", "-")
    ]
    for item in wrong_items:
        mid = bot.db.add_mistake(
            user_id=uid,
            subject="Mixed",
            chapter=name.strip().lower(),
            note=item,
            source=f"test: {name.strip()}",
        )
        await bot.post_user_mistake(
            uid, mid, "Mixed", name.strip().lower(), item, f"test: {name.strip()}"
        )

    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)

    lvl_tag = f" · `lv. {res['new_level']}!`" if res["leveled_up"] else ""
    msg = (
        f"**mock test** · `{name.strip()}` (`{score}/{max_score}` · `{pct}%`) · "
        f"`+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{mastery_gain} mastery` · "
        f"`{len(wrong_items)}` logged to `#mistakes`{lvl_tag}"
    )
    await bot.post_user_log(uid, msg)
    await bot.post_buddy_feed(interaction.guild, uid, msg)
    await interaction.followup.send(msg)


@bot.tree.command(
    name="shield",
    description="Activate a rest/exam shield for today until 04:55 AM IST (max 2 per rolling 7 days).",
)
async def shield_command(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    ok, msg = bot.db.activate_shield(uid)
    if ok:
        await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)
        await bot.post_user_log(uid, f"**rest shield** · {msg}")
    await interaction.followup.send(msg)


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
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    new_mode = bot.db.set_mode(uid, mode.value)
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)
    await bot.post_user_log(uid, f"**mode** · switched to `{new_mode}`")
    await interaction.followup.send(f"mode set to `{new_mode}`.")


@bot.tree.command(
    name="quiz",
    description="Generate customizable NEET/JEE MCQs (set batch size, focus & difficulty) with flashcards & notes.",
)
@app_commands.describe(
    subject="Biology (NEET), Mathematics (JEE), Physics, or Chemistry",
    chapter="Chapter name",
    count="Batch size of MCQs (5 to 25, default: 10)",
    focus="All topics or Growth areas (your weak subtopics & traps)",
    difficulty="Easier, Standard (exam level), or Harder",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology (NEET)", value="Biology"),
        app_commands.Choice(name="Mathematics (JEE)", value="Mathematics"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ],
    focus=[
        app_commands.Choice(name="All topics", value="all"),
        app_commands.Choice(name="Growth areas (weak topics & traps)", value="growth"),
    ],
    difficulty=[
        app_commands.Choice(name="Easier", value="easier"),
        app_commands.Choice(name="Standard (about the same)", value="standard"),
        app_commands.Choice(name="Harder", value="harder"),
    ],
)
async def quiz_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
    count: Optional[app_commands.Range[int, 5, 25]] = 10,
    focus: Optional[app_commands.Choice[str]] = None,
    difficulty: Optional[app_commands.Choice[str]] = None,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()

    canon_subj = normalize_subject(subject.value, track)
    matched = bot.db.resolve_chapter(uid, chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()

    batch_size = int(count) if count is not None else 10
    focus_val = focus.value if focus else "all"
    diff_val = difficulty.value if difficulty else "standard"
    weak_notes = bot.db.get_chapter_mistakes(uid, chap_name, limit=6) if focus_val == "growth" else None

    questions, err = await bot.gemini.generate_quiz(
        exam_track=track,
        subject=canon_subj,
        chapter=chap_name,
        count=batch_size,
        focus_mode=focus_val,
        difficulty=diff_val,
        weak_subtopics=weak_notes,
    )
    if err or not questions:
        await interaction.followup.send(err or "failed to generate quiz.")
        return

    session_id = bot.db.save_quiz_session(uid, canon_subj, chap_name, questions)
    sess = bot.db.get_quiz_session(session_id)
    embed = build_quiz_embed(sess, 0)
    view = QuizView(bot, session_id=session_id, owner_id=uid, q_idx=0)
    header_text = (
        f"**{interaction.user.display_name.lower()}** started a `{canon_subj.lower()}` quiz "
        f"(`{batch_size} qs` · `{diff_val}` · `focus: {focus_val}`):"
    )

    quiz_arena_id = bot.db.get_int_state("ch_shared_quiz")
    quiz_arena_ch = (
        interaction.guild.get_channel(quiz_arena_id)
        if (interaction.guild and quiz_arena_id)
        else None
    )
    if not isinstance(quiz_arena_ch, discord.TextChannel) and interaction.guild:
        quiz_arena_ch = discord.utils.get(interaction.guild.text_channels, name=SHARED_QUIZ_NAME)

    current_ch_name = getattr(interaction.channel, "name", "").lower()
    is_already_in_any_quiz_arena = "quiz-arena" in current_ch_name

    if (
        isinstance(quiz_arena_ch, discord.TextChannel)
        and interaction.channel_id != quiz_arena_ch.id
        and not is_already_in_any_quiz_arena
    ):
        quiz_msg = await quiz_arena_ch.send(content=header_text, embed=embed, view=view)
        await interaction.followup.send(
            f"📝 quiz launched in {quiz_arena_ch.mention} → {quiz_msg.jump_url}"
        )
    else:
        await interaction.followup.send(
            content=header_text,
            embed=embed,
            view=view,
        )


@bot.tree.command(
    name="flashcards",
    description="Generate interactive active-recall flashcards for any NEET/JEE chapter.",
)
@app_commands.describe(
    subject="Biology (NEET), Mathematics (JEE), Physics, or Chemistry",
    chapter="Chapter name",
    focus_topic="Optional specific subtopic to focus the flashcards on",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology (NEET)", value="Biology"),
        app_commands.Choice(name="Mathematics (JEE)", value="Mathematics"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ]
)
async def flashcards_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
    focus_topic: Optional[str] = None,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()

    canon_subj = normalize_subject(subject.value, track)
    matched = bot.db.resolve_chapter(uid, chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()

    cards, err = await bot.gemini.generate_flashcards(
        exam_track=track,
        subject=canon_subj,
        chapter=chap_name,
        focus_notes=focus_topic,
    )
    if err or not cards:
        await interaction.followup.send(err or "failed to generate flashcards.")
        return

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=45,
        coins_gain=20,
        d_concepts=1,
        action_type="flashcards",
        subject=canon_subj,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)

    view = FlashcardsView(owner_id=uid, subject=canon_subj, chapter=chap_name, cards=cards)
    await interaction.followup.send(
        content=f"**{interaction.user.display_name.lower()}** generated a flashcard deck (`+{res['xp_added']} xp` · `+1 concepts`):",
        embed=build_flashcard_embed(canon_subj, chap_name, cards, 0, revealed=False),
        view=view,
    )


@bot.tree.command(
    name="notes",
    description="Generate concise revision notes & exam traps for any NEET/JEE chapter (+Concepts & Mastery).",
)
@app_commands.describe(
    subject="Biology (NEET), Mathematics (JEE), Physics, or Chemistry",
    chapter="Chapter name",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
@app_commands.choices(
    subject=[
        app_commands.Choice(name="Biology (NEET)", value="Biology"),
        app_commands.Choice(name="Mathematics (JEE)", value="Mathematics"),
        app_commands.Choice(name="Physics", value="Physics"),
        app_commands.Choice(name="Chemistry", value="Chemistry"),
    ]
)
async def notes_command(
    interaction: discord.Interaction,
    subject: app_commands.Choice[str],
    chapter: str,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()

    canon_subj = normalize_subject(subject.value, track)
    matched = bot.db.resolve_chapter(uid, chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()
    weak_notes = bot.db.get_chapter_mistakes(uid, chap_name, limit=6)

    guide, err = await bot.gemini.generate_study_guide(
        exam_track=track,
        subject=canon_subj,
        chapter=chap_name,
        weak_notes=weak_notes,
    )
    if err or not guide:
        await interaction.followup.send(err or "failed to generate revision notes.")
        return

    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=60,
        coins_gain=25,
        d_concepts=1,
        d_mastery=1,
        action_type="notes",
        subject=canon_subj,
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)

    embed = build_study_guide_embed(track, canon_subj, chap_name, guide)
    await bot.post_user_log(uid, f"**revision notes** · `{chap_name}` · `+{res['xp_added']} xp`")
    await interaction.followup.send(
        content=f"**{interaction.user.display_name.lower()}** created revision notes (`+{res['xp_added']} xp` · `+1 concepts` · `+1 mastery`):",
        embed=embed,
    )


@bot.tree.command(
    name="analyze",
    description="Get tailored AI feedback on your chapter notes/mistakes right in the channel (+Mastery XP).",
)
@app_commands.describe(
    chapter="Chapter name",
    details="Your specific mistakes, score, or doubts in this chapter",
)
@app_commands.autocomplete(chapter=chapter_autocomplete)
async def analyze_command(
    interaction: discord.Interaction,
    chapter: str,
    details: str,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    prof = bot.db.get_profile(uid)
    track = (prof.get("exam_track") or "NEET").upper()

    matched = bot.db.resolve_chapter(uid, chapter)
    chap_name = matched["name"] if matched else chapter.strip().lower()

    if matched:
        stage_summary = (
            f"notes: {'done' if matched['notes'] else 'pending'}, "
            f"topics: {'done' if matched['topics'] else 'pending'}, "
            f"mcqs: {'done' if matched['mcqs'] else 'pending'}, "
            f"mistakes reviewed: {'done' if matched['mistakes'] else 'pending'}, "
            f"revised: {'done' if matched['revised'] else 'pending'}"
        )
    else:
        stage_summary = "custom chapter (not in default checklist)"

    logged_mistakes = bot.db.get_chapter_mistakes(uid, chap_name, limit=8)

    report, err = await bot.gemini.analyze_chapter(
        exam_track=track,
        chapter=chap_name,
        details=details,
        chapter_stage_summary=stage_summary,
        logged_mistakes=logged_mistakes,
    )
    if err or not report:
        await interaction.followup.send(err or "analysis failed.")
        return

    is_exam = prof.get("mode") == "exam"
    mastery_gain = 3 if is_exam else 2
    res = bot.db.apply_progress(
        user_id=uid,
        xp_gain=100 if is_exam else 75,
        coins_gain=35,
        d_mastery=mastery_gain,
        action_type="analyze",
        subject=matched["subject"] if matched else "General",
    )
    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)

    strengths = "\n".join(f"· {s}" for s in report.strength_areas) or "· none noted"
    focus = "\n".join(f"· {f}" for f in report.focus_areas) or "· none noted"
    tips = "\n".join(f"· {t}" for t in report.revision_tips) or "· review key examples"

    embed = discord.Embed(
        description=(
            f"**◈  analysis · {chap_name}  [{track}]**\n"
            f"`for {interaction.user.display_name.lower()}` · `+{res['xp_added']} xp` · `+{res['coins_added']} coins` · `+{mastery_gain} mastery`"
        ),
        color=get_track_color(track),
    )
    embed.add_field(name="strength areas", value=strengths, inline=False)
    embed.add_field(name="focus areas", value=focus, inline=False)
    embed.add_field(name="next revision steps", value=tips, inline=False)

    await bot.post_user_log(
        uid, f"**analyze** · `{chap_name}` · `+{res['xp_added']} xp` · `+{mastery_gain} mastery`"
    )
    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="report",
    description="View and post your Daily, Weekly, Monthly, or Yearly study report.",
)
@app_commands.describe(
    period="Choose report timeframe: daily, weekly, monthly, or yearly",
)
@app_commands.choices(
    period=[
        app_commands.Choice(name="daily", value="daily"),
        app_commands.Choice(name="weekly", value="weekly"),
        app_commands.Choice(name="monthly", value="monthly"),
        app_commands.Choice(name="yearly", value="yearly"),
    ]
)
async def report_command(
    interaction: discord.Interaction,
    period: Optional[app_commands.Choice[str]] = None,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    chosen = period.value if period else "daily"

    report_data = bot.db.build_period_report_data(uid, chosen)  # type: ignore[arg-type]
    embed = build_report_embed(report_data)

    if interaction.guild:
        await bot.post_user_report(interaction.guild, uid, embed)

    await interaction.followup.send(embed=embed)


@bot.tree.command(
    name="battle",
    description="Challenge your study buddy to a live 1v1 focus-minute or MCQ duel!",
)
@app_commands.describe(
    opponent="Your study buddy to challenge",
    goal_type="Race by Focus Minutes or Solved MCQs/Questions",
    target="Target amount to win (e.g., 120 minutes or 100 questions)",
    wager="Coin pot per player (winner takes double + 200 bonus XP)",
)
@app_commands.choices(
    goal_type=[
        app_commands.Choice(name="Focus Minutes (study time race)", value="minutes"),
        app_commands.Choice(name="Solved Questions / MCQs (practice race)", value="questions"),
    ]
)
async def battle_command(
    interaction: discord.Interaction,
    opponent: discord.Member,
    goal_type: app_commands.Choice[str],
    target: app_commands.Range[int, 10, 2000],
    wager: Optional[app_commands.Range[int, 0, 1000]] = 50,
):
    await interaction.response.defer(ephemeral=False)
    uid = interaction.user.id
    if opponent.bot or opponent.id == uid:
        await interaction.followup.send("pick your study buddy (another human in the server) to duel!")
        return

    bot.db.ensure_user(uid, display_name=interaction.user.display_name)
    bot.db.ensure_user(opponent.id, display_name=opponent.display_name)

    coin_wager = int(wager) if wager is not None else 50
    battle_id, err = bot.db.create_battle(
        challenger_id=uid,
        opponent_id=opponent.id,
        battle_type=goal_type.value,
        target_amount=int(target),
        wager_coins=coin_wager,
    )
    if err or battle_id is None:
        await interaction.followup.send(err or "could not create battle.")
        return

    await bot.sync_user_dashboards(uid, refresh_profile=True, refresh_quests=False, refresh_chapters=False)
    battle = bot.db.get_battle(battle_id)
    if not battle:
        await interaction.followup.send("could not create battle.")
        return

    embed = build_battle_embed(bot.db, battle)
    view = BattleChallengeView(bot, battle_id=battle_id)
    challenge_text = f"{opponent.mention} — **{interaction.user.display_name.lower()}** challenged you to a study duel!"

    arena_id = bot.db.get_int_state("ch_shared_arena")
    arena_ch = (
        interaction.guild.get_channel(arena_id)
        if (interaction.guild and arena_id)
        else None
    )
    if not isinstance(arena_ch, discord.TextChannel) and interaction.guild:
        arena_ch = discord.utils.get(interaction.guild.text_channels, name=SHARED_ARENA_NAME)

    if isinstance(arena_ch, discord.TextChannel) and interaction.channel_id != arena_ch.id:
        sent_msg = await arena_ch.send(content=challenge_text, embed=embed, view=view)
        await interaction.followup.send(
            f"⚔️ duel posted in {arena_ch.mention} → {sent_msg.jump_url}"
        )
    else:
        sent_msg = await interaction.followup.send(
            content=challenge_text,
            embed=embed,
            view=view,
            wait=True,
        )
    bot.db.set_battle_message(battle_id, sent_msg.channel.id, sent_msg.id)


@bot.tree.error
async def on_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    if isinstance(error, app_commands.CheckFailure):
        return
    logger.error("Slash command error: %s\n%s", error, traceback.format_exc())
    text = f"error: `{error}`"
    try:
        if interaction.response.is_done():
            await interaction.followup.send(text)
        else:
            await interaction.response.send_message(text)
    except discord.HTTPException:
        pass


# ==============================================================================
# 9. ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    start_keep_alive_server()
    bot.run(DISCORD_TOKEN)
