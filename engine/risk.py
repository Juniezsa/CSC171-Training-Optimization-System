import math
from typing import Dict, List
from engine.exercises import EXERCISES
from engine.models import RiskProfile, UserProfile

ALL_BODY_AREAS = [
    "ankle",
    "knee",
    "hip",
    "lower_back",
    "shoulder",
    "wrist",
    "hamstring",
    "calf",
    "core",
]


def assess_risk(profile: UserProfile) -> RiskProfile:
    """
    Convert user injury history, sickness, soreness, and fatigue into:
    - per-body-area risk multipliers (with exponential time decay)
    - global load multiplier
    - hard-forbidden exercises and max intensity caps
    """
    body_multipliers: Dict[str, float] = {area: 1.0 for area in ALL_BODY_AREAS}
    forbidden_ids: List[str] = []
    warnings: List[str] = []

    # 1. Per-body-area multipliers from injury history
    active_severe_areas = set()
    active_moderate_areas = set()

    for inj in profile.injuries:
        area = inj.body_area.lower()
        if area not in body_multipliers:
            body_multipliers[area] = 1.0

        # Base penalty by severity (1=mild, 2=moderate, 3=severe)
        severity_boost = {1: 0.45, 2: 1.0, 3: 1.8}.get(inj.severity, 0.8)

        if not inj.recovered:
            # Active / unrecovered injury keeps full multiplier boost
            boost = severity_boost * 1.4
            if inj.severity >= 3:
                active_severe_areas.add(area)
            elif inj.severity == 2:
                active_moderate_areas.add(area)
            warnings.append(
                f"Active {area} injury (severity {inj.severity}/3): high-stress drills filtered."
            )
        else:
            # Past recovered injury decays over time (~6-month half-life)
            decay = math.exp(-0.12 * max(inj.months_ago, 0.0))
            boost = severity_boost * decay

        # Combine multiplicatively or take the worst risk for that area
        body_multipliers[area] = round(max(body_multipliers[area], 1.0 + boost), 2)

    # 2. Global multiplier from soreness (1-5) and fatigue (1-5)
    soreness_factor = 1.0 + 0.12 * max(profile.soreness - 1, 0)
    fatigue_factor = 1.0 + 0.14 * max(profile.fatigue - 1, 0)
    global_multiplier = round(soreness_factor * fatigue_factor, 2)

    # 3. Sickness rules ("Neck Check" sports medicine heuristic)
    max_allowed_intensity = 5
    force_rest_only = False

    if profile.sickness == "severe":
        # Fever, body aches, chest congestion -> rest / gentle breathing only
        force_rest_only = True
        max_allowed_intensity = 1
        global_multiplier = round(global_multiplier * 2.0, 2)
        warnings.append(
            "Systemic/severe illness reported: intense training blocked; rest & light breathing only."
        )
    elif profile.sickness == "mild":
        # Mild above-the-neck symptoms -> cap intensity to 3
        max_allowed_intensity = 3
        global_multiplier = round(global_multiplier * 1.35, 2)
        warnings.append("Mild illness reported: intensity capped at 3/5.")

    if profile.fatigue >= 5 or profile.soreness >= 5:
        max_allowed_intensity = min(max_allowed_intensity, 3)
        warnings.append("High fatigue/soreness reported: intensity capped at 3/5.")

    # 4. Hard-filter forbidden exercises
    for ex in EXERCISES:
        if force_rest_only and ex.id != "breathing_recovery":
            forbidden_ids.append(ex.id)
            continue

        stresses_severe = any(area in active_severe_areas for area in ex.body_areas)
        stresses_moderate = any(area in active_moderate_areas for area in ex.body_areas)

        # Active severe injury -> block any exercise stressing that area (except zero-impact recovery)
        if stresses_severe and ex.category != "recovery":
            forbidden_ids.append(ex.id)
        # Active moderate injury -> block medium/high impact exercises stressing that area
        elif stresses_moderate and ex.impact_level in ("medium", "high"):
            forbidden_ids.append(ex.id)

    return RiskProfile(
        body_multipliers=body_multipliers,
        global_multiplier=global_multiplier,
        max_allowed_intensity=max_allowed_intensity,
        forbidden_exercise_ids=sorted(set(forbidden_ids)),
        force_rest_only=force_rest_only,
        warnings=warnings,
    )