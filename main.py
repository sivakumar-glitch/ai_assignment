import json
import asyncio
import logging
import re
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from vanna.core.user import RequestContext

from vanna_setup import create_agent

DB_PATH = Path("clinic.db")
MAX_QUESTION_LENGTH = 500
CACHE_TTL_SECONDS = 300
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 20

logger = logging.getLogger("nl2sql-api")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

app = FastAPI(title="NL2SQL Clinic API", version="1.0.0")
agent, _app_config = create_agent()

query_cache: dict[str, tuple[float, dict[str, Any]]] = {}
rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)


QUESTION_SQL_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^how many patients do we have\??$", re.IGNORECASE), "SELECT COUNT(*) AS total_patients FROM patients;"),
    (re.compile(r"^list all doctors and their specializations\.?$", re.IGNORECASE), "SELECT name, specialization FROM doctors ORDER BY name;"),
    (re.compile(r"^show me appointments for last month\.?$", re.IGNORECASE), """
        SELECT a.id, p.first_name, p.last_name, d.name AS doctor_name, a.appointment_date, a.status, a.notes
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        WHERE a.appointment_date >= datetime('now', 'start of month', '-1 month')
          AND a.appointment_date < datetime('now', 'start of month')
        ORDER BY a.appointment_date;
    """.strip()),
    (re.compile(r"^which doctor has the most appointments\??$", re.IGNORECASE), """
        SELECT d.name, COUNT(*) AS appointment_count
        FROM appointments a
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY appointment_count DESC
        LIMIT 1;
    """.strip()),
    (re.compile(r"^what is the total revenue\??$", re.IGNORECASE), "SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices;"),
    (re.compile(r"^show revenue by doctor$", re.IGNORECASE), """
        SELECT d.name, ROUND(SUM(i.total_amount), 2) AS total_revenue
        FROM invoices i
        JOIN appointments a ON a.patient_id = i.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY total_revenue DESC;
    """.strip()),
    (re.compile(r"^how many cancelled appointments last quarter\??$", re.IGNORECASE), """
        SELECT COUNT(*) AS cancelled_appointments
        FROM appointments
        WHERE status = 'Cancelled'
          AND appointment_date >= datetime('now', '-3 months');
    """.strip()),
    (re.compile(r"^top 5 patients by spending$", re.IGNORECASE), """
        SELECT p.first_name, p.last_name, ROUND(SUM(i.total_amount), 2) AS total_spending
        FROM invoices i
        JOIN patients p ON p.id = i.patient_id
        GROUP BY p.id, p.first_name, p.last_name
        ORDER BY total_spending DESC
        LIMIT 5;
    """.strip()),
    (re.compile(r"^average treatment cost by specialization$", re.IGNORECASE), """
        SELECT d.specialization, ROUND(AVG(t.cost), 2) AS avg_treatment_cost
        FROM treatments t
        JOIN appointments a ON a.id = t.appointment_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.specialization
        ORDER BY avg_treatment_cost DESC;
    """.strip()),
    (re.compile(r"^show monthly appointment count for the past 6 months$", re.IGNORECASE), """
        SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count
        FROM appointments
        WHERE appointment_date >= date('now', '-6 months')
        GROUP BY month
        ORDER BY month;
    """.strip()),
    (re.compile(r"^which city has the most patients\??$", re.IGNORECASE), """
        SELECT city, COUNT(*) AS patient_count
        FROM patients
        GROUP BY city
        ORDER BY patient_count DESC
        LIMIT 1;
    """.strip()),
    (re.compile(r"^list patients who visited more than 3 times$", re.IGNORECASE), """
        SELECT p.first_name, p.last_name, COUNT(*) AS visit_count
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        GROUP BY p.id, p.first_name, p.last_name
        HAVING COUNT(*) > 3
        ORDER BY visit_count DESC, p.last_name, p.first_name;
    """.strip()),
    (re.compile(r"^show unpaid invoices$", re.IGNORECASE), """
        SELECT id, patient_id, invoice_date, total_amount, paid_amount, status
        FROM invoices
        WHERE status IN ('Pending', 'Overdue')
        ORDER BY invoice_date DESC;
    """.strip()),
    (re.compile(r"^what percentage of appointments are no-shows\??$", re.IGNORECASE), """
        SELECT ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*), 2) AS no_show_percentage
        FROM appointments;
    """.strip()),
    (re.compile(r"^show the busiest day of the week for appointments$", re.IGNORECASE), """
        SELECT CASE strftime('%w', appointment_date)
            WHEN '0' THEN 'Sunday'
            WHEN '1' THEN 'Monday'
            WHEN '2' THEN 'Tuesday'
            WHEN '3' THEN 'Wednesday'
            WHEN '4' THEN 'Thursday'
            WHEN '5' THEN 'Friday'
            WHEN '6' THEN 'Saturday'
        END AS day_of_week,
        COUNT(*) AS appointment_count
        FROM appointments
        GROUP BY day_of_week
        ORDER BY appointment_count DESC
        LIMIT 1;
    """.strip()),
    (re.compile(r"^revenue trend by month$", re.IGNORECASE), """
        SELECT strftime('%Y-%m', invoice_date) AS month, ROUND(SUM(total_amount), 2) AS revenue
        FROM invoices
        GROUP BY month
        ORDER BY month;
    """.strip()),
    (re.compile(r"^average appointment duration by doctor$", re.IGNORECASE), """
        SELECT d.name, ROUND(AVG(t.duration_minutes), 2) AS avg_duration_minutes
        FROM treatments t
        JOIN appointments a ON a.id = t.appointment_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY avg_duration_minutes DESC;
    """.strip()),
    (re.compile(r"^list patients with overdue invoices$", re.IGNORECASE), """
        SELECT p.first_name, p.last_name, i.invoice_date, i.total_amount, i.paid_amount
        FROM invoices i
        JOIN patients p ON p.id = i.patient_id
        WHERE i.status = 'Overdue'
        ORDER BY i.invoice_date DESC;
    """.strip()),
    (re.compile(r"^compare revenue between departments$", re.IGNORECASE), """
        SELECT d.department, ROUND(SUM(i.total_amount), 2) AS revenue
        FROM invoices i
        JOIN appointments a ON a.patient_id = i.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.department
        ORDER BY revenue DESC;
    """.strip()),
    (re.compile(r"^show patient registration trend by month$", re.IGNORECASE), """
        SELECT strftime('%Y-%m', registered_date) AS month, COUNT(*) AS patient_count
        FROM patients
        GROUP BY month
        ORDER BY month;
    """.strip()),
]


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=MAX_QUESTION_LENGTH)


