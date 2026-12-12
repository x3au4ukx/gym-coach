from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class ExerciseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    day: Optional[str] = None
    target_reps: Optional[str] = None


class ExerciseRead(BaseModel):
    id: int
    name: str
    day: Optional[str] = None
    target_reps: Optional[str] = None

    class Config:
        from_attributes = True


class WorkoutEntryCreate(BaseModel):
    exercise_id: int
    weight: float = Field(..., gt=0)
    reps: int = Field(..., gt=0, le=100)
    sets_count: int = Field(..., gt=0, le=20)
    date: date
    feeling: Optional[str] = None


class WorkoutEntryRead(BaseModel):
    id: int
    exercise_id: int
    weight: float
    reps: int
    sets_count: int
    date: date
    feeling: Optional[str]

    class Config:
        from_attributes = True


class UserProfileBase(BaseModel):
    goal: str = Field(..., pattern="^(strength|hypertrophy|endurance|fat_loss)$")
    sex: str = Field(..., pattern="^(male|female)$")
    height_cm: Optional[int] = Field(None, gt=50, lt=250)
    weight_kg: Optional[float] = Field(None, gt=20, lt=300)
    age: Optional[int] = Field(None, gt=10, lt=100)


class UserProfileRead(UserProfileBase):
    id: int

    class Config:
        from_attributes = True
