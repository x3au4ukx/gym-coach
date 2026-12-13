"""REST API для учёта тренировок и генерации рекомендаций Gym Coach."""

from typing import List

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from llm_service import generate_weekly_plan, polish_reason, recommend_next_set
import models
import schemas
from database import engine, Base
from dependencies import get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Gym Coach")


@app.get("/")
def read_root():
    """Проверить, что API запущен."""

    return {"status": "ok", "message": "Gym Coach API is running"}


@app.post("/exercises", response_model=schemas.ExerciseRead)
def create_exercise(
    exercise: schemas.ExerciseCreate, db: Session = Depends(get_db)
):
    """Создать упражнение, если его название ещё не используется."""

    existing = (
        db.query(models.Exercise)
        .filter(models.Exercise.name == exercise.name)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Exercise already exists")

    db_exercise = models.Exercise(
        name=exercise.name,
        day=exercise.day,
        target_reps=exercise.target_reps,
    )
    db.add(db_exercise)
    db.commit()
    db.refresh(db_exercise)
    return db_exercise


@app.get("/exercises", response_model=List[schemas.ExerciseRead])
def list_exercises(db: Session = Depends(get_db)):
    """Вернуть все сохранённые упражнения."""

    return db.query(models.Exercise).all()


@app.post("/entries", response_model=schemas.WorkoutEntryRead)
def create_entry(entry: schemas.WorkoutEntryCreate, db: Session = Depends(get_db)):
    """Сохранить тренировочную запись для существующего упражнения."""

    exercise = (
        db.query(models.Exercise)
        .filter(models.Exercise.id == entry.exercise_id)
        .first()
    )
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    db_entry = models.WorkoutEntry(**entry.model_dump())
    db.add(db_entry)
    db.commit()
    db.refresh(db_entry)
    return db_entry


@app.get("/entries/{exercise_id}", response_model=List[schemas.WorkoutEntryRead])
def get_entries_for_exercise(exercise_id: int, db: Session = Depends(get_db)):
    """Вернуть историю упражнения, начиная с самой свежей записи."""

    return (
        db.query(models.WorkoutEntry)
        .filter(models.WorkoutEntry.exercise_id == exercise_id)
        .order_by(models.WorkoutEntry.date.desc())
        .all()
    )


@app.get("/suggest/{exercise_id}")
def suggest(exercise_id: int, db: Session = Depends(get_db)):
    """Рассчитать и объяснить рекомендацию для следующего подхода."""

    exercise = (
        db.query(models.Exercise)
        .filter(models.Exercise.id == exercise_id)
        .first()
    )
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    entries = (
        db.query(models.WorkoutEntry)
        .filter(models.WorkoutEntry.exercise_id == exercise_id)
        .order_by(models.WorkoutEntry.date.desc())
        .limit(10)
        .all()
    )
    if not entries:
        raise HTTPException(status_code=400, detail="No history for this exercise")

    history = [
        {
            "date": e.date.isoformat(),
            "weight": e.weight,
            "reps": e.reps,
            "sets_count": e.sets_count,
            "feeling": e.feeling,
        }
        for e in entries
    ]

    profile = db.query(models.UserProfile).first()
    goal = profile.goal if profile else None
    profile_dict = (
        {"goal": profile.goal, "sex": profile.sex, "height_cm": profile.height_cm,
         "weight_kg": profile.weight_kg, "age": profile.age}
        if profile else None
    )

    # 1. Детерминированное решение
    base = recommend_next_set(history, exercise.target_reps, goal)

    # 2. LLM только для текста
    base["reason"] = polish_reason(base, exercise.name, profile_dict)

    return {"exercise": exercise.name, "suggestion": base}


@app.get("/profile", response_model=schemas.UserProfileRead)
def get_profile(db: Session = Depends(get_db)):
    """Вернуть текущий профиль пользователя."""

    profile = db.query(models.UserProfile).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not set")
    return profile


@app.put("/profile", response_model=schemas.UserProfileRead)
def upsert_profile(
    payload: schemas.UserProfileBase, db: Session = Depends(get_db)
):
    """Создать профиль или обновить существующий."""

    profile = db.query(models.UserProfile).first()
    if not profile:
        profile = models.UserProfile(**payload.model_dump())
        db.add(profile)
    else:
        for key, value in payload.model_dump().items():
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


@app.get("/program")
def get_program(db: Session = Depends(get_db)):
    """Сгенерировать недельную программу на основе профиля."""

    profile = db.query(models.UserProfile).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Сначала заполните профиль")
    profile_dict = {"goal": profile.goal, "sex": profile.sex, "height_cm": profile.height_cm, "weight_kg": profile.weight_kg, "age": profile.age}
    try:
        plan = generate_weekly_plan(profile_dict)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {e}")
    if plan is None:
        raise HTTPException(status_code=502, detail="LLM returned invalid JSON")
    return plan


@app.get("/exercises/by-day/{day}", response_model=List[schemas.ExerciseRead])
def list_exercises_by_day(day: str, db: Session = Depends(get_db)):
    """Вернуть упражнения, назначенные указанному тренировочному дню."""

    return db.query(models.Exercise).filter(models.Exercise.day == day).all()
