"""Scaled multi-episode Baum-Welch estimation; no held-out observations enter fit.

The tiny symmetric pseudocount is a Dirichlet MAP regularizer that keeps unseen
symbols possible. Convergence is measured on the regularized objective per
training observation. Every restart and its diagnostics are deterministic.
"""

from __future__ import annotations

import math
import random
from typing import Iterable, Sequence

from .hmm import DiscreteHMM, OBSERVATIONS


def _encode(episode: Iterable[str]) -> list[int]:
    result = []
    for symbol in episode:
        if symbol not in OBSERVATIONS:
            raise ValueError(f"Unknown observation {symbol!r}; expected {OBSERVATIONS}.")
        result.append(OBSERVATIONS.index(symbol))
    if not result:
        raise ValueError("Training episodes must be nonempty.")
    return result


def _forward_backward(model: DiscreteHMM, obs: Sequence[int]) -> dict:
    """Scaled alpha/beta with beta[t] divided by scale[t+1]."""
    pi, a, b = model.initial, model.transition, model.emission
    alpha, scales = [], []
    prior = pi
    for symbol in obs:
        weights = (prior[0] * b[0][symbol], prior[1] * b[1][symbol])
        scale = sum(weights)
        if scale <= 0 or not math.isfinite(scale):
            raise ValueError("Training sequence has zero probability under this model.")
        current = (weights[0] / scale, weights[1] / scale)
        alpha.append(current)
        scales.append(scale)
        prior = (current[0] * a[0][0] + current[1] * a[1][0],
                 current[0] * a[0][1] + current[1] * a[1][1])
    beta = [(1.0, 1.0)] * len(obs)
    for t in range(len(obs) - 2, -1, -1):
        nxt = obs[t + 1]
        v0, v1 = b[0][nxt] * beta[t + 1][0], b[1][nxt] * beta[t + 1][1]
        beta[t] = ((a[0][0] * v0 + a[0][1] * v1) / scales[t + 1],
                   (a[1][0] * v0 + a[1][1] * v1) / scales[t + 1])
    gamma = []
    for al, be in zip(alpha, beta):
        weights = (al[0] * be[0], al[1] * be[1])
        total = sum(weights)
        gamma.append((weights[0] / total, weights[1] / total))
    xi = []
    for t in range(len(obs) - 1):
        nxt = obs[t + 1]
        weights = [[alpha[t][i] * a[i][j] * b[j][nxt] * beta[t + 1][j]
                    for j in range(2)] for i in range(2)]
        total = sum(map(sum, weights))
        xi.append([[v / total for v in row] for row in weights])
    return {"log_likelihood": math.fsum(math.log(c) for c in scales),
            "gamma": gamma, "xi": xi}


def forward_backward(model: DiscreteHMM, observations: Iterable[str]) -> dict:
    """Return training-only smoothed state/transition posteriors and log P(x)."""
    return _forward_backward(model, _encode(observations))


def _expectation(model: DiscreteHMM, episodes: Sequence[Sequence[int]]) -> dict:
    initial = [0.0, 0.0]
    transition = [[0.0, 0.0], [0.0, 0.0]]
    emission = [[0.0] * 3 for _ in range(2)]
    likelihoods = []
    for obs in episodes:
        result = _forward_backward(model, obs)
        likelihoods.append(result["log_likelihood"])
        for i in range(2):
            initial[i] += result["gamma"][0][i]
        for t, symbol in enumerate(obs):
            for i in range(2):
                emission[i][symbol] += result["gamma"][t][i]
        for pair in result["xi"]:
            for i in range(2):
                for j in range(2):
                    transition[i][j] += pair[i][j]
    return {"initial": initial, "transition": transition, "emission": emission,
            "log_likelihood": math.fsum(likelihoods)}


def expectation_step(model: DiscreteHMM, episodes: Iterable[Iterable[str]]) -> dict:
    """Expected sufficient statistics, resetting pi for every episode."""
    encoded = [_encode(ep) for ep in episodes]
    if not encoded:
        raise ValueError("At least one training episode is required.")
    return _expectation(model, encoded)


def _normalize(counts: Sequence[float], previous: Sequence[float], pseudo: float):
    values = [value + pseudo for value in counts]
    total = math.fsum(values)
    # With no outgoing transitions (e.g., all singleton episodes), pi and B
    # can still be fit; an unidentifiable A row retains its previous values
    # only when the user explicitly disables regularization.
    return tuple(value / total for value in values) if total else tuple(previous)


def maximization_step(model: DiscreteHMM, counts: dict, pseudocount: float = 1e-6):
    """MAP parameter update, with explicit fallback for an unobserved row."""
    if not math.isfinite(pseudocount) or pseudocount < 0:
        raise ValueError("pseudocount must be finite and nonnegative.")
    return DiscreteHMM(
        _normalize(counts["initial"], model.initial, pseudocount),
        tuple(_normalize(counts["transition"][i], model.transition[i], pseudocount)
              for i in range(2)),
        tuple(_normalize(counts["emission"][i], model.emission[i], pseudocount)
              for i in range(2)),
    )


