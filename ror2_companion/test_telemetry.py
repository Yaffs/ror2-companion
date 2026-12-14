import unittest
from telemetry import decode,changes,display
class TelemetryTests(unittest.TestCase):
    def test_unknown(self):
        d=decode({"active":False,"rules_known":False,"artifacts":[]})
        self.assertIsNone(d["artifacts"])
        self.assertEqual(display(d["artifacts"]),"Not detected")
    def test_empty_confirmed(self):
        d=decode({"active":False,"rules_known":True,"artifacts":[],"expansions":[]})
        self.assertEqual(display(d["artifacts"]),"None enabled")
    def test_pickup(self):
        a=decode({"active":True,"inventory":{"Gasoline":1}})
        b=decode({"active":True,"inventory":{"Gasoline":2}})
        self.assertEqual(changes(a,b),["Gasoline: +1 (total 2)"])
    def test_no_duplicates(self):
        a=decode({"active":False,"rules_known":True,"artifacts":["Glass","Command"]})
        b=decode({"active":False,"rules_known":True,"artifacts":["Command","Glass"]})
        self.assertEqual(changes(a,b),[])
    def test_invalid(self):
        with self.assertRaises(ValueError):decode({})
