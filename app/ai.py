"""A local-only client for Ollama's non-streaming generation API."""
from threading import Lock

import httpx
from fastapi import HTTPException

from .config import Settings
from .schemas import ModelStatus

BASE_URL = "http://127.0.0.1:11434"
OFFLINE = "Cannot reach local Ollama. Start it with: sudo systemctl start ollama"
BAD_RESPONSE = "Ollama returned an invalid or empty response. Try a shorter question."


class Ollama:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.model = settings.model
        self.client = httpx.Client(
            base_url=BASE_URL,
            timeout=httpx.Timeout(settings.timeout, connect=3),
            trust_env=False,  # never route local prompts through an environment proxy
            follow_redirects=False,
            transport=transport,
        )
        self.slot = Lock()  # one generation at a time on a small laptop

    @property
    def missing(self) -> str:
        return f"Model not installed. Run: ollama pull {self.model}"

    def status(self) -> ModelStatus:
        """Check that the configured tag is installed without loading it into RAM."""
        try:
            reply = self.client.get("/api/tags", timeout=3)
            reply.raise_for_status()
            items = reply.json()["models"]
            if not isinstance(items, list):
                raise ValueError
            names = {item["name"] for item in items}
        except httpx.RequestError:
            return ModelStatus(status="offline", model=self.model, detail=OFFLINE)
        except (httpx.HTTPStatusError, KeyError, TypeError, ValueError):
            return ModelStatus(status="error", model=self.model, detail="Cannot read Ollama models.")
        tag = self.model if ":" in self.model else self.model + ":latest"
        if tag not in names and self.model not in names:
            return ModelStatus(status="missing", model=self.model, detail=self.missing)
        return ModelStatus(status="ready", model=self.model, detail="Local model installed.")

    def ask_model(self, question: str) -> str:
        if not self.slot.acquire(blocking=False):
            raise HTTPException(503, "Ollama is answering another question. Please retry shortly.")
        try:
            reply = self.client.post(
                "/api/generate",
                json={"model": self.model, "prompt": question, "stream": False},
            )
        except httpx.TimeoutException as exc:
            raise HTTPException(504, "Ollama timed out. Try a shorter question.") from exc
        except httpx.RequestError as exc:
            raise HTTPException(503, OFFLINE) from exc
        finally:
            self.slot.release()

        if reply.status_code == 404:
            raise HTTPException(503, self.missing)
        if reply.status_code in (429, 503):
            raise HTTPException(503, "Ollama is busy. Try again in a moment.")
        if not reply.is_success:
            raise HTTPException(502, "Ollama could not generate an answer. Check its logs.")
        try:
            data = reply.json()
        except ValueError as exc:
            raise HTTPException(502, BAD_RESPONSE) from exc
        if not isinstance(data, dict) or data.get("error") or data.get("done") is False:
            raise HTTPException(502, BAD_RESPONSE)
        answer = data.get("response")
        if not isinstance(answer, str) or not answer.strip():
            raise HTTPException(502, BAD_RESPONSE)
        return answer.strip()
