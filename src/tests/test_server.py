import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import SCENARIOS, messages


class MessagesTest(unittest.TestCase):
    def test_surface_and_model_are_consistent(self):
        for scenario in SCENARIOS:
            sequence = messages(scenario)
            self.assertEqual([m["version"] for m in sequence], ["1.0"] * 3)
            ids = [next(iter({k for k in m if k != "version"})) for m in sequence]
            self.assertEqual(
                ids, ["createSurface", "updateComponents", "updateDataModel"]
            )
            self.assertEqual(
                sequence[2]["updateDataModel"]["value"], SCENARIOS[scenario]
            )
            self.assertTrue(
                any(
                    c["id"] == "root"
                    for c in sequence[1]["updateComponents"]["components"]
                )
            )

    def test_unknown_scenario_rejected(self):
        with self.assertRaises(KeyError):
            messages("missing")


if __name__ == "__main__":
    unittest.main()
