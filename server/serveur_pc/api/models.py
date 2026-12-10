from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from .database import Base

class Workout(Base):
    __tablename__ = "workouts"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    name = Column(String, index=True)
    readiness_score = Column(Float, nullable=True)
    volume_load = Column(Float, default=0.0)
    effort_score = Column(Float, nullable=True)

    exercises = relationship("Exercise", back_populates="workout", cascade="all, delete-orphan")

class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True, index=True)
    workout_id = Column(Integer, ForeignKey("workouts.id"))
    name = Column(String, index=True)
    muscle_group = Column(String, nullable=True)

    workout = relationship("Workout", back_populates="exercises")
    sets = relationship("Set", back_populates="exercise", cascade="all, delete-orphan")

class Set(Base):
    __tablename__ = "sets"

    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    set_number = Column(Integer)
    weight = Column(Float)
    reps = Column(Integer)

    # Métriques biomécaniques issues du pipeline ZPUT
    avg_velocity_concentric = Column(Float, nullable=True)
    peak_velocity = Column(Float, nullable=True)
    avg_amplitude = Column(Float, nullable=True)
    stability_variance_pc3 = Column(Float, nullable=True)
    tempo_eccentric = Column(Float, nullable=True)

    # Nom du fichier JSON des séries temporelles pour les graphiques
    json_data_path = Column(String, nullable=True)

    exercise = relationship("Exercise", back_populates="sets")
