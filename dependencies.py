"""Зависимости FastAPI для работы с базой данных."""

from database import SessionLocal


def get_db():
    """Предоставить сессию базы данных и закрыть её после обработки запроса."""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()