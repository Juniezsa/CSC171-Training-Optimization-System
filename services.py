from dataclasses import asdict

from engine.exercises import EXERCISE_MAP, REST_ID
from engine.models import InjuryRecord, UserProfile
from engine.risk import ALL_BODY_AREAS

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
GOALS = ("stamina", "strength", "flexibility", "technique", "power")


def _num(form, name, default, lo, hi, cast=int):
    try:
        value = cast(form.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(lo, min(hi, value))


def parse_profile(form) -> UserProfile:
    """Turn the planner form into a validated UserProfile."""
    sport = (form.get("sport_or_style") or "").strip()[:100] or "Dance / Athletics"
    goal = form.get("goal", "stamina")
    if goal not in GOALS:
        goal = "stamina"
    mode = "daily" if form.get("mode") == "daily" else "weekly"
    sickness = form.get("sickness", "none")
    if sickness not in ("none", "mild", "severe"):
        sickness = "none"

    raw_days = form.getlist("available_days")
    available_days = sorted({int(d) for d in raw_days if d.isdigit() and 0 <= int(d) <= 6}) or list(range(7))

    injuries = []
    rows = zip(
        form.getlist("injury_area[]"),
        form.getlist("injury_severity[]"),
        form.getlist("injury_months[]"),
        form.getlist("injury_recovered[]"),
    )
    for area, sev, mos, rec in rows:
        if area not in ALL_BODY_AREAS:
            continue
        try:
            severity = max(1, min(3, int(sev)))
            months = max(0.0, float(mos or 0))
        except ValueError:
            continue
        injuries.append(InjuryRecord(area, severity, months, rec == "yes"))

    return UserProfile(
        sport_or_style=sport,
        goal=goal,
        mode=mode,
        available_days=available_days,
        max_minutes_per_day=_num(form, "max_minutes_per_day", 50, 15, 120),
        min_rest_days=_num(form, "min_rest_days", 1, 0, 5) if mode == "weekly" else 0,
        injuries=injuries,
        sickness=sickness,
        soreness=_num(form, "soreness", 1, 1, 5),
        fatigue=_num(form, "fatigue", 1, 1, 5),
    )


def _exercise_reason(ex, profile: UserProfile, risk_profile) -> str:
    """Build a concise, athlete-friendly explanation for why this exercise was chosen."""
    if getattr(risk_profile, "force_rest_only", False):
        return "Selected for gentle breathing and recovery while you rest from illness."

    goal_score = ex.goal_contributions.get(profile.goal, 0.0)
    if goal_score >= 0.75:
        lead = f"Strong {profile.goal} builder"
    elif goal_score >= 0.4:
        lead = f"Supports your {profile.goal} goal"
    else:
        lead = f"Adds balanced {ex.category} variety"

    injured_areas = []
    for inj in profile.injuries:
        area = inj.body_area
        if area not in injured_areas:
            injured_areas.append(area)

    if injured_areas:
        stresses_injured = any(a in ex.body_areas for a in injured_areas)
        if not stresses_injured:
            labels = ", ".join(a.replace("_", " ") for a in injured_areas[:2])
            if len(injured_areas) > 2:
                labels += f" (+{len(injured_areas) - 2} more)"
            tail = f"while avoiding stress on your {labels}"
        elif ex.impact_level in ("none", "low"):
            tail = "using joint-friendly low impact to protect recovering areas"
        else:
            tail = "at a controlled load for your recovery status"
    elif profile.sickness == "mild" or profile.fatigue >= 4 or profile.soreness >= 4:
        tail = "at a recovery-safe intensity for your current fatigue/health"
    elif ex.impact_level in ("none", "low"):
        tail = "with low joint strain"
    else:
        tail = f"targeting {', '.join(a.replace('_', ' ') for a in ex.body_areas[:2])}"

    return f"{lead} {tail}."


def build_snapshot(profile: UserProfile, risk_profile, result) -> dict:
    """JSON-serializable dict holding everything results.html needs (used live and for saved plans)."""
    schedule = []
    area_minutes = {}
    total_plan_minutes = 0
    training_days = 0
    rest_days = 0

    for d_idx, day in enumerate(result.best_chromosome):
        label = "Today's Session" if profile.mode == "daily" else DAY_NAMES[d_idx]
        exercises = []
        total_minutes = 0
        for g in day:
            if g.exercise_id == REST_ID:
                continue
            ex = EXERCISE_MAP[g.exercise_id]
            total_minutes += g.duration
            for area in ex.body_areas:
                area_minutes[area] = area_minutes.get(area, 0) + g.duration
            exercises.append(
                {
                    "name": ex.name,
                    "category": ex.category,
                    "impact": ex.impact_level,
                    "intensity": g.intensity,
                    "duration": g.duration,
                    "body_areas": list(ex.body_areas),
                    "reason": _exercise_reason(ex, profile, risk_profile),
                }
            )
        is_rest = not exercises
        if is_rest:
            rest_days += 1
        else:
            training_days += 1
            total_plan_minutes += total_minutes
        schedule.append(
            {
                "label": label,
                "is_rest": is_rest,
                "total_minutes": total_minutes,
                "exercises": exercises,
            }
        )

    max_area_min = max(area_minutes.values(), default=1)
    focus_areas = [
        {
            "area": area,
            "minutes": mins,
            "pct": round((mins / max_area_min) * 100),
        }
        for area, mins in sorted(area_minutes.items(), key=lambda x: -x[1])
    ]

    return {
        "profile": asdict(profile),
        "risk_profile": {
            "warnings": list(risk_profile.warnings),
            "max_allowed_intensity": risk_profile.max_allowed_intensity,
        },
        "result": {
            "best_fitness": result.best_fitness,
            "baseline_fitness": result.baseline_fitness,
            "performance_score": result.performance_score,
            "injury_risk_score": result.injury_risk_score,
            "risk_level": result.risk_level,
            "generations_run": result.generations_run,
            "fitness_history": list(result.fitness_history),
            "body_area_loads": dict(result.body_area_loads),
        },
        "schedule": schedule,
        "focus_areas": focus_areas,
        "summary": {
            "total_minutes": total_plan_minutes,
            "training_days": training_days,
            "rest_days": rest_days,
        },
        "elevated_multipliers": {k: v for k, v in risk_profile.body_multipliers.items() if v > 1.0},
        "filtered_names": [EXERCISE_MAP[e].name for e in risk_profile.forbidden_exercise_ids if e in EXERCISE_MAP],
    }