import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.exercises import REST_ID
from engine.ga import optimize_training
from engine.models import InjuryRecord, UserProfile


def used_ids(result):
    return {g.exercise_id for day in result.best_chromosome for g in day if g.exercise_id != REST_ID}


class EngineSafetyTests(unittest.TestCase):
    def test_forbidden_exercises_never_scheduled(self):
        profile = UserProfile(
            sport_or_style="Dance", goal="power", mode="weekly",
            injuries=[InjuryRecord("ankle", 3, 0.2, False)],
        )
        risk, result = optimize_training(profile)
        self.assertTrue(risk.forbidden_exercise_ids)
        self.assertFalse(used_ids(result) & set(risk.forbidden_exercise_ids))

    def test_severe_sickness_is_rest_or_breathing_only(self):
        profile = UserProfile(sport_or_style="Ballet", goal="power", mode="daily", sickness="severe")
        _, result = optimize_training(profile)
        self.assertTrue(used_ids(result) <= {"breathing_recovery"})

    def test_intensity_cap_respected(self):
        profile = UserProfile(sport_or_style="Track", goal="strength", mode="daily", sickness="mild")
        risk, result = optimize_training(profile)
        for day in result.best_chromosome:
            for g in day:
                self.assertLessEqual(g.intensity, risk.max_allowed_intensity)

    def test_daily_time_budget_respected(self):
        profile = UserProfile(sport_or_style="Track", goal="stamina", mode="daily", max_minutes_per_day=40)
        _, result = optimize_training(profile)
        self.assertLessEqual(sum(g.duration for g in result.best_chromosome[0]), 40)

    def test_weekly_min_rest_days(self):
        profile = UserProfile(sport_or_style="Dance", goal="stamina", mode="weekly", min_rest_days=2)
        _, result = optimize_training(profile)
        rest = sum(all(g.exercise_id == REST_ID for g in d) for d in result.best_chromosome)
        self.assertGreaterEqual(rest, 2)

    def test_ga_not_worse_than_random_baseline(self):
        profile = UserProfile(sport_or_style="Dance", goal="stamina", mode="weekly")
        _, result = optimize_training(profile)
        self.assertGreaterEqual(result.best_fitness, result.baseline_fitness - 0.02)


if __name__ == "__main__":
    unittest.main()