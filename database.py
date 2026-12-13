from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from engine import exercises as catalog
from engine.models import Exercise

db = SQLAlchemy()

PROTECTED_EXERCISE_IDS = {"breathing_recovery"}  # required by the safety rules


def _now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=_now, nullable=False)

    plans = db.relationship("SavedPlan", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)


class ExerciseRow(db.Model):
    """Exercise catalog stored in the database (edit rows to change what the GA can pick)."""

    __tablename__ = "exercises"

    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(20), nullable=False)  # dance / athletic / recovery
    impact_level = db.Column(db.String(10), nullable=False)  # none / low / medium / high
    body_areas = db.Column(db.JSON, nullable=False)  # ["ankle", "knee"]
    goal_contributions = db.Column(db.JSON, nullable=False)  # {"stamina": 0.8}
    base_risk = db.Column(db.Float, nullable=False)
    min_duration = db.Column(db.Integer, nullable=False)
    max_duration = db.Column(db.Integer, nullable=False)
    max_intensity = db.Column(db.Integer, default=5, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    def to_engine(self) -> Exercise:
        return Exercise(
            id=self.id,
            name=self.name,
            category=self.category,
            impact_level=self.impact_level,
            body_areas=list(self.body_areas),
            goal_contributions=dict(self.goal_contributions),
            base_risk=self.base_risk,
            min_duration=self.min_duration,
            max_duration=self.max_duration,
            max_intensity=self.max_intensity,
        )


class SavedPlan(db.Model):
    __tablename__ = "saved_plans"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    sport_or_style = db.Column(db.String(100), nullable=False)
    goal = db.Column(db.String(20), nullable=False)
    mode = db.Column(db.String(10), nullable=False)
    sickness = db.Column(db.String(10), nullable=False, default="none")
    soreness = db.Column(db.Integer, nullable=False, default=1)
    fatigue = db.Column(db.Integer, nullable=False, default=1)
    risk_level = db.Column(db.String(10), nullable=False)
    injury_risk_score = db.Column(db.Float, nullable=False)
    fitness = db.Column(db.Float, nullable=False)
    snapshot = db.Column(db.JSON, nullable=False)  # everything needed to re-render results.html
    created_at = db.Column(db.DateTime, default=_now, nullable=False, index=True)

    user = db.relationship("User", back_populates="plans")
    injuries = db.relationship("PlanInjury", back_populates="plan", cascade="all, delete-orphan")


class PlanInjury(db.Model):
    __tablename__ = "plan_injuries"

    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("saved_plans.id"), nullable=False, index=True)
    body_area = db.Column(db.String(30), nullable=False)
    severity = db.Column(db.Integer, nullable=False)
    months_ago = db.Column(db.Float, nullable=False)
    recovered = db.Column(db.Boolean, nullable=False, default=False)

    plan = db.relationship("SavedPlan", back_populates="injuries")


# ---------- Catalog helpers ----------

DEFAULT_EXERCISES = catalog.DEFAULT_EXERCISES


def seed_exercises() -> int:
    """Insert any default exercises that are not yet in the database. Returns rows added."""
    existing = {row.id for row in ExerciseRow.query.with_entities(ExerciseRow.id).all()}
    added = 0
    for ex in DEFAULT_EXERCISES:
        if ex.id in existing:
            continue
        db.session.add(
            ExerciseRow(
                id=ex.id,
                name=ex.name,
                category=ex.category,
                impact_level=ex.impact_level,
                body_areas=list(ex.body_areas),
                goal_contributions=dict(ex.goal_contributions),
                base_risk=ex.base_risk,
                min_duration=ex.min_duration,
                max_duration=ex.max_duration,
                max_intensity=ex.max_intensity,
                is_active=True,
            )
        )
        added += 1
    if added:
        db.session.commit()
    return added


def refresh_catalog() -> None:
    """Load active exercises from the DB into the engine (call before running the GA)."""
    rows = ExerciseRow.query.filter_by(is_active=True).all()
    items = [row.to_engine() for row in rows]
    ids = {ex.id for ex in items}
    for ex in DEFAULT_EXERCISES:  # safety-critical exercises must always exist
        if ex.id in PROTECTED_EXERCISE_IDS and ex.id not in ids:
            items.append(ex)
    catalog.load_catalog(items or list(DEFAULT_EXERCISES))