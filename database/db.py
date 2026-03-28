import sqlite3
from pathlib import Path
from typing import Optional, List, Tuple


DB_PATH = Path(__file__).resolve().parent / "bot.db"


def get_connection() -> sqlite3.Connection:
    """
    Повертає нове підключення до бази даних SQLite.
    УВАГА: підключення потрібно закривати після використання.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Ініціалізація таблиць бази даних.
    Викликається при старті бота.
    """
    conn = get_connection()
    cur = conn.cursor()

    # Користувачі
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER UNIQUE NOT NULL,
            name TEXT,
            phone TEXT,
            is_subscribed INTEGER DEFAULT 0
        )
        """
    )

    # Робочі дні
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS work_days (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT UNIQUE NOT NULL,         -- YYYY-MM-DD
            is_closed INTEGER DEFAULT 0
        )
        """
    )

    # Часові слоти
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS time_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            work_day_id INTEGER NOT NULL,
            time TEXT NOT NULL,                -- HH:MM
            is_available INTEGER DEFAULT 1,
            FOREIGN KEY (work_day_id) REFERENCES work_days (id)
        )
        """
    )

    # Записи клієнтів
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            work_day_id INTEGER NOT NULL,
            time_slot_id INTEGER NOT NULL,
            appointment_datetime TEXT NOT NULL,   -- ISO datetime
            status TEXT DEFAULT 'active',         -- active / cancelled
            reminder_job_id TEXT,                 -- ID задачі APScheduler
            created_at TEXT NOT NULL,
            UNIQUE (user_id, status)              -- один активний запис на користувача
                ON CONFLICT IGNORE,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (work_day_id) REFERENCES work_days (id),
            FOREIGN KEY (time_slot_id) REFERENCES time_slots (id)
        )
        """
    )

    conn.commit()

    # Нормалізація старих записів: якщо статус NULL, вважаємо їх скасованими
    # щоб вони не блокували нові бронювання.
    cur.execute(
        """
        UPDATE bookings
        SET status = 'cancelled'
        WHERE status IS NULL
        """
    )

    conn.close()


def get_or_create_user(tg_id: int) -> int:
    """
    Повертає внутрішній ID користувача з таблиці users.
    Якщо користувач не існує – створює його.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT id FROM users WHERE tg_id = ?", (tg_id,))
    row = cur.fetchone()
    if row:
        user_id = row["id"]
    else:
        cur.execute("INSERT INTO users (tg_id) VALUES (?)", (tg_id,))
        user_id = cur.lastrowid
        conn.commit()

    conn.close()
    return user_id


def update_user_info(tg_id: int, name: str, phone: str) -> None:
    """
    Оновлює ПІБ та телефон користувача.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET name = ?, phone = ? WHERE tg_id = ?",
        (name, phone, tg_id),
    )
    conn.commit()
    conn.close()


def set_user_subscription(tg_id: int, is_subscribed: bool) -> None:
    """
    Оновлює статус підписки користувача.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET is_subscribed = ? WHERE tg_id = ?",
        (1 if is_subscribed else 0, tg_id),
    )
    conn.commit()
    conn.close()


def user_has_active_booking(user_id: int) -> bool:
    """
    Перевіряє, чи є у користувача активний запис (status = 'active').
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) AS c FROM bookings WHERE user_id = ? AND status = 'active'",
        (user_id,),
    )
    row = cur.fetchone()
    conn.close()
    return bool(row["c"])


def create_work_day(date_str: str) -> int:
    """
    Створює робочий день (якщо ще не існує) і повертає його ID.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM work_days WHERE date = ?", (date_str,))
    row = cur.fetchone()
    if row:
        day_id = row["id"]
    else:
        cur.execute("INSERT INTO work_days (date) VALUES (?)", (date_str,))
        day_id = cur.lastrowid
        conn.commit()
    conn.close()
    return day_id


def add_time_slot(date_str: str, time_str: str) -> None:
    """
    Додає часовий слот до вказаного дня.
    """
    day_id = create_work_day(date_str)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO time_slots (work_day_id, time)
        VALUES (?, ?)
        """,
        (day_id, time_str),
    )
    conn.commit()
    conn.close()


