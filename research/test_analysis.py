import unittest
from analyze import parse, present, vote, wilson


class Votes(unittest.TestCase):
    def test_quorum(self):
        self.assertIsNone(vote([100, 100, None, None], 3))
        self.assertEqual(vote([100, 100, 100, None], 3), 100)
        self.assertIsNone(vote([100, 100, 100, 200], 4))
        self.assertEqual(vote([0, 0, 0, 0], 4), 0)

    def test_parser(self):
        self.assertIsNone(parse("net 12.00"))
        self.assertEqual(parse("$12.00"), 1200)
        self.assertEqual(present("12.00 12.000 $3,000.02"), {1200, 300002})

    def test_interval(self):
        self.assertEqual(wilson(0, 0), ("", ""))
        self.assertEqual(wilson(0, 100)[0], 0)


if __name__ == "__main__":
    unittest.main()
