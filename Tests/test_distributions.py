import unittest

import numpy as np
from fullflow import State, StateArray

from MonteCarlo import Normal, Uniform, Choice, Factor, Offset, Absolute


class TestDistributions(unittest.TestCase):
    def test_seeded_draws(self):
        for distribution in (Normal(1, 0.1), Uniform(0, 1), Choice([1, 2, 3])):
            with self.subTest(distribution=type(distribution).__name__):
                a = np.random.default_rng(42)
                b = np.random.default_rng(42)
                self.assertEqual([distribution.sample(a) for _ in range(10)],
                                 [distribution.sample(b) for _ in range(10)])

    def test_deterministic_distributions(self):
        rng = np.random.default_rng(42)
        self.assertEqual(Normal(2, 0).sample(rng), 2)
        self.assertEqual(Uniform(2, 2).sample(rng), 2)
        self.assertEqual(Choice(["a", "b"], [0, 1]).sample(rng), "b")
        np.testing.assert_array_equal(Normal([2, 3], 0).sample(rng), [2, 3])

    def test_invalid_parameters(self):
        for create in (
            lambda: Normal(0, -1),
            lambda: Uniform(5, 2),
            lambda: Choice([]),
            lambda: Choice([1, 2], [1]),
            lambda: Choice([1, 2], [-1, 2]),
        ):
            with self.subTest(create=create), self.assertRaises(ValueError):
                create().sample(np.random.default_rng(42))


class TestPerturbations(unittest.TestCase):
    def test_scalar(self):
        target = State(10)
        factor = Factor(target, Normal(1, 0.1))
        offset = Offset(target, Normal(0, 1))
        absolute = Absolute(target, Uniform(0, 20))

        self.assertEqual(factor.apply(1.2), 12)
        self.assertEqual(factor.apply(0.9), 9)
        self.assertEqual(offset.apply(3), 13)
        self.assertEqual(absolute.apply(7), 7)
        self.assertEqual(target.value, 7)

    def test_categorical(self):
        target = State("a")
        perturbation = Absolute(target, Choice(["a", "b"], [0, 1]))
        perturbation.apply(perturbation.sample(np.random.default_rng(42)))
        self.assertEqual(target.value, "b")

    def test_array_nominal_is_copied(self):
        original = np.array([[1., 2.], [3., 4.]])
        target = State(original)
        factor = Factor(target, Normal(1, 0.1))
        factor.nominal[:] = 0
        factor.apply(2)
        np.testing.assert_array_equal(target.value, [[2, 4], [6, 8]])
        np.testing.assert_array_equal(original, [[1, 2], [3, 4]])
        factor.apply(0.5)
        np.testing.assert_array_equal(target.value, [[0.5, 1], [1.5, 2]])

    def test_vector(self):
        target = StateArray([State(1), State(2), State(3)])
        offset = Offset(target, Normal([0, 0, 0], 0.1))
        offset.apply([0.5, 1, -1])
        np.testing.assert_array_equal(target.value, [1.5, 3, 2])
        offset.apply(1)
        np.testing.assert_array_equal(target.value, [2, 3, 4])

    def test_absolute_array(self):
        target = StateArray.full((2, 2), 0)
        perturbation = Absolute(target, Choice([[[1, 2], [3, 4]]]))
        perturbation.apply(perturbation.sample(np.random.default_rng(42)))
        np.testing.assert_array_equal(target.value, [[1, 2], [3, 4]])

    def test_bounds(self):
        target = State(5, bounds=(0, 10))
        perturbation = Absolute(target, Normal(5, 1), bounds=(2, 8))
        for value in (1, 9, np.nan, np.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                perturbation.apply(value)
            self.assertEqual(target.value, 5)
        with self.assertRaises(ValueError):
            Absolute(target, Normal(5, 1)).apply(11)
        self.assertEqual(target.value, 5)

    def test_array_bounds(self):
        target = State(np.array([1., 2.]))
        perturbation = Factor(target, Normal(1, 0.1), bounds=(0, 3))
        with self.assertRaises(ValueError):
            perturbation.apply(2)
        np.testing.assert_array_equal(target.value, [1, 2])

    def test_member_bounds(self):
        target = StateArray([State(1), State(2, bounds=(0, 3))])
        perturbation = Offset(target, Normal(0, 1))
        with self.assertRaises(ValueError):
            perturbation.apply(2)
        np.testing.assert_array_equal(target.value, [1, 2])

    def test_invalid_shape(self):
        target = StateArray.full((3,), 1)
        for cls, sample in ((Factor, [[1], [2]]), (Absolute, 5)):
            with self.subTest(cls=cls), self.assertRaises(ValueError):
                cls(target, Normal(1, 0.1)).apply(sample)
        np.testing.assert_array_equal(target.value, [1, 1, 1])

    def test_invalid_target(self):
        derived = State()
        derived <<= State(1)
        with self.assertRaises(ValueError):
            Factor(State(), Normal(1, 0.1))
        with self.assertRaises(AttributeError):
            Factor(1, Normal(1, 0.1))
        for target in (derived, StateArray([State(1), derived])):
            with self.subTest(target=target), self.assertRaises(AttributeError):
                Factor(target, Normal(1, 0.1)).apply(1)

    def test_reject_categorical_factor_and_offset(self):
        target = State("a")
        for cls in (Factor, Offset):
            with self.subTest(cls=cls), self.assertRaises(ValueError):
                cls(target, Choice(["b"])).apply("b")
        self.assertEqual(target.value, "a")

    def test_reject_non_numeric_draw(self):
        target = State(1)
        with self.assertRaises(ValueError):
            Absolute(target, Choice(["a"])).apply("a")
        self.assertEqual(target.value, 1)


if __name__ == "__main__":
    unittest.main()
