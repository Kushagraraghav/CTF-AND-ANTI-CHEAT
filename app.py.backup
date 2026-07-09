from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
import datetime
from user_agents import parse
import base64
import io

import cv2
import numpy as np
from PIL import Image

from ai_detect import run_ai_detection
# Optional ML inference for webcam cheating detection
try:
    from ml.inference import ModelWrapper
    # prefer tuned model if present
    model_path = 'ml/best_model.pkl' if os.path.exists('ml/best_model.pkl') else 'ml/model.pkl'
    _ml_model = ModelWrapper(model_path=model_path)
except Exception:
    _ml_model = None
from enhancements import (
    init_enhancement_tables, check_and_award_achievements, log_user_activity,
    generate_browser_fingerprint, check_rate_limit, rate_limit_decorator,
    ACHIEVEMENTS
)
import os
import csv
from werkzeug.utils import secure_filename

# Hint routes will be defined directly in app.py to avoid circular imports

app = Flask(__name__)
app.secret_key = "secret123"
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'challenges'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'avatars'), exist_ok=True)

# Initialize enhancement tables
init_enhancement_tables()

def get_db():
    return sqlite3.connect("database.db")


@app.route('/predict_image', methods=['POST'])
def predict_image():
    """Accept JSON {"image": "data:image/...;base64,..."} and return cheating score 0..1"""
    if _ml_model is None or not getattr(_ml_model, 'loaded', False):
        return jsonify({'error': 'model not available'}), 503
    data = request.get_json(force=True)
    if not data or 'image' not in data:
        return jsonify({'error': 'missing image'}), 400
    img_b64 = data['image']
    try:
        header, b64 = img_b64.split(',', 1) if ',' in img_b64 else ('', img_b64)
        img_bytes = base64.b64decode(b64)
        img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
        arr = np.array(img)[:, :, ::-1]  # RGB->BGR for cv2
        score = _ml_model.predict_frame(arr)
        return jsonify({'score': float(score)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect("/login")

# ---------------- GUIDE ----------------
@app.route("/guide")
def guide():
    # simple user-facing instructions
    if "user_id" not in session:
        return redirect("/login")
    return render_template("guide.html")

# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        conn = get_db()
        c = conn.cursor()

        c.execute("""
        INSERT INTO users 
        (first_name, last_name, email, phone, username, password, role)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            request.form["first_name"],
            request.form["last_name"],
            request.form["email"],
            request.form["phone"],
            request.form["username"],
            generate_password_hash(request.form["password"]),
            "user"
        ))

        conn.commit()
        conn.close()
        return redirect("/login")

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        conn = get_db()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=?", (request.form["username"],))
        user = c.fetchone()

        if user and check_password_hash(user[6], request.form["password"]):
            session["user_id"] = user[0]
            session["role"] = user[7]

            ip = request.remote_addr
            user_agent = request.headers.get("User-Agent", "")
            c.execute("UPDATE users SET ip=? WHERE id=?", (ip, user[0]))
            conn.commit()

            # Track sessions for multi-device / multi-IP detection
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                login_time TEXT,
                ip TEXT,
                user_agent TEXT
                )
                """
            )

            login_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c.execute(
                """
                INSERT INTO sessions (user_id, login_time, ip, user_agent)
                VALUES (?, ?, ?, ?)
                """,
                (user[0], login_time, ip, user_agent),
            )

            # Check for multiple distinct IPs / user agents in a short window
            cutoff = (
                datetime.datetime.now() - datetime.timedelta(minutes=10)
            ).strftime("%Y-%m-%d %H:%M:%S")

            c.execute(
                """
                SELECT COUNT(DISTINCT ip), COUNT(DISTINCT user_agent)
                FROM sessions
                WHERE user_id=? AND login_time > ?
                """,
                (user[0], cutoff),
            )
            distinct_ip_count, distinct_ua_count = c.fetchone()

            if (distinct_ip_count or 0) > 1 or (distinct_ua_count or 0) > 1:
                c.execute(
                    """
                    INSERT INTO alerts (user_id, reason, risk_score)
                    VALUES (?, ?, ?)
                    """,
                    (
                        user[0],
                        "Multiple devices / IPs detected in short time window",
                        35,
                    ),
                )

            conn.commit()

            # Same IP detection
            c.execute("SELECT COUNT(*) FROM users WHERE ip=?", (ip,))
            if c.fetchone()[0] > 1:
                c.execute("""
                INSERT INTO alerts (user_id, reason, risk_score)
                VALUES (?, ?, ?)
                """, (user[0], "Multiple accounts detected from same IP", 40))
                conn.commit()

            conn.close()
            # Redirect to overview dashboard instead of challenges
            if session.get("role") == "superadmin":
                return redirect("/superadmin")
            elif session.get("role") in ["admin", "moderator"]:
                return redirect("/dashboard")
            else:
                return redirect("/overview")

        conn.close()
        return "Invalid login"

    return render_template("login.html")

# ---------------- OVERVIEW DASHBOARD ----------------
@app.route("/overview")
def overview():
    """Overview dashboard shown after login - before starting challenges"""
    if "user_id" not in session:
        return redirect("/login")
    
    if session.get("role") == "superadmin":
        return redirect("/superadmin")
    
    if session.get("role") in ["admin", "moderator"]:
        return redirect("/dashboard")
    
    conn = get_db()
    c = conn.cursor()
    
    # Get user info
    c.execute("SELECT first_name, last_name, username FROM users WHERE id=?", (session["user_id"],))
    user = c.fetchone()
    full_name = f"{user[0]} {user[1]}" if user[0] and user[1] else user[2]
    
    # Get stats
    c.execute("SELECT COUNT(*) FROM submissions WHERE user_id=?", (session["user_id"],))
    solved_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM challenges")
    total_challenges = c.fetchone()[0]
    
    # Calculate score
    c.execute("""
    SELECT IFNULL(SUM(challenges.points),0)
    FROM submissions
    JOIN challenges ON submissions.challenge_id = challenges.id
    WHERE submissions.user_id=?
    """, (session["user_id"],))
    base_score = c.fetchone()[0] or 0
    
    c.execute("""
    SELECT IFNULL(SUM(cost_points), 0)
    FROM hints_usage
    WHERE user_id=?
    """, (session["user_id"],))
    penalties = c.fetchone()[0] or 0
    
    total_score = base_score - penalties
    
    # Get rank
    c.execute("""
    SELECT s.user_id, IFNULL(SUM(ch.points), 0) AS total_points
    FROM submissions s
    JOIN challenges ch ON s.challenge_id = ch.id
    GROUP BY s.user_id
    """)
    solved_points = {row[0]: row[1] for row in c.fetchall()}
    
    c.execute("SELECT user_id, IFNULL(SUM(cost_points), 0) AS penalty FROM hints_usage GROUP BY user_id")
    penalties_map = {row[0]: row[1] for row in c.fetchall()}
    
    c.execute("SELECT id, username FROM users")
    users = c.fetchall()
    
    board = []
    for uid, username in users:
        base = solved_points.get(uid, 0)
        penalty = penalties_map.get(uid, 0)
        score = base - penalty
        board.append((uid, username, score))
    
    board.sort(key=lambda x: x[2], reverse=True)
    rank = next((idx + 1 for idx, (uid, _, _) in enumerate(board) if uid == session["user_id"]), len(board) + 1)
    
    # Get achievements count
    c.execute("SELECT COUNT(*) FROM achievements WHERE user_id=?", (session["user_id"],))
    achievements_count = c.fetchone()[0]
    
    # Get recent activity
    c.execute("""
    SELECT activity_type, description, timestamp
    FROM user_activity
    WHERE user_id = ?
    ORDER BY timestamp DESC
    LIMIT 5
    """, (session["user_id"],))
    recent_activity = c.fetchall()
    
    conn.close()
    
    return render_template("overview.html",
                         full_name=full_name,
                         solved_count=solved_count,
                         total_challenges=total_challenges,
                         total_score=total_score,
                         rank=rank,
                         achievements_count=achievements_count,
                         recent_activity=recent_activity)

# ---------------- CHALLENGES ----------------
@app.route("/challenges", methods=["GET", "POST"])
def challenges():
    if "user_id" not in session:
        return redirect("/login")

    # Superadmin should go to superadmin panel, not challenges
    if session.get("role") == "superadmin":
        return redirect("/superadmin")
    
    if session.get("role") not in ["user", "moderator", "admin"]:
        return redirect("/dashboard")

    conn = get_db()
    c = conn.cursor()
    result = ""

    if request.method == "POST":
        flag = request.form["flag"]
        challenge_id = request.form["challenge_id"]

        # Create attempts table if it doesn't exist (for anti-bruteforce & analytics)
        c.execute("""
        CREATE TABLE IF NOT EXISTS attempts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        flag_submitted TEXT,
        time TEXT,
        ip TEXT
        )
        """)

        now = datetime.datetime.now()
        time_now = now.strftime("%Y-%m-%d %H:%M:%S")
        cutoff = (now - datetime.timedelta(seconds=10)).strftime("%Y-%m-%d %H:%M:%S")

        # Simple per-user per-challenge rate limit: max 5 attempts in last 10 seconds
        c.execute("""
        SELECT COUNT(*) FROM attempts
        WHERE user_id=? AND challenge_id=? AND time > ?
        """, (session["user_id"], challenge_id, cutoff))
        recent_attempts = c.fetchone()[0]

        if recent_attempts >= 5:
            result = "Too many attempts. Please wait a few seconds before trying again."
        else:
            # Log this attempt
            ip = request.remote_addr
            c.execute("""
            INSERT INTO attempts (user_id, challenge_id, flag_submitted, time, ip)
            VALUES (?, ?, ?, ?, ?)
            """, (session["user_id"], challenge_id, flag, time_now, ip))

            # Prevent re-solve submissions
            c.execute("""
            SELECT * FROM submissions
            WHERE user_id=? AND challenge_id=?
            """, (session["user_id"], challenge_id))

            if c.fetchone():
                result = "You already solved this challenge!"
            else:
                c.execute("SELECT flag FROM challenges WHERE id=?", (challenge_id,))
                real_flag = c.fetchone()[0]

                if flag == real_flag:
                    result = "Correct Flag!"

                    device = parse(request.headers.get("User-Agent")).browser.family
                    
                    # Get base points
                    c.execute("SELECT points FROM challenges WHERE id=?", (challenge_id,))
                    base_points = c.fetchone()[0]
                    
                    # Calculate dynamic score
                    dynamic_points = calculate_dynamic_score(base_points, challenge_id, session["user_id"])

                    c.execute("""
                    INSERT INTO submissions (user_id, challenge_id, time, ip, device)
                    VALUES (?, ?, ?, ?, ?)
                    """, (session["user_id"], challenge_id, time_now, ip, device))
                    conn.commit()
                    
                    # Log activity
                    log_user_activity(session["user_id"], "solve", f"Solved challenge {challenge_id}", {"challenge_id": challenge_id})
                    
                    # Check for achievements
                    c.execute("SELECT COUNT(*) FROM submissions WHERE user_id=?", (session["user_id"],))
                    total_solves = c.fetchone()[0]
                    
                    if total_solves == 1:
                        check_and_award_achievements(session["user_id"], "first_solve")
                    elif total_solves == 10:
                        check_and_award_achievements(session["user_id"], "ten_solves")
                    elif total_solves == 50:
                        check_and_award_achievements(session["user_id"], "fifty_solves")
                    elif total_solves == 100:
                        check_and_award_achievements(session["user_id"], "hundred_solves")
                    
                    # Check for speed demon achievement (solve in under 30 seconds)
                    c.execute("""
                    SELECT MIN(time) FROM attempts
                    WHERE user_id=? AND challenge_id=?
                    """, (session["user_id"], challenge_id))
                    first_attempt = c.fetchone()[0]
                    if first_attempt:
                        try:
                            first_time = datetime.datetime.strptime(first_attempt, "%Y-%m-%d %H:%M:%S")
                            solve_time = datetime.datetime.strptime(time_now, "%Y-%m-%d %H:%M:%S")
                            delta = (solve_time - first_time).total_seconds()
                            if delta > 0 and delta < 30:
                                check_and_award_achievements(session["user_id"], "speed_demon")
                        except:
                            pass
                    
                    # Check for perfect score
                    c.execute("SELECT COUNT(*) FROM challenges")
                    total_challenges = c.fetchone()[0]
                    if total_solves >= total_challenges and total_challenges > 0:
                        check_and_award_achievements(session["user_id"], "perfect_score")

                else:
                    result = "Wrong Flag!"

    # Challenges with optional hints and whether current user already used the hint
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS hints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER,
        hint_text TEXT,
        cost_points INTEGER
        )
        """
    )

    c.execute(
        """
        CREATE TABLE IF NOT EXISTS hints_usage(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        hint_id INTEGER,
        cost_points INTEGER,
        time TEXT
        )
        """
    )

    c.execute(
        """
        SELECT
            c.*,
            h.hint_text,
            h.cost_points,
            EXISTS(
                SELECT 1 FROM hints_usage hu
                WHERE hu.user_id=? AND hu.challenge_id=c.id
            ) AS used_hint,
            EXISTS(
                SELECT 1 FROM submissions s
                WHERE s.user_id=? AND s.challenge_id=c.id
            ) AS solved,
            GROUP_CONCAT(DISTINCT cc.category) as categories
        FROM challenges c
        LEFT JOIN hints h ON h.challenge_id = c.id
        LEFT JOIN challenge_categories cc ON cc.challenge_id = c.id
        GROUP BY c.id
        """,
        (session["user_id"], session["user_id"]),
    )
    all_challenges = c.fetchall()
    
    # Calculate total challenges and solved count for progress
    total_challenges = len(all_challenges)
    solved_count = sum(1 for ch in all_challenges if ch[9])  # ch[9] is solved boolean
    
    conn.close()

    return render_template("challenges.html", 
                         challenges=all_challenges, 
                         result=result,
                         total_challenges=total_challenges,
                         solved_count=solved_count)

# ---------------- LEADERBOARD ----------------
@app.route("/leaderboard")
def leaderboard():
    conn = get_db()
    c = conn.cursor()

    # Base points from solved challenges
    c.execute(
        """
        SELECT s.user_id, IFNULL(SUM(ch.points), 0) AS total_points
        FROM submissions s
        JOIN challenges ch ON s.challenge_id = ch.id
        GROUP BY s.user_id
        """
    )
    solved_points = {row[0]: row[1] for row in c.fetchall()}

    # Penalties from hints
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS hints_usage(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        hint_id INTEGER,
        cost_points INTEGER,
        time TEXT
        )
        """
    )

    c.execute(
        """
        SELECT user_id, IFNULL(SUM(cost_points), 0) AS penalty
        FROM hints_usage
        GROUP BY user_id
        """
    )
    penalties = {row[0]: row[1] for row in c.fetchall()}

    # Join with users to build leaderboard
    c.execute("SELECT id, username FROM users")
    users = c.fetchall()

    board = []
    for uid, username in users:
        base = solved_points.get(uid, 0)
        penalty = penalties.get(uid, 0)
        score = base - penalty
        board.append((username, score))

    # Sort by score descending
    board.sort(key=lambda x: x[1], reverse=True)
    
    # Check for leaderboard achievements
    for idx, (username, score) in enumerate(board):
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        user_row = c.fetchone()
        if user_row:
            user_id = user_row[0]
            if idx == 0:
                check_and_award_achievements(user_id, "first_place")
            elif idx < 3:
                check_and_award_achievements(user_id, "top_three")
            elif idx < 10:
                check_and_award_achievements(user_id, "top_ten")

    conn.close()
    return render_template("leaderboard.html", board=board)

