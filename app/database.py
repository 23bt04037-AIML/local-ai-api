"""One engine per app and one SQLAlchemy session per request."""
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import URL, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import Settings


class Base(DeclarativeBase):
    pass


def make_engine(settings: Settings):
    path = settings.database
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        connect_args={"check_same_thread": False, "timeout": 10},
        hide_parameters=True,
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        # Readers can still see committed rows while a writer is active.
        connection.execute("PRAGMA journal_mode=WAL")

    return engine


def get_db(request: Request) -> Iterator[Session]:
    factory: sessionmaker = request.app.state.sessions
    with factory() as session:
        yield session  # closing also rolls back an uncommitted transaction
