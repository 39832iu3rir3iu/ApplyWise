
import sqlite3
import logging

from datetime import datetime, timedelta

from config import DATABASE_PATH, DATABASE_DIR


logger = logging.getLogger(__name__)


# =====================================================
# DATABASE CONNECTION
# =====================================================

class DatabaseConnection(sqlite3.Connection):
    """
    Automatically commits or rolls back transactions
    and closes the connection when used with `with`.
    """

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(
                exc_type,
                exc_value,
                traceback
            )
        finally:
            self.close()


def get_connection():

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(
        str(DATABASE_PATH),
        timeout=30,
        factory=DatabaseConnection
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn


def execute_query(query, params=()):

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        return cursor.fetchall()


def execute_insert(query, params=()):

    with get_connection() as conn:
        cursor = conn.execute(query, params)
        return cursor.lastrowid


# =====================================================
# MAIN DATABASE INITIALIZATION
# =====================================================

def initialize_database():

    with get_connection() as conn:

        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")

        # USERS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                phone TEXT,
                location TEXT,
                target_role TEXT,
                skills TEXT,
                education TEXT,
                linkedin TEXT,
                github TEXT,
                portfolio TEXT,
                about TEXT
            )
        """)

        # APPLICATIONS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                company_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                location TEXT,
                job_type TEXT,
                application_date DATE,
                status TEXT DEFAULT 'Applied',
                job_url TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # OPPORTUNITIES
        conn.execute("""
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                company_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                location TEXT,
                job_type TEXT,
                salary TEXT,
                required_skills TEXT,
                job_description TEXT,
                deadline DATE,
                job_url TEXT,
                status TEXT DEFAULT 'Saved',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # RESUMES
        conn.execute("""
            CREATE TABLE IF NOT EXISTS resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                resume_name TEXT NOT NULL,
                target_role TEXT,
                file_name TEXT,
                file_path TEXT,
                is_primary INTEGER DEFAULT 0,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # SKILL PROGRESS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS skill_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                skill TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, skill),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # FOLLOW-UPS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS application_followups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                application_id INTEGER NOT NULL,
                followup_date DATE,
                note TEXT,
                status TEXT DEFAULT 'Pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (application_id)
                    REFERENCES applications(id)
                    ON DELETE CASCADE
            )
        """)

        # PRODUCTIVITY GOALS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS productivity_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                daily_goal INTEGER DEFAULT 1,
                weekly_goal INTEGER DEFAULT 5,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # NOTIFICATIONS
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT,
                notification_type TEXT,
                reference_id INTEGER,
                is_read INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, title, reference_id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

    ensure_profile_columns()

    initialize_status_history_table()
    initialize_saved_searches_table()
    initialize_job_alert_history_table()


# =====================================================
# SAFE COLUMN MIGRATION
# =====================================================

def ensure_columns(table_name, columns):
    """
    Adds missing columns without deleting existing data.
    Table and column names must be internal constants.
    """

    with get_connection() as conn:

        existing_columns = {
            row["name"]
            for row in conn.execute(
                f"PRAGMA table_info({table_name})"
            ).fetchall()
        }

        for column, data_type in columns.items():

            if column not in existing_columns:

                conn.execute(
                    f"ALTER TABLE {table_name} "
                    f"ADD COLUMN {column} {data_type}"
                )


# =====================================================
# PROFILE COLUMN MIGRATION
# =====================================================

def ensure_profile_columns():

    columns = {
        "phone": "TEXT",
        "location": "TEXT",
        "target_role": "TEXT",
        "skills": "TEXT",
        "education": "TEXT",
        "linkedin": "TEXT",
        "github": "TEXT",
        "portfolio": "TEXT",
        "about": "TEXT"
    }

    ensure_columns("users", columns)


# =====================================================
# APPLICATION STATUS HISTORY
# =====================================================