# ---------------- PROFILE ----------------
@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT first_name, last_name FROM users WHERE id=?", (session["user_id"],))
    user = c.fetchone()
    full_name = user[0] + " " + user[1]

    # Base score from solved challenges
    c.execute("""
    SELECT IFNULL(SUM(challenges.points),0)
    FROM submissions
    JOIN challenges ON submissions.challenge_id = challenges.id
    WHERE submissions.user_id=?
    """, (session["user_id"],))
    base_score = c.fetchone()[0]

    # Penalties from hints
    c.execute("""
    CREATE TABLE IF NOT EXISTS hints_usage(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    challenge_id INTEGER,
    hint_id INTEGER,
    cost_points INTEGER,
    time TEXT
    )
    """)

    c.execute("""
    SELECT IFNULL(SUM(cost_points), 0)
    FROM hints_usage
    WHERE user_id=?
    """, (session["user_id"],))
    penalties = c.fetchone()[0] or 0

    total_score = base_score - penalties

    # Hints stats
    c.execute("""
    SELECT COUNT(*), IFNULL(SUM(cost_points), 0)
    FROM hints_usage
    WHERE user_id=?
    """, (session["user_id"],))
    hints_row = c.fetchone()
    hints_used = hints_row[0]
    hints_penalty = hints_row[1] or 0

    c.execute("SELECT COUNT(*) FROM submissions WHERE user_id=?", (session["user_id"],))
    solved = c.fetchone()[0]
    
    # Get achievements
    c.execute("""
    SELECT achievement_type, achievement_name, unlocked_at
    FROM achievements
    WHERE user_id = ?
    ORDER BY unlocked_at DESC
    """, (session["user_id"],))
    achievements = c.fetchall()
    
    # Get avatar
    c.execute("SELECT avatar_path FROM user_avatars WHERE user_id=?", (session["user_id"],))
    avatar_row = c.fetchone()
    avatar_path = avatar_row[0] if avatar_row else None
    
    # Get recent activity
    c.execute("""
    SELECT activity_type, description, timestamp
    FROM user_activity
    WHERE user_id = ?
    ORDER BY timestamp DESC
    LIMIT 10
    """, (session["user_id"],))
    recent_activity = c.fetchall()

    conn.close()

    return render_template("profile.html",
                           full_name=full_name,
                           total_score=total_score,
                           achievements=achievements,
                           avatar_path=avatar_path,
                           recent_activity=recent_activity,
                           solved=solved,
                           rank=1,
                           hints_used=hints_used,
                           hints_penalty=hints_penalty)

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if session.get("role") not in ["moderator", "admin", "superadmin"]:
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()

    # Per-user aggregated risk analytics from alerts, attempts, and keystrokes
    c.execute("""
    SELECT
        u.id,
        u.username,
        u.ip,
        IFNULL(a.alert_count, 0) AS alert_count,
        IFNULL(a.alert_risk, 0) AS alert_risk,
        IFNULL(at.attempt_count, 0) AS attempt_count,
        IFNULL(k.total_keys, 0) AS total_keys,
        IFNULL(a.last_reason, 'None') AS last_reason
    FROM users u
    LEFT JOIN (
        SELECT
            user_id,
            COUNT(*) AS alert_count,
            SUM(risk_score) AS alert_risk,
            MAX(reason) AS last_reason
        FROM alerts
        GROUP BY user_id
    ) a ON u.id = a.user_id
    LEFT JOIN (
        SELECT
            user_id,
            COUNT(*) AS attempt_count
        FROM attempts
        GROUP BY user_id
    ) at ON u.id = at.user_id
    LEFT JOIN (
        SELECT
            user_id,
            SUM(total_keys) AS total_keys
        FROM keystrokes
        GROUP BY user_id
    ) k ON u.id = k.user_id
    """)
    rows = c.fetchall()

    analytics = []
    for row in rows:
        (
            user_id,
            username,
            ip,
            alert_count,
            alert_risk,
            attempt_count,
            total_keys,
            last_reason,
        ) = row

        # Simple suspicion scoring heuristic:
        #  - Alert risk dominates
        #  - Attempts add a small amount
        #  - Keystrokes add a tiny amount (scaled)
        suspicion_score = int(
            alert_risk
            + attempt_count * 2
            + (total_keys or 0) / 200.0
        )

        analytics.append(
            (
                username,
                ip,
                alert_count,
                attempt_count,
                int(total_keys or 0),
                suspicion_score,
                last_reason,
            )
        )

    # Individual alerts list for the "Live Security Alerts" section
    c.execute("""
    SELECT alerts.id,
           users.username,
           alerts.reason,
           alerts.risk_score
    FROM alerts
    JOIN users ON alerts.user_id = users.id
    ORDER BY alerts.id DESC
    """)
    alerts = c.fetchall()

    conn.close()

    return render_template("admin.html", analytics=analytics, alerts=alerts)


