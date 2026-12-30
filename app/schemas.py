"""Validate input before it reaches SQLite or Ollama."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class NoteIn(Input):
    title: str = Field(min_length=1, max_length=200, examples=["HTTP methods"])
    content: str = Field(min_length=1, max_length=20000, examples=["POST creates a new note."])


class NoteOut(NoteIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class Question(Input):
    question: str = Field(
        min_length=1, max_length=4000, examples=["Explain an API in one simple sentence."]
    )


class QAOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    question: str
    answer: str
    model: str
    created_at: datetime


class ModelStatus(BaseModel):
    model: str
    status: Literal["ready", "offline", "missing", "error"]
    detail: str