def get_available_days_with_slots(limit_days: int = 30) -> List[str]:
    """
    Повертає список дат (YYYY-MM-DD) на найближчі limit_days,
    де є хоча б один доступний слот.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT DISTINCT wd.date
        FROM work_days wd
        JOIN time_slots ts ON ts.work_day_id = wd.id
        WHERE wd.is_closed = 0 AND ts.is_available = 1
        ORDER BY wd.date
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [r["date"] for r in rows][:limit_days]


def get_available_slots_for_date(date_str: str) -> List[Tuple[int, str]]:
    """
    Повертає список доступних слотів для конкретної дати:
    (id слоту, час у форматі HH:MM).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT ts.id, ts.time
        FROM time_slots ts
        JOIN work_days wd ON wd.id = ts.work_day_id
        WHERE wd.date = ? AND wd.is_closed = 0 AND ts.is_available = 1
        ORDER BY ts.time
        """,
        (date_str,),
    )
    rows = cur.fetchall()
    conn.close()
    return [(r["id"], r["time"]) for r in rows]


def get_slot_info(slot_id: int) -> Optional[sqlite3.Row]:
    """
    Повертає інформацію про слот разом з датою дня.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT ts.id AS slot_id,
               ts.time AS time,
               wd.id AS day_id,
               wd.date AS date
        FROM time_slots ts
        JOIN work_days wd ON wd.id = ts.work_day_id
        WHERE ts.id = ?
        """,
        (slot_id,),
    )
    row = cur.fetchone()
    conn.close()
    return row


def mark_slot_unavailable(slot_id: int) -> None:
    """
    Позначає слот як недоступний.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE time_slots SET is_available = 0 WHERE id = ?", (slot_id,))
    conn.commit()
    conn.close()


def mark_slot_available(slot_id: int) -> None:
    """
    Позначає слот як доступний.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE time_slots SET is_available = 1 WHERE id = ?", (slot_id,))
    conn.commit()
    conn.close()


def create_booking(
    user_id: int,
    day_id: int,
    slot_id: int,
    appointment_datetime: str,
    created_at: str,
) -> Optional[int]:
    """
    Створює новий запис зі статусом 'active'.
    Якщо в користувача вже є активний запис
    (через UNIQUE (user_id, status)), повернеться None.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO bookings (
                user_id, work_day_id, time_slot_id,
                appointment_datetime, created_at, status
            ) VALUES (?, ?, ?, ?, ?, 'active')
            """,
            (user_id, day_id, slot_id, appointment_datetime, created_at),
        )
        booking_id = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        booking_id = None
    finally:
        conn.close()
    return booking_id


def set_booking_reminder_job(booking_id: int, job_id: Optional[str]) -> None:
    """
    Зберігає або очищає ID задачі нагадування для запису.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE bookings SET reminder_job_id = ? WHERE id = ?",
        (job_id, booking_id),
    )
    conn.commit()
    conn.close()


def cancel_booking_by_user(tg_id: int) -> Optional[sqlite3.Row]:
    """
    Скасовує активний запис користувача (якщо є) та повертає інформацію
    про цей запис для подальшої обробки (розблокування слоту, скасування задачі тощо).
    """
    conn = get_connection()
    cur = conn.cursor()

    # Знаходимо user_id по tg_id
    cur.execute("SELECT id FROM users WHERE tg_id = ?", (tg_id,))
    user_row = cur.fetchone()
    if not user_row:
        conn.close()
        return None
    user_id = user_row["id"]

    # Беремо будь-який активний запис цього користувача (наприклад, найближчий)
    cur.execute(
        """
        SELECT b.id AS booking_id,
               b.reminder_job_id,
               b.time_slot_id,
               wd.date,
               ts.time
        FROM bookings b
        JOIN work_days wd ON wd.id = b.work_day_id
        JOIN time_slots ts ON ts.id = b.time_slot_id
        WHERE b.user_id = ? AND b.status = 'active'
        ORDER BY b.appointment_datetime ASC
        LIMIT 1
        """,
        (user_id,),
    )
    row = cur.fetchone()
    if not row:
        conn.close()
        return None

    # Скасовуємо всі активні записи користувача, щоб вони більше не блокували нові бронювання
    cur.execute(
        "UPDATE bookings SET status = 'cancelled' WHERE user_id = ? AND status = 'active'",
        (user_id,),
    )
    conn.commit()
    conn.close()
    return row


