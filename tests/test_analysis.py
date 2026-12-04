import unittest
from noesis.analysis import analyze_csv


class DataTests(unittest.TestCase):
    def test_pair_and_missing(self):
        r = analyze_csv("age,score\n1,2\n2,4\n3,6\n4,")
        self.assertEqual(r["columns"][1]["missing"], 1)
        self.assertEqual(r["series"]["score"][-1], None)
        self.assertAlmostEqual(r["association"]["slope"], 2)
        self.assertEqual(r["association"]["n"], 3)

    def test_invalid(self):
        for text in ("a,a\n1,2","a,b\n1,2,3", "text\nhello"):
            with self.assertRaises(ValueError):
                analyze_csv(text)