def initialize_status_history_table():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS application_status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                application_id INTEGER NOT NULL,
                old_status TEXT,
                new_status TEXT NOT NULL,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id),

                FOREIGN KEY (application_id)
                    REFERENCES applications(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_user
            ON application_status_history(user_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_application
            ON application_status_history(application_id)
        """)


def add_status_history(
    user_id,
    application_id,
    old_status,
    new_status
):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO application_status_history (
                user_id,
                application_id,
                old_status,
                new_status
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            application_id,
            old_status,
            new_status
        ))


def get_status_history(user_id, application_id=None):

    with get_connection() as conn:

        if application_id is not None:

            return conn.execute("""
                SELECT
                    h.*,
                    a.company_name,
                    a.job_title
                FROM application_status_history h
                JOIN applications a
                    ON a.id = h.application_id
                WHERE h.user_id = ?
                AND h.application_id = ?
                ORDER BY h.changed_at DESC, h.id DESC
            """, (
                user_id,
                application_id
            )).fetchall()

        return conn.execute("""
            SELECT
                h.*,
                a.company_name,
                a.job_title
            FROM application_status_history h
            JOIN applications a
                ON a.id = h.application_id
            WHERE h.user_id = ?
            ORDER BY h.changed_at DESC, h.id DESC
        """, (user_id,)).fetchall()


# =====================================================
# SAVED JOB SEARCHES
# =====================================================

def initialize_saved_searches_table():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS saved_searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                search_name TEXT NOT NULL,
                keyword TEXT,
                city TEXT,
                job_type TEXT DEFAULT 'Any',
                is_active INTEGER DEFAULT 1,

                frequency TEXT DEFAULT 'Daily',
                scheduler_status TEXT DEFAULT 'Active',
                next_check_at TEXT,
                last_checked_at TEXT,
                last_run_status TEXT,
                last_run_error TEXT,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        columns = {
            "frequency": "TEXT DEFAULT 'Daily'",
            "scheduler_status": "TEXT DEFAULT 'Active'",
            "next_check_at": "TEXT",
            "last_checked_at": "TEXT",
            "last_run_status": "TEXT",
            "last_run_error": "TEXT"
        }

        existing_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(saved_searches)"
            ).fetchall()
        }

        for column, data_type in columns.items():

            if column not in existing_columns:

                conn.execute(
                    "ALTER TABLE saved_searches "
                    f"ADD COLUMN {column} {data_type}"
                )

        now = datetime.now().isoformat(timespec="seconds")

        conn.execute("""
            UPDATE saved_searches
            SET next_check_at = ?
            WHERE next_check_at IS NULL
        """, (now,))

        conn.execute("""
            UPDATE saved_searches
            SET scheduler_status = 'Paused'
            WHERE is_active = 0
        """)

        conn.execute("""
            UPDATE saved_searches
            SET scheduler_status = 'Active'
            WHERE is_active = 1
            AND (
                scheduler_status IS NULL
                OR scheduler_status = ''
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_saved_searches_user
            ON saved_searches(user_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_saved_searches_due
            ON saved_searches(
                scheduler_status,
                is_active,
                next_check_at
            )
        """)


def add_saved_search(
    user_id,
    search_name,
    keyword,
    city,
    job_type
):

    initialize_saved_searches_table()

    next_check = datetime.now().isoformat(timespec="seconds")

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO saved_searches (
                user_id,
                search_name,
                keyword,
                city,
                job_type,
                is_active,
                frequency,
                scheduler_status,
                next_check_at
            )
            VALUES (?, ?, ?, ?, ?, 1, 'Daily', 'Active', ?)
        """, (
            user_id,
            str(search_name or "").strip(),
            str(keyword or "").strip(),
            str(city or "").strip(),
            str(job_type or "Any").strip(),
            next_check
        ))

        return cursor.lastrowid


def get_saved_searches(user_id):

    initialize_saved_searches_table()

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM saved_searches
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
        """, (user_id,)).fetchall()


def get_saved_search_by_id(user_id, search_id):

    initialize_saved_searches_table()

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM saved_searches
            WHERE id = ?
            AND user_id = ?
        """, (
            search_id,
            user_id
        )).fetchone()


def update_saved_search(
    user_id,
    search_id,
    search_name,
    keyword,
    city,
    job_type,
    is_active
):

    initialize_saved_searches_table()

    active_value = int(bool(is_active))
    scheduler_status = "Active" if active_value else "Paused"

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE saved_searches
            SET
                search_name = ?,
                keyword = ?,
                city = ?,
                job_type = ?,
                is_active = ?,
                scheduler_status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            str(search_name or "").strip(),
            str(keyword or "").strip(),
            str(city or "").strip(),
            str(job_type or "Any").strip(),
            active_value,
            scheduler_status,
            search_id,
            user_id
        ))

        return cursor.rowcount > 0


