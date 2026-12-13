"""SQLAlchemy-модели данных Gym Coach."""

from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey
from sqlalchemy.orm import relationship

from database import Base


class Exercise(Base):
    """Упражнение и его целевые параметры."""

    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False, index=True)
    day = Column(String, nullable=True)
    target_reps = Column(String, nullable=True)

    entries = relationship("WorkoutEntry", back_populates="exercise")


class WorkoutEntry(Base):
    """Одна сохранённая тренировочная запись."""

    __tablename__ = "workout_entries"

    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=False)
    weight = Column(Float, nullable=False)
    reps = Column(Integer, nullable=False)
    sets_count = Column(Integer, nullable=False, default=1)
    date = Column(Date, nullable=False)
    feeling = Column(String, nullable=True)

    exercise = relationship("Exercise", back_populates="entries")


class UserProfile(Base):
    """Профиль пользователя для персонализации рекомендаций."""

    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    goal = Column(String, nullable=False, default="hypertrophy")
    sex = Column(String, nullable=False, default="male")
    height_cm = Column(Integer, nullable=True)
    weight_kg = Column(Float, nullable=True)
    age = Column(Integer, nullable=True)
