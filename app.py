import os
import sqlite3
from datetime import date, datetime

import psycopg2
from flask import Flask, request, redirect, render_template, jsonify, abort

app = Flask(__name__)

ACCESS_CODE = os.environ.get("ACCESS_CODE", "h2otech")
DATABASE_URL = os.environ.get("DATABASE_URL")
LOCAL_DB = "interventions.db"


def is_postgres():
    return bool(DATABASE_URL and DATABASE_URL.startswith(("postgres://", "postgresql://")))


def get_conn():
    if is_postgres():
        return psycopg2.connect(DATABASE_URL)
    return sqlite3.connect(LOCAL_DB)


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    if is_postgres():
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS interventions (
                id SERIAL PRIMARY KEY,
                client TEXT NOT NULL,
                adresse TEXT NOT NULL,
                nature TEXT NOT NULL,
                urgence TEXT NOT NULL DEFAULT 'NORMALE',
                statut TEXT NOT NULL DEFAULT 'A FAIRE',
                date_intervention DATE NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NULL
            )
            """
        )
    else:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS interventions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client TEXT NOT NULL,
                adresse TEXT NOT NULL,
                nature TEXT NOT NULL,
                urgence TEXT NOT NULL DEFAULT 'NORMALE',
                statut TEXT NOT NULL DEFAULT 'A FAIRE',
                date_intervention TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NULL
            )
            """
        )
    conn.commit()
    conn.close()


def require_code():
    code = request.values.get("code", "")
    if code != ACCESS_CODE:
        abort(403)


def rows_to_dicts(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def get_interventions(include_done=True):
    conn = get_conn()
    cur = conn.cursor()
    where = []
    params = []
    if not include_done:
        where.append("statut <> 'TERMINE'")

    sql = """
        SELECT id, client, adresse, nature, urgence, statut, date_intervention, created_at, updated_at
        FROM interventions
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += """
        ORDER BY
            CASE WHEN urgence='URGENT' AND statut <> 'TERMINE' THEN 0 ELSE 1 END,
            CASE statut WHEN 'A FAIRE' THEN 0 WHEN 'EN COURS' THEN 1 WHEN 'TERMINE' THEN 2 ELSE 3 END,
            date_intervention ASC,
            created_at DESC
    """
    cur.execute(sql, params)
    data = rows_to_dicts(cur)
    conn.close()
    return data


@app.route("/", methods=["GET", "POST"])
def index():
    code = request.values.get("code", "")
    if code != ACCESS_CODE:
        return render_template("login.html")

    if request.method == "POST":
        client = request.form.get("client", "").strip()
        adresse = request.form.get("adresse", "").strip()
        nature = request.form.get("nature", "").strip()
        urgence = request.form.get("urgence", "NORMALE").strip().upper()
        statut = request.form.get("statut", "A FAIRE").strip().upper()
        date_intervention = request.form.get("date_intervention", "").strip() or date.today().isoformat()

        if urgence not in ["NORMALE", "URGENT"]:
            urgence = "NORMALE"
        if statut not in ["A FAIRE", "EN COURS", "TERMINE"]:
            statut = "A FAIRE"

        if client and adresse and nature:
            conn = get_conn()
            cur = conn.cursor()
            ph = "%s" if is_postgres() else "?"
            cur.execute(
                f"""
                INSERT INTO interventions (client, adresse, nature, urgence, statut, date_intervention)
                VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})
                """,
                (client, adresse, nature, urgence, statut, date_intervention),
            )
            conn.commit()
            conn.close()
        return redirect(f"/?code={ACCESS_CODE}")

    interventions = get_interventions(include_done=True)
    return render_template("index.html", interventions=interventions, code=ACCESS_CODE, today=date.today().isoformat())


@app.route("/ecran")
def ecran():
    return render_template("ecran.html")


@app.route("/api/interventions")
def api_interventions():
    return jsonify(get_interventions(include_done=True))


@app.route("/statut/<int:intervention_id>/<statut>", methods=["POST", "GET"])
def statut(intervention_id, statut):
    require_code()
    statut = statut.upper().replace("_", " ")
    if statut not in ["A FAIRE", "EN COURS", "TERMINE"]:
        abort(400)
    conn = get_conn()
    cur = conn.cursor()
    ph = "%s" if is_postgres() else "?"
    cur.execute(
        f"UPDATE interventions SET statut={ph}, updated_at={ph} WHERE id={ph}",
        (statut, datetime.now().isoformat(timespec="seconds"), intervention_id),
    )
    conn.commit()
    conn.close()
    return redirect(f"/?code={ACCESS_CODE}")


@app.route("/urgence/<int:intervention_id>/<urgence>", methods=["POST", "GET"])
def changer_urgence(intervention_id, urgence):
    require_code()
    urgence = urgence.upper()
    if urgence not in ["NORMALE", "URGENT"]:
        abort(400)
    conn = get_conn()
    cur = conn.cursor()
    ph = "%s" if is_postgres() else "?"
    cur.execute(
        f"UPDATE interventions SET urgence={ph}, updated_at={ph} WHERE id={ph}",
        (urgence, datetime.now().isoformat(timespec="seconds"), intervention_id),
    )
    conn.commit()
    conn.close()
    return redirect(f"/?code={ACCESS_CODE}")


@app.route("/delete/<int:intervention_id>", methods=["POST", "GET"])
def delete(intervention_id):
    require_code()
    conn = get_conn()
    cur = conn.cursor()
    ph = "%s" if is_postgres() else "?"
    cur.execute(f"DELETE FROM interventions WHERE id={ph}", (intervention_id,))
    conn.commit()
    conn.close()
    return redirect(f"/?code={ACCESS_CODE}")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