def get_future_bookings_for_reminders() -> List[sqlite3.Row]:
    """
    Повертає всі активні майбутні записи для яких потрібно запланувати нагадування.
    Використовується при старті бота для відновлення задач APScheduler.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT b.id AS booking_id,
               b.appointment_datetime,
               b.reminder_job_id,
               u.tg_id
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        WHERE b.status = 'active'
        """
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def close_day(date_str: str) -> None:
    """
    Повністю закриває день (нові записи неможливі).
    Існуючі слоти позначаються як недоступні.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE work_days SET is_closed = 1 WHERE date = ?", (date_str,))
    cur.execute(
        """
        UPDATE time_slots
        SET is_available = 0
        WHERE work_day_id IN (SELECT id FROM work_days WHERE date = ?)
        """,
        (date_str,),
    )
    conn.commit()
    conn.close()


def admin_get_bookings_for_date(date_str: str) -> List[sqlite3.Row]:
    """
    Повертає всі записи на вказану дату для перегляду адміністратором.
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT b.id AS booking_id,
               u.tg_id,
               u.name,
               u.phone,
               ts.time,
               b.status
        FROM bookings b
        JOIN users u ON u.id = b.user_id
        JOIN work_days wd ON wd.id = b.work_day_id
        JOIN time_slots ts ON ts.id = b.time_slot_id
        WHERE wd.date = ?
        ORDER BY ts.time
        """,
        (date_str,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def _work_day_id_by_date(conn: sqlite3.Connection, date_str: str) -> Optional[int]:
    cur = conn.cursor()
    cur.execute("SELECT id FROM work_days WHERE date = ?", (date_str,))
    row = cur.fetchone()
    return row["id"] if row else None


def admin_get_days_with_slots(limit_days: int = 60) -> List[str]:
    """
    Повертає список дат (YYYY-MM-DD), де існують будь-які слоти (доступні чи ні).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT DISTINCT wd.date
        FROM work_days wd
        JOIN time_slots ts ON ts.work_day_id = wd.id
        ORDER BY wd.date
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [r["date"] for r in rows][:limit_days]


def admin_get_slots_for_date(date_str: str) -> List[sqlite3.Row]:
    """
    Повертає всі слоти на дату для адміна (включно з недоступними).
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT ts.id AS slot_id,
               ts.time,
               ts.is_available
        FROM time_slots ts
        JOIN work_days wd ON wd.id = ts.work_day_id
        WHERE wd.date = ?
        ORDER BY ts.time
        """,
        (date_str,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def delete_time_slot_by_id(slot_id: int) -> bool:
    """
    Видаляє часовий слот за ID.
    Повертає True якщо видалено, False якщо є активний запис або слота не існує.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT COUNT(*) AS c FROM bookings WHERE time_slot_id = ? AND status = 'active'",
            (slot_id,),
        )
        if cur.fetchone()["c"]:
            return False

        cur.execute("DELETE FROM time_slots WHERE id = ?", (slot_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def admin_clear_all_bookings() -> int:
    """
    Повністю очищає історію записів (таблиця bookings).
    Додатково робить всі слоти знову доступними.
    Повертає кількість видалених записів.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) AS c FROM bookings")
        count = int(cur.fetchone()["c"])

        cur.execute("DELETE FROM bookings")
        cur.execute("UPDATE time_slots SET is_available = 1")
        conn.commit()
        return count
    finally:
        conn.close()


def delete_time_slot_by_datetime(date_str: str, time_str: str) -> bool:
    """
    Видаляє часовий слот за (date, time).
    Повертає True якщо видалено, False якщо не знайдено або є активний запис.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        day_id = _work_day_id_by_date(conn, date_str)
        if day_id is None:
            return False

        cur.execute(
            "SELECT id FROM time_slots WHERE work_day_id = ? AND time = ?",
            (day_id, time_str),
        )
        slot = cur.fetchone()
        if not slot:
            return False
        slot_id = slot["id"]

        cur.execute(
            "SELECT COUNT(*) AS c FROM bookings WHERE time_slot_id = ? AND status = 'active'",
            (slot_id,),
        )
        if cur.fetchone()["c"]:
            return False

        cur.execute("DELETE FROM time_slots WHERE id = ?", (slot_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_work_day_by_date(date_str: str) -> bool:
    """
    Видаляє робочий день за датою (разом зі слотами).
    Повертає True якщо видалено, False якщо не знайдено або є активні записи.
    """
    conn = get_connection()
    cur = conn.cursor()
    try:
        day_id = _work_day_id_by_date(conn, date_str)
        if day_id is None:
            return False

        cur.execute(
            """
            SELECT COUNT(*) AS c
            FROM bookings
            WHERE work_day_id = ? AND status = 'active'
            """,
            (day_id,),
        )
        if cur.fetchone()["c"]:
            return False

        cur.execute("DELETE FROM time_slots WHERE work_day_id = ?", (day_id,))
        cur.execute("DELETE FROM work_days WHERE id = ?", (day_id,))
        conn.commit()
        return True
    finally:
        conn.close()


