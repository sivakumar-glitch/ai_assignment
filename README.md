# AI-Powered NL2SQL System (Vanna 2.0 + FastAPI)

This project implements a Natural Language to SQL chatbot for a clinic dataset.
Users ask questions in plain English, the Vanna 2.0 agent generates SQL, the backend validates and executes it on SQLite, and the API returns rows plus a Plotly chart when possible.

## Tech Stack

- Python 3.10+
- Vanna 2.0 (`vanna[gemini,sqlite]>=2.0.0`)
- FastAPI + Uvicorn
- SQLite
- Plotly + Pandas
- LLM provider used: Google Gemini (`gemini-2.5-flash`)

## Project Files

- `setup_database.py`: Creates schema and inserts realistic dummy data
- `vanna_setup.py`: Initializes Vanna 2.0 agent components
- `seed_memory.py`: Seeds DemoAgentMemory with 15 question-SQL pairs
- `main.py`: FastAPI app (`/chat`, `/health`)
- `benchmark_questions.py`: Runs 20 required questions against the API and writes `RESULTS.md`
- `requirements.txt`: Dependencies

## Setup Instructions

1. Create and activate a virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure environment variables:
   - Copy `.env.example` to `.env`
   - Set `LLM_PROVIDER=gemini`
   - Set `GOOGLE_API_KEY=<your_key>`
   - (Optional) set `GEMINI_MODEL=gemini-2.5-flash`
4. Create database:
   ```bash
   python setup_database.py
   ```
5. Seed memory:
   ```bash
   python seed_memory.py
   ```
6. Run API:
   ```bash
   uvicorn main:app --port 8000 --reload
   ```

## API Documentation

### POST `/chat`

Request:
```json
{
  "question": "Show me the top 5 patients by total spending"
}
```

Response:
```json
{
  "message": "Found 5 rows for: Show me the top 5 patients by total spending",
  "sql_query": "SELECT ...",
  "columns": ["first_name", "last_name", "total_spending"],
  "rows": [["John", "Smith", 4500.0]],
  "row_count": 5,
  "chart": {"data": [], "layout": {}},
  "chart_type": "bar"
}
```

### GET `/health`

Response:
```json
{
  "status": "ok",
  "database": "connected",
  "agent_memory_items": "available-after-seeding"
}
```

## Architecture Overview

1. Client sends natural language question to `/chat`
2. Vanna agent generates SQL using selected LLM service
3. SQL validator allows only safe `SELECT` statements
4. SQLite executes query
5. Results are summarized and charted with Plotly
6. Response returns SQL, table data, and visualization

## Safety and Reliability Features

- SQL validation (SELECT-only, blocked dangerous keywords/system tables)
- Input validation (empty/too-long question checks)
- Friendly error handling for AI and DB failures
- In-memory caching for repeated questions
- Basic IP-based rate limiting
- Structured logging

## Running the 20-Question Evaluation

After the server is running:

```bash
python benchmark_questions.py
```

This generates `RESULTS.md` with:
- Generated SQL for each question
- Pass/fail status
- Result summary
- Overall pass count

## Submission Command Sequence

```bash
pip install -r requirements.txt
python setup_database.py
python seed_memory.py
uvicorn main:app --port 8000
```

## Notes

- This implementation uses Vanna 2.0 APIs (Agent architecture + DemoAgentMemory).
- No API key is hardcoded; all secrets are loaded from environment variables.
- If you use Groq or Ollama in `vanna_setup.py`, install the OpenAI SDK as well: `pip install openai`.
