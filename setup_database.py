import random
import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

DB_PATH = Path("clinic.db")
RANDOM_SEED = 42


def random_date_within_last_year() -> date:
    days_back = random.randint(0, 364)
    return date.today() - timedelta(days=days_back)


def random_datetime_within_last_year() -> datetime:
    base = datetime.now() - timedelta(days=random.randint(0, 364))
    hour = random.randint(8, 18)
    minute = random.choice([0, 15, 30, 45])
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def maybe_null(value: str, probability: float) -> str | None:
    return None if random.random() < probability else value


def create_schema(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    cursor.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            date_of_birth DATE,
            gender TEXT,
            city TEXT,
            registered_date DATE
        );

        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT,
            department TEXT,
            phone TEXT
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            doctor_id INTEGER,
            appointment_date DATETIME,
            status TEXT,
            notes TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        );

        CREATE TABLE IF NOT EXISTS treatments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER,
            treatment_name TEXT,
            cost REAL,
            duration_minutes INTEGER,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id)
        );

        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            invoice_date DATE,
            total_amount REAL,
            paid_amount REAL,
            status TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(id)
        );
        """
    )
    conn.commit()


def insert_doctors(conn: sqlite3.Connection) -> int:
    doctors = [
        ("Dr. Emma Carter", "Dermatology", "Skin Care", "555-1001"),
        ("Dr. Liam Brooks", "Dermatology", "Skin Care", "555-1002"),
        ("Dr. Ava Patel", "Dermatology", "Skin Care", "555-1003"),
        ("Dr. Noah Singh", "Cardiology", "Heart Center", "555-2001"),
        ("Dr. Mia Johnson", "Cardiology", "Heart Center", "555-2002"),
        ("Dr. Ethan Kumar", "Cardiology", "Heart Center", "555-2003"),
        ("Dr. Sophia Clark", "Orthopedics", "Bone & Joint", "555-3001"),
        ("Dr. Lucas Brown", "Orthopedics", "Bone & Joint", "555-3002"),
        ("Dr. Isabella Lee", "Orthopedics", "Bone & Joint", "555-3003"),
        ("Dr. Mason Davis", "General", "Primary Care", "555-4001"),
        ("Dr. Harper White", "General", "Primary Care", "555-4002"),
        ("Dr. James Wilson", "General", "Primary Care", "555-4003"),
        ("Dr. Ella Martin", "Pediatrics", "Child Care", "555-5001"),
        ("Dr. Benjamin Hall", "Pediatrics", "Child Care", "555-5002"),
        ("Dr. Amelia Young", "Pediatrics", "Child Care", "555-5003"),
    ]

    conn.executemany(
        """
        INSERT INTO doctors(name, specialization, department, phone)
        VALUES (?, ?, ?, ?)
        """,
        doctors,
    )
    conn.commit()
    return len(doctors)


def insert_patients(conn: sqlite3.Connection, count: int = 200) -> int:
    first_names = [
        "John", "Jane", "Michael", "Emily", "David", "Olivia", "Daniel", "Sophia",
        "Matthew", "Ava", "Andrew", "Mia", "Joseph", "Charlotte", "William", "Amelia",
        "Benjamin", "Harper", "Samuel", "Evelyn", "Henry", "Abigail", "Jack", "Scarlett",
        "Luke", "Aria", "Elijah", "Grace", "Leo", "Chloe",
    ]
    last_names = [
        "Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Garcia",
        "Rodriguez", "Wilson", "Martinez", "Anderson", "Taylor", "Thomas", "Moore",
        "Jackson", "Martin", "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez",
    ]
    cities = [
        "New York", "Los Angeles", "Chicago", "Houston", "Phoenix",
        "Philadelphia", "San Antonio", "San Diego", "Dallas", "San Jose",
    ]

    rows = []
    for _ in range(count):
        first = random.choice(first_names)
        last = random.choice(last_names)
        dob = date.today() - timedelta(days=random.randint(18 * 365, 80 * 365))
        gender = random.choice(["M", "F"])
        city = random.choice(cities)
        registered = random_date_within_last_year()

        email = maybe_null(f"{first.lower()}.{last.lower()}@example.com", probability=0.12)
        phone = maybe_null(f"555-{random.randint(1000, 9999)}", probability=0.15)

        rows.append(
            (
                first,
                last,
                email,
                phone,
                dob.isoformat(),
                gender,
                city,
                registered.isoformat(),
            )
        )

    conn.executemany(
        """
        INSERT INTO patients(first_name, last_name, email, phone, date_of_birth, gender, city, registered_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def insert_appointments(conn: sqlite3.Connection, patient_count: int, doctor_count: int, count: int = 500) -> int:
    statuses = ["Scheduled", "Completed", "Cancelled", "No-Show"]
    status_weights = [0.2, 0.55, 0.15, 0.1]

    heavy_patients = random.sample(range(1, patient_count + 1), k=40)
    regular_patients = [pid for pid in range(1, patient_count + 1) if pid not in heavy_patients]

    heavy_doctors = random.sample(range(1, doctor_count + 1), k=5)
    other_doctors = [did for did in range(1, doctor_count + 1) if did not in heavy_doctors]

    rows = []
    for _ in range(count):
        if random.random() < 0.65:
            patient_id = random.choice(heavy_patients)
        else:
            patient_id = random.choice(regular_patients)

        if random.random() < 0.6:
            doctor_id = random.choice(heavy_doctors)
        else:
            doctor_id = random.choice(other_doctors)

        appointment_dt = random_datetime_within_last_year().isoformat(sep=" ")
        status = random.choices(statuses, weights=status_weights, k=1)[0]
        notes = maybe_null(
            random.choice(
                [
                    "Follow-up recommended",
                    "Patient reported mild symptoms",
                    "Lab test advised",
                    "Routine checkup",
                ]
            ),
            probability=0.3,
        )

        rows.append((patient_id, doctor_id, appointment_dt, status, notes))

    conn.executemany(
        """
        INSERT INTO appointments(patient_id, doctor_id, appointment_date, status, notes)
        VALUES (?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def insert_treatments(conn: sqlite3.Connection, count: int = 350) -> int:
    treatment_names = [
        "Skin Biopsy", "ECG", "X-Ray", "Physical Therapy", "Vaccination",
        "Blood Test", "Minor Surgery", "Consultation", "MRI Scan", "Fracture Casting",
    ]

    completed_ids = [
        row[0]
        for row in conn.execute("SELECT id FROM appointments WHERE status = 'Completed'").fetchall()
    ]
    if not completed_ids:
        return 0

    selected_ids = random.choices(completed_ids, k=count)
    rows = []
    for appointment_id in selected_ids:
        treatment = random.choice(treatment_names)
        cost = round(random.uniform(50, 5000), 2)
        duration = random.randint(10, 180)
        rows.append((appointment_id, treatment, cost, duration))

    conn.executemany(
        """
        INSERT INTO treatments(appointment_id, treatment_name, cost, duration_minutes)
        VALUES (?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def insert_invoices(conn: sqlite3.Connection, patient_count: int, count: int = 300) -> int:
    statuses = ["Paid", "Pending", "Overdue"]
    weights = [0.62, 0.23, 0.15]

    rows = []
    for _ in range(count):
        patient_id = random.randint(1, patient_count)
        invoice_date = random_date_within_last_year().isoformat()
        total_amount = round(random.uniform(80, 8000), 2)

        status = random.choices(statuses, weights=weights, k=1)[0]
        if status == "Paid":
            paid_amount = total_amount
        elif status == "Pending":
            paid_amount = round(total_amount * random.uniform(0.1, 0.8), 2)
        else:
            paid_amount = round(total_amount * random.uniform(0.0, 0.4), 2)

        rows.append((patient_id, invoice_date, total_amount, paid_amount, status))

    conn.executemany(
        """
        INSERT INTO invoices(patient_id, invoice_date, total_amount, paid_amount, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def main() -> None:
    random.seed(RANDOM_SEED)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        create_schema(conn)
        doctor_count = insert_doctors(conn)
        patient_count = insert_patients(conn, count=200)
        appointment_count = insert_appointments(conn, patient_count, doctor_count, count=500)
        treatment_count = insert_treatments(conn, count=350)
        invoice_count = insert_invoices(conn, patient_count, count=300)

        appt_statuses = Counter(
            row[0] for row in conn.execute("SELECT status FROM appointments").fetchall()
        )
        invoice_statuses = Counter(
            row[0] for row in conn.execute("SELECT status FROM invoices").fetchall()
        )

        print(
            f"Created {patient_count} patients, {doctor_count} doctors, "
            f"{appointment_count} appointments, {treatment_count} treatments, {invoice_count} invoices."
        )
        print(f"Appointment status distribution: {dict(appt_statuses)}")
        print(f"Invoice status distribution: {dict(invoice_statuses)}")
        print(f"Database file: {DB_PATH.resolve()}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