# ---------------- TRIGGER AI RISK ANALYSIS ----------------
@app.route("/run_ai_detection", methods=["POST"])
def run_ai_detection_route():
    if session.get("role") not in ["moderator", "admin", "superadmin"]:
        return "Access Denied"

    # Re-run offline AI risk analysis to refresh 'AI Suspicious Behaviour' alerts
    stats = run_ai_detection() or {
        "analyzed_users": 0,
        "inserted_alerts": 0,
        "cleared_alerts": 0,
    }

    conn = get_db()
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_runs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ran_at TEXT,
            triggered_by INTEGER,
            analyzed_users INTEGER,
            inserted_alerts INTEGER,
            cleared_alerts INTEGER,
            ai_alerts_total INTEGER,
            ai_flagged_users INTEGER
        )
        """
    )

    c.execute("SELECT COUNT(*) FROM alerts WHERE reason = 'AI Suspicious Behaviour'")
    ai_alerts_total = int(c.fetchone()[0] or 0)

    c.execute(
        "SELECT COUNT(DISTINCT user_id) FROM alerts WHERE reason = 'AI Suspicious Behaviour'"
    )
    ai_flagged_users = int(c.fetchone()[0] or 0)

    ran_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        """
        INSERT INTO ai_runs(
            ran_at, triggered_by, analyzed_users, inserted_alerts, cleared_alerts,
            ai_alerts_total, ai_flagged_users
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ran_at,
            session.get("user_id"),
            int(stats.get("analyzed_users", 0)),
            int(stats.get("inserted_alerts", 0)),
            int(stats.get("cleared_alerts", 0)),
            ai_alerts_total,
            ai_flagged_users,
        ),
    )
    conn.commit()
    conn.close()

    wants_json = (
        request.args.get("json") == "1"
        or "application/json" in (request.headers.get("Accept") or "")
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    )
    if wants_json:
        return jsonify(
            {
                "status": "ok",
                "ran_at": ran_at,
                "stats": stats,
                "summary": {
                    "ai_alerts_total": ai_alerts_total,
                    "ai_flagged_users": ai_flagged_users,
                },
            }
        )

    next_path = request.form.get("next") or request.args.get("next") or "/dashboard"
    if not isinstance(next_path, str) or not next_path.startswith("/"):
        next_path = "/dashboard"
    joiner = "&" if "?" in next_path else "?"
    return redirect(f"{next_path}{joiner}ai_ran=1")

