import sqlite3
from collections import defaultdict
from datetime import datetime

def detect_cheating():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("SELECT user_id, challenge_id, time, ip FROM submissions")
    rows = c.fetchall()

    ip_users = defaultdict(set)
    user_submissions = defaultdict(list)
    challenge_times = defaultdict(list)

    for user_id, ch_id, time_str, ip in rows:
        ip_users[ip].add(user_id)
        user_submissions[user_id].append(time_str)
        challenge_times[ch_id].append(time_str)

    # RULE 1: Multiple users from same IP
    for ip, users in ip_users.items():
        if len(users) > 1:
            for u in users:
                c.execute("INSERT INTO alerts (user_id, reason, risk_score) VALUES (?, ?, ?)",
                          (u, "Multiple accounts from same IP", 30))

    # RULE 2: Too many submissions quickly
    for user, times in user_submissions.items():
        if len(times) > 5:
            c.execute("INSERT INTO alerts (user_id, reason, risk_score) VALUES (?, ?, ?)",
                      (user, "Too many submissions (Bot behavior)", 25))

    # RULE 3: Same challenge solved too fast by many users
    for ch, times in challenge_times.items():
        if len(times) > 3:
            c.execute("INSERT INTO alerts (user_id, reason, risk_score) VALUES (?, ?, ?)",
                      (1, "Possible flag sharing detected", 20))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    detect_cheating()
    print("Detection complete")
