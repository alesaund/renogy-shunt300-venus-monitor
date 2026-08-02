import unittest

from renogy_shunt.alarms import AlarmDebouncer, high_temperature_alarm, low_temperature_alarm


class TemperatureAlarmTests(unittest.TestCase):
    def test_low_temperature_warning_alarm_and_hysteresis(self):
        self.assertEqual(low_temperature_alarm(9.0), 0)
        self.assertEqual(low_temperature_alarm(8.0), 1)
        self.assertEqual(low_temperature_alarm(3.0), 2)
        self.assertEqual(low_temperature_alarm(4.9, previous=2), 2)
        self.assertEqual(low_temperature_alarm(5.0, previous=2), 1)
        self.assertEqual(low_temperature_alarm(9.9, previous=1), 1)
        self.assertEqual(low_temperature_alarm(10.0, previous=1), 0)

    def test_high_temperature_warning_alarm_and_hysteresis(self):
        self.assertEqual(high_temperature_alarm(44.0), 0)
        self.assertEqual(high_temperature_alarm(45.0), 1)
        self.assertEqual(high_temperature_alarm(50.0), 2)
        self.assertEqual(high_temperature_alarm(48.1, previous=2), 2)
        self.assertEqual(high_temperature_alarm(48.0, previous=2), 1)
        self.assertEqual(high_temperature_alarm(43.1, previous=1), 1)
        self.assertEqual(high_temperature_alarm(43.0, previous=1), 0)

    def test_alarm_state_requires_three_matching_samples(self):
        alarm = AlarmDebouncer(3)
        self.assertEqual(alarm.update(2), 0)
        self.assertEqual(alarm.update(2), 0)
        self.assertEqual(alarm.update(2), 2)
        self.assertEqual(alarm.update(0), 2)
        self.assertEqual(alarm.update(2), 2)
        self.assertEqual(alarm.update(0), 2)
        self.assertEqual(alarm.update(0), 2)
        self.assertEqual(alarm.update(0), 0)


if __name__ == "__main__":
    unittest.main()
