import json
from pathlib import Path

import requests

API_URL = "http://127.0.0.1:8000/chat"

QUESTIONS = [
    "How many patients do we have?",
    "List all doctors and their specializations",
    "Show me appointments for last month",
    "Which doctor has the most appointments?",
    "What is the total revenue?",
    "Show revenue by doctor",
    "How many cancelled appointments last quarter?",
    "Top 5 patients by spending",
    "Average treatment cost by specialization",
    "Show monthly appointment count for the past 6 months",
    "Which city has the most patients?",
    "List patients who visited more than 3 times",
    "Show unpaid invoices",
    "What percentage of appointments are no-shows?",
    "Show the busiest day of the week for appointments",
    "Revenue trend by month",
    "Average appointment duration by doctor",
    "List patients with overdue invoices",
    "Compare revenue between departments",
    "Show patient registration trend by month",
]


def markdown_escape(value: str) -> str:
    return value.replace("|", "\\|")


def main() -> None:
    rows = []
    passed = 0

    for idx, question in enumerate(QUESTIONS, start=1):
        try:
            response = requests.post(API_URL, json={"question": question}, timeout=90)
            payload = response.json()

            sql = payload.get("sql_query", "") if response.status_code == 200 else ""
            ok = response.status_code == 200 and bool(sql.strip())
            summary = payload.get("message", payload.get("detail", "No response message"))

            if ok:
                passed += 1

            rows.append(
                {
                    "id": idx,
                    "question": question,
                    "sql": sql if sql else "(none)",
                    "status": "PASS" if ok else "FAIL",
                    "summary": summary,
                }
            )
        except Exception as exc:
            rows.append(
                {
                    "id": idx,
                    "question": question,
                    "sql": "(none)",
                    "status": "FAIL",
                    "summary": f"Request failed: {exc}",
                }
            )

    lines = [
        "# RESULTS",
        "",
        f"Passed: {passed}/20",
        "",
        "| # | Question | Generated SQL | Correct? | Result Summary |",
        "|---|---|---|---|---|",
    ]

    for row in rows:
        lines.append(
            "| {id} | {q} | {sql} | {status} | {summary} |".format(
                id=row["id"],
                q=markdown_escape(row["question"]),
                sql=markdown_escape(row["sql"]),
                status=row["status"],
                summary=markdown_escape(str(row["summary"])),
            )
        )

    lines.extend(
        [
            "",
            "## Notes",
            "- PASS means the API returned a SQL query and executed successfully.",
            "- Manually review SQL quality for semantic correctness before submission.",
        ]
    )

    Path("RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote RESULTS.md with {passed}/20 passing responses.")


if __name__ == "__main__":
    main()
