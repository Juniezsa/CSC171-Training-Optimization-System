import os

from flask import Flask, g, render_template, request

from auth import auth_bp
from database import PlanInjury, SavedPlan, db, refresh_catalog, seed_exercises
from engine.ga import optimize_training
from engine.risk import ALL_BODY_AREAS
from plans import plans_bp
from services import DAY_NAMES, build_snapshot, parse_profile

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
# Default: SQLite file in ./instance. Override with DATABASE_URL for MySQL / PostgreSQL.
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///trAIning.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

db.init_app(app)
app.register_blueprint(auth_bp)
app.register_blueprint(plans_bp)

with app.app_context():
    db.create_all()
    seed_exercises()

@app.route("/")
def index():
    """Render the trAIning homepage with general system overview and GA architecture."""
    ga_components = [
        {
            "name": "Chromosome",
            "tag": "Representation",
            "summary": "7 days × N slots (Weekly) or 1 day × N slots (Daily). Each gene stores (exercise, intensity 1–5, duration). Rest days are represented cleanly at the day level.",
        },
        {
            "name": "Population",
            "tag": "Initialization",
            "summary": "50–100 valid candidate routines seeded from a pre-filtered safe exercise pool that excludes exercises contraindicated by active injuries or illness.",
        },
        {
            "name": "Fitness Function",
            "tag": "Evaluation",
            "summary": "F = w₁·Performance − w₂·InjuryRisk − w₃·ConstraintPenalty, with normalized terms and diminishing returns to encourage balanced, varied routines.",
        },
        {
            "name": "Selection",
            "tag": "Tournament (k = 3)",
            "summary": "Randomly samples 3 routines and advances the fittest, preserving selection pressure while keeping population diversity healthy.",
        },
        {
            "name": "Crossover",
            "tag": "Day / Slot Level",
            "summary": "Swaps whole days between parents in Weekly mode (preserving daily structure) or individual slots in Daily mode.",
        },
        {
            "name": "Mutation & Elitism",
            "tag": "Exploration + Stability",
            "summary": "Mutates exercise, intensity, duration, or swaps days (rate 0.05–0.10) with repair checks, while preserving the top 2 elites each generation.",
        },
    ]

    pipeline_steps = [
        {
            "step": "01",
            "title": "Profile & Health Input",
            "description": "Enter sport or dance style, goal, available schedule, past injury history, current soreness, fatigue, and any active illness.",
        },
        {
            "step": "02",
            "title": "Injury Risk Multipliers",
            "description": "Convert injury history and current status into per-body-area risk multipliers with time-decay recovery and hard safety filters.",
        },
        {
            "step": "03",
            "title": "Genetic Evolution",
            "description": "Evolve candidate routines across generations via tournament selection, crossover, mutation, and elitism until convergence.",
        },
        {
            "step": "04",
            "title": "Routine & Risk Report",
            "description": "Receive an optimized daily or 7-day plan, an overall injury risk score with body-area drivers, and a fitness convergence graph.",
        },
    ]

    sample_week = [
        {"day": "Mon", "focus": "Upper Body & Core Stability", "intensity": 3, "duration": "45 min", "status": "safe"},
        {"day": "Tue", "focus": "Low-Impact Cardio & Barre", "intensity": 3, "duration": "40 min", "status": "safe"},
        {"day": "Wed", "focus": "Active Recovery & Mobility", "intensity": 1, "duration": "25 min", "status": "rest"},
        {"day": "Thu", "focus": "Technique & Balance Control", "intensity": 2, "duration": "45 min", "status": "caution"},
        {"day": "Fri", "focus": "Stamina Conditioning (No Jump)", "intensity": 4, "duration": "50 min", "status": "safe"},
        {"day": "Sat", "focus": "Flexibility & Floor Work", "intensity": 2, "duration": "35 min", "status": "safe"},
        {"day": "Sun", "focus": "Full Rest Day", "intensity": 0, "duration": "Rest", "status": "rest"},
    ]

    return render_template(
        "index.html",
        ga_components=ga_components,
        pipeline_steps=pipeline_steps,
        sample_week=sample_week,
    )

@app.route("/planner", methods=["GET", "POST"])
def planner():
    """Render the assessment form (GET) or run the GA optimizer and show results (POST)."""
    if request.method == "GET":
        return render_template("planner.html", body_areas=ALL_BODY_AREAS, day_names=DAY_NAMES)

    profile = parse_profile(request.form)
    refresh_catalog()  # use the active exercises from the database
    risk_profile, result = optimize_training(profile)
    snapshot = build_snapshot(profile, risk_profile, result)

    saved_plan_id = None
    if g.user is not None:
        plan = SavedPlan(
            user_id=g.user.id,
            title=f"{profile.sport_or_style} - {profile.goal.title()} ({profile.mode})",
            sport_or_style=profile.sport_or_style,
            goal=profile.goal,
            mode=profile.mode,
            sickness=profile.sickness,
            soreness=profile.soreness,
            fatigue=profile.fatigue,
            risk_level=result.risk_level,
            injury_risk_score=result.injury_risk_score,
            fitness=result.best_fitness,
            snapshot=snapshot,
            injuries=[
                PlanInjury(
                    body_area=i.body_area,
                    severity=i.severity,
                    months_ago=i.months_ago,
                    recovered=i.recovered,
                )
                for i in profile.injuries
            ],
        )
        db.session.add(plan)
        db.session.commit()
        saved_plan_id = plan.id

    return render_template("results.html", saved_plan_id=saved_plan_id, **snapshot)

@app.route("/methodology")
def methodology():
    return render_template("methodology.html")

if __name__ == "__main__":
    app.run(debug=True)
