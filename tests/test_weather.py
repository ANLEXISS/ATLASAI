import unittest

from atlas.weather import estimate_rain_risk


class RainRiskTests(unittest.TestCase):
    def test_dry_conditions_have_zero_risk(self):
        data = {"current": {"condition": {"text": "Sunny"}, "precip_mm": 0, "humidity": 40}}
        self.assertEqual(estimate_rain_risk(data), 0)

    def test_heavy_rain_and_humidity(self):
        data = {"current": {"condition": {"text": "Heavy rain"}, "precip_mm": 8, "humidity": 90}}
        self.assertEqual(estimate_rain_risk(data), 80)

    def test_precipitation_counts_even_with_unknown_label(self):
        data = {"current": {"condition": {"text": "Cloudy"}, "precip_mm": 1, "humidity": 65}}
        self.assertEqual(estimate_rain_risk(data), 35)

    def test_missing_fields_are_tolerated(self):
        self.assertEqual(estimate_rain_risk({}), 0)


if __name__ == "__main__":
    unittest.main()