# ---------------- SUPERADMIN ----------------
@app.route("/superadmin")
def superadmin():
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM users")
    total_users = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM challenges")
    total_challenges = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM alerts")
    total_alerts = c.fetchone()[0]

    # --- AI risk analysis summary (Superadmin) ---
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_runs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ran_at TEXT,
            triggered_by INTEGER,
            analyzed_users INTEGER,
            inserted_alerts INTEGER,
            cleared_alerts INTEGER,
            ai_alerts_total INTEGER,
            ai_flagged_users INTEGER
        )
        """
    )

    c.execute(
        """
        SELECT ran_at, analyzed_users, inserted_alerts, cleared_alerts, ai_alerts_total, ai_flagged_users
        FROM ai_runs
        ORDER BY id DESC
        LIMIT 1
        """
    )
    last_ai_run = c.fetchone()

    c.execute("SELECT COUNT(*) FROM alerts WHERE reason = 'AI Suspicious Behaviour'")
    ai_alerts_total = int(c.fetchone()[0] or 0)

    c.execute(
        "SELECT COUNT(DISTINCT user_id) FROM alerts WHERE reason = 'AI Suspicious Behaviour'"
    )
    ai_flagged_users = int(c.fetchone()[0] or 0)

    c.execute(
        """
        SELECT users.username, alerts.risk_score, alerts.id
        FROM alerts
        JOIN users ON alerts.user_id = users.id
        WHERE alerts.reason = 'AI Suspicious Behaviour'
        ORDER BY alerts.risk_score DESC, alerts.id DESC
        LIMIT 10
        """
    )
    ai_top = c.fetchall()

    # Challenge analytics: attempts, solves, and time-to-solve
    # Total attempts per challenge
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS attempts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        flag_submitted TEXT,
        time TEXT,
        ip TEXT
        )
        """
    )

    c.execute(
        """
        SELECT challenge_id, COUNT(*) AS attempts
        FROM attempts
        GROUP BY challenge_id
        """
    )
    attempts_map = {row[0]: row[1] for row in c.fetchall()}

    # Solves per challenge
    c.execute(
        """
        SELECT challenge_id, COUNT(*) AS solves
        FROM submissions
        GROUP BY challenge_id
        """
    )
    solves_map = {row[0]: row[1] for row in c.fetchall()}

    # Time-to-solve per (user, challenge)
    c.execute(
        """
        SELECT user_id, challenge_id, time
        FROM submissions
        """
    )
    subs = c.fetchall()

    c.execute(
        """
        SELECT user_id, challenge_id, MIN(time) as first_time
        FROM attempts
        GROUP BY user_id, challenge_id
        """
    )
    first_attempts = {
        (row[0], row[1]): row[2]
        for row in c.fetchall()
    }

    time_to_solve_per_challenge = {}
    suspicious_fast_solves = {}

    for user_id, challenge_id, sub_time_str in subs:
        key = (user_id, challenge_id)
        first_time_str = first_attempts.get(key)
        try:
            sub_time = datetime.datetime.strptime(sub_time_str, "%Y-%m-%d %H:%M:%S")
            if first_time_str:
                first_time = datetime.datetime.strptime(first_time_str, "%Y-%m-%d %H:%M:%S")
            else:
                first_time = sub_time
            delta = (sub_time - first_time).total_seconds()
        except Exception:
            delta = 0

        time_to_solve_per_challenge.setdefault(challenge_id, []).append(delta)
        # Mark suspicious if solved in under 20 seconds
        if delta > 0 and delta < 20:
            suspicious_fast_solves[challenge_id] = suspicious_fast_solves.get(challenge_id, 0) + 1

    # Build challenge stats
    c.execute("SELECT id, name FROM challenges")
    challenge_rows = c.fetchall()
    challenge_stats = []
    for cid, name in challenge_rows:
        attempts = attempts_map.get(cid, 0)
        solves = solves_map.get(cid, 0)
        avg_attempts = attempts / solves if solves else 0

        times = time_to_solve_per_challenge.get(cid, [])
        if times:
            avg_time = sum(times) / len(times)
        else:
            avg_time = 0

        fast_count = suspicious_fast_solves.get(cid, 0)

        challenge_stats.append(
            {
                "id": cid,
                "name": name,
                "attempts": attempts,
                "solves": solves,
                "avg_attempts": round(avg_attempts, 2),
                "avg_time": int(avg_time),
                "fast_solves": fast_count,
            }
        )

    conn.close()

    return render_template(
        "superadmin.html",
        total_users=total_users,
        total_challenges=total_challenges,
        total_alerts=total_alerts,
        challenge_stats=challenge_stats,
        ai_alerts_total=ai_alerts_total,
        ai_flagged_users=ai_flagged_users,
        last_ai_run=last_ai_run,
        ai_top=ai_top,
        ai_ran=("ai_ran" in request.args),
    )

# ---------------- MANAGE USERS ----------------
@app.route("/manage_users")
def manage_users():
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, username, role FROM users")
    users = c.fetchall()
    conn.close()

    return render_template("manage_users.html", users=users)

# ---------------- EDIT USER ----------------
@app.route("/edit_user/<int:id>", methods=["GET", "POST"])
def edit_user(id):
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        username = request.form.get("username", "").strip()
        role = request.form.get("role", "user").strip()
        new_password = request.form.get("password", "")

        if new_password:
            c.execute("""
            UPDATE users
            SET first_name=?, last_name=?, email=?, phone=?, username=?, role=?, password=?
            WHERE id=?
            """, (
                first_name, last_name, email, phone, username, role,
                generate_password_hash(new_password), id
            ))
        else:
            c.execute("""
            UPDATE users
            SET first_name=?, last_name=?, email=?, phone=?, username=?, role=?
            WHERE id=?
            """, (first_name, last_name, email, phone, username, role, id))

        conn.commit()
        conn.close()
        return redirect("/manage_users")

    c.execute("""
    SELECT id, first_name, last_name, email, phone, username, role
    FROM users
    WHERE id=?
    """, (id,))
    user = c.fetchone()
    conn.close()

    if not user:
        return "User not found", 404

    return render_template("edit_user.html", user=user)


