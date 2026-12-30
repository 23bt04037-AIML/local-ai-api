"""Use real SQLite files and an in-process Ollama HTTP double. No model download needed."""
import json
import tempfile
import unittest
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class APITests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = Settings(database=Path(folder.name) / "data" / "app.db")
        self.sent = []
        self.reply = httpx.Response(200, json={"response": "An interface.", "done": True})
        self.client = self.make_client()
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def make_client(self):
        def handle(request):
            self.sent.append(request)
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

        return TestClient(create_app(self.config, transport=httpx.MockTransport(handle)))

    def note(self, title="Networking", content="Learn HTTP"):
        response = self.client.post("/notes", json={"title": title, "content": content})
        self.assertEqual(response.status_code, 201)
        return response.json()

    def ask(self):
        return self.client.post("/ai/ask", json={"question": "  What is an API?  "})

    def test_crud_and_404(self):
        note = self.note()
        url = f"/notes/{note['id']}"
        self.assertEqual(self.client.get(url).json(), note)
        self.assertEqual(self.client.get("/notes").json(), [note])
        change = {"title": "Updated", "content": "Read the docs"}
        updated = self.client.put(url, json=change)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["created_at"], note["created_at"])
        self.assertEqual(self.client.get(url).json()["content"], change["content"])
        deleted = self.client.delete(url)
        self.assertEqual((deleted.status_code, deleted.content), (204, b""))
        for response in (self.client.get(url), self.client.put(url, json=change), self.client.delete(url)):
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json()["detail"], "Note not found")
        self.assertEqual(self.client.get("/notes").json(), [])

    def test_invalid_notes(self):
        for payload in ({}, {"title": " ", "content": "OK"}, {"title": "x", "content": ""},
                        {"title": "x" * 201, "content": "ok"},
                        {"title": "x", "content": "ok", "unknown": 1}):
            self.assertEqual(self.client.post("/notes", json=payload).status_code, 422)
        self.assertEqual(self.client.get("/notes/99999999999999999999").status_code, 422)

    def test_search_literal_and_pagination(self):
        one = self.note("100%_ready", "Use 'quotes' and Unicode – नमस्ते")
        two = self.note("Second")
        self.assertEqual(self.client.get("/notes", params={"q": "%_"}).json(), [one])
        self.assertEqual(self.client.get("/notes", params={"q": "नमस्ते"}).json(), [one])
        self.assertEqual(self.client.get("/notes?limit=1&offset=1").json(), [one])
        self.assertEqual(self.client.get("/notes").json(), [two, one])
        self.assertEqual(self.client.get("/notes?limit=0").status_code, 422)

    def test_ollama_request_and_saved_result(self):
        self.note(content="Private note")
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        req = self.sent[0]
        self.assertEqual(str(req.url), "http://127.0.0.1:11434/api/generate")
        self.assertEqual(req.method, "POST")
        self.assertEqual(json.loads(req.content),
                         {"model": "llama3.2:1b", "prompt": "What is an API?", "stream": False})
        row = response.json()
        self.assertEqual(row["answer"], "An interface.")
        self.assertTrue(row["created_at"].endswith("Z"))
        self.assertEqual(self.client.get("/ai/history?q=interface").json(), [row])
        self.assertEqual(self.client.get("/ai/history?q=absent").json(), [])
        url = f"/ai/history/{row['id']}"
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get("/ai/history").json(), [])

    def test_persistent_on_new_app(self):
        note, row = self.note(), self.ask().json()
        # A new app has a separate engine and session pool, using the same file.
        with self.make_client() as other:
            self.assertEqual(other.get("/ai/history").json(), [row])
            self.assertEqual(other.get("/notes").json(), [note])

    def test_question_validation_precedes_generation(self):
        for bad in (" \t", "", "x" * 4001, None, 42):
            self.assertEqual(self.client.post("/ai/ask", json={"question": bad}).status_code, 422)
        self.assertEqual(self.sent, [])

    def test_service_down_still_allows_notes(self):
        self.reply = httpx.ConnectError("refused")
        response = self.ask()
        self.assertEqual(response.status_code, 503)
        self.assertIn("start ollama", response.json()["detail"])
        self.assertEqual(self.client.get("/ai/status").json()["status"], "offline")
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.note()
        self.assertEqual(self.client.get("/ai/history").json(), [])

    def test_bad_replies_never_saved(self):
        for reply, status in [
            (httpx.ReadTimeout("slow"), 504),
            (httpx.Response(404), 503), (httpx.Response(503), 503),
            (httpx.Response(500), 502), (httpx.Response(200, text="broken"), 502),
            (httpx.Response(200, json={"response": " "}), 502),
            (httpx.Response(200, json={"response": "partial", "done": False}), 502),
            (httpx.Response(200, json={"error": "failed"}), 502),
        ]:
            self.reply = reply
            self.assertEqual(self.ask().status_code, status)
        self.assertEqual(self.client.get("/ai/history").json(), [])

    def test_local_model_status(self):
        self.reply = httpx.Response(200, json={"models": []})
        self.assertEqual(self.client.get("/ai/status").json()["status"], "missing")
        self.reply = httpx.Response(200, json={"models": [{"name": "llama3.2:1b"}]})
        self.assertEqual(self.client.get("/ai/status").json()["status"], "ready")
        self.assertEqual(self.sent[-1].url.path, "/api/tags")
        with self.assertRaises(ValueError):
            Settings(model="something:cloud")

    def test_busy_model(self):
        with self.client.app.state.ollama.slot:
            self.assertEqual(self.ask().status_code, 503)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.ask().status_code, 200)

    def test_docs_use_local_assets(self):
        docs = self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)
        self.assertIn("/static-offline-docs/swagger-ui-bundle.js", docs.text)
        self.assertEqual(self.client.get("/static-offline-docs/swagger-ui.css").status_code, 200)
        self.assertIn("/ai/ask", self.client.get("/openapi.json").json()["paths"])

    def test_rejects_foreign_host(self):
        self.assertEqual(self.client.get("/notes", headers={"Host": "outside.example"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