def delete_saved_search(user_id, search_id):

    initialize_saved_searches_table()

    with get_connection() as conn:

        cursor = conn.execute("""
            DELETE FROM saved_searches
            WHERE id = ?
            AND user_id = ?
        """, (
            search_id,
            user_id
        ))

        return cursor.rowcount > 0


# =====================================================
# SCHEDULER SETTINGS
# =====================================================

VALID_SCHEDULE_FREQUENCIES = ("Daily", "Weekly")


def calculate_next_check(frequency, from_time=None):

    frequency = str(frequency or "Daily").strip().title()

    if frequency not in VALID_SCHEDULE_FREQUENCIES:
        raise ValueError("Frequency must be Daily or Weekly.")

    if from_time is None:
        from_time = datetime.now()

    if isinstance(from_time, str):
        from_time = datetime.fromisoformat(from_time)

    if frequency == "Weekly":
        return from_time + timedelta(days=7)

    return from_time + timedelta(days=1)


def update_saved_search_schedule(
    user_id,
    search_id,
    frequency,
    scheduler_status,
    next_check_at=None
):

    initialize_saved_searches_table()

    frequency = str(frequency or "Daily").strip().title()
    scheduler_status = str(
        scheduler_status or "Active"
    ).strip().title()

    if frequency not in VALID_SCHEDULE_FREQUENCIES:
        return False

    if scheduler_status not in ("Active", "Paused"):
        return False

    if next_check_at is None:
        next_check_at = datetime.now().isoformat(timespec="seconds")

    elif isinstance(next_check_at, datetime):
        next_check_at = next_check_at.isoformat(timespec="seconds")

    else:
        try:
            parsed = datetime.fromisoformat(str(next_check_at))
            next_check_at = parsed.isoformat(timespec="seconds")
        except ValueError:
            return False

    active_value = 1 if scheduler_status == "Active" else 0

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE saved_searches
            SET
                frequency = ?,
                scheduler_status = ?,
                is_active = ?,
                next_check_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            frequency,
            scheduler_status,
            active_value,
            next_check_at,
            search_id,
            user_id
        ))

        return cursor.rowcount > 0


def set_saved_search_scheduler_status(
    user_id,
    search_id,
    scheduler_status
):

    initialize_saved_searches_table()

    scheduler_status = str(
        scheduler_status or ""
    ).strip().title()

    if scheduler_status not in ("Active", "Paused"):
        return False

    active_value = 1 if scheduler_status == "Active" else 0

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE saved_searches
            SET
                scheduler_status = ?,
                is_active = ?,
                next_check_at = CASE
                    WHEN ? = 'Active'
                    THEN ?
                    ELSE next_check_at
                END,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            scheduler_status,
            active_value,
            scheduler_status,
            datetime.now().isoformat(timespec="seconds"),
            search_id,
            user_id
        ))

        return cursor.rowcount > 0


def get_due_saved_searches(user_id=None, now=None, limit=100):

    initialize_saved_searches_table()

    if now is None:
        now = datetime.now()

    if isinstance(now, datetime):
        now = now.isoformat(timespec="seconds")

    limit = max(1, min(int(limit), 1000))

    with get_connection() as conn:

        if user_id is not None:

            return conn.execute("""
                SELECT *
                FROM saved_searches
                WHERE user_id = ?
                AND is_active = 1
                AND scheduler_status = 'Active'
                AND (
                    next_check_at IS NULL
                    OR next_check_at <= ?
                )
                ORDER BY
                    CASE
                        WHEN next_check_at IS NULL THEN 0
                        ELSE 1
                    END,
                    next_check_at ASC,
                    id ASC
                LIMIT ?
            """, (
                user_id,
                now,
                limit
            )).fetchall()

        return conn.execute("""
            SELECT *
            FROM saved_searches
            WHERE is_active = 1
            AND scheduler_status = 'Active'
            AND (
                next_check_at IS NULL
                OR next_check_at <= ?
            )
            ORDER BY
                CASE
                    WHEN next_check_at IS NULL THEN 0
                    ELSE 1
                END,
                next_check_at ASC,
                id ASC
            LIMIT ?
        """, (
            now,
            limit
        )).fetchall()


