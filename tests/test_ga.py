from engine.exercises import EXERCISE_MAP, REST_ID
from engine.ga import optimize_training
from engine.models import InjuryRecord, UserProfile

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def print_report(title: str, profile: UserProfile):
    print("=" * 72)
    print(f"SCENARIO: {title}")
    print("=" * 72)

    risk_profile, result = optimize_training(profile)

    elevated = {k: v for k, v in risk_profile.body_multipliers.items() if v > 1.0}
    print(f"Elevated body multipliers : {elevated or 'None'}")
    print(f"Global multiplier         : {risk_profile.global_multiplier}x (max intensity {risk_profile.max_allowed_intensity}/5)")
    print(f"Filtered exercises        : {len(risk_profile.forbidden_exercise_ids)}")
    for w in risk_profile.warnings:
        print(f"  [!] {w}")

    print("\nOptimized Routine:")
    for d_idx, day in enumerate(result.best_chromosome):
        label = "Today" if profile.mode == "daily" else DAY_NAMES[d_idx]
        if all(g.exercise_id == REST_ID for g in day):
            print(f"  {label}: REST DAY")
        else:
            parts = []
            for g in day:
                if g.exercise_id == REST_ID:
                    continue
                name = EXERCISE_MAP[g.exercise_id].name
                parts.append(f"{name} (Int {g.intensity}/5, {g.duration}m)")
            print(f"  {label}: " + " + ".join(parts))

    print("\nEvaluation:")
    print(f"  GA Fitness          : {result.best_fitness} (stopped at gen {result.generations_run})")
    print(f"  Random Baseline     : {result.baseline_fitness}")
    print(f"  Performance Score   : {result.performance_score}")
    print(f"  Injury Risk Score   : {result.injury_risk_score} ({result.risk_level})")
    print(f"  Constraint Penalty  : {result.penalty_score}")
    print(f"  Top Stressed Areas  : {dict(list(result.body_area_loads.items())[:4])}")
    print()


if __name__ == "__main__":
    # Scenario 1: Contemporary Dancer with active moderate ankle injury (Weekly)
    dancer = UserProfile(
        sport_or_style="Contemporary Dance",
        goal="stamina",
        mode="weekly",
        available_days=[0, 1, 2, 3, 4, 5],  # Sunday unavailable
        max_minutes_per_day=50,
        min_rest_days=2,
        injuries=[
            InjuryRecord(body_area="ankle", severity=2, months_ago=0.5, recovered=False),
            InjuryRecord(body_area="lower_back", severity=1, months_ago=4.0, recovered=True),
        ],
        sickness="none",
        soreness=2,
        fatigue=2,
    )
    print_report("Weekly — Contemporary Dancer (Active Ankle Sprain)", dancer)

    # Scenario 2: Athlete wanting a single-day strength workout with mild cold (Daily)
    daily_athlete = UserProfile(
        sport_or_style="Track & Field",
        goal="strength",
        mode="daily",
        max_minutes_per_day=45,
        injuries=[InjuryRecord(body_area="knee", severity=3, months_ago=0.2, recovered=False)],
        sickness="mild",
        soreness=3,
        fatigue=2,
    )
    print_report("Daily — Athlete (Severe Active Knee Injury + Mild Cold)", daily_athlete)

    # Scenario 3: Athlete with fever / systemic sickness
    sick_user = UserProfile(
        sport_or_style="Ballet",
        goal="power",
        mode="daily",
        max_minutes_per_day=45,
        sickness="severe",
        soreness=4,
        fatigue=5,
    )
    print_report("Daily — Systemic Illness (Fever Safety Guardrail)", sick_user)