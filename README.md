# Notefold | Local AI-Powered CRUD API

**Harnishkumar Makwana** · Python With AI Internship, Batch 4 · Mini project

Notefold is a local notebook built with FastAPI, SQLAlchemy and SQLite. Create, edit, search and delete notes, ask Llama questions through Ollama, and turn an answer into an editable note. A Linux systemd unit runs the API in the background and restarts it after a crash.

![Notefold notebook with three example notes](screenshots/notebook.png)

**Start here** • [Six-page setup and demonstration guide](docs/Notefold-Guide.pdf)

## 1. Choose your Linux environment

Use Ubuntu 24.04, or a similar Linux distribution with Python 3.10 or newer and systemd. Python 3.12 is recommended. Run the API and Ollama in **the same Linux environment**. A fresh installation starts with an empty notebook. The ZIP excludes the database, model weights and Python environment.

On Windows, run the following in an **administrator PowerShell** if you do not already have Ubuntu in WSL.

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested, open Ubuntu and finish creating your Linux account. For an existing WSL installation, run `wsl --list --verbose` in PowerShell and use WSL 2. All commands below run in the **Ubuntu terminal**, except those explicitly marked PowerShell.

```bash
ps -p 1 -o comm=
python3 --version
```

The first command should print `systemd`. If WSL prints a different name, use `sudo nano /etc/wsl.conf` and add the setting below. If a boot section already exists, edit that section. Preserve any other settings.

```ini
[boot]
systemd=true
```

Save your work in all WSL terminals. Run `wsl --shutdown` in **PowerShell** and reopen Ubuntu. Check PID 1 again. The service runs while the Linux environment is active. Shutting down WSL also stops its services.

