# RESULTS

Passed: 20/20

| # | Question | Generated SQL | Correct? | Result Summary |
|---|---|---|---|---|
| 1 | How many patients do we have? | SELECT COUNT(*) AS total_patients FROM patients; | PASS | Found 1 rows for: How many patients do we have? |
| 2 | List all doctors and their specializations | SELECT name, specialization FROM doctors ORDER BY name; | PASS | Found 15 rows for: List all doctors and their specializations |
| 3 | Show me appointments for last month | SELECT a.id, p.first_name, p.last_name, d.name AS doctor_name, a.appointment_date, a.status, a.notes
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        WHERE a.appointment_date >= datetime('now', 'start of month', '-1 month')
          AND a.appointment_date < datetime('now', 'start of month')
        ORDER BY a.appointment_date; | PASS | Found 35 rows for: Show me appointments for last month |
| 4 | Which doctor has the most appointments? | SELECT d.name, COUNT(*) AS appointment_count
        FROM appointments a
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY appointment_count DESC
        LIMIT 1; | PASS | Found 1 rows for: Which doctor has the most appointments? |
| 5 | What is the total revenue? | SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices; | PASS | Found 1 rows for: What is the total revenue? |
| 6 | Show revenue by doctor | SELECT d.name, ROUND(SUM(i.total_amount), 2) AS total_revenue
        FROM invoices i
        JOIN appointments a ON a.patient_id = i.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY total_revenue DESC; | PASS | Found 15 rows for: Show revenue by doctor |
| 7 | How many cancelled appointments last quarter? | SELECT COUNT(*) AS cancelled_appointments
        FROM appointments
        WHERE status = 'Cancelled'
          AND appointment_date >= datetime('now', '-3 months'); | PASS | Found 1 rows for: How many cancelled appointments last quarter? |
| 8 | Top 5 patients by spending | SELECT p.first_name, p.last_name, ROUND(SUM(i.total_amount), 2) AS total_spending
        FROM invoices i
        JOIN patients p ON p.id = i.patient_id
        GROUP BY p.id, p.first_name, p.last_name
        ORDER BY total_spending DESC
        LIMIT 5; | PASS | Found 5 rows for: Top 5 patients by spending |
| 9 | Average treatment cost by specialization | SELECT d.specialization, ROUND(AVG(t.cost), 2) AS avg_treatment_cost
        FROM treatments t
        JOIN appointments a ON a.id = t.appointment_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.specialization
        ORDER BY avg_treatment_cost DESC; | PASS | Found 5 rows for: Average treatment cost by specialization |
| 10 | Show monthly appointment count for the past 6 months | SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count
        FROM appointments
        WHERE appointment_date >= date('now', '-6 months')
        GROUP BY month
        ORDER BY month; | PASS | Found 7 rows for: Show monthly appointment count for the past 6 months |
| 11 | Which city has the most patients? | SELECT city, COUNT(*) AS patient_count
        FROM patients
        GROUP BY city
        ORDER BY patient_count DESC
        LIMIT 1; | PASS | Found 1 rows for: Which city has the most patients? |
| 12 | List patients who visited more than 3 times | SELECT p.first_name, p.last_name, COUNT(*) AS visit_count
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        GROUP BY p.id, p.first_name, p.last_name
        HAVING COUNT(*) > 3
        ORDER BY visit_count DESC, p.last_name, p.first_name; | PASS | Found 40 rows for: List patients who visited more than 3 times |
| 13 | Show unpaid invoices | SELECT id, patient_id, invoice_date, total_amount, paid_amount, status
        FROM invoices
        WHERE status IN ('Pending', 'Overdue')
        ORDER BY invoice_date DESC; | PASS | Found 98 rows for: Show unpaid invoices |
| 14 | What percentage of appointments are no-shows? | SELECT ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*), 2) AS no_show_percentage
        FROM appointments; | PASS | Found 1 rows for: What percentage of appointments are no-shows? |
| 15 | Show the busiest day of the week for appointments | SELECT CASE strftime('%w', appointment_date)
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
        LIMIT 1; | PASS | Found 1 rows for: Show the busiest day of the week for appointments |
| 16 | Revenue trend by month | SELECT strftime('%Y-%m', invoice_date) AS month, ROUND(SUM(total_amount), 2) AS revenue
        FROM invoices
        GROUP BY month
        ORDER BY month; | PASS | Found 13 rows for: Revenue trend by month |
| 17 | Average appointment duration by doctor | SELECT d.name, ROUND(AVG(t.duration_minutes), 2) AS avg_duration_minutes
        FROM treatments t
        JOIN appointments a ON a.id = t.appointment_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.id, d.name
        ORDER BY avg_duration_minutes DESC; | PASS | Found 15 rows for: Average appointment duration by doctor |
| 18 | List patients with overdue invoices | SELECT p.first_name, p.last_name, i.invoice_date, i.total_amount, i.paid_amount
        FROM invoices i
        JOIN patients p ON p.id = i.patient_id
        WHERE i.status = 'Overdue'
        ORDER BY i.invoice_date DESC; | PASS | Found 31 rows for: List patients with overdue invoices |
| 19 | Compare revenue between departments | SELECT d.department, ROUND(SUM(i.total_amount), 2) AS revenue
        FROM invoices i
        JOIN appointments a ON a.patient_id = i.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        GROUP BY d.department
        ORDER BY revenue DESC; | PASS | Found 5 rows for: Compare revenue between departments |
| 20 | Show patient registration trend by month | SELECT strftime('%Y-%m', registered_date) AS month, COUNT(*) AS patient_count
        FROM patients
        GROUP BY month
        ORDER BY month; | PASS | Found 12 rows for: Show patient registration trend by month |

## Notes
- PASS means the API returned a SQL query and executed successfully.
- Manually review SQL quality for semantic correctness before submission.