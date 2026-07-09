import sqlite3
import pandas as pd
from sklearn.ensemble import IsolationForest


def run_ai_detection():
    """
    Offline-style AI risk analysis integrated as a callable function.
    Uses IsolationForest on submission counts per user to flag anomalies
    and writes 'AI Suspicious Behaviour' alerts into the database.
    Existing AI alerts of this type are cleared before re-running so
    results stay fresh instead of duplicating.
    """
    conn = sqlite3.connect("database.db")
    inserted_alerts = 0
    cleared_alerts = 0

    # Get submission count per user
    df = pd.read_sql_query(
        """
        SELECT user_id, COUNT(*) as submissions
        FROM submissions
        GROUP BY user_id
        """,
        conn,
    )

    if df.empty:
        conn.close()
        return {
            "analyzed_users": 0,
            "inserted_alerts": 0,
            "cleared_alerts": 0,
        }

    # Train AI model
    model = IsolationForest(contamination=0.2, random_state=42)
    df["anomaly"] = model.fit_predict(df[["submissions"]])

    # Calculate risk score
    df["risk_score"] = 0

    for i, row in df.iterrows():
        risk = 0

        if row["submissions"] > 10:
            risk += 20

        if row["anomaly"] == -1:
            risk += 40

        df.at[i, "risk_score"] = risk

    # Save alerts to DB
    c = conn.cursor()

    # Clear previous AI alerts so we don't duplicate
    c.execute(
        """
        DELETE FROM alerts
        WHERE reason = 'AI Suspicious Behaviour'
        """
    )
    cleared_alerts = c.rowcount if c.rowcount is not None else 0

    for _, row in df.iterrows():
        if row["risk_score"] > 0:
            c.execute(
                """
                INSERT INTO alerts (user_id, reason, risk_score)
                VALUES (?, ?, ?)
                """,
                (row["user_id"], "AI Suspicious Behaviour", int(row["risk_score"])),
            )
            inserted_alerts += 1

    conn.commit()
    conn.close()
    return {
        "analyzed_users": int(len(df.index)),
        "inserted_alerts": int(inserted_alerts),
        "cleared_alerts": int(cleared_alerts),
    }


if __name__ == "__main__":
    run_ai_detection()
    print("AI Risk Analysis Completed")
