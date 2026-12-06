"""Enumerated hidden paths independently verify training sufficient statistics."""

from itertools import product
import math
import unittest

from tempo_scout.hmm import DiscreteHMM, OBSERVATIONS
from tempo_scout.training import (
    expectation_step, fit_hmm, forward_backward, maximization_step,
    model_from_fit, relabel_fast,
)


def enumerate_paths(model, observations):
    """Brute force all 2**T hidden paths; no forward/backward recursion."""
    weighted = []
    for states in product((0, 1), repeat=len(observations)):
        probability = model.initial[states[0]]
        for t, symbol in enumerate(observations):
            probability *= model.emission[states[t]][OBSERVATIONS.index(symbol)]
            if t:
                probability *= model.transition[states[t - 1]][states[t]]
        weighted.append((states, probability))
    likelihood = math.fsum(p for _, p in weighted)
    initial = [0.0, 0.0]
    transition = [[0.0, 0.0], [0.0, 0.0]]
    emission = [[0.0] * 3 for _ in range(2)]
    gamma = [[0.0, 0.0] for _ in observations]
    xi = [[[0.0, 0.0], [0.0, 0.0]] for _ in observations[1:]]
    for states, probability in weighted:
        posterior = probability / likelihood
        initial[states[0]] += posterior
        for t, (state, symbol) in enumerate(zip(states, observations)):
            gamma[t][state] += posterior
            emission[state][OBSERVATIONS.index(symbol)] += posterior
            if t:
                transition[states[t - 1]][state] += posterior
                xi[t - 1][states[t - 1]][state] += posterior
    return {"initial": initial, "transition": transition, "emission": emission,
            "gamma": gamma, "xi": xi, "log_likelihood": math.log(likelihood)}


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.model = DiscreteHMM((0.7, 0.3), ((0.8, 0.2), (0.3, 0.7)),
                                 ((0.6, 0.3, 0.1), (0.1, 0.4, 0.5)))

    def assertNestedAlmostEqual(self, actual, expected):
        if isinstance(expected, (float, int)):
            self.assertAlmostEqual(actual, expected, places=11)
        else:
            self.assertEqual(len(actual), len(expected))
            for a, b in zip(actual, expected):
                self.assertNestedAlmostEqual(a, b)

    def test_forward_backward_against_all_eight_hidden_paths(self):
        obs = ["QUICK", "NORMAL", "LONG"]
        expected = enumerate_paths(self.model, obs)
        actual = forward_backward(self.model, obs)
        for key in ("gamma", "xi", "log_likelihood"):
            self.assertNestedAlmostEqual(actual[key], expected[key])

    def test_expected_counts_against_independent_path_enumeration(self):
        episodes = [["QUICK", "LONG", "QUICK"], ["NORMAL", "LONG"]]
        expected = [enumerate_paths(self.model, ep) for ep in episodes]
        actual = expectation_step(self.model, episodes)
        self.assertAlmostEqual(actual["log_likelihood"], sum(e["log_likelihood"] for e in expected))
        for i in range(2):
            self.assertAlmostEqual(actual["initial"][i], sum(e["initial"][i] for e in expected))
            for key, columns in (("transition", 2), ("emission", 3)):
                for j in range(columns):
                    self.assertAlmostEqual(actual[key][i][j], sum(e[key][i][j] for e in expected))

    def test_one_em_step_matches_enumerated_counts(self):
        obs = ["QUICK", "LONG", "QUICK"]
        counts = enumerate_paths(self.model, obs)
        actual = maximization_step(self.model, expectation_step(self.model, [obs]), 0)
        self.assertNestedAlmostEqual(actual.initial, counts["initial"])
        for key in ("transition", "emission"):
            for row, expected in zip(getattr(actual, key), counts[key]):
                self.assertNestedAlmostEqual(row, [x / sum(expected) for x in expected])

    def test_episode_boundary_never_creates_transition(self):
        stats = expectation_step(self.model, [["QUICK"], ["LONG"]])
        self.assertEqual(stats["transition"], [[0.0, 0.0], [0.0, 0.0]])
        self.assertAlmostEqual(sum(stats["initial"]), 2)
        self.assertAlmostEqual(sum(map(sum, stats["emission"])), 2)
        updated = maximization_step(self.model, stats, pseudocount=0)
        self.assertEqual(updated.transition, self.model.transition)

    def test_first_observation_conditions_initial_without_transition(self):
        # P(FAST | QUICK) = .7*.6 / (.7*.6 + .3*.1) = 14/15.
        result = forward_backward(self.model, ["QUICK"])
        self.assertAlmostEqual(result["gamma"][0][0], 14 / 15)
        self.assertEqual(result["xi"], [])

    def test_scaled_likelihood_survives_long_episode(self):
        result = forward_backward(self.model, ["QUICK", "NORMAL", "LONG"] * 1500)
        self.assertTrue(math.isfinite(result["log_likelihood"]))
        self.assertLess(result["log_likelihood"], -1000)
        for row in result["gamma"]:
            self.assertAlmostEqual(sum(row), 1)

    def test_relabel_permutates_initial_and_both_transition_axes(self):
        reversed_model = DiscreteHMM((0.3, 0.7), ((0.7, 0.3), (0.2, 0.8)),
                                    ((0.1, 0.4, 0.5), (0.6, 0.3, 0.1)))
        canonical = relabel_fast(reversed_model)
        self.assertEqual(canonical, self.model)
        obs = ["QUICK", "LONG", "NORMAL"]
        self.assertAlmostEqual(forward_backward(canonical, obs)["log_likelihood"],
                               forward_backward(reversed_model, obs)["log_likelihood"])
        self.assertAlmostEqual(canonical.predict_next_quick(canonical.filter_sequence(obs)[-1]),
                               reversed_model.predict_next_quick(reversed_model.filter_sequence(obs)[-1]))

    def test_fit_deterministic_and_normalized(self):
        episodes = [["QUICK", "QUICK", "NORMAL", "LONG", "LONG"]] * 5
        fitted = fit_hmm(episodes, restarts=2, max_iterations=30)
        self.assertEqual(fitted, fit_hmm(episodes, restarts=2, max_iterations=30))
        model = model_from_fit(fitted)  # DiscreteHMM validates all distributions.
        self.assertGreaterEqual(model.emission[0][0], model.emission[1][0])
        self.assertEqual(fitted["diagnostics"]["observations"], 25)
        self.assertEqual(fitted["diagnostics"]["episodes"], 5)
        self.assertEqual(fitted["diagnostics"]["transitions"], 20)

    def test_regularized_objective_is_monotonic(self):
        fitted = fit_hmm([["QUICK", "NORMAL", "LONG", "LONG"]] * 4,
                         restarts=2, max_iterations=40)
        for run in fitted["diagnostics"]["restarts"]:
            values = run["objective_trace"]
            for before, after in zip(values, values[1:]):
                self.assertGreaterEqual(after + 1e-8, before)

    def test_unseen_training_symbols_remain_possible(self):
        fitted = fit_hmm([["QUICK"]] * 5, restarts=1, max_iterations=20)
        model = model_from_fit(fitted)
        self.assertTrue(all(v > 0 for row in model.emission for v in row))
        self.assertAlmostEqual(sum(model.filter_sequence(["LONG"])[0]), 1)
        self.assertEqual(fitted["diagnostics"]["transitions"], 0)

    def test_iteration_cap_is_reported_honestly(self):
        fitted = fit_hmm([["QUICK", "LONG", "NORMAL"]] * 3,
                         restarts=1, max_iterations=1, tolerance=1e-15)
        self.assertFalse(fitted["diagnostics"]["converged"])
        self.assertEqual(fitted["diagnostics"]["iterations"], 1)
        self.assertEqual(fitted["diagnostics"]["restarts"][0]["stop_reason"], "iteration_limit")

    def test_invalid_episodes_and_settings_rejected(self):
        for episodes in ([], [[]], [["INVALID"]]):
            with self.assertRaises(ValueError):
                fit_hmm(episodes)
        for settings in ({"restarts": 0}, {"max_iterations": 0}, {"tolerance": 0},
                         {"pseudocount": -1}, {"tolerance": float("nan")}):
            with self.assertRaises(ValueError):
                fit_hmm([["QUICK"]], **settings)


if __name__ == "__main__":
    unittest.main()