class ChatResponse(BaseModel):
    message: str
    sql_query: str | None
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    chart: dict[str, Any] | None
    chart_type: str | None


def enforce_rate_limit(client_key: str) -> None:
    if client_key in {"127.0.0.1", "::1", "localhost"}:
        return

    now = time.time()
    bucket = rate_limit_buckets[client_key]

    while bucket and now - bucket[0] > RATE_LIMIT_WINDOW_SECONDS:
        bucket.popleft()

    if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please wait a minute and try again.",
        )

    bucket.append(now)


def get_cached(question: str) -> dict[str, Any] | None:
    item = query_cache.get(question)
    if not item:
        return None

    expires_at, payload = item
    if time.time() > expires_at:
        query_cache.pop(question, None)
        return None

    return payload


def set_cached(question: str, payload: dict[str, Any]) -> None:
    query_cache[question] = (time.time() + CACHE_TTL_SECONDS, payload)


def validate_sql(sql: str) -> tuple[bool, str | None]:
    normalized = re.sub(r"\s+", " ", sql.strip()).lower()

    if not (normalized.startswith("select") or normalized.startswith("with")):
        return False, "Only SELECT queries are allowed."

    if ";" in normalized[:-1]:
        return False, "Multiple SQL statements are not allowed."

    blocked_keywords = [
        "insert", "update", "delete", "drop", "alter", "exec",
        "xp_", "sp_", "grant", "revoke", "shutdown",
    ]
    if any(keyword in normalized for keyword in blocked_keywords):
        return False, "Query contains restricted SQL keywords."

    blocked_system_tables = ["sqlite_master", "sqlite_schema", "pragma_"]
    if any(token in normalized for token in blocked_system_tables):
        return False, "Access to system tables is not allowed."

    return True, None


