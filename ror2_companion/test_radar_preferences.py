import unittest
from radar_preferences import normalize_scan_interval, format_scan_interval

class RadarPreferencesTests(unittest.TestCase):
    def test_all_steps(self):
        for seconds in range(10,241,10):
            self.assertEqual(normalize_scan_interval(str(seconds)),seconds)
    def test_migration_and_limits(self):
        for value in (None,'bad','nan','inf','0.5','1.5',-10,0):
            self.assertEqual(normalize_scan_interval(value),10)
        self.assertEqual(normalize_scan_interval('15'),20)
        self.assertEqual(normalize_scan_interval('244'),240)
    def test_labels(self):
        self.assertEqual(format_scan_interval(10),'10s')
        self.assertEqual(format_scan_interval(60),'1m')
        self.assertEqual(format_scan_interval(70),'1m 10s')
        self.assertEqual(format_scan_interval(240),'4m')
