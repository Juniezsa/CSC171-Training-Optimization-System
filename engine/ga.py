import random
from typing import Dict, List, Tuple
from engine.exercises import EXERCISE_MAP, EXERCISES, REST_ID
from engine.models import GAResult, Gene, RiskProfile, UserProfile
from engine.risk import assess_risk


class TrainingGA:
    def __init__(
        self,
        profile: UserProfile,
        risk_profile: RiskProfile,
        pop_size: int = 60,
        max_generations: int = 200,
        stagnation_limit: int = 30,
        mutation_rate: float = 0.08,
        tournament_k: int = 3,
        elitism_count: int = 2,
        w_perf: float = 0.55,
        w_risk: float = 0.35,
        w_penalty: float = 1.00,
        seed: int = 42,
    ):
        self.profile = profile
        self.risk = risk_profile
        self.pop_size = pop_size
        self.max_generations = max_generations
        self.stagnation_limit = stagnation_limit
        self.mutation_rate = mutation_rate
        self.tournament_k = tournament_k
        self.elitism_count = elitism_count
        self.w_perf = w_perf
        self.w_risk = w_risk
        self.w_penalty = w_penalty
        self.rng = random.Random(seed)

        self.num_days = 7 if profile.mode == "weekly" else 1
        self.slots = profile.slots_per_day
        self.available_days = (
            set(profile.available_days) if self.num_days == 7 else {0}
        )

        # Safe exercise pool (hard-filtered)
        forbidden = set(risk_profile.forbidden_exercise_ids)
        self.safe_pool = [ex for ex in EXERCISES if ex.id not in forbidden]
        if not self.safe_pool:
            self.safe_pool = [EXERCISE_MAP["breathing_recovery"]]

    # ---------- Chromosome Helpers ----------

    def _rest_day(self) -> List[Gene]:
        return [Gene(REST_ID, 0, 0) for _ in range(self.slots)]

    def _is_rest_day(self, day: List[Gene]) -> bool:
        return all(g.exercise_id == REST_ID for g in day)

    def _random_gene(self) -> Gene:
        if self.risk.force_rest_only and self.rng.random() < 0.65:
            return Gene(REST_ID, 0, 0)

        ex = self.rng.choice(self.safe_pool)
        max_int = min(ex.max_intensity, self.risk.max_allowed_intensity)
        intensity = self.rng.randint(1, max(1, max_int))
        # Pick duration in 5-minute increments within allowed bounds
        possible_durs = list(range(ex.min_duration, ex.max_duration + 1, 5))
        duration = self.rng.choice(possible_durs) if possible_durs else ex.min_duration
        return Gene(ex.id, intensity, duration)

    def _random_training_day(self) -> List[Gene]:
        day = [self._random_gene() for _ in range(self.slots)]
        return self._repair_day(day)

    def _repair_day(self, day: List[Gene]) -> List[Gene]:
        """Keep a day within max_minutes_per_day and max_allowed_intensity."""
        if self._is_rest_day(day):
            return self._rest_day()

        repaired = []
        total_min = 0
        for g in day:
            if g.exercise_id == REST_ID:
                repaired.append(Gene(REST_ID, 0, 0))
                continue
            ex = EXERCISE_MAP[g.exercise_id]
            intensity = min(g.intensity, ex.max_intensity, self.risk.max_allowed_intensity)
            duration = g.duration
            if total_min + duration > self.profile.max_minutes_per_day:
                remaining = self.profile.max_minutes_per_day - total_min
                if remaining >= ex.min_duration:
                    duration = (remaining // 5) * 5
                else:
                    repaired.append(Gene(REST_ID, 0, 0))
                    continue
            total_min += duration
            repaired.append(Gene(ex.id, max(1, intensity), duration))
        return repaired

    def _random_chromosome(self) -> List[List[Gene]]:
        chrom: List[List[Gene]] = []
        for d in range(self.num_days):
            if d not in self.available_days:
                chrom.append(self._rest_day())
            elif self.num_days == 7 and self.rng.random() < 0.22:
                chrom.append(self._rest_day())
            else:
                chrom.append(self._random_training_day())
        return chrom

    def _clone(self, chrom: List[List[Gene]]) -> List[List[Gene]]:
        return [[Gene(g.exercise_id, g.intensity, g.duration) for g in day] for day in chrom]

    # ---------- Fitness Evaluation ----------

    def evaluate(
        self, chrom: List[List[Gene]]
    ) -> Tuple[float, float, float, float, Dict[str, float]]:
        """
        Returns: (fitness, norm_performance, norm_risk, norm_penalty, body_area_loads)
        """
        raw_perf = 0.0
        raw_risk = 0.0
        penalty = 0.0
        body_loads: Dict[str, float] = {}
        exercise_counts_week: Dict[str, int] = {}

        rest_days = 0
        prev_day_hard = False

        # Max theoretical baselines for normalization
        active_day_budget = max(1, len(self.available_days) - (self.profile.min_rest_days if self.num_days == 7 else 0))
        max_possible_perf = active_day_budget * self.profile.max_minutes_per_day * 5.0
        max_possible_risk = max(1.0, active_day_budget * self.profile.max_minutes_per_day * 2.5)

        for d_idx, day in enumerate(chrom):
            if self._is_rest_day(day):
                rest_days += 1
                prev_day_hard = False
                continue

            if d_idx not in self.available_days:
                penalty += 0.5  # scheduled workout on an unavailable day

            day_minutes = 0
            day_load = 0.0
            seen_today = set()

            for g in day:
                if g.exercise_id == REST_ID:
                    continue
                ex = EXERCISE_MAP[g.exercise_id]
                day_minutes += g.duration

                # Diminishing returns for repeating the same exercise
                week_count = exercise_counts_week.get(ex.id, 0)
                repeat_decay = 0.7 ** week_count
                same_day_decay = 0.4 if ex.id in seen_today else 1.0
                seen_today.add(ex.id)
                exercise_counts_week[ex.id] = week_count + 1

                # Performance contribution toward user's primary goal (+ small general credit)
                goal_weight = ex.goal_contributions.get(self.profile.goal, 0.15)
                raw_perf += goal_weight * g.intensity * g.duration * repeat_decay * same_day_decay

                # Injury risk for this exercise
                area_mult = max(
                    (self.risk.body_multipliers.get(a, 1.0) for a in ex.body_areas),
                    default=1.0,
                )
                ex_load = (g.intensity / 5.0) * (g.duration / 30.0)
                ex_risk = ex.base_risk * area_mult * self.risk.global_multiplier * ex_load * 30.0
                raw_risk += ex_risk
                day_load += g.intensity * g.duration

                for area in ex.body_areas:
                    body_loads[area] = body_loads.get(area, 0.0) + ex_risk / max(1, len(ex.body_areas))

            # Consecutive hard days increase cumulative injury risk
            is_hard_day = day_load >= (self.profile.max_minutes_per_day * 3.2)
            if prev_day_hard and is_hard_day:
                raw_risk *= 1.15
            prev_day_hard = is_hard_day

            if day_minutes > self.profile.max_minutes_per_day:
                penalty += 0.35 * ((day_minutes - self.profile.max_minutes_per_day) / 15.0)

        # Weekly rest-day constraint
        if self.num_days == 7 and rest_days < self.profile.min_rest_days:
            penalty += 0.45 * (self.profile.min_rest_days - rest_days)

        # Normalize to [0, 1] range
        norm_perf = min(1.0, raw_perf / max(max_possible_perf, 1e-6))
        norm_risk = min(1.0, raw_risk / max(max_possible_risk, 1e-6))
        norm_penalty = min(1.0, penalty)

        fitness = (
            self.w_perf * norm_perf
            - self.w_risk * norm_risk
            - self.w_penalty * norm_penalty
        )
        return fitness, norm_perf, norm_risk, norm_penalty, body_loads

    # ---------- GA Operators ----------

    def _tournament_select(self, scored_pop: List[Tuple[float, List[List[Gene]]]]) -> List[List[Gene]]:
        competitors = self.rng.sample(scored_pop, k=min(self.tournament_k, len(scored_pop)))
        winner = max(competitors, key=lambda item: item[0])
        return self._clone(winner[1])

    def _crossover(
        self, p1: List[List[Gene]], p2: List[List[Gene]]
    ) -> Tuple[List[List[Gene]], List[List[Gene]]]:
        c1, c2 = self._clone(p1), self._clone(p2)

        if self.num_days == 7:
            # Day-level crossover: swap whole days to preserve daily structure
            cut = self.rng.randint(1, self.num_days - 1)
            c1 = c1[:cut] + c2[cut:]
            c2 = p2[:cut] + p1[cut:]
        else:
            # Daily mode: slot-level crossover
            if self.slots > 1:
                cut = self.rng.randint(1, self.slots - 1)
                c1[0] = self._repair_day(p1[0][:cut] + p2[0][cut:])
                c2[0] = self._repair_day(p2[0][:cut] + p1[0][cut:])

        return c1, c2

    def _mutate(self, chrom: List[List[Gene]]) -> List[List[Gene]]:
        mutated = self._clone(chrom)

        # Optional day-swap mutation in weekly mode
        if self.num_days == 7 and self.rng.random() < self.mutation_rate:
            avail = list(self.available_days)
            if len(avail) >= 2:
                d1, d2 = self.rng.sample(avail, 2)
                mutated[d1], mutated[d2] = mutated[d2], mutated[d1]

        for d_idx in range(self.num_days):
            if d_idx not in self.available_days:
                mutated[d_idx] = self._rest_day()
                continue

            # Toggle full rest day occasionally in weekly mode
            if self.num_days == 7 and self.rng.random() < (self.mutation_rate * 0.5):
                mutated[d_idx] = (
                    self._random_training_day()
                    if self._is_rest_day(mutated[d_idx])
                    else self._rest_day()
                )
                continue

            if self._is_rest_day(mutated[d_idx]):
                continue

            changed = False
            for s_idx in range(self.slots):
                if self.rng.random() < self.mutation_rate:
                    mutated[d_idx][s_idx] = self._random_gene()
                    changed = True
            if changed:
                mutated[d_idx] = self._repair_day(mutated[d_idx])

        return mutated

    # ---------- Main Evolution Loop ----------

    def run(self, run_baseline: bool = True) -> GAResult:
        population = [self._random_chromosome() for _ in range(self.pop_size)]
        fitness_history: List[float] = []

        best_overall_fit = -999.0
        best_overall_chrom = population[0]
        stagnation = 0
        gens_run = 0

        for gen in range(1, self.max_generations + 1):
            gens_run = gen
            scored = [(self.evaluate(c)[0], c) for c in population]
            scored.sort(key=lambda item: item[0], reverse=True)

            gen_best_fit, gen_best_chrom = scored[0]
            fitness_history.append(round(gen_best_fit, 4))

            if gen_best_fit > best_overall_fit + 1e-4:
                best_overall_fit = gen_best_fit
                best_overall_chrom = self._clone(gen_best_chrom)
                stagnation = 0
            else:
                stagnation += 1

            if stagnation >= self.stagnation_limit:
                break

            # Elitism
            next_pop = [self._clone(scored[i][1]) for i in range(self.elitism_count)]

            # Breed new generation
            while len(next_pop) < self.pop_size:
                p1 = self._tournament_select(scored)
                p2 = self._tournament_select(scored)
                c1, c2 = self._crossover(p1, p2)
                next_pop.append(self._mutate(c1))
                if len(next_pop) < self.pop_size:
                    next_pop.append(self._mutate(c2))

            population = next_pop

        fit, perf, risk_score, pen, body_loads = self.evaluate(best_overall_chrom)

        if risk_score < 0.30:
            risk_level = "Low"
        elif risk_score < 0.60:
            risk_level = "Moderate"
        else:
            risk_level = "High"

        # Optional random-search baseline (same evaluation budget as 1st gen * 5)
        baseline_fit = None
        if run_baseline:
            random_candidates = [self._random_chromosome() for _ in range(self.pop_size * 5)]
            baseline_fit = round(max(self.evaluate(c)[0] for c in random_candidates), 4)

        return GAResult(
            best_chromosome=best_overall_chrom,
            best_fitness=round(fit, 4),
            performance_score=round(perf, 4),
            injury_risk_score=round(risk_score, 4),
            risk_level=risk_level,
            body_area_loads={k: round(v, 2) for k, v in sorted(body_loads.items(), key=lambda x: -x[1])},
            penalty_score=round(pen, 4),
            fitness_history=fitness_history,
            generations_run=gens_run,
            baseline_fitness=baseline_fit,
        )


def optimize_training(profile: UserProfile) -> Tuple[RiskProfile, GAResult]:
    risk_profile = assess_risk(profile)
    ga = TrainingGA(profile, risk_profile)
    result = ga.run(run_baseline=True)
    return risk_profile, result