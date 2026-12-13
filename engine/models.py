from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Exercise:
    id: str
    name: str
    category: str  # "dance", "athletic", "recovery"
    impact_level: str  # "none", "low", "medium", "high"
    body_areas: List[str]  # e.g., ["ankle", "knee", "core"]
    goal_contributions: Dict[str, float]  # keys: strength, flexibility, stamina, technique, power
    base_risk: float  # 0.0 to 1.0
    min_duration: int  # minutes
    max_duration: int  # minutes
    max_intensity: int = 5  # 1 to 5


@dataclass
class InjuryRecord:
    body_area: str  # ankle, knee, hip, lower_back, shoulder, wrist, hamstring, calf
    severity: int  # 1 (mild), 2 (moderate), 3 (severe)
    months_ago: float  # 0.0 = current/today
    recovered: bool = False


@dataclass
class UserProfile:
    sport_or_style: str  # e.g., "Contemporary Dance", "Track & Field"
    goal: str  # "strength", "flexibility", "stamina", "technique", "power"
    mode: str = "weekly"  # "weekly" or "daily"
    available_days: List[int] = field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])  # 0=Mon..6=Sun
    max_minutes_per_day: int = 60
    slots_per_day: int = 3
    min_rest_days: int = 1
    injuries: List[InjuryRecord] = field(default_factory=list)
    sickness: str = "none"  # "none", "mild" (above neck), "severe" (fever/systemic)
    soreness: int = 1  # 1 (none) to 5 (very sore)
    fatigue: int = 1  # 1 (fresh) to 5 (exhausted)


@dataclass
class Gene:
    exercise_id: str  # "REST" or an Exercise.id
    intensity: int  # 0 for REST, otherwise 1..5
    duration: int  # 0 for REST, otherwise minutes


@dataclass
class RiskProfile:
    body_multipliers: Dict[str, float]
    global_multiplier: float
    max_allowed_intensity: int
    forbidden_exercise_ids: List[str]
    force_rest_only: bool
    warnings: List[str]


@dataclass
class GAResult:
    best_chromosome: List[List[Gene]]
    best_fitness: float
    performance_score: float
    injury_risk_score: float  # 0.0 to 1.0 scale
    risk_level: str  # "Low", "Moderate", "High"
    body_area_loads: Dict[str, float]
    penalty_score: float
    fitness_history: List[float]
    generations_run: int
    baseline_fitness: Optional[float] = None