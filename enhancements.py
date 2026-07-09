"""
Comprehensive enhancements module for CTF platform
This module contains helper functions and utilities for new features
"""

import sqlite3
import json
import hashlib
from datetime import datetime, timedelta
from functools import wraps
from flask import request, session, jsonify

def get_db():
    return sqlite3.connect("database.db")

# Initialize all new database tables
def init_enhancement_tables():
    """Initialize all new database tables for enhancements"""
    conn = get_db()
    c = conn.cursor()
    
    # Challenge categories
    c.execute("""
    CREATE TABLE IF NOT EXISTS challenge_categories(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER,
        category TEXT
    )
    """)
    
    # Achievements
    c.execute("""
    CREATE TABLE IF NOT EXISTS achievements(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        achievement_type TEXT,
        achievement_name TEXT,
        unlocked_at TEXT,
        metadata TEXT
    )
    """)
    
    # User activity log
    c.execute("""
    CREATE TABLE IF NOT EXISTS user_activity(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        activity_type TEXT,
        description TEXT,
        timestamp TEXT,
        ip TEXT,
        metadata TEXT
    )
    """)
    
    # Tab switching detection
    c.execute("""
    CREATE TABLE IF NOT EXISTS tab_switches(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        timestamp TEXT,
        count INTEGER
    )
    """)
    
    # Browser fingerprinting
    c.execute("""
    CREATE TABLE IF NOT EXISTS browser_fingerprints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        fingerprint_hash TEXT,
        user_agent TEXT,
        screen_resolution TEXT,
        timezone TEXT,
        language TEXT,
        plugins TEXT,
        created_at TEXT
    )
    """)
    
    # Challenge writeups
    c.execute("""
    CREATE TABLE IF NOT EXISTS writeups(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        content TEXT,
        created_at TEXT,
        updated_at TEXT,
        approved INTEGER DEFAULT 0
    )
    """)
    
    # Challenge dependencies
    c.execute("""
    CREATE TABLE IF NOT EXISTS challenge_dependencies(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER,
        required_challenge_id INTEGER
    )
    """)
    
    # Challenge files
    c.execute("""
    CREATE TABLE IF NOT EXISTS challenge_files(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER,
        filename TEXT,
        file_path TEXT,
        file_size INTEGER,
        uploaded_at TEXT
    )
    """)
    
    # CTF events
    c.execute("""
    CREATE TABLE IF NOT EXISTS ctf_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        description TEXT,
        start_time TEXT,
        end_time TEXT,
        is_active INTEGER DEFAULT 0
    )
    """)
    
    # User avatars
    c.execute("""
    CREATE TABLE IF NOT EXISTS user_avatars(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        avatar_path TEXT,
        uploaded_at TEXT
    )
    """)
    
    # System logs
    c.execute("""
    CREATE TABLE IF NOT EXISTS system_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        log_level TEXT,
        message TEXT,
        user_id INTEGER,
        ip TEXT,
        timestamp TEXT,
        metadata TEXT
    )
    """)
    
    # Rate limiting
    c.execute("""
    CREATE TABLE IF NOT EXISTS rate_limits(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        endpoint TEXT,
        count INTEGER,
        window_start TEXT
    )
    """)
    
    conn.commit()
    conn.close()

# Achievement system
ACHIEVEMENTS = {
    "first_solve": {"name": "First Blood", "description": "Solved your first challenge"},
    "ten_solves": {"name": "Decade", "description": "Solved 10 challenges"},
    "fifty_solves": {"name": "Half Century", "description": "Solved 50 challenges"},
    "hundred_solves": {"name": "Centurion", "description": "Solved 100 challenges"},
    "top_ten": {"name": "Top Ten", "description": "Reached top 10 on leaderboard"},
    "top_three": {"name": "Podium", "description": "Reached top 3 on leaderboard"},
    "first_place": {"name": "Champion", "description": "Reached #1 on leaderboard"},
    "no_hints": {"name": "No Hints", "description": "Solved 5 challenges without hints"},
    "speed_demon": {"name": "Speed Demon", "description": "Solved a challenge in under 30 seconds"},
    "perfect_score": {"name": "Perfect Score", "description": "Solved all challenges"},
}

def check_and_award_achievements(user_id, achievement_type):
    """Check and award achievements to users"""
    conn = get_db()
    c = conn.cursor()
    
    # Check if already awarded
    c.execute("""
    SELECT id FROM achievements
    WHERE user_id=? AND achievement_type=?
    """, (user_id, achievement_type))
    
    if c.fetchone():
        conn.close()
        return False
    
    achievement = ACHIEVEMENTS.get(achievement_type)
    if achievement:
        c.execute("""
        INSERT INTO achievements (user_id, achievement_type, achievement_name, unlocked_at)
        VALUES (?, ?, ?, ?)
        """, (user_id, achievement_type, achievement["name"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        return True
    
    conn.close()
    return False

def log_user_activity(user_id, activity_type, description, metadata=None):
    """Log user activity"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("""
    INSERT INTO user_activity (user_id, activity_type, description, timestamp, ip, metadata)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        activity_type,
        description,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        request.remote_addr,
        json.dumps(metadata) if metadata else None
    ))
    conn.commit()
    conn.close()

def generate_browser_fingerprint():
    """Generate browser fingerprint from request"""
    user_agent = request.headers.get("User-Agent", "")
    screen = request.args.get("screen", "")
    timezone = request.args.get("timezone", "")
    language = request.headers.get("Accept-Language", "")
    
    fingerprint_string = f"{user_agent}|{screen}|{timezone}|{language}"
    fingerprint_hash = hashlib.sha256(fingerprint_string.encode()).hexdigest()
    
    return fingerprint_hash

def check_rate_limit(user_id, endpoint, max_requests=100, window_minutes=60):
    """Check rate limiting for endpoints"""
    conn = get_db()
    c = conn.cursor()
    
    window_start = (datetime.now() - timedelta(minutes=window_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    
    c.execute("""
    SELECT count FROM rate_limits
    WHERE user_id=? AND endpoint=? AND window_start > ?
    """, (user_id, endpoint, window_start))
    
    result = c.fetchone()
    
    if result and result[0] >= max_requests:
        conn.close()
        return False
    
    # Update or insert rate limit
    if result:
        c.execute("""
        UPDATE rate_limits SET count=count+1
        WHERE user_id=? AND endpoint=? AND window_start > ?
        """, (user_id, endpoint, window_start))
    else:
        c.execute("""
        INSERT INTO rate_limits (user_id, endpoint, count, window_start)
        VALUES (?, ?, 1, ?)
        """, (user_id, endpoint, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    
    conn.commit()
    conn.close()
    return True

def rate_limit_decorator(max_requests=100, window_minutes=60):
    """Decorator for rate limiting"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return jsonify({"error": "Unauthorized"}), 401
            
            if not check_rate_limit(session["user_id"], request.endpoint, max_requests, window_minutes):
                return jsonify({"error": "Rate limit exceeded"}), 429
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Initialize tables on import
init_enhancement_tables()
