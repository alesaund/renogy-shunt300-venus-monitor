import unittest

from renogy_shunt.temperature import TemperatureFilter


class TemperatureFilterTests(unittest.TestCase):
    def test_initial_value_requires_confirmation(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        self.assertEqual(temperature.update(33.0)[0], None)
        self.assertEqual(temperature.update(33.0)[0], None)
        self.assertEqual(temperature.update(34.0)[0], 33.0)

    def test_isolated_high_spike_is_discarded(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            value, _ = temperature.update(sample)
        self.assertEqual(value, 33.0)
        self.assertEqual(temperature.update(66.0)[0], 33.0)
        value, event = temperature.update(33.0)
        self.assertEqual(value, 33.0)
        self.assertIn("discarded", event)

    def test_isolated_low_spike_is_discarded(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            temperature.update(sample)
        self.assertEqual(temperature.update(27.0)[0], 33.0)
        self.assertEqual(temperature.update(33.0)[0], 33.0)

    def test_real_jump_is_accepted_after_three_consistent_samples(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            temperature.update(sample)
        self.assertEqual(temperature.update(51.0)[0], 33.0)
        self.assertEqual(temperature.update(50.5)[0], 33.0)
        value, event = temperature.update(51.5)
        self.assertEqual(value, 51.0)
        self.assertIn("confirmed temperature jump", event)

    def test_normal_change_is_immediate(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            temperature.update(sample)
        self.assertEqual(temperature.update(34.0)[0], 34.0)

    def test_one_invalid_sample_does_not_clear_temperature(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            temperature.update(sample)
        self.assertEqual(temperature.update(None)[0], 33.0)
        self.assertEqual(temperature.update(34.0)[0], 34.0)

    def test_repeated_invalid_samples_clear_temperature(self):
        temperature = TemperatureFilter(confirmation_samples=3)
        for sample in (33.0, 33.0, 33.0):
            temperature.update(sample)
        self.assertEqual(temperature.update(None)[0], 33.0)
        self.assertEqual(temperature.update(None)[0], 33.0)
        value, event = temperature.update(None)
        self.assertIsNone(value)
        self.assertIn("unavailable", event)


if __name__ == "__main__":
    unittest.main()
