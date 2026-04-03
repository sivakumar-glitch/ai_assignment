import asyncio
from uuid import uuid4

from vanna.core.tool import ToolContext
from dataclasses import dataclass
from typing import Iterable

from vanna.core.user import User

from vanna_setup import create_agent


@dataclass
class SeedPair:
    question: str
    sql: str


SEED_PAIRS: list[SeedPair] = [
    SeedPair("How many patients do we have?", "SELECT COUNT(*) AS total_patients FROM patients;"),
    SeedPair("List all doctors and their specializations.", "SELECT name, specialization FROM doctors ORDER BY name;"),
    SeedPair("Show patient count by city.", "SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC;"),
    SeedPair("How many female patients are there?", "SELECT COUNT(*) AS female_patients FROM patients WHERE gender = 'F';"),
    SeedPair("Show appointments by status.", "SELECT status, COUNT(*) AS appointment_count FROM appointments GROUP BY status ORDER BY appointment_count DESC;"),
    SeedPair("Which doctor has the most appointments?", "SELECT d.name, COUNT(*) AS total_appointments FROM appointments a JOIN doctors d ON d.id = a.doctor_id GROUP BY d.name ORDER BY total_appointments DESC LIMIT 1;"),
    SeedPair("Show appointments per doctor.", "SELECT d.name, COUNT(*) AS total_appointments FROM appointments a JOIN doctors d ON d.id = a.doctor_id GROUP BY d.name ORDER BY total_appointments DESC;"),
    SeedPair("Show appointments in the last 3 months.", "SELECT COUNT(*) AS recent_appointments FROM appointments WHERE appointment_date >= datetime('now', '-3 months');"),
    SeedPair("Monthly appointment trend for the last 6 months.", "SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count FROM appointments WHERE appointment_date >= datetime('now', '-6 months') GROUP BY month ORDER BY month;"),
    SeedPair("What is the total revenue?", "SELECT SUM(total_amount) AS total_revenue FROM invoices;"),
    SeedPair("How much unpaid amount is pending?", "SELECT SUM(total_amount - paid_amount) AS unpaid_amount FROM invoices WHERE status IN ('Pending', 'Overdue');"),
    SeedPair("Average treatment cost.", "SELECT AVG(cost) AS avg_treatment_cost FROM treatments;"),
    SeedPair("Top 5 patients by spending.", "SELECT p.first_name, p.last_name, SUM(i.total_amount) AS total_spending FROM invoices i JOIN patients p ON p.id = i.patient_id GROUP BY p.id, p.first_name, p.last_name ORDER BY total_spending DESC LIMIT 5;"),
    SeedPair("Show overdue invoices.", "SELECT id, patient_id, invoice_date, total_amount, paid_amount FROM invoices WHERE status = 'Overdue' ORDER BY invoice_date DESC;"),
    SeedPair("Revenue by month.", "SELECT strftime('%Y-%m', invoice_date) AS month, SUM(total_amount) AS monthly_revenue FROM invoices GROUP BY month ORDER BY month;"),
]


async def seed_memory(pairs: Iterable[SeedPair]) -> int:
    agent, _ = create_agent()
    user = User(
        id="default-user",
        email="default.user@example.com",
        group_memberships=["users"],
    )

    seeded = 0

    for pair in pairs:
        context = ToolContext(
            user=user,
            conversation_id=f"seed-conv-{uuid4()}",
            request_id=f"seed-req-{uuid4()}",
            agent_memory=agent.agent_memory,
        )
        # Save known-good run_sql usage patterns so Vanna can retrieve similar examples.
        await agent.agent_memory.save_tool_usage(
            question=pair.question,
            tool_name="run_sql",
            args={"sql": pair.sql},
            context=context,
            success=True,
            metadata={"source": "seed_memory.py", "validated": True},
        )
        seeded += 1

    return seeded


def main() -> None:
    count = asyncio.run(seed_memory(SEED_PAIRS))
    print(f"Seeded {count} question-SQL pairs into DemoAgentMemory.")


if __name__ == "__main__":
    main()
