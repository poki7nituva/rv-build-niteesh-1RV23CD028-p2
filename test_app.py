import unittest
from app import build_report


class TestReconciliation(unittest.TestCase):
    def setUp(self):
        self.by_rider = {r["rider_id"]: r for r in build_report()}

    def test_rider_totals_and_differences(self):
        expected = {
            "R1": (7199, 8449, 1250),
            "R2": (5447, 5447, 0),
            "R3": (2695, 3046, 351),
            "R4": (2646, 2247, -399),
            "R5": (4296, 4296, 0),
        }
        for rid, (exp, col, diff) in expected.items():
            r = self.by_rider[rid]
            self.assertEqual(r["total_expected"], exp)
            self.assertEqual(r["total_collected"], col)
            self.assertEqual(r["difference"], diff)

    def test_edge_cases_flagged(self):
        self.assertEqual(self.by_rider["R2"]["mismatches"], [])
        self.assertEqual([d["shipment_id"] for d in self.by_rider["R1"]["deduplicated"]], ["SF3005"])
        self.assertEqual([m["shipment_id"] for m in self.by_rider["R1"]["mismatches"]], ["SF3022"])
        self.assertEqual([m["shipment_id"] for m in self.by_rider["R3"]["mismatches"]], ["SF3022", "SF3999"])
        self.assertEqual([m["shipment_id"] for m in self.by_rider["R4"]["mismatches"]], ["SF3003", "SF3007", "SF3023"])
        self.assertEqual([m["shipment_id"] for m in self.by_rider["R5"]["mismatches"]], ["SF3009", "SF3024"])


if __name__ == "__main__":
    unittest.main()