def mark_saved_search_checked(
    user_id,
    search_id,
    run_status="Success",
    error_message=None,
    checked_at=None
):

    initialize_saved_searches_table()

    if checked_at is None:
        checked_at = datetime.now()

    elif isinstance(checked_at, str):
        try:
            checked_at = datetime.fromisoformat(checked_at)
        except ValueError:
            return False

    if not isinstance(checked_at, datetime):
        return False

    run_status = str(run_status or "Success").strip().title()

    if run_status not in ("Success", "Failed"):
        return False

    safe_error = (
        str(error_message)[:1000]
        if error_message
        else None
    )

    with get_connection() as conn:

        search = conn.execute("""
            SELECT frequency
            FROM saved_searches
            WHERE id = ?
            AND user_id = ?
        """, (
            search_id,
            user_id
        )).fetchone()

        if search is None:
            return False

        frequency = search["frequency"] or "Daily"

        try:
            next_check = calculate_next_check(
                frequency,
                checked_at
            )
        except ValueError:
            frequency = "Daily"
            next_check = calculate_next_check(
                frequency,
                checked_at
            )

        cursor = conn.execute("""
            UPDATE saved_searches
            SET
                last_checked_at = ?,
                next_check_at = ?,
                last_run_status = ?,
                last_run_error = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            checked_at.isoformat(timespec="seconds"),
            next_check.isoformat(timespec="seconds"),
            run_status,
            safe_error,
            search_id,
            user_id
        ))

        return cursor.rowcount > 0


def get_scheduler_stats(user_id):

    initialize_saved_searches_table()

    with get_connection() as conn:

        return conn.execute("""
            SELECT
                COUNT(*) AS total_searches,

                COALESCE(
                    SUM(
                        CASE
                            WHEN scheduler_status = 'Active'
                            AND is_active = 1
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS active_searches,

                COALESCE(
                    SUM(
                        CASE
                            WHEN scheduler_status = 'Paused'
                            OR is_active = 0
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS paused_searches,

                COALESCE(
                    SUM(
                        CASE
                            WHEN last_run_status = 'Success'
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS successful_runs,

                COALESCE(
                    SUM(
                        CASE
                            WHEN last_run_status = 'Failed'
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS failed_runs

            FROM saved_searches
            WHERE user_id = ?
        """, (user_id,)).fetchone()


# =====================================================
# SMART JOB ALERT HISTORY
# =====================================================

def initialize_job_alert_history_table():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS job_alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                saved_search_id INTEGER,
                job_url TEXT NOT NULL,
                job_title TEXT,
                company_name TEXT,
                location TEXT,
                job_type TEXT,
                salary TEXT,

                required_skills TEXT,
                job_description TEXT,
                posted_date TEXT,
                source TEXT,

                notification_status TEXT DEFAULT 'pending',
                notification_attempts INTEGER DEFAULT 0,
                notification_id INTEGER,
                notification_error TEXT,
                notification_updated_at TIMESTAMP,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE,

                UNIQUE(user_id, job_url)
            )
        """)

        # Migrate older databases without deleting existing records.
        columns = {
            "notification_status": "TEXT DEFAULT 'pending'",
            "notification_attempts": "INTEGER DEFAULT 0",
            "notification_id": "INTEGER",
            "notification_error": "TEXT",
            "notification_updated_at": "TIMESTAMP",
            "required_skills": "TEXT",
            "job_description": "TEXT",
            "posted_date": "TEXT",
            "source": "TEXT"
        }

        existing_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(job_alert_history)"
            ).fetchall()
        }

        for column, data_type in columns.items():

            if column not in existing_columns:

                conn.execute(
                    "ALTER TABLE job_alert_history "
                    f"ADD COLUMN {column} {data_type}"
                )

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_job_alert_history_user
            ON job_alert_history(user_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_job_alert_notification_status
            ON job_alert_history(
                user_id,
                notification_status,
                notification_attempts
            )
        """)


def is_job_alert_already_sent(user_id, job_url):

    if not job_url:
        return False

    initialize_job_alert_history_table()

    with get_connection() as conn:

        result = conn.execute("""
            SELECT id
            FROM job_alert_history
            WHERE user_id = ?
            AND job_url = ?
        """, (
            user_id,
            str(job_url).strip()
        )).fetchone()

        return result is not None


def save_job_alert_history(user_id, saved_search_id, job):

    if not isinstance(job, dict):
        return False

    job_url = str(job.get("job_url") or "").strip()

    if not job_url:
        return False

    skills = (
        job.get("required_skills")
        or job.get("skills")
        or job.get("job_skills")
        or ""
    )

    if isinstance(skills, (list, tuple, set)):
        skills = ", ".join(str(skill) for skill in skills)

    description = (
        job.get("job_description")
        or job.get("description")
        or ""
    )

    posted_date = (
        job.get("posted_date")
        or job.get("date_posted")
        or ""
    )

    source = job.get("source") or "Youth4work"

    initialize_job_alert_history_table()

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT OR IGNORE INTO job_alert_history (
                user_id,
                saved_search_id,
                job_url,
                job_title,
                company_name,
                location,
                job_type,
                salary,
                required_skills,
                job_description,
                posted_date,
                source,
                notification_status,
                notification_attempts
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0)
        """, (
            user_id,
            saved_search_id,
            job_url,
            job.get("job_title"),
            job.get("company_name"),
            job.get("location"),
            job.get("job_type"),
            job.get("salary"),
            str(skills),
            str(description),
            str(posted_date),
            str(source)
        ))

        return cursor.rowcount > 0


def get_job_alert_history(user_id):

    initialize_job_alert_history_table()

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM job_alert_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
        """, (user_id,)).fetchall()


# =====================================================
# JOB ALERT NOTIFICATION DELIVERY TRACKING
# =====================================================

def get_pending_job_alert_notifications(
    user_id,
    limit=100,
    max_attempts=5
):

    initialize_job_alert_history_table()

    limit = max(1, min(int(limit), 500))
    max_attempts = max(1, int(max_attempts))

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM job_alert_history
            WHERE user_id = ?
            AND notification_status IN ('pending', 'failed')
            AND COALESCE(notification_attempts, 0) < ?
            ORDER BY created_at ASC, id ASC
            LIMIT ?
        """, (
            user_id,
            max_attempts,
            limit
        )).fetchall()


def mark_job_alert_notification_sent(
    user_id,
    alert_id,
    notification_id=None
):

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE job_alert_history
            SET
                notification_status = 'sent',
                notification_id = ?,
                notification_error = NULL,
                notification_updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            notification_id,
            alert_id,
            user_id
        ))

        return cursor.rowcount > 0


def mark_job_alert_notification_failed(
    user_id,
    alert_id,
    error_message
):

    safe_error = str(
        error_message or "Notification delivery failed."
    )[:1000]

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE job_alert_history
            SET
                notification_status = 'failed',
                notification_attempts =
                    COALESCE(notification_attempts, 0) + 1,
                notification_error = ?,
                notification_updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND user_id = ?
        """, (
            safe_error,
            alert_id,
            user_id
        ))

        return cursor.rowcount > 0


def get_job_alert_notification_stats(user_id):

    initialize_job_alert_history_table()

    with get_connection() as conn:

        return conn.execute("""
            SELECT
                COUNT(*) AS total,

                COALESCE(
                    SUM(
                        CASE
                            WHEN notification_status = 'sent'
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS sent,

                COALESCE(
                    SUM(
                        CASE
                            WHEN notification_status = 'pending'
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS pending,

                COALESCE(
                    SUM(
                        CASE
                            WHEN notification_status = 'failed'
                            THEN 1 ELSE 0
                        END
                    ), 0
                ) AS failed

            FROM job_alert_history
            WHERE user_id = ?
        """, (user_id,)).fetchone()