# ---------------- DELETE USER ----------------
@app.route("/delete_user/<int:id>", methods=["POST"])
def delete_user(id):
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/manage_users")

# ---------------- MANAGE CHALLENGES ----------------
@app.route("/manage_challenges")
def manage_challenges():
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM challenges")
    challenges = c.fetchall()
    conn.close()

    return render_template("manage_challenges.html", challenges=challenges)

# ---------------- ADD CHALLENGE ----------------
@app.route("/add_challenge", methods=["GET", "POST"])
def add_challenge():
    if session.get("role") != "superadmin":
        return "Access Denied"

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        flag = request.form.get("flag", "").strip()
        points_raw = request.form.get("points", "0").strip()
        hint_text = request.form.get("hint_text", "").strip()
        hint_cost_raw = request.form.get("hint_cost", "0").strip()

        try:
            points = int(points_raw)
        except ValueError:
            points = 0

        try:
            hint_cost = int(hint_cost_raw)
        except ValueError:
            hint_cost = 0

        conn = get_db()
        c = conn.cursor()
        c.execute("""
        INSERT INTO challenges (name, description, difficulty, flag, points)
        VALUES (?, ?, ?, ?, ?)
        """, (name, description, difficulty, flag, points))
        challenge_id = c.lastrowid

        # Optional hint for this challenge
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS hints(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            challenge_id INTEGER,
            hint_text TEXT,
            cost_points INTEGER
            )
            """
        )
        if hint_text:
            c.execute(
                """
                INSERT INTO hints (challenge_id, hint_text, cost_points)
                VALUES (?, ?, ?)
                """,
                (challenge_id, hint_text, hint_cost),
            )
        
        # Handle categories
        categories = request.form.getlist("categories")
        for category in categories:
            if category.strip():
                c.execute("""
                INSERT INTO challenge_categories (challenge_id, category)
                VALUES (?, ?)
                """, (challenge_id, category.strip()))

        conn.commit()
        conn.close()

        return redirect("/manage_challenges")

    return render_template("add_challenge.html")


# ---------------- EDIT CHALLENGE ----------------
@app.route("/edit_challenge/<int:id>", methods=["GET", "POST"])
def edit_challenge(id):
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        flag = request.form.get("flag", "").strip()
        points_raw = request.form.get("points", "0").strip()
        hint_text = request.form.get("hint_text", "").strip()
        hint_cost_raw = request.form.get("hint_cost", "0").strip()

        try:
            points = int(points_raw)
        except ValueError:
            points = 0

        try:
            hint_cost = int(hint_cost_raw)
        except ValueError:
            hint_cost = 0

        c.execute("""
        UPDATE challenges
        SET name=?, description=?, difficulty=?, flag=?, points=?
        WHERE id=?
        """, (name, description, difficulty, flag, points, id))

        # Upsert hint for this challenge
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS hints(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            challenge_id INTEGER,
            hint_text TEXT,
            cost_points INTEGER
            )
            """
        )
        c.execute("SELECT id FROM hints WHERE challenge_id=?", (id,))
        existing = c.fetchone()
        if hint_text:
            if existing:
                c.execute(
                    "UPDATE hints SET hint_text=?, cost_points=? WHERE id=?",
                    (hint_text, hint_cost, existing[0]),
                )
            else:
                c.execute(
                    "INSERT INTO hints (challenge_id, hint_text, cost_points) VALUES (?, ?, ?)",
                    (id, hint_text, hint_cost),
                )
        else:
            # If hint_text cleared, remove any existing hint row
            if existing:
                c.execute("DELETE FROM hints WHERE id=?", (existing[0],))
        
        # Update categories
        c.execute("DELETE FROM challenge_categories WHERE challenge_id=?", (id,))
        categories = request.form.getlist("categories")
        for category in categories:
            if category.strip():
                c.execute("""
                INSERT INTO challenge_categories (challenge_id, category)
                VALUES (?, ?)
                """, (id, category.strip()))

        conn.commit()
        conn.close()
        return redirect("/manage_challenges")

    c.execute("SELECT id, name, description, difficulty, flag, points FROM challenges WHERE id=?", (id,))
    ch = c.fetchone()

    # Existing hint, if any
    c.execute(
        "CREATE TABLE IF NOT EXISTS hints(id INTEGER PRIMARY KEY AUTOINCREMENT, challenge_id INTEGER, hint_text TEXT, cost_points INTEGER)"
    )
    c.execute("SELECT hint_text, cost_points FROM hints WHERE challenge_id=? LIMIT 1", (id,))
    hint = c.fetchone()
    
    # Get existing categories
    c.execute("SELECT category FROM challenge_categories WHERE challenge_id=?", (id,))
    existing_categories = [row[0] for row in c.fetchall()]

    conn.close()

    if not ch:
        return "Challenge not found", 404

    return render_template("edit_challenge.html", challenge=ch, hint=hint, existing_categories=existing_categories)


# ---------------- DELETE CHALLENGE ----------------
@app.route("/delete_challenge/<int:id>", methods=["POST"])
def delete_challenge(id):
    if session.get("role") != "superadmin":
        return "Access Denied"

    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM challenges WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/manage_challenges")

