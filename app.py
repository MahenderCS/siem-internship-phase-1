from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests
from flask import Flask, flash, g, redirect, render_template, request, url_for

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "jobs.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")


@dataclass
class UANValidationResult:
    is_valid: bool
    status: str
    message: str


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_e: Optional[BaseException] = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT NOT NULL,
            salary_range TEXT,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            uan TEXT NOT NULL,
            uan_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(job_id) REFERENCES jobs(id)
        );
        """
    )

    existing = db.execute("SELECT COUNT(*) AS c FROM jobs").fetchone()[0]
    if existing == 0:
        seed_jobs = [
            (
                "Python Backend Developer",
                "Acme FinTech",
                "Bengaluru",
                "₹10–16 LPA",
                "Build APIs for payroll and compliance workflows.",
            ),
            (
                "SOC Analyst",
                "SecureOps Labs",
                "Pune",
                "₹6–10 LPA",
                "Monitor SIEM alerts and automate incident response.",
            ),
            (
                "Frontend Engineer (React)",
                "TalentBridge",
                "Hyderabad",
                "₹8–14 LPA",
                "Develop recruiter and candidate dashboards.",
            ),
        ]
        now = datetime.now(timezone.utc).isoformat()
        db.executemany(
            """
            INSERT INTO jobs(title, company, location, salary_range, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [(t, c, l, s, d, now) for t, c, l, s, d in seed_jobs],
        )

    db.commit()
    db.close()


def validate_uan(uan: str) -> UANValidationResult:
    if not uan.isdigit() or len(uan) != 12:
        return UANValidationResult(False, "format_error", "UAN must be exactly 12 digits.")

    endpoint = os.getenv("UAN_VALIDATION_API")
    token = os.getenv("UAN_VALIDATION_TOKEN")

    if endpoint and token:
        try:
            response = requests.post(
                endpoint,
                json={"uan": uan},
                headers={"Authorization": f"Bearer {token}"},
                timeout=5,
            )
            response.raise_for_status()
            payload = response.json()
            is_valid = bool(payload.get("valid", False))
            return UANValidationResult(
                is_valid,
                "verified" if is_valid else "rejected",
                payload.get("message", "UAN verified via external service."),
            )
        except Exception:
            return UANValidationResult(
                False,
                "verification_error",
                "Unable to verify UAN right now; please try again later.",
            )

    if uan.startswith(("10", "11", "12", "13", "14")):
        return UANValidationResult(True, "simulated_verified", "UAN passed simulated EPFO validation.")

    return UANValidationResult(False, "simulated_rejected", "UAN failed simulated EPFO validation.")


@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()

    query = "SELECT * FROM jobs WHERE 1=1"
    params: list[str] = []

    if q:
        query += " AND (title LIKE ? OR company LIKE ? OR description LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])

    if location:
        query += " AND location LIKE ?"
        params.append(f"%{location}%")

    query += " ORDER BY created_at DESC"

    jobs = get_db().execute(query, params).fetchall()
    return render_template("index.html", jobs=jobs, q=q, location=location)


@app.route("/jobs/<int:job_id>")
def job_detail(job_id: int):
    job = get_db().execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        flash("Job not found", "error")
        return redirect(url_for("home"))
    return render_template("job_detail.html", job=job)


@app.route("/jobs/<int:job_id>/apply", methods=["POST"])
def apply(job_id: int):
    db = get_db()
    job = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        flash("Job not found", "error")
        return redirect(url_for("home"))

    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    phone = request.form.get("phone", "").strip()
    uan = request.form.get("uan", "").strip()

    if not (full_name and email and phone and uan):
        flash("All fields are required.", "error")
        return redirect(url_for("job_detail", job_id=job_id))

    result = validate_uan(uan)
    if not result.is_valid:
        flash(f"Application rejected: {result.message}", "error")
        return redirect(url_for("job_detail", job_id=job_id))

    db.execute(
        """
        INSERT INTO applications(job_id, full_name, email, phone, uan, uan_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            job_id,
            full_name,
            email,
            phone,
            uan,
            result.status,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    db.commit()
    flash("Application submitted successfully. UAN validated.", "success")
    return redirect(url_for("job_detail", job_id=job_id))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