## 2. Install the tools and open the project

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl zstd unzip less
```

For a ZIP saved in Windows Downloads, replace **YOUR_WINDOWS_USER** with the Windows folder name under `C:\Users`. Extract once into your Linux home directory. If you cloned the repository, skip extraction.

```bash
unzip "/mnt/c/Users/YOUR_WINDOWS_USER/Downloads/local-ai-api.zip" -d "$HOME"
cd ~/local-ai-api
bash scripts/setup.sh
```

For native Linux, use `unzip ~/Downloads/local-ai-api.zip -d "$HOME"` instead. Keep the project in a simple path like `~/local-ai-api`. The setup script creates `venv`, installs the Python packages and runs the automated tests against temporary databases. These tests use simulated Ollama replies. You can already use notes without the model.

## 3. Set up local Llama

If Ollama is already installed in Ubuntu, skip the installer. Otherwise download its official installer, inspect it with `less` (press **q** to exit), then run it.

```bash
curl -fsSL https://ollama.com/install.sh -o /tmp/ollama-install.sh
less /tmp/ollama-install.sh
sh /tmp/ollama-install.sh
sudo systemctl enable --now ollama
ollama pull llama3.2:1b
ollama list
```

The default **llama3.2:1b** is a small Llama 3.2 model with an approximately 1.3 GB download. It was chosen for a student laptop and was tested on CPU. Installation and the first model pull require internet. The app uses a loopback connection and needs no paid API key. Only the current question is sent to Ollama. Earlier answers and your notes are separate.

```bash
curl -fsS http://127.0.0.1:11434/api/generate -d '{
  "model":"llama3.2:1b",
  "prompt":"What is an API? Answer in one sentence.",
  "stream":false
}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["response"])'
```

## 4. Start the app

For normal background use, run this from the project directory as your regular Linux user. The installer calls sudo for the system files and service commands. It renders the supplied unit with your Linux username and the actual project path. It checks the unit before installing it. You can preview it with `bash scripts/install-service.sh --render`.

```bash
bash scripts/install-service.sh
systemctl is-enabled local-ai-api
systemctl status local-ai-api --no-pager
venv/bin/python scripts/verify.py --ai
```

The live check creates and removes one temporary note. With `--ai` it also keeps one real question and answer in history. The first model response may take a while.

| Open in your browser | Purpose |
| --- | --- |
| [Notebook](http://127.0.0.1:8000/) | Write notes, search, ask Llama and save answers as notes |
| [Swagger UI](http://127.0.0.1:8000/docs) | Choose a route, click **Try it out**, edit the JSON and click **Execute** |
| [Health](http://127.0.0.1:8000/health) | Check API and database availability |
| [Model status](http://127.0.0.1:8000/ai/status) | Check that Ollama is reachable and the selected model is installed |

For foreground development, use `bash scripts/run.sh` instead of installing the service. Stop a foreground run with **Ctrl+C** before starting systemd. Only one process can own port 8000. To work on the code while the service is installed, run `sudo systemctl stop local-ai-api`, then `venv/bin/python -m uvicorn app.main:app --reload`. Restart the service when finished.

![Llama answer in the notebook](screenshots/ask.png)

## 5. API reference

| Method | Path | Success and behaviour |
| --- | --- | --- |
| GET | `/health` | 200, checks SQLite even when Ollama is stopped |
| GET | `/ai/status` | 200, reports ready, missing, offline or error |
| POST | `/notes` | 201, saves a title and content |
| GET | `/notes` | 200, all notes ordered by newest ID first |
| GET | `/notes/{note_id}` | 200, one note |
| PUT | `/notes/{note_id}` | 200, replaces both fields and preserves the ID |
| DELETE | `/notes/{note_id}` | 204, empty body |
| POST | `/ai/ask` | 200, returns the committed Q&A row |
| GET | `/ai/history` | 200, all saved questions and answers, newest first |
| DELETE | `/ai/history/{entry_id}` | 204, removes one answer and its question |

Both list routes accept `q`, `offset` and `limit`. For example, `/notes?q=Linux&limit=10&offset=0`. Omit the limit to retrieve all rows. A supplied limit must be 1–200. Search uses literal substrings. The web interface loads 12 items at a time.

A missing positive ID returns 404. Invalid input returns 422. A title, body and question must contain non-whitespace text, up to 200, 20,000 and 4,000 characters respectively. Missing, unavailable or busy Ollama returns 503, invalid upstream replies return 502, and timeouts return 504. Failed generations do not create history rows.

### Try it in a terminal

These commands only change the new example note. The question and its answer stay in history.

```bash
base=http://127.0.0.1:8000
note=$(curl -fsS "$base/notes" -H 'Content-Type: application/json' \
  -d '{"title":"HTTP","content":"POST creates a note."}')
