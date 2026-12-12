from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class ExerciseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class ExerciseRead(BaseModel):
    id: int
    name: str

    class Config:
        from_attributes = True


class WorkoutSetCreate(BaseModel):
    exercise_id: int
    weight: float = Field(..., gt=0)
    reps: int = Field(..., gt=0, le=100)
    date: date
    feeling: Optional[str] = None


class WorkoutSetRead(BaseModel):
    id: int
    exercise_id: int
    weight: float
    reps: int
    date: date
    feeling: Optional[str]

    class Config:
        from_attributes = True