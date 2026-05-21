import sqlite3
import os
from datetime import datetime

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database")
DB_PATH = os.path.join(DB_DIR, "productivity.db")

def init_db():
    """Initializes the SQLite database and creates the required tables if they do not exist."""
    if not os.path.exists(DB_DIR):
        os.makedirs(DB_DIR)
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 1. Sessions Table: High-level metrics for each focus session
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            start_time TEXT NOT NULL,
            end_time TEXT,
            duration_seconds INTEGER DEFAULT 0,
            avg_focus REAL DEFAULT 0.0,
            total_blinks INTEGER DEFAULT 0,
            total_yawns INTEGER DEFAULT 0,
            total_sleeps INTEGER DEFAULT 0
        )
    """)
    
    # 2. Fatigue & Focus Events Table: Logs distinct alert triggers
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fatigue_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            event_type TEXT NOT NULL, -- 'Drowsy', 'Sleeping', 'Yawn', 'Distracted'
            duration_seconds REAL DEFAULT 0.0,
            FOREIGN KEY (session_id) REFERENCES sessions (session_id)
        )
    """)
    
    # 3. Focus Logs Table: Time-series tracking of EAR, MAR, and calculated Focus Score
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS focus_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            ear REAL NOT NULL,
            mar REAL NOT NULL,
            focus_score REAL NOT NULL,
            state TEXT NOT NULL, -- 'Awake', 'Drowsy', 'Sleeping', 'Distracted'
            FOREIGN KEY (session_id) REFERENCES sessions (session_id)
        )
    """)
    
    conn.commit()
    conn.close()

def start_session(session_id, start_time=None):
    """Inserts a new session record in the database."""
    if start_time is None:
        start_time = datetime.now().isoformat()
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO sessions (session_id, start_time) VALUES (?, ?)",
            (session_id, start_time)
        )
        conn.commit()
    except sqlite3.Error as e:
        print(f"[DB ERROR] Failed to start session: {e}")
    finally:
        conn.close()

def end_session(session_id, end_time, duration_seconds, avg_focus, total_blinks, total_yawns, total_sleeps):
    """Updates a session with closing stats and end time."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE sessions 
            SET end_time = ?, duration_seconds = ?, avg_focus = ?, 
                total_blinks = ?, total_yawns = ?, total_sleeps = ?
            WHERE session_id = ?
        """, (end_time, duration_seconds, avg_focus, total_blinks, total_yawns, total_sleeps, session_id))
        conn.commit()
    except sqlite3.Error as e:
        print(f"[DB ERROR] Failed to end session: {e}")
    finally:
        conn.close()

def log_fatigue_event(session_id, timestamp, event_type, duration_seconds=0.0):
    """Logs an occurrence of Drowsy, Sleeping, Yawn, or Distracted behavior."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO fatigue_events (session_id, timestamp, event_type, duration_seconds)
            VALUES (?, ?, ?, ?)
        """, (session_id, timestamp, event_type, duration_seconds))
        conn.commit()
    except sqlite3.Error as e:
        print(f"[DB ERROR] Failed to log fatigue event: {e}")
    finally:
        conn.close()

def log_focus(session_id, timestamp, ear, mar, focus_score, state):
    """Records a single time-series data point for focus tracking."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO focus_logs (session_id, timestamp, ear, mar, focus_score, state)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session_id, timestamp, ear, mar, focus_score, state))
        conn.commit()
    except sqlite3.Error as e:
        print(f"[DB ERROR] Failed to log focus metrics: {e}")
    finally:
        conn.close()

def get_session_stats(session_id):
    """Fetches high-level metrics for a specific session."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "session_id": row[0],
            "start_time": row[1],
            "end_time": row[2],
            "duration_seconds": row[3],
            "avg_focus": row[4],
            "total_blinks": row[5],
            "total_yawns": row[6],
            "total_sleeps": row[7]
        }
    return None

def get_historical_focus(session_id):
    """Retrieves all focus log entries for plotting productivity charts."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp, focus_score, ear, mar, state 
        FROM focus_logs 
        WHERE session_id = ? 
        ORDER BY timestamp ASC
    """, (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_historical_events(session_id):
    """Retrieves all distinct fatigue events logged for a specific session."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp, event_type, duration_seconds 
        FROM fatigue_events 
        WHERE session_id = ? 
        ORDER BY timestamp ASC
    """, (session_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_today_summary():
    """Aggregates all stats for focus sessions completed today."""
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            COUNT(session_id), 
            SUM(duration_seconds), 
            AVG(avg_focus), 
            SUM(total_blinks), 
            SUM(total_yawns), 
            SUM(total_sleeps)
        FROM sessions 
        WHERE start_time LIKE ? AND end_time IS NOT NULL
    """, (f"{today}%",))
    row = cursor.fetchone()
    conn.close()
    
    if row and row[0] > 0:
        return {
            "session_count": row[0] or 0,
            "total_duration_sec": row[1] or 0,
            "avg_focus_score": round(row[2] or 0.0, 1),
            "total_blinks": row[3] or 0,
            "total_yawns": row[4] or 0,
            "total_sleeps": row[5] or 0
        }
    return {
        "session_count": 0,
        "total_duration_sec": 0,
        "avg_focus_score": 0.0,
        "total_blinks": 0,
        "total_yawns": 0,
        "total_sleeps": 0
    }