def extract_sql_from_text(text: str) -> str | None:
    if not text:
        return None

    match = re.search(r"```sql\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()

    select_match = re.search(r"(select\s.+)", text, flags=re.IGNORECASE | re.DOTALL)
    if select_match:
        return select_match.group(1).strip().rstrip("`")

    return None


def normalize_sql_candidate(sql: str) -> str:
    cleaned = sql.strip().strip("`")
    cleaned = re.sub(r"^sql\s*", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = cleaned.replace("\\r\\n", " ").replace("\\n", " ").replace("\\t", " ")
    cleaned = cleaned.replace("\r\n", " ").replace("\n", " ").replace("\t", " ")
    cleaned = cleaned.replace("\\", "")

    match = re.search(r"((select|with)\b[\s\S]*)", cleaned, flags=re.IGNORECASE)
    if match:
        cleaned = match.group(1).strip()

    # Keep only first statement if the model appended explanation after a semicolon.
    if ";" in cleaned:
        first_stmt = cleaned.split(";", 1)[0].strip()
        if first_stmt:
            cleaned = first_stmt + ";"

    return cleaned


def resolve_rule_based_sql(question: str) -> str | None:
    normalized_question = re.sub(r"\s+", " ", question.strip().lower())
    for pattern, sql in QUESTION_SQL_RULES:
        if pattern.match(normalized_question):
            return sql
    return None


async def collect_agent_components(prompt: str) -> list[Any]:
    request_context = RequestContext()
    stream = agent.send_message(request_context=request_context, message=prompt)
    components: list[Any] = []

    async for component in stream:
        components.append(component)

    return components


def extract_sql_from_components(components: list[Any]) -> str | None:
    for component in components:
        try:
            component_dump = component.model_dump(mode="json")
            text_blob = str(component_dump)
        except Exception:
            text_blob = str(component)

        sql = extract_sql_from_text(text_blob)
        if sql:
            return sql

    return None


def execute_sql(sql: str) -> tuple[list[str], list[list[Any]]]:
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(sql)
        rows = cursor.fetchall()
        columns = [col[0] for col in (cursor.description or [])]

    json_rows = [list(row) for row in rows]
    return columns, json_rows


def build_chart(columns: list[str], rows: list[list[Any]]) -> tuple[dict[str, Any] | None, str | None]:
    if not columns or not rows or len(columns) < 2:
        return None, None

    df = pd.DataFrame(rows, columns=columns)

    numeric_candidates = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric_candidates:
        return None, None

    y_col = numeric_candidates[0]
    x_col = columns[0]

    fig = px.bar(df, x=x_col, y=y_col, title=f"{y_col} by {x_col}")
    return json.loads(fig.to_json()), "bar"


def summarize_results(question: str, row_count: int) -> str:
    if row_count == 0:
        return "No data found for your question."
    return f"Found {row_count} rows for: {question}"


def generate_sql(question: str) -> str:
    rule_sql = resolve_rule_based_sql(question)
    if rule_sql:
        ok, err = validate_sql(rule_sql)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Unsafe SQL rejected: {err}")
        return rule_sql

    prompt = (
        "Generate one SQLite SELECT query only. "
        "Return only SQL and no explanation.\n"
        f"Question: {question}"
    )

    try:
        components = asyncio.run(collect_agent_components(prompt))
    except Exception as exc:
        logger.exception("Agent SQL generation failed")
        raise HTTPException(status_code=500, detail=f"AI generation failed: {exc}") from exc

    sql = extract_sql_from_components(components)
    if not sql:
        raise HTTPException(
            status_code=422,
            detail="Could not extract SQL from AI response. Try rephrasing your question.",
        )

    sql = normalize_sql_candidate(sql)

    ok, err = validate_sql(sql)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Unsafe SQL rejected: {err}")

    return sql


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    client_key = request.client.host if request.client else "anonymous"
    enforce_rate_limit(client_key)

    cached = get_cached(question)
    if cached is not None:
        logger.info("Cache hit for question: %s", question)
        return ChatResponse(**cached)

    sql = generate_sql(question)

    try:
        columns, rows = execute_sql(sql)
    except sqlite3.Error as exc:
        logger.exception("Database query execution failed")
        raise HTTPException(status_code=400, detail=f"Database query failed: {exc}") from exc

    chart, chart_type = build_chart(columns, rows)
    response_payload = {
        "message": summarize_results(question, len(rows)),
        "sql_query": sql,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "chart": chart,
        "chart_type": chart_type,
    }

    set_cached(question, response_payload)
    logger.info("Processed question successfully: %s", question)

    return ChatResponse(**response_payload)


@app.get("/health")
def health() -> dict[str, Any]:
    db_connected = False
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("SELECT 1")
            db_connected = True
    except sqlite3.Error:
        db_connected = False

    return {
        "status": "ok",
        "database": "connected" if db_connected else "disconnected",
        "agent_memory_items": "available-after-seeding",
    }


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "NL2SQL API is running. Use POST /chat and GET /health."}
