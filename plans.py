from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from auth import admin_required, login_required
from database import PROTECTED_EXERCISE_IDS, ExerciseRow, SavedPlan, db

plans_bp = Blueprint("plans", __name__)


@plans_bp.route("/history")
@login_required
def history():
    plans = (
        SavedPlan.query.filter_by(user_id=g.user.id)
        .order_by(SavedPlan.created_at.desc())
        .all()
    )
    return render_template("history.html", plans=plans)


def _own_plan_or_404(plan_id: int) -> SavedPlan:
    plan = db.session.get(SavedPlan, plan_id)
    if plan is None or plan.user_id != g.user.id:
        abort(404)
    return plan


@plans_bp.route("/history/<int:plan_id>")
@login_required
def view_plan(plan_id):
    plan = _own_plan_or_404(plan_id)
    return render_template("results.html", saved_plan_id=plan.id, **plan.snapshot)


@plans_bp.route("/history/<int:plan_id>/delete", methods=["POST"])
@login_required
def delete_plan(plan_id):
    plan = _own_plan_or_404(plan_id)
    db.session.delete(plan)
    db.session.commit()
    flash("Plan deleted.", "success")
    return redirect(url_for("plans.history"))


@plans_bp.route("/exercises")
def exercises():
    rows = ExerciseRow.query.order_by(ExerciseRow.category, ExerciseRow.name).all()
    return render_template("exercises.html", rows=rows, protected=PROTECTED_EXERCISE_IDS)


@plans_bp.route("/exercises/<exercise_id>/toggle", methods=["POST"])
@admin_required
def toggle_exercise(exercise_id):
    row = db.session.get(ExerciseRow, exercise_id)
    if row is None:
        abort(404)
    if row.id in PROTECTED_EXERCISE_IDS:
        flash("This exercise is required by the safety rules and cannot be disabled.", "warning")
    else:
        row.is_active = not row.is_active
        db.session.commit()
        flash(f"{row.name} {'enabled' if row.is_active else 'disabled'}.", "success")
    return redirect(url_for("plans.exercises"))