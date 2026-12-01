"""Executable checks of plan-body-specs.md (sections 1, 2, 3, 4, 6, 8)."""

import unittest

import reference_geometry as g


class StraightRW(unittest.TestCase):  # spec 1
    def test_areas_by_quarter(self):
        poly, opposite = g.rw_polygon([(1000, 200), (1000, 500), (1000, 1200)], 15)
        self.assertEqual({round(p[0], 6) for p in opposite}, {1015.0})
        a = g.area(g.clip_convex(poly, g.rect(800, 1600, 0, 800))) / 1e4
        b = g.area(g.clip_convex(poly, g.rect(800, 1600, 800, 1600))) / 1e4
        self.assertAlmostEqual(a, 0.900, places=3)
        self.assertAlmostEqual(b, 0.600, places=3)
        self.assertAlmostEqual(a + b, 1.500, places=3)


class Mitre(unittest.TestCase):  # spec 2
    def setUp(self):
        self.poly, self.opposite = g.rw_polygon([(1000, 0), (1000, 400), (1100, 700)], 15)

    def test_opposite_vertices(self):
        for got, want in zip(self.opposite, [(1015.0, 0.0), (1015.0, 397.566), (1114.230, 695.257)]):
            self.assertAlmostEqual(got[0], want[0], places=3)
            self.assertAlmostEqual(got[1], want[1], places=3)

    def test_areas(self):
        self.assertAlmostEqual(g.area(self.poly), 10706.9, places=1)
        self.assertAlmostEqual(g.area(g.clip_convex(self.poly, g.rect(0, 2000, 0, 400))), 6001.0, places=1)
        self.assertAlmostEqual(g.area(g.clip_convex(self.poly, g.rect(0, 2000, 400, 800))), 4705.9, places=1)


class Stacks(unittest.TestCase):  # specs 3 and 4
    def test_readable_rotations(self):
        for bearing, want in [(0, 90), (90, 0), (180, 90), (270, 0), (135, 315), (225, 45)]:
            self.assertAlmostEqual(g.readable_rotation(bearing), want)

    def test_distance_nearest_the_line(self):
        rot = g.readable_rotation(0)
        self.assertEqual(g.stack_top_to_bottom(rot, (-1, 0), ["distance", "bearing"]), ["bearing", "distance"])
        self.assertEqual(g.stack_top_to_bottom(rot, (1, 0), ["distance", "bearing"]), ["distance", "bearing"])

    def test_operator_farthest_either_side(self):
        rows = ["PLAN 123 4567", "15 P/L R/W", "(OPERATOR)"]
        for outward, far in [((-1, 0), 0), ((1, 0), -1)]:
            order = g.stack_top_to_bottom(90, outward, rows)
            self.assertEqual(order[far], "(OPERATOR)")


class ScaleFactor(unittest.TestCase):  # spec 6
    def test_csf(self):
        self.assertAlmostEqual(g.combined_scale_factor(440000, 5600000, 800), 0.999521, places=6)
        self.assertAlmostEqual(g.combined_scale_factor(500000, 5600000, 0), 0.999602, places=6)


class RegistrationOrder(unittest.TestCase):  # spec 8
    def test_order(self):
        plans = ["2420746", "9023138", "2825 RS", "0821283", "9120463", "2021060"]
        self.assertEqual(sorted(plans, key=g.registration_sort_key),
                         ["2825 RS", "9023138", "9120463", "0821283", "2021060", "2420746"])


class RoadAllowanceEnds(unittest.TestCase):  # spec 10
    def test_boundary_stops_at_allowance_and_distance_ties_to_posted_line(self):
        west_line = ((0, 0), (0, 1600))
        east_line = ((1600, 0), (1600, 1600))
        posted_west = ((-20.12, 0), (-20.12, 1600))
        poly, ties = g.rw_between_lines((0, 500), 90, 15, west_line, east_line, posted_west)
        xs = sorted(round(p[0], 6) for p in poly)
        self.assertEqual(xs, [0.0, 0.0, 1600.0, 1600.0])
        self.assertAlmostEqual(g.area(poly) / 1e4, 2.400, places=3)
        self.assertAlmostEqual(ties[0], 1620.12, places=2)
        self.assertAlmostEqual(ties[1], 1620.12, places=2)

    def test_end_carried_across_the_east_allowance_is_detected(self):
        poly, _ = g.rw_between_lines((0, 500), 90, 15, ((0, 0), (0, 1)), ((1600, 0), (1600, 1)))
        drafted_end = (1645.0, 500.0)
        self.assertAlmostEqual(drafted_end[0] - poly[1][0], 45.00, places=2)


if __name__ == "__main__":
    unittest.main()
