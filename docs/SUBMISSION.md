# Demo and submission checklist

The supplied Batch 4 guide asks for a public GitHub repository named **local-ai-api**. The stated deadline is **7 January 2027 at 11:59 PM**. Check the student portal for the displayed local time and any updates.

## Demonstrate it in five steps

1. Run `ollama list` and send the direct question in README section 3. Capture both the installed model and its reply.
2. Open [Swagger UI](http://127.0.0.1:8000/docs). Expand POST /notes, click **Try it out**, enter a title and content and click **Execute**. Show status 201 and the returned ID. Use that ID to demonstrate GET, PUT and DELETE. A final GET should return 404.
3. Ask a question using POST /ai/ask. Note its ID and creation time. Restart the service, wait for health, then run GET /ai/history. Show the matching row.
4. When no important request is running, execute `bash scripts/check-restart.sh --confirm`. Capture the new PID and the enabled, active status.
5. Visit /docs and run a request. Run `sudo journalctl -u local-ai-api -n 30 --no-pager`. Capture the service restart and successful request lines.

The repository includes test evidence from a development environment. If you are submitting your own demonstration, repeat these steps, replace the five numbered files with your own captures and update the evidence description in README. Use these filenames so the links continue to work.

| Evidence | File |
| --- | --- |
| Ollama | `screenshots/01-ollama.png` |
| Swagger | `screenshots/02-docs.png` |
| Question and history | `screenshots/03-history.png` |
| Restart | `screenshots/04-service.png` |
| Logs | `screenshots/05-journal.png` |

## Publish when ready

Check your name, review all source files and explain the design in your own words. Keep personal details, credentials, private questions and database files out of the repository. The guide allows AI coding assistance and expects you to understand and test the code.

Create a new **public** repository named `local-ai-api` on GitHub. Leave it empty without an initial README. Replace YOUR_GITHUB_NAME below. Review the staged filenames before committing.

```bash
cd ~/local-ai-api
git init
git add .gitignore README.md requirements.txt local-ai-api.service app docs scripts screenshots tests
git status --short
git diff --cached --stat
```

If your virtual environment, database or personal information appears, correct that before continuing. Configure your Git name and email if Git requests them. Use your normal GitHub sign-in or credential manager.

```bash
git commit -m "Build a local AI-powered notes API with Ollama and systemd"
git branch -M main
git remote add origin https://github.com/YOUR_GITHUB_NAME/local-ai-api.git
git push -u origin main
```

Open your repository in a private browser window. Check the README, source code, service file and screenshot links. Sign in to the [EWB classroom](https://www.ewbcourses.com/classroom), open Python With AI Internship Batch 4, choose the mini project under Assessment and projects, paste the **public repository URL** and select **Submit my work**. The assignment requests only that link.
