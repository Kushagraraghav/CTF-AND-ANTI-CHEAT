from flask import request, session, redirect
import datetime

from app import app, get_db


@app.route("/get_hint/<int:challenge_id>", methods=["POST"])
def get_hint(challenge_id: int):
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