# ---------------- LOG VIOLATION ----------------
@app.route("/log_violation", methods=["POST"])
def log_violation():
    if "user_id" not in session:
        return jsonify({"status": "not_logged_in"}), 401

    data = request.get_json(silent=True) or {}
    vtype = (data.get("type") or "").lower()

    # Map front-end violation "type" to reason and risk_score on the server
    reason = "Exam violation detected"
    risk_score = 10

    if "tab switch" in vtype:
        reason = "Tab / window switch detected"
        risk_score = 15
    elif "fullscreen" in vtype or "esc" in vtype:
        reason = "Exited fullscreen / ESC pressed"
        risk_score = 15
    elif "idle" in vtype:
        reason = "User idle for too long"
        risk_score = 8
    elif "paste attempt" in vtype:
        reason = "Paste attempt into flag field"
        risk_score = 20
    elif "fast typing" in vtype:
        reason = "Unnatural fast typing pattern"
        risk_score = 25
    elif "eye / gaze moved outside exam area" in vtype or "out of frame" in vtype:
        reason = "Eye / face moved outside camera frame"
        risk_score = 30
    elif "frequent eye/head movement" in vtype:
        reason = "Frequent eye / head movement"
        risk_score = 18
    elif "eyes not clearly visible" in vtype:
        reason = "Eyes not clearly visible / possibly closed"
        risk_score = 15

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        INSERT INTO alerts (user_id, reason, risk_score)
        VALUES (?, ?, ?)
    """, (session["user_id"], reason, risk_score))

    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})


# ---------------- KEYSTROKE LOGGING ----------------
@app.route("/log_keystroke", methods=["POST"])
def log_keystroke():
    """
    Store keystroke statistics for monitoring user behavior.
    """
    if "user_id" not in session:
        return jsonify({"status": "not_logged_in"}), 401

    try:
        data = request.get_json()
        backspaces = data.get("backspaces", 0)
        pastes = data.get("pastes", 0)
        total_keys = data.get("totalKeys", 0)
        
        conn = get_db()
        c = conn.cursor()
        
        # Create keystrokes table if it doesn't exist
        c.execute("""
        CREATE TABLE IF NOT EXISTS keystrokes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        backspaces INTEGER,
        pastes INTEGER,
        total_keys INTEGER,
        timestamp TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
        )
        """)
        
        # Get current challenge_id from session or form if available
        challenge_id = data.get("challenge_id") or None
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        c.execute("""
        INSERT INTO keystrokes (user_id, challenge_id, backspaces, pastes, total_keys, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (session["user_id"], challenge_id, backspaces, pastes, total_keys, timestamp))
        
        conn.commit()
        conn.close()
        
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ---------------- FRAME ANALYSIS (AI-STYLE EYE / FACE CHECK) ----------------
@app.route("/analyze_frame", methods=["POST"])
def analyze_frame():
    """
    Basic image-based analysis using OpenCV:
    - Detects if a face is in frame.
    - Approximates whether the face is roughly centered horizontally.
    This is a placeholder \"AI\" service you can later replace with a
    trained gaze/attention model.
    """
    if "user_id" not in session:
        return jsonify({"status": "not_logged_in"}), 401

    data = request.get_json(silent=True) or {}
    img_data = data.get("image")
    if not img_data:
        return jsonify({"status": "error", "message": "no_image"}), 400

    try:
        # Expect a data URL: "data:image/jpeg;base64,..."
        if "," in img_data:
            img_data = img_data.split(",", 1)[1]

        raw = base64.b64decode(img_data)
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        frame = np.array(img)
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)

        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_eye.xml"
        )

        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)

        if len(faces) == 0:
            # No face detected: treat as not in frame
            return jsonify({"status": "ok", "in_frame": False, "centered": False, "eyes_detected": False})

        # Take the largest face (most likely the user)
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])

        frame_h, frame_w = gray.shape
        face_center_x = x + w / 2

        # Consider "centered" if face is roughly in the central third of the image
        left_bound = frame_w / 3
        right_bound = 2 * frame_w / 3
        centered = left_bound <= face_center_x <= right_bound

        # Detect eyes within the upper half of the face region
        face_roi = gray[y : y + h // 2, x : x + w]
        eyes = eye_cascade.detectMultiScale(face_roi, scaleFactor=1.1, minNeighbors=5)
        eyes_detected = len(eyes) > 0
        resp = {
            "status": "ok",
            "in_frame": True,
            "centered": bool(centered),
            "eyes_detected": bool(eyes_detected),
        }

        # If a trained model exists, run inference and include a cheating score
        try:
            if _ml_model and getattr(_ml_model, 'loaded', False):
                # pass the original BGR frame (cv2 uses BGR)
                cheating_score = float(_ml_model.predict_frame(frame))
                resp['cheating_score'] = cheating_score
                resp['likely_cheating'] = cheating_score > 0.6
        except Exception:
            # ignore model errors; keep base response
            pass

        return jsonify(resp)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ================ ENHANCEMENT ROUTES ================

# ---------------- CHALLENGE CATEGORIES ----------------
@app.route("/api/categories", methods=["GET"])
def get_categories():
    """Get all available challenge categories"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT DISTINCT category FROM challenge_categories WHERE category IS NOT NULL")
    categories = [row[0] for row in c.fetchall()]
    conn.close()
    return jsonify({"categories": categories})

@app.route("/api/challenges/by_category/<category>", methods=["GET"])
def get_challenges_by_category(category):
    """Get challenges by category"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT c.* FROM challenges c
    JOIN challenge_categories cc ON c.id = cc.challenge_id
    WHERE cc.category = ?
    """, (category,))
    challenges = c.fetchall()
    conn.close()
    return jsonify({"challenges": challenges})

# ---------------- ACHIEVEMENTS ----------------
@app.route("/api/achievements", methods=["GET"])
def get_user_achievements():
    """Get user achievements"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT achievement_type, achievement_name, unlocked_at
    FROM achievements
    WHERE user_id = ?
    ORDER BY unlocked_at DESC
    """, (session["user_id"],))
    achievements = c.fetchall()
    conn.close()
    return jsonify({"achievements": achievements})

# ---------------- TAB SWITCHING DETECTION ----------------
@app.route("/api/log_tab_switch", methods=["POST"])
def log_tab_switch():
    """Log tab switching events"""
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    try:
        data = request.get_json()
        challenge_id = data.get("challenge_id")
        count = data.get("count", 1)
        
        conn = get_db()
        c = conn.cursor()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        c.execute("""
        INSERT INTO tab_switches (user_id, challenge_id, timestamp, count)
        VALUES (?, ?, ?, ?)
        """, (session["user_id"], challenge_id, timestamp, count))
        
        # Log as activity
        log_user_activity(session["user_id"], "tab_switch", f"Tab switched {count} times", {"challenge_id": challenge_id})
        
        # Create alert if excessive
        if count > 5:
            c.execute("""
            INSERT INTO alerts (user_id, reason, risk_score)
            VALUES (?, ?, ?)
            """, (session["user_id"], "Excessive tab switching detected", 15))
        
        conn.commit()
        conn.close()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ---------------- EXPORT REPORTS ----------------
@app.route("/export/leaderboard", methods=["GET"])
def export_leaderboard():
    """Export leaderboard as CSV"""
    if session.get("role") not in ["admin", "moderator", "superadmin"]:
        return "Access Denied", 403
    
    conn = get_db()
    c = conn.cursor()
    
    c.execute("""
    SELECT s.user_id, IFNULL(SUM(ch.points), 0) AS total_points
    FROM submissions s
    JOIN challenges ch ON s.challenge_id = ch.id
    GROUP BY s.user_id
    """)
    solved_points = {row[0]: row[1] for row in c.fetchall()}
    
    c.execute("SELECT user_id, IFNULL(SUM(cost_points), 0) AS penalty FROM hints_usage GROUP BY user_id")
    penalties = {row[0]: row[1] for row in c.fetchall()}
    
    c.execute("SELECT id, username FROM users")
    users = c.fetchall()
    
    board = []
    for uid, username in users:
        base = solved_points.get(uid, 0)
        penalty = penalties.get(uid, 0)
        score = base - penalty
        board.append((username, score))
    
    board.sort(key=lambda x: x[1], reverse=True)
    conn.close()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Rank", "Username", "Score"])
    for idx, (username, score) in enumerate(board, 1):
        writer.writerow([idx, username, score])
    
    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=leaderboard.csv"}
    )

@app.route("/export/analytics", methods=["GET"])
def export_analytics():
    """Export analytics as CSV"""
    if session.get("role") not in ["admin", "moderator", "superadmin"]:
        return "Access Denied", 403
    
    conn = get_db()
    c = conn.cursor()
    
    c.execute("""
    SELECT u.username, u.id,
           COUNT(DISTINCT a.id) as alert_count,
           COALESCE(SUM(a.risk_score), 0) as total_risk,
           COUNT(DISTINCT att.id) as attempt_count,
           COUNT(DISTINCT k.id) as keystroke_count
    FROM users u
    LEFT JOIN alerts a ON u.id = a.user_id
    LEFT JOIN attempts att ON u.id = att.user_id
    LEFT JOIN keystrokes k ON u.id = k.user_id
    GROUP BY u.id, u.username
    """)
    
    rows = c.fetchall()
    conn.close()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Username", "User ID", "Alerts", "Total Risk", "Attempts", "Keystrokes"])
    for row in rows:
        writer.writerow(row)
    
    from flask import Response
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=analytics.csv"}
    )

# ---------------- USER AVATARS ----------------
@app.route("/api/upload_avatar", methods=["POST"])
def upload_avatar():
    """Upload user avatar"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    if "avatar" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files["avatar"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(f"{session['user_id']}_{file.filename}")
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'avatars', filename)
        file.save(filepath)
        
        conn = get_db()
        c = conn.cursor()
        c.execute("""
        INSERT OR REPLACE INTO user_avatars (user_id, avatar_path, uploaded_at)
        VALUES (?, ?, ?)
        """, (session["user_id"], f"/static/uploads/avatars/{filename}", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        
        return jsonify({"status": "ok", "avatar_path": f"/static/uploads/avatars/{filename}"})
    
    return jsonify({"error": "Invalid file type"}), 400

def allowed_file(filename):
    """Check if file extension is allowed"""
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_flag_format(flag, pattern):
    """Validate flag format against pattern (e.g., 'flag{.*}')"""
    import re
    try:
        return bool(re.match(pattern, flag))
    except:
        return True  # If pattern invalid, allow all flags

# ---------------- BULK CHALLENGE IMPORT ----------------
@app.route("/api/bulk_import_challenges", methods=["POST"])
def bulk_import_challenges():
    """Bulk import challenges from JSON"""
    if session.get("role") != "superadmin":
        return jsonify({"error": "Access Denied"}), 403
    
    try:
        data = request.get_json()
        challenges = data.get("challenges", [])
        
        if not challenges:
            return jsonify({"error": "No challenges provided"}), 400
        
        conn = get_db()
        c = conn.cursor()
        imported = 0
        
        for ch in challenges:
            try:
                c.execute("""
                INSERT INTO challenges (name, description, difficulty, flag, points)
                VALUES (?, ?, ?, ?, ?)
                """, (
                    ch.get("name", ""),
                    ch.get("description", ""),
                    ch.get("difficulty", "Easy"),
                    ch.get("flag", ""),
                    int(ch.get("points", 0))
                ))
                challenge_id = c.lastrowid
                
                # Add categories if provided
                categories = ch.get("categories", [])
                for category in categories:
                    if category:
                        c.execute("""
                        INSERT INTO challenge_categories (challenge_id, category)
                        VALUES (?, ?)
                        """, (challenge_id, category))
                
                imported += 1
            except Exception as e:
                continue
        
        conn.commit()
        conn.close()
        
        return jsonify({"status": "ok", "imported": imported, "total": len(challenges)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ---------------- DYNAMIC SCORING ----------------
def calculate_dynamic_score(base_points, challenge_id, user_id):
    """Calculate dynamic score based on solves and time"""
    conn = get_db()
    c = conn.cursor()
    
    # Get solve count for this challenge
    c.execute("SELECT COUNT(*) FROM submissions WHERE challenge_id=?", (challenge_id,))
    solve_count = c.fetchone()[0]
    
    # Get time since challenge creation (or first solve)
    c.execute("SELECT MIN(time) FROM submissions WHERE challenge_id=?", (challenge_id,))
    first_solve = c.fetchone()[0]
    
    # Calculate decay factor (points decrease as more people solve)
    decay_factor = max(0.5, 1.0 - (solve_count * 0.05))  # Max 50% reduction
    
    # Time bonus (solving early gives bonus)
    time_bonus = 1.0
    if first_solve:
        try:
            first_time = datetime.datetime.strptime(first_solve, "%Y-%m-%d %H:%M:%S")
            now = datetime.datetime.now()
            hours_since_first = (now - first_time).total_seconds() / 3600
            if hours_since_first < 24:
                time_bonus = 1.2  # 20% bonus for solving within 24 hours
        except:
            pass
    
    dynamic_score = int(base_points * decay_factor * time_bonus)
    conn.close()
    
    return max(int(base_points * 0.5), dynamic_score)  # Never go below 50% of base

# ---------------- CHALLENGE WRITEUPS ----------------
@app.route("/api/writeups/<int:challenge_id>", methods=["GET"])
def get_writeups(challenge_id):
    """Get writeups for a challenge"""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT w.*, u.username
    FROM writeups w
    JOIN users u ON w.user_id = u.id
    WHERE w.challenge_id = ? AND w.approved = 1
    ORDER BY w.created_at DESC
    """, (challenge_id,))
    writeups = c.fetchall()
    conn.close()
    return jsonify({"writeups": writeups})

@app.route("/api/writeups", methods=["POST"])
def submit_writeup():
    """Submit a writeup"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    challenge_id = data.get("challenge_id")
    content = data.get("content", "")
    
    if not challenge_id or not content:
        return jsonify({"error": "Missing required fields"}), 400
    
    # Check if user solved the challenge
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM submissions WHERE user_id=? AND challenge_id=?", (session["user_id"], challenge_id))
    if not c.fetchone():
        conn.close()
        return jsonify({"error": "You must solve the challenge first"}), 400
    
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("""
    INSERT INTO writeups (user_id, challenge_id, content, created_at, updated_at, approved)
    VALUES (?, ?, ?, ?, ?, 0)
    """, (session["user_id"], challenge_id, content, timestamp, timestamp))
    conn.commit()
    conn.close()
    
    return jsonify({"status": "ok", "message": "Writeup submitted for review"})

# ---------------- USER ACTIVITY TIMELINE ----------------
@app.route("/api/activity/<int:user_id>", methods=["GET"])
def get_user_activity(user_id):
    """Get user activity timeline"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    # Users can only see their own activity unless admin
    if session["user_id"] != user_id and session.get("role") not in ["admin", "moderator", "superadmin"]:
        return jsonify({"error": "Access Denied"}), 403
    
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT activity_type, description, timestamp, metadata
    FROM user_activity
    WHERE user_id = ?
    ORDER BY timestamp DESC
    LIMIT 100
    """, (user_id,))
    activities = c.fetchall()
    conn.close()
    return jsonify({"activities": activities})

# ---------------- BROWSER FINGERPRINTING ----------------
@app.route("/api/fingerprint", methods=["POST"])
def store_fingerprint():
    """Store browser fingerprint"""
    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    fingerprint_hash = generate_browser_fingerprint()
    
    conn = get_db()
    c = conn.cursor()
    
    # Check for existing fingerprint
    c.execute("SELECT id FROM browser_fingerprints WHERE user_id=? AND fingerprint_hash=?", (session["user_id"], fingerprint_hash))
    if not c.fetchone():
        c.execute("""
        INSERT INTO browser_fingerprints (user_id, fingerprint_hash, user_agent, screen_resolution, timezone, language, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            fingerprint_hash,
            request.headers.get("User-Agent", ""),
            data.get("screen", ""),
            data.get("timezone", ""),
            request.headers.get("Accept-Language", ""),
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
    
    conn.close()
    return jsonify({"status": "ok"})

# ---------------- CHALLENGE STATISTICS ----------------
@app.route("/api/challenge_stats/<int:challenge_id>", methods=["GET"])
def get_challenge_stats(challenge_id):
    """Get detailed statistics for a challenge"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM attempts WHERE challenge_id=?", (challenge_id,))
    attempts = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM submissions WHERE challenge_id=?", (challenge_id,))
    solves = c.fetchone()[0]
    
    c.execute("SELECT AVG((julianday(time) - julianday((SELECT MIN(time) FROM attempts WHERE user_id=submissions.user_id AND challenge_id=?))) * 86400) FROM submissions WHERE challenge_id=?", (challenge_id, challenge_id))
    avg_time = c.fetchone()[0] or 0
    
    c.execute("SELECT COUNT(*) FROM hints_usage WHERE challenge_id=?", (challenge_id,))
    hints_used = c.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        "attempts": attempts,
        "solves": solves,
        "avg_time_seconds": round(avg_time, 2),
        "hints_used": hints_used,
        "solve_rate": round((solves / attempts * 100) if attempts > 0 else 0, 2)
    })

# ---------------- CTF EVENTS ----------------
@app.route("/api/events", methods=["GET"])
def get_events():
    """Get all CTF events"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM ctf_events ORDER BY start_time DESC")
    events = []
    for row in c.fetchall():
        events.append({
            "id": row[0],
            "name": row[1],
            "description": row[2],
            "start_time": row[3],
            "end_time": row[4],
            "is_active": bool(row[5])
        })
    conn.close()
    return jsonify({"events": events})

@app.route("/api/events", methods=["POST"])
def create_event():
    """Create a new CTF event"""
    if session.get("role") != "superadmin":
        return jsonify({"error": "Access Denied"}), 403
    
    data = request.get_json()
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    INSERT INTO ctf_events (name, description, start_time, end_time, is_active)
    VALUES (?, ?, ?, ?, ?)
    """, (
        data.get("name"),
        data.get("description"),
        data.get("start_time"),
        data.get("end_time"),
        data.get("is_active", 0)
    ))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

