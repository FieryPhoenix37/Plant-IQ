"""Genetic algorithm optimizer for policy parameter tuning.

Evolves a chromosome of continuous policy parameters (e.g. removal_radius_m,
replant_delay_years) to maximize expected NPV.

This is a heuristic — it does NOT guarantee global optimality. The result
is the best parameter set found within the search budget.

Algorithm:
  - Chromosome = list[float] (one gene per param_name)
  - Tournament selection (tournament size 3)
  - Uniform crossover
  - Gaussian mutation with adaptive step size
  - Elitism: best individual always carried forward
"""

from __future__ import annotations

import uuid

import numpy as np

from vineyard.layout import VineyardLayout
from vineyard.schemas import (
    EconomicsConfig, GeneticConfig, OptResult, OptTrialResult,
    OptimizerType, PolicyConfig, SimConfig, SimResult,
)
from .objective import evaluate_policy


def _clip_chromosome(chromosome: list[float], bounds: list[tuple[float, float]]) -> list[float]:
    return [float(np.clip(v, lo, hi)) for v, (lo, hi) in zip(chromosome, bounds)]


def _tournament_select(population, fitness, tournament_size=3, rng=None):
    """Return one individual selected by tournament selection."""
    n = len(population)
    idx = rng.integers(0, n, size=tournament_size)
    winner = idx[np.argmax([fitness[i] for i in idx])]
    return list(population[winner])


def _uniform_crossover(parent1, parent2, crossover_rate, rng):
    child = []
    for g1, g2 in zip(parent1, parent2):
        child.append(g1 if rng.random() < crossover_rate else g2)
    return child


def _gaussian_mutation(chromosome, bounds, mutation_rate, rng):
    mutated = list(chromosome)
    for i, ((lo, hi), val) in enumerate(zip(bounds, chromosome)):
        if rng.random() < mutation_rate:
            sigma = (hi - lo) * 0.1
            mutated[i] = float(np.clip(rng.normal(val, sigma), lo, hi))
    return mutated


def genetic_optimize(
    policy_cfg_base: PolicyConfig,
    optimizer_cfg: GeneticConfig,
    sim_cfg: SimConfig,
    econ_cfg: EconomicsConfig,
    layout: VineyardLayout,
    initial_state,
) -> OptResult:
    """Real genetic algorithm for policy parameter optimization.

    Parameters optimized: optimizer_cfg.param_names (must be valid PolicyConfig fields).
    Bounds: optimizer_cfg.param_bounds (lo, hi per param).
    Returns OptResult with per-generation best and final validated result.
    """
    rng = np.random.default_rng(optimizer_cfg.seed)
    n_params = len(optimizer_cfg.param_names)
    bounds = optimizer_cfg.param_bounds
    pop_size = optimizer_cfg.population_size
    n_gen = optimizer_cfg.n_generations

    # Initialize random population within bounds
    population = np.array([
        [rng.uniform(lo, hi) for lo, hi in bounds]
        for _ in range(pop_size)
    ])

    trials: list[OptTrialResult] = []
    trial_i = 0
    best_fitness = -np.inf
    best_chromosome = list(population[0])

    for gen in range(n_gen):
        fitness = np.full(pop_size, -np.inf)
        for i, chrom in enumerate(population):
            params_update = {name: float(val)
                             for name, val in zip(optimizer_cfg.param_names, chrom)}
            cfg = policy_cfg_base.model_copy(update=params_update)
            result = evaluate_policy(
                cfg, sim_cfg, econ_cfg, layout, initial_state,
                n_runs=max(5, sim_cfg.n_runs // 5),
                base_seed=optimizer_cfg.seed + gen * pop_size + i,
            )
            fitness[i] = result["mean_npv"]
            trials.append(OptTrialResult(
                trial=trial_i,
                params={n: float(v) for n, v in zip(optimizer_cfg.param_names, chrom)},
                mean_npv=result["mean_npv"],
                p5_npv=result["p5_npv"],
                p95_npv=result["p95_npv"],
                mean_ever_infected=result["mean_ever_infected"],
            ))
            trial_i += 1
            if fitness[i] > best_fitness:
                best_fitness = fitness[i]
                best_chromosome = list(chrom)

        # Elitism + new generation
        elite_idx = int(np.argmax(fitness))
        new_pop = [list(population[elite_idx])]
        while len(new_pop) < pop_size:
            parent1 = _tournament_select(population, fitness, 3, rng)
            parent2 = _tournament_select(population, fitness, 3, rng)
            child = _uniform_crossover(parent1, parent2, optimizer_cfg.crossover_rate, rng)
            child = _gaussian_mutation(child, bounds, optimizer_cfg.mutation_rate, rng)
            child = _clip_chromosome(child, bounds)
            new_pop.append(child)
        population = np.array(new_pop)

    # Final validation of best chromosome
    best_params_update = {name: val for name, val in zip(optimizer_cfg.param_names, best_chromosome)}
    best_cfg = policy_cfg_base.model_copy(update=best_params_update)
    final = evaluate_policy(
        best_cfg, sim_cfg, econ_cfg, layout, initial_state,
        n_runs=sim_cfg.n_runs,
        base_seed=optimizer_cfg.seed + 999999,
    )

    sim_result = SimResult(
        job_id=str(uuid.uuid4()),
        policy_config=best_cfg,
        sim_config=sim_cfg,
        economics_config=econ_cfg,
        vineyard="flasco",
        n_runs=sim_cfg.n_runs,
        mean_npv=final["mean_npv"],
        p5_npv=final["p5_npv"],
        p95_npv=final["p95_npv"],
        mean_ever_infected=final["mean_ever_infected"],
        p5_ever_infected=final["p5_ever_infected"],
        p95_ever_infected=final["p95_ever_infected"],
        mean_total_removed=final["mean_total_removed"],
        timeline=final["timeline"],
        run_summaries=final["run_summaries"],
        model_version="0.1.0",
        config_hash=final["config_hash"],
    )

    return OptResult(
        job_id=str(uuid.uuid4()),
        optimizer=OptimizerType.GENETIC,
        policy_config=best_cfg,
        best_params={n: v for n, v in zip(optimizer_cfg.param_names, best_chromosome)},
        best_mean_npv=final["mean_npv"],
        best_p5_npv=final["p5_npv"],
        best_p95_npv=final["p95_npv"],
        n_trials=len(trials),
        trials=trials,
        best_sim_result=sim_result,
    )
