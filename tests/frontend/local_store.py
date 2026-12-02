import json
import math
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any

DATABASE_PATH = Path(__file__).resolve().parents[1] / "fitness_data.sqlite3"


def _connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def init_store() -> None:
    connection = _connect()
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS workout_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                completed_at TEXT NOT NULL,
                workout_name TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL,
                calories_estimate INTEGER NOT NULL,
                exercises_json TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS journal_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS challenge_checkins (
                challenge TEXT NOT NULL,
                checkin_date TEXT NOT NULL,
                PRIMARY KEY (challenge, checkin_date)
            );
            CREATE TABLE IF NOT EXISTS favorites (
                exercise_name TEXT PRIMARY KEY,
                added_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS water_intake (
                intake_date TEXT PRIMARY KEY,
                glasses INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS body_measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                measured_on TEXT NOT NULL,
                weight_kg REAL,
                height_cm REAL,
                chest_cm REAL,
                waist_cm REAL,
                hips_cm REAL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_body_measurements_measured_on
                ON body_measurements (measured_on DESC, id DESC);
            CREATE TABLE IF NOT EXISTS meal_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_date TEXT NOT NULL,
                logged_at TEXT NOT NULL,
                meal_type TEXT NOT NULL,
                food_name TEXT NOT NULL,
                calories REAL NOT NULL,
                protein_g REAL NOT NULL,
                carbs_g REAL NOT NULL,
                fat_g REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_meal_entries_date_logged
                ON meal_entries (meal_date, logged_at DESC);
            """
        )
        connection.commit()
    finally:
        connection.close()


def add_body_measurement(
    measured_on: date,
    weight_kg: float | None = None,
    height_cm: float | None = None,
    chest_cm: float | None = None,
    waist_cm: float | None = None,
    hips_cm: float | None = None,
) -> int:
    measurements = {
        "weight_kg": weight_kg,
        "height_cm": height_cm,
        "chest_cm": chest_cm,
        "waist_cm": waist_cm,
        "hips_cm": hips_cm,
    }
    clean_values: dict[str, float | None] = {}
    for name, value in measurements.items():
        if value is None:
            clean_values[name] = None
            continue
        number = float(value)
        if not math.isfinite(number) or not 0 < number <= 500:
            raise ValueError(f"{name.replace('_', ' ').capitalize()} must be between 0 and 500.")
        clean_values[name] = number
    if all(value is None for value in clean_values.values()):
        raise ValueError("Enter at least one measurement before saving.")

    connection = _connect()
    try:
        cursor = connection.execute(
            """
            INSERT INTO body_measurements (
                measured_on, weight_kg, height_cm, chest_cm, waist_cm, hips_cm, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                measured_on.isoformat(),
                clean_values["weight_kg"],
                clean_values["height_cm"],
                clean_values["chest_cm"],
                clean_values["waist_cm"],
                clean_values["hips_cm"],
                datetime.now().astimezone().isoformat(timespec="seconds"),
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)
    finally:
        connection.close()


def list_body_measurements(limit: int = 100) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        rows = connection.execute(
            """
            SELECT * FROM body_measurements
            ORDER BY measured_on DESC, id DESC
            LIMIT ?
            """,
            (max(1, min(int(limit), 500)),),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def add_workout_log(
    workout_name: str,
    duration_minutes: int,
    calories_estimate: int,
    exercises: list[dict[str, Any]],
    notes: str = "",
) -> int:
    connection = _connect()
    try:
        cursor = connection.execute(
            """
            INSERT INTO workout_logs (
                completed_at, workout_name, duration_minutes,
                calories_estimate, exercises_json, notes
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().astimezone().isoformat(timespec="seconds"),
                workout_name.strip() or "Workout",
                max(0, int(duration_minutes)),
                max(0, int(calories_estimate)),
                json.dumps(exercises, ensure_ascii=False),
                notes.strip()[:2000],
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)
    finally:
        connection.close()


def list_workout_logs(limit: int = 100) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT * FROM workout_logs ORDER BY completed_at DESC, id DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        ).fetchall()
        return [
            {
                **dict(row),
                "exercises": json.loads(row["exercises_json"]),
            }
            for row in rows
        ]
    finally:
        connection.close()


def get_workout_minutes_by_day(days: int = 7) -> dict[str, int]:
    days = max(1, min(int(days), 90))
    start_date = date.fromordinal(date.today().toordinal() - days + 1)
    connection = _connect()
    try:
        rows = connection.execute(
            """
            SELECT substr(completed_at, 1, 10) AS workout_date,
                   SUM(duration_minutes) AS minutes
            FROM workout_logs
            WHERE completed_at >= ?
            GROUP BY workout_date
            """,
            (start_date.isoformat(),),
        ).fetchall()
        return {str(row["workout_date"]): int(row["minutes"]) for row in rows}
    finally:
        connection.close()


def get_today_workout_minutes() -> int:
    return get_workout_minutes_by_day(1).get(date.today().isoformat(), 0)


def get_workout_totals(on_date: date | None = None) -> dict[str, int]:
    workout_date = (on_date or date.today()).isoformat()
    connection = _connect()
    try:
        row = connection.execute(
            """
            SELECT COUNT(*) AS sessions,
                   COALESCE(SUM(duration_minutes), 0) AS minutes,
                   COALESCE(SUM(calories_estimate), 0) AS calories
            FROM workout_logs
            WHERE substr(completed_at, 1, 10) = ?
            """,
            (workout_date,),
        ).fetchone()
        return {
            "sessions": int(row["sessions"]),
            "minutes": int(row["minutes"]),
            "calories": int(row["calories"]),
        }
    finally:
        connection.close()


def get_total_workout_count() -> int:
    connection = _connect()
    try:
        row = connection.execute("SELECT COUNT(*) AS sessions FROM workout_logs").fetchone()
        return int(row["sessions"])
    finally:
        connection.close()


def get_workout_streak() -> int:
    days = set(get_workout_minutes_by_day(90))
    cursor = date.today()
    if cursor.isoformat() not in days:
        cursor = date.fromordinal(cursor.toordinal() - 1)
    streak = 0
    while cursor.isoformat() in days:
        streak += 1
        cursor = date.fromordinal(cursor.toordinal() - 1)
    return streak


def add_journal_entry(entry_type: str, title: str, body: str) -> int:
    allowed_types = {"workout", "progress", "note"}
    if entry_type not in allowed_types:
        raise ValueError("Unsupported journal entry type.")
    if not title.strip() or not body.strip():
        raise ValueError("A title and entry are required.")
    connection = _connect()
    try:
        cursor = connection.execute(
            """
            INSERT INTO journal_entries (created_at, entry_type, title, body)
            VALUES (?, ?, ?, ?)
            """,
            (
                datetime.now().astimezone().isoformat(timespec="seconds"),
                entry_type,
                title.strip()[:120],
                body.strip()[:4000],
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)
    finally:
        connection.close()


def list_journal_entries(limit: int = 100) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT * FROM journal_entries ORDER BY created_at DESC, id DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def delete_journal_entry(entry_id: int) -> None:
    connection = _connect()
    try:
        connection.execute("DELETE FROM journal_entries WHERE id = ?", (int(entry_id),))
        connection.commit()
    finally:
        connection.close()


def complete_challenge_day(challenge: str, completed_on: date | None = None) -> bool:
    if not challenge.strip():
        raise ValueError("A challenge name is required.")
    connection = _connect()
    try:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO challenge_checkins (challenge, checkin_date)
            VALUES (?, ?)
            """,
            (challenge.strip()[:80], (completed_on or date.today()).isoformat()),
        )
        connection.commit()
        return cursor.rowcount == 1
    finally:
        connection.close()


def get_challenge_dates(challenge: str) -> set[str]:
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT checkin_date FROM challenge_checkins WHERE challenge = ?",
            (challenge,),
        ).fetchall()
        return {str(row["checkin_date"]) for row in rows}
    finally:
        connection.close()


def toggle_favorite(exercise_name: str) -> bool:
    name = exercise_name.strip()
    if not name:
        raise ValueError("An exercise name is required.")
    connection = _connect()
    try:
        existing = connection.execute(
            "SELECT 1 FROM favorites WHERE exercise_name = ?", (name,)
        ).fetchone()
        if existing:
            connection.execute(
                "DELETE FROM favorites WHERE exercise_name = ?", (name,)
            )
            is_favorite = False
        else:
            connection.execute(
                "INSERT INTO favorites (exercise_name, added_at) VALUES (?, ?)",
                (name, datetime.now().astimezone().isoformat(timespec="seconds")),
            )
            is_favorite = True
        connection.commit()
        return is_favorite
    finally:
        connection.close()


def list_favorites() -> set[str]:
    connection = _connect()
    try:
        rows = connection.execute(
            "SELECT exercise_name FROM favorites ORDER BY exercise_name"
        ).fetchall()
        return {str(row["exercise_name"]) for row in rows}
    finally:
        connection.close()


def get_water_glasses(on_date: date | None = None) -> int:
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT glasses FROM water_intake WHERE intake_date = ?",
            ((on_date or date.today()).isoformat(),),
        ).fetchone()
        return int(row["glasses"]) if row else 0
    finally:
        connection.close()


def add_water_glasses(count: int = 1, on_date: date | None = None) -> int:
    if count < 1:
        raise ValueError("Water amount must be positive.")
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO water_intake (intake_date, glasses) VALUES (?, ?)
            ON CONFLICT(intake_date) DO UPDATE SET glasses = glasses + excluded.glasses
            """,
            ((on_date or date.today()).isoformat(), int(count)),
        )
        connection.commit()
        row = connection.execute(
            "SELECT glasses FROM water_intake WHERE intake_date = ?",
            ((on_date or date.today()).isoformat(),),
        ).fetchone()
        return int(row["glasses"])
    finally:
        connection.close()


def set_water_glasses(count: int, on_date: date | None = None) -> None:
    if count < 0:
        raise ValueError("Water amount cannot be negative.")
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO water_intake (intake_date, glasses) VALUES (?, ?)
            ON CONFLICT(intake_date) DO UPDATE SET glasses = excluded.glasses
            """,
            ((on_date or date.today()).isoformat(), int(count)),
        )
        connection.commit()
    finally:
        connection.close()


def add_meal_entry(
    meal_date: date,
    meal_type: str,
    food_name: str,
    calories: float,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
) -> int:
    allowed_meals = {"Breakfast", "Lunch", "Dinner", "Snack"}
    if meal_type not in allowed_meals:
        raise ValueError("Choose a supported meal type.")
    clean_name = food_name.strip()
    if not clean_name:
        raise ValueError("Enter a food or meal name.")
    values = {
        "calories": calories,
        "protein": protein_g,
        "carbohydrates": carbs_g,
        "fat": fat_g,
    }
    clean_values: dict[str, float] = {}
    for name, value in values.items():
        number = float(value)
        limit = 10000 if name == "calories" else 1000
        if not math.isfinite(number) or not 0 <= number <= limit:
            raise ValueError(f"{name.capitalize()} must be between 0 and {limit}.")
        clean_values[name] = number
    if not any(clean_values.values()):
        raise ValueError("Enter at least one nutrition estimate before saving.")
    connection = _connect()
    try:
        cursor = connection.execute(
            """
            INSERT INTO meal_entries (
                meal_date, logged_at, meal_type, food_name, calories,
                protein_g, carbs_g, fat_g
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                meal_date.isoformat(),
                datetime.now().astimezone().isoformat(timespec="seconds"),
                meal_type,
                clean_name[:160],
                clean_values["calories"],
                clean_values["protein"],
                clean_values["carbohydrates"],
                clean_values["fat"],
            ),
        )
        connection.commit()
        return int(cursor.lastrowid)
    finally:
        connection.close()


def list_meal_entries(
    on_date: date | None = None, limit: int = 200
) -> list[dict[str, Any]]:
    connection = _connect()
    try:
        if on_date is None:
            rows = connection.execute(
                """
                SELECT * FROM meal_entries
                ORDER BY meal_date DESC, logged_at DESC, id DESC
                LIMIT ?
                """,
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT * FROM meal_entries
                WHERE meal_date = ?
                ORDER BY logged_at DESC, id DESC
                LIMIT ?
                """,
                (on_date.isoformat(), max(1, min(int(limit), 500))),
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_daily_macros(on_date: date | None = None) -> dict[str, float]:
    connection = _connect()
    try:
        row = connection.execute(
            """
            SELECT COALESCE(SUM(calories), 0) AS calories,
                   COALESCE(SUM(protein_g), 0) AS protein_g,
                   COALESCE(SUM(carbs_g), 0) AS carbs_g,
                   COALESCE(SUM(fat_g), 0) AS fat_g
            FROM meal_entries WHERE meal_date = ?
            """,
            ((on_date or date.today()).isoformat(),),
        ).fetchone()
        return {key: float(row[key]) for key in ("calories", "protein_g", "carbs_g", "fat_g")}
    finally:
        connection.close()


def get_setting(key: str, default: str) -> str:
    connection = _connect()
    try:
        row = connection.execute(
            "SELECT setting_value FROM settings WHERE setting_key = ?", (key,)
        ).fetchone()
        return str(row["setting_value"]) if row else default
    finally:
        connection.close()


def set_setting(key: str, value: str) -> None:
    connection = _connect()
    try:
        connection.execute(
            """
            INSERT INTO settings (setting_key, setting_value) VALUES (?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
            """,
            (key, value),
        )
        connection.commit()
    finally:
        connection.close()


def clear_progress() -> None:
    connection = _connect()
    try:
        connection.executescript(
            """
            DELETE FROM workout_logs;
            DELETE FROM journal_entries;
            DELETE FROM challenge_checkins;
            DELETE FROM favorites;
            DELETE FROM water_intake;
            DELETE FROM body_measurements;
            DELETE FROM meal_entries;
            """
        )
        connection.commit()
    finally:
        connection.close()