# ---------------- CHALLENGE DEPENDENCIES ----------------
@app.route("/api/challenges/<int:challenge_id>/dependencies", methods=["GET"])
def get_challenge_dependencies(challenge_id):
    """Get challenge dependencies"""
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT c.id, c.name FROM challenges c
    JOIN challenge_dependencies cd ON c.id = cd.required_challenge_id
    WHERE cd.challenge_id = ?
    """, (challenge_id,))
    dependencies = [{"id": row[0], "name": row[1]} for row in c.fetchall()]
    conn.close()
    return jsonify({"dependencies": dependencies})

@app.route("/api/challenges/<int:challenge_id>/can_access", methods=["GET"])
def can_access_challenge(challenge_id):
    """Check if user can access challenge (dependencies met)"""
    if "user_id" not in session:
        return jsonify({"can_access": False, "reason": "Not logged in"}), 401
    
    conn = get_db()
    c = conn.cursor()
    c.execute("""
    SELECT required_challenge_id FROM challenge_dependencies
    WHERE challenge_id = ?
    """, (challenge_id,))
    required = [row[0] for row in c.fetchall()]
    
    if not required:
        conn.close()
        return jsonify({"can_access": True})
    
    # Check if user solved all required challenges
    placeholders = ",".join("?" * len(required))
    c.execute(f"""
    SELECT COUNT(DISTINCT challenge_id) FROM submissions
    WHERE user_id = ? AND challenge_id IN ({placeholders})
    """, [session["user_id"]] + required)
    
    solved_count = c.fetchone()[0]
    conn.close()
    
    can_access = solved_count == len(required)
    return jsonify({
        "can_access": can_access,
        "required_solved": solved_count,
        "required_total": len(required)
    })

# ---------------- CHALLENGE FILES ----------------
@app.route("/api/challenges/<int:challenge_id>/files", methods=["GET"])
def get_challenge_files(challenge_id):
    """Get files for a challenge"""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, filename, file_path, file_size FROM challenge_files WHERE challenge_id=?", (challenge_id,))
    files = []
    for row in c.fetchall():
        files.append({
            "id": row[0],
            "filename": row[1],
            "file_path": row[2],
            "file_size": row[3]
        })
    conn.close()
    return jsonify({"files": files})

@app.route("/api/challenges/<int:challenge_id>/files", methods=["POST"])
def upload_challenge_file(challenge_id):
    """Upload a file for a challenge"""
    if session.get("role") != "superadmin":
        return jsonify({"error": "Access Denied"}), 403
    
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    
    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], 'challenges', f"{challenge_id}_{filename}")
        file.save(filepath)
        file_size = os.path.getsize(filepath)
        
        conn = get_db()
        c = conn.cursor()
        c.execute("""
        INSERT INTO challenge_files (challenge_id, filename, file_path, file_size, uploaded_at)
        VALUES (?, ?, ?, ?, ?)
        """, (
            challenge_id,
            filename,
            f"/static/uploads/challenges/{challenge_id}_{filename}",
            file_size,
            datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()
        
        return jsonify({"status": "ok", "file_path": f"/static/uploads/challenges/{challenge_id}_{filename}"})
    
    return jsonify({"error": "Invalid file"}), 400

# ---------------- SYSTEM LOGS ----------------
@app.route("/api/logs", methods=["GET"])
def get_logs():
    """Get system logs"""
    if session.get("role") not in ["admin", "moderator", "superadmin"]:
        return jsonify({"error": "Access Denied"}), 403
    
    level = request.args.get("level", "all")
    limit = int(request.args.get("limit", 100))
    
    conn = get_db()
    c = conn.cursor()
    
    if level == "all":
        c.execute("""
        SELECT log_level, message, user_id, ip, timestamp
        FROM system_logs
        ORDER BY timestamp DESC
        LIMIT ?
        """, (limit,))
    else:
        c.execute("""
        SELECT log_level, message, user_id, ip, timestamp
        FROM system_logs
        WHERE log_level = ?
        ORDER BY timestamp DESC
        LIMIT ?
        """, (level, limit))
    
    logs = []
    for row in c.fetchall():
        logs.append({
            "level": row[0],
            "message": row[1],
            "user_id": row[2],
            "ip": row[3],
            "timestamp": row[4]
        })
    conn.close()
    return jsonify({"logs": logs})

# ---------------- GET HINT ----------------
@app.route("/get_hint/<int:challenge_id>", methods=["POST"])
def get_hint(challenge_id):
    """Get hint for a challenge - deducts points"""
    if "user_id" not in session:
        return redirect("/login")
    
    user_id = session["user_id"]
    conn = get_db()
    c = conn.cursor()
    
    # Ensure hints tables exist
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS hints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER,
        hint_text TEXT,
        cost_points INTEGER
        )
        """
    )
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS hints_usage(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        challenge_id INTEGER,
        hint_id INTEGER,
        cost_points INTEGER,
        time TEXT
        )
        """
    )
    
    # If no hint exists for this challenge, nothing to do
    c.execute("SELECT id, cost_points FROM hints WHERE challenge_id=? LIMIT 1", (challenge_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return redirect("/challenges")
    
    hint_id, cost_points = row
    
    # If user already used this hint, don't charge twice
    c.execute(
        """
        SELECT 1 FROM hints_usage
        WHERE user_id=? AND challenge_id=? AND hint_id=?
        """,
        (user_id, challenge_id, hint_id),
    )
    if c.fetchone():
        conn.close()
        return redirect("/challenges")
    
    time_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        """
        INSERT INTO hints_usage (user_id, challenge_id, hint_id, cost_points, time)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, challenge_id, hint_id, cost_points or 0, time_now),
    )
    
    conn.commit()
    conn.close()
    
    return redirect("/challenges")

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    if "user_id" in session:
        log_user_activity(session["user_id"], "logout", "User logged out")
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)