def relabel_fast(model: DiscreteHMM) -> DiscreteHMM:
    """Place greater P(QUICK | state) first; permute both transition axes."""
    order = (0, 1) if model.emission[0][0] >= model.emission[1][0] else (1, 0)
    return DiscreteHMM(tuple(model.initial[i] for i in order),
                       tuple(tuple(model.transition[i][j] for j in order) for i in order),
                       tuple(model.emission[i] for i in order))


def _objective(model: DiscreteHMM, log_likelihood: float, pseudocount: float) -> float:
    if pseudocount == 0:
        return log_likelihood
    values = (*model.initial, *model.transition[0], *model.transition[1],
              *model.emission[0], *model.emission[1])
    return log_likelihood + pseudocount * math.fsum(math.log(v) for v in values)


def _initial_model(rng: random.Random, restart: int) -> DiscreteHMM:
    if restart == 0:
        return DiscreteHMM()
    def vector(size):
        values = [rng.uniform(0.15, 1.0) for _ in range(size)]
        return tuple(v / sum(values) for v in values)
    return DiscreteHMM(vector(2), (vector(2), vector(2)), (vector(3), vector(3)))


def model_from_fit(fit: dict) -> DiscreteHMM:
    return DiscreteHMM(fit["initial"], fit["transition"], fit["emission"])


def fit_hmm(episodes: Iterable[Iterable[str]], *, seed: int = 471,
            restarts: int = 3, max_iterations: int = 200, tolerance: float = 1e-6,
            pseudocount: float = 1e-6) -> dict:
    """Fit only supplied training episodes and return a JSON-serializable model.

    Stops when objective improvement per observation <= tolerance, or the
    iteration cap is reached. Restart selection also uses training objective.
    Weak separation is declared when QUICK emissions differ by less than .10;
    this is a diagnostic convention, not a ground-truth tempo label.
    """
    if not isinstance(restarts, int) or restarts < 1:
        raise ValueError("restarts must be a positive integer.")
    if not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer.")
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance must be positive and finite.")
    if not math.isfinite(pseudocount) or pseudocount < 0:
        raise ValueError("pseudocount must be finite and nonnegative.")
    encoded = [_encode(ep) for ep in episodes]
    if not encoded:
        raise ValueError("At least one training episode is required.")
    samples = sum(map(len, encoded))
    rng = random.Random(seed)
    runs, models = [], []
    for restart in range(restarts):
        model = _initial_model(rng, restart)
        stats = _expectation(model, encoded)
        likelihoods = [stats["log_likelihood"]]
        objectives = [_objective(model, likelihoods[-1], pseudocount)]
        converged = False
        for _ in range(max_iterations):
            model = maximization_step(model, stats, pseudocount)
            stats = _expectation(model, encoded)
            likelihoods.append(stats["log_likelihood"])
            objectives.append(_objective(model, likelihoods[-1], pseudocount))
            gain = objectives[-1] - objectives[-2]
            if gain < -1e-8 * max(1.0, abs(objectives[-2])):
                raise ArithmeticError("Baum-Welch objective decreased beyond numerical tolerance.")
            if abs(gain) / samples <= tolerance:
                converged = True
                break
        runs.append({"restart": restart, "iterations": len(likelihoods) - 1,
                     "converged": converged,
                     "stop_reason": "tolerance" if converged else "iteration_limit",
                     "log_likelihood": likelihoods[-1], "objective": objectives[-1],
                     "log_likelihood_trace": likelihoods, "objective_trace": objectives,
                     "final_gain_per_observation": gain / samples})
        models.append(model)
    chosen = max(range(restarts), key=lambda i: runs[i]["objective"])
    model = relabel_fast(models[chosen])
    separation = model.emission[0][0] - model.emission[1][0]
    return {"initial": list(model.initial),
            "transition": [list(row) for row in model.transition],
            "emission": [list(row) for row in model.emission],
            "settings": {"algorithm": "scaled multi-episode Baum-Welch MAP",
                         "seed": seed, "restarts": restarts, "max_iterations": max_iterations,
                         "tolerance_per_observation": tolerance, "pseudocount": pseudocount,
                         "states": ["FAST", "CONTROLLED"], "observations": list(OBSERVATIONS),
                         "weak_separation_threshold": 0.10},
            "diagnostics": {"observations": samples, "episodes": len(encoded),
                            "transitions": samples - len(encoded),
                            "chosen_restart": chosen, "converged": runs[chosen]["converged"],
                            "iterations": runs[chosen]["iterations"],
                            "log_likelihood": runs[chosen]["log_likelihood"],
                            "quick_emission_separation": separation,
                            "weakly_separated": separation < 0.10, "restarts": runs}}
