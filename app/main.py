"""Run with: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Path as PathParam, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi_offline import FastAPIOffline
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ai import Ollama
from .config import Settings
from .database import Base, get_db, make_engine
from .models import Note, QAHistory
from .schemas import ModelStatus, NoteIn, NoteOut, QAOut, Question

STATIC = Path(__file__).parent / "static"
DB = Annotated[Session, Depends(get_db)]
RowID = Annotated[int, PathParam(ge=1, le=2**63 - 1)]
Search = Annotated[str, Query(max_length=200)]
Limit = Annotated[int | None, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=2**31 - 1)]
log = logging.getLogger("uvicorn.error")


def find_note(db: Session, note_id: int) -> Note:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(404, "Note not found")
    return note


def create_app(settings: Settings | None = None, *, transport: httpx.BaseTransport | None = None):
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        engine = make_engine(settings)
        ollama = Ollama(settings, transport)
        try:
            Base.metadata.create_all(engine)
            application.state.sessions = sessionmaker(engine, expire_on_commit=False)
            application.state.ollama = ollama
            log.info("SQLite ready. Local model: %s", settings.model)
            yield
        finally:
            ollama.client.close()
            engine.dispose()

    api = FastAPIOffline(
        title="Local AI-Powered CRUD API",
        description="Save notes, ask Llama through Ollama and browse saved answers. [Open notebook](/)",
        version="1.0.0",
        lifespan=lifespan,
        swagger_ui_parameters={"defaultModelsExpandDepth": -1, "validatorUrl": None},
    )
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    api.mount("/static", StaticFiles(directory=STATIC), name="static")

    @api.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        log.error("Database error on %s: %s", request.method, type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database unavailable. Please retry."})

    @api.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(STATIC / "index.html")

    @api.get("/health", tags=["System"])
    def health(db: DB) -> dict[str, str]:
        """Database health is independent of model availability."""
        db.execute(select(Note.id).limit(1))
        return {"status": "ok"}

    @api.get("/ai/status", tags=["System"])
    def model_status(request: Request) -> ModelStatus:
        return request.app.state.ollama.status()

    @api.post("/notes", status_code=201, response_model=NoteOut, tags=["Notes"])
    def create_note(data: NoteIn, db: DB):
        note = Note(title=data.title, content=data.content)
        db.add(note)
        db.commit()
        return note

    @api.get("/notes", response_model=list[NoteOut], tags=["Notes"])
    def list_notes(db: DB, q: Search = "", limit: Limit = None, offset: Offset = 0):
        """Newest first. Omit limit to get all notes. Search treats % and _ literally."""
        stmt = select(Note).order_by(Note.id.desc())
        if term := q.strip():
            stmt = stmt.where(or_(Note.title.contains(term, autoescape=True),
                                  Note.content.contains(term, autoescape=True)))
        return db.scalars(stmt.offset(offset).limit(limit)).all()

    @api.get("/notes/{note_id}", response_model=NoteOut, tags=["Notes"])
    def read_note(note_id: RowID, db: DB):
        return find_note(db, note_id)

    @api.put("/notes/{note_id}", response_model=NoteOut, tags=["Notes"])
    def replace_note(note_id: RowID, data: NoteIn, db: DB):
        note = find_note(db, note_id)
        note.title, note.content = data.title, data.content
        db.commit()
        return note

    @api.delete("/notes/{note_id}", status_code=204, tags=["Notes"])
    def delete_note(note_id: RowID, db: DB):
        db.delete(find_note(db, note_id))
        db.commit()
        return Response(status_code=204)

    @api.post(
        "/ai/ask", response_model=QAOut, tags=["Local AI"],
        responses={502: {"description": "Invalid model reply"},
                   503: {"description": "Ollama unavailable, busy, or model missing"},
                   504: {"description": "Inference timed out"}},
    )
    def ask(data: Question, request: Request, db: DB):
        """Send only the new question. Save a row after receiving a valid answer."""
        ollama = request.app.state.ollama
        # No database transaction is held while we wait for inference.
        answer = ollama.ask_model(data.question)
        row = QAHistory(question=data.question, answer=answer, model=ollama.model)
        db.add(row)
        db.commit()
        return row

    @api.get("/ai/history", response_model=list[QAOut], tags=["Local AI"])
    def history(db: DB, q: Search = "", limit: Limit = None, offset: Offset = 0):
        stmt = select(QAHistory).order_by(QAHistory.id.desc())
        if term := q.strip():
            stmt = stmt.where(or_(QAHistory.question.contains(term, autoescape=True),
                                  QAHistory.answer.contains(term, autoescape=True)))
        return db.scalars(stmt.offset(offset).limit(limit)).all()

    @api.delete("/ai/history/{entry_id}", status_code=204, tags=["Local AI"])
    def delete_history_entry(entry_id: RowID, db: DB):
        entry = db.get(QAHistory, entry_id)
        if entry is None:
            raise HTTPException(404, "History entry not found")
        db.delete(entry)
        db.commit()
        return Response(status_code=204)

    return api


app = create_app()
