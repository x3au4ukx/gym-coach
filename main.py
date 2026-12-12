from typing import List

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from llm_service import suggest_next_set
import models
import schemas
from database import engine, Base
from dependencies import get_db

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Gym Coach")


@app.get("/")
def read_root():
    return {"status": "ok", "message": "Gym Coach API is running"}


@app.post("/exercises", response_model=schemas.ExerciseRead)
def create_exercise(
    exercise: schemas.ExerciseCreate, db: Session = Depends(get_db)
):
    existing = (
        db.query(models.Exercise)
        .filter(models.Exercise.name == exercise.name)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Exercise already exists")

    db_exercise = models.Exercise(name=exercise.name)
    db.add(db_exercise)
    db.commit()
    db.refresh(db_exercise)
    return db_exercise


@app.get("/exercises", response_model=List[schemas.ExerciseRead])
def list_exercises(db: Session = Depends(get_db)):
    return db.query(models.Exercise).all()


@app.post("/sets", response_model=schemas.WorkoutSetRead)
def create_set(workout_set: schemas.WorkoutSetCreate, db: Session = Depends(get_db)):
    exercise = (
        db.query(models.Exercise)
        .filter(models.Exercise.id == workout_set.exercise_id)
        .first()
    )
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    db_set = models.WorkoutSet(**workout_set.model_dump())
    db.add(db_set)
    db.commit()
    db.refresh(db_set)
    return db_set


@app.get("/sets/{exercise_id}", response_model=List[schemas.WorkoutSetRead])
def get_sets_for_exercise(exercise_id: int, db: Session = Depends(get_db)):
    return (
        db.query(models.WorkoutSet)
        .filter(models.WorkoutSet.exercise_id == exercise_id)
        .order_by(models.WorkoutSet.date.desc())
        .all()
    )


@app.get("/suggest/{exercise_id}")
def suggest(exercise_id: int, db: Session = Depends(get_db)):
    exercise = (
        db.query(models.Exercise)
        .filter(models.Exercise.id == exercise_id)
        .first()
    )
    if not exercise:
        raise HTTPException(status_code=404, detail="Exercise not found")

    sets = (
        db.query(models.WorkoutSet)
        .filter(models.WorkoutSet.exercise_id == exercise_id)
        .order_by(models.WorkoutSet.date.desc())
        .limit(10)
        .all()
    )

    if not sets:
        raise HTTPException(status_code=400, detail="No history for this exercise")

    history = [
        {
            "date": s.date.isoformat(),
            "weight": s.weight,
            "reps": s.reps,
            "feeling": s.feeling,
        }
        for s in sets
    ]

    suggestion = suggest_next_set(exercise.name, history)
    if suggestion is None:
        raise HTTPException(status_code=502, detail="LLM returned invalid JSON")

    return {"exercise": exercise.name, "suggestion": suggestion}