echo "$note"
id=$(echo "$note" | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
curl -fsS "$base/notes"
curl -fsS "$base/notes/$id"
curl -fsS -X PUT "$base/notes/$id" -H 'Content-Type: application/json' \
  -d '{"title":"HTTP methods","content":"PUT replaces a note."}'
curl -i -X DELETE "$base/notes/$id"
curl -i "$base/notes/$id"
curl -fsS "$base/ai/ask" -H 'Content-Type: application/json' \
  -d '{"question":"What does CRUD stand for? Answer in one sentence."}'
curl -fsS "$base/ai/history" | python3 -m json.tool
```

## 6. Manage and prove the service

```bash
sudo systemctl restart local-ai-api
curl --retry 10 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:8000/ai/history
sudo journalctl -u local-ai-api -n 30 --no-pager
sudo journalctl -u local-ai-api -f
```

Wait for startup before sending a request. Use **Ctrl+C** to exit the live logs. A deliberate `systemctl stop` keeps the unit stopped. A crash triggers an automatic restart after the configured three-second delay, plus Python startup time. Test only when the demo app is idle. This command deliberately kills its process and checks the new PID, health and logs.

```bash
bash scripts/check-restart.sh --confirm
```

After a source change, run `sudo systemctl restart local-ai-api`. After changing the unit template, rerun the installer. To stop automatic startup, use `sudo systemctl disable --now local-ai-api`. This leaves your notes and Ollama in place.

## Configuration and data

| Name | Default | Meaning |
| --- | --- | --- |
| `APP_DB_PATH` | `data/app.db` | Path relative to the project or an absolute path writable by the service account |
| `OLLAMA_MODEL` | `llama3.2:1b` | Also supports `llama3.2`, `llama3.2:3b` and `tinyllama`. Pull your selection first |
| `OLLAMA_TIMEOUT` | `300` | Model HTTP read timeout in seconds, up to 1800 |

For a foreground run, set a variable before the command, for example `OLLAMA_MODEL=llama3.2 bash scripts/run.sh`. For the service, run `sudo systemctl edit local-ai-api`, enter the following lines, save and restart the service. Shell variables are not automatically inherited by systemd.

```ini
[Service]
Environment=OLLAMA_MODEL=llama3.2
```

Use the same database path in both modes. A backup can be made with Python's SQLite backup API while the database is open. Use a fresh backup filename.

```bash
venv/bin/python - <<'PY'
import sqlite3, time
from app.config import Settings
with sqlite3.connect(Settings.from_env().database) as source:
    with sqlite3.connect(f"data/backup-{int(time.time())}.db") as backup:
        source.backup(backup)
PY
```

This single-user app listens on 127.0.0.1 and has no login. Keep it on your own computer. Local processes can call the API. SQLite stores plain text. Keep the database and backups out of Git. Search terms in request URLs may appear in access logs. Review screenshots for personal information before publishing. Check factual answers from the model independently.

## Implementation and troubleshooting

A problem during integration was that the API had to remain usable while Ollama was stopped. The app checks database health separately from the model, uses a bounded HTTP timeout and writes a history row only after a valid answer arrives. A live shutdown test confirmed 503 for a new question and continued access to existing data.

| Symptom | What to check |
| --- | --- |
| Connection refused on 11434 | Start Ollama in the same Linux installation with `sudo systemctl start ollama` |
| Model missing | Run `ollama list` and `ollama pull llama3.2:1b` |
| Port 8000 in use | Stop the other foreground copy with Ctrl+C before installing |
| Service cannot import a module | Run `bash scripts/setup.sh` and reinstall the service if the directory moved |
| Service fails on WSL | Check PID 1, keep the project under Linux home and read the journal |
| Browser cannot open the app | Run `curl http://127.0.0.1:8000/health` in Ubuntu, then try `http://localhost:8000` in Windows |
| Model is too slow | Allow a cold start, ask a shorter question or pull and configure `tinyllama` |

Read [How the code works](docs/WALKTHROUGH.md) for the file map, database schema, tests and viva questions. See [Submission checklist](docs/SUBMISSION.md) to reproduce the evidence and prepare the public GitHub link.

## Verification screenshots

These are development test captures. The real model and API ran together in Linux for tests 1–3. A separate Debian VM ran the same backend under systemd for tests 4–5. The terminal pictures display captured command output. Repeat the checks on your computer for your own submission.

1. [Installed Llama model and direct answer](screenshots/01-ollama.png)
2. [Swagger API routes and successful health check](screenshots/02-docs.png)
3. [Real answer and matching history after restart](screenshots/03-history.png)
4. [Service running again after SIGKILL](screenshots/04-service.png)
5. [journalctl request and restart logs](screenshots/05-journal.png)

## References

- EWB Python With AI Batch 4 mini project student guide, supplied with the assignment
- [FastAPI documentation](https://fastapi.tiangolo.com/) and [SQLAlchemy ORM](https://docs.sqlalchemy.org/en/20/orm/)
- [Ollama Linux installation](https://docs.ollama.com/linux), [generation API](https://docs.ollama.com/api/generate) and [Llama 3.2 1B](https://ollama.com/library/llama3.2:1b)
- [WSL and systemd](https://learn.microsoft.com/en-us/windows/wsl/systemd) and [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
