# How to explain Notefold

## What happens when I save a note?

1. The browser sends a JSON object containing a title and content to `POST /notes`.
2. FastAPI matches the request to `create_note`. Pydantic trims both fields and checks the length rules. Missing or blank input produces a 422 response before the endpoint runs.
3. The database dependency opens one SQLAlchemy session. The endpoint creates a `Note` object, adds it to that session and commits the transaction.
4. SQLite allocates a numeric ID. The server supplies timestamps in UTC. FastAPI sends the new note back with HTTP 201.
5. When you refresh the browser, the UI requests `GET /notes`. The rows come from the database file.

## What happens when I ask Llama?

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as FastAPI
    participant AI as Local Ollama
    participant DB as SQLite
    UI->>API: POST /ai/ask with question
    API->>API: Validate and trim input
    API->>AI: POST /api/generate with stream false
    alt Valid answer
        AI-->>API: Response text
        API->>DB: Insert question, answer, model and time
        DB-->>API: Commit and assign ID
        API-->>UI: 200 with the saved row
        UI->>API: GET /ai/history
        API->>DB: Select saved rows
        DB-->>API: Newest first
        API-->>UI: History
    else Ollama unavailable
        API-->>UI: 503 with recovery steps
    end
```

The generation request contains only the selected model, the current question as the prompt, and `stream: false`. With streaming disabled the model returns a single JSON object. The backend reads its `response` field. Each question stands alone. Saving a response as a note copies it, so editing that note leaves the history intact.

### A real result from the development test

```json
{
  "id": 1,
  "question": "What does CRUD stand for? Answer in one short sentence.",
  "answer": "CRUD stands for Create, Read, Update, and Delete.",
  "model": "llama3.2:1b",
  "created_at": "2026-12-30T11:12:53.808250Z"
}
```

An answer can vary between runs. Compare the record ID, question, answer and timestamp against the history response to verify storage.

## File map

| File | Responsibility |
| --- | --- |
| `app/__init__.py` | Identifies the Python package |
| `app/main.py` | Constructs the FastAPI app, creates tables at startup, serves the UI and defines routes |
| `app/config.py` | Controls the database path, supported local models and HTTP timeout |
| `app/database.py` | Builds the SQLite engine and provides a short-lived session per request |
| `app/models.py` | Describes both SQLAlchemy tables and supplies UTC timestamps |
| `app/schemas.py` | Defines accepted input, returned fields and validation rules |
| `app/ai.py` | Calls Ollama and maps connection, timeout and response problems to HTTP errors |
| `app/static/` | Holds the HTML, CSS, JavaScript and SVGs served by the API |
| `local-ai-api.service` | Provides the Linux username and project path template, restart policy and journal output |
| `scripts/setup.sh` | Installs packages inside venv and runs the automated tests |
| `scripts/run.sh` | Starts a single foreground Uvicorn process |
| `scripts/install-service.sh` | Renders the template, verifies it, installs the unit and checks readiness |
| `scripts/verify.py` | Exercises the running HTTP service, with optional live inference |
| `scripts/check-restart.sh` | Deliberately interrupts an idle demo after the explicit confirmation flag |
| `tests/test_api.py` | Exercises real SQLite transactions with controlled model replies |

## Database design

| Table | Fields and meaning |
| --- | --- |
| `notes` | `id` is the primary key. `title` and `content` store the note. `created_at` is fixed and `updated_at` changes when content or title changes. |
| `qa_history` | `id` is the primary key. `question`, `answer`, `model` and `created_at` identify an independent completed response. |

IDs are generated separately for each table. The tables have no foreign key because questions do not depend on a note. Timestamps are stored as ISO 8601 text in UTC and parsed as datetimes for the response. The integer primary key supports single-row lookups. Substring searches scan the matching table, which is suitable for a small personal notebook.

SQLAlchemy builds queries using bound values. The application never concatenates a user question into SQL. Input validation and bound values solve different problems. Validation enforces the shape of data, while binding keeps a text value separate from the query. Search escapes wildcard characters so a percent sign matches a literal percent sign.

The app uses SQLite write-ahead logging. Readers can access committed data while a writer is active. A session is created before a generation request but no query or insert is issued until the model answers. Only one generation runs per Uvicorn process at a time. Simultaneous questions receive a short retry message. Notes remain available while a question runs.

## Linux service explained

| Setting | Why it matters |
| --- | --- |
| `After=network.target ollama.service` | Orders startup when the units are started together |
| `Wants=ollama.service` | Asks systemd to start Ollama. The notes backend can still run when Ollama fails |
| `User` | Runs the app as the regular Linux account that owns its data |
| `WorkingDirectory` | Makes the project package importable by Python |
| `ExecStart` | Uses the virtual environment's Python to run Uvicorn on 127.0.0.1 port 8000 |
| `Restart=always` and `RestartSec=3` | Schedules recovery after process exit. An intentional stop through systemctl stays stopped |
| `StandardOutput` and `StandardError` | Send Uvicorn output to the journal |
| `WantedBy=multi-user.target` | Lets systemctl enable the service for ordinary Linux startup |

## Test plan

The 12 automated tests are repeatable without the model. Run `venv/bin/python -m unittest discover -s tests -v` from the project root. Each test runs against a separate temporary database. A test transport supplies model replies to test success and failure paths. Live tests are distinct from the automated suite.

| Check | Expected result |
| --- | --- |
| Create, list, read, edit, delete and reread | 201, 200, 200, 200, 204, 404 |
| Empty note or blank question | 422 and no saved row |
| Ask a real question and restart the server | The same history ID, answer and timestamp remain accessible |
| Stop Ollama while leaving the API running | New questions return 503. Notes, health and existing history still work |
| Invalid upstream response or slow model | 502 or 504 and no partial history row |
| Crash an idle service | New process ID, incremented restart count and a successful health request |
| Inspect logs | Uvicorn request paths and status codes appear in journalctl |

**Results from development.** All 12 tests passed. Linux CPU inference through Ollama returned an answer from llama3.2:1b. The browser workflow was tested at desktop and phone widths. In an isolated Debian test VM, systemd restarted process 151 as process 301, reported one automatic restart and served the same note after recovery. The model run and the systemd run were performed in separate test environments. A software-emulated VM took longer to start Python than a typical laptop. Check the health route before judging readiness.

## Short viva practice

1. **Why FastAPI?** It turns Python functions and type annotations into HTTP endpoints, validates input through Pydantic and generates interactive API documentation.
2. **Why SQLite?** It keeps the entire small project in one local database without a separate database server.
3. **What is an ORM?** An object-relational mapper lets Python classes represent database tables and turns operations on objects into SQL.
4. **What is a commit?** It finishes a transaction and makes the changes durable. Uncommitted changes can be rolled back.
5. **How is PUT different from POST here?** POST creates a new note and ID. PUT replaces both editable fields of an existing ID.
6. **What is Ollama?** It runs the downloaded model and exposes a local HTTP API. Llama generates the answer.
7. **Did you train a model?** This project runs inference with an existing Llama model. Writing history does not retrain it.
8. **Why return 503 when the model is stopped?** The request is valid but a required local service is unavailable. The user can start Ollama and retry.
9. **How can you prove persistence?** Record the ID and creation time, restart the app, then fetch and compare the same row.
10. **What are the limitations?** The app is single-user, uses plain-text local storage, and relies on a small model that can make mistakes. A shared deployment would need user isolation, authentication, access controls and capacity planning.
