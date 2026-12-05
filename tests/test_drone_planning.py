import math
import unittest
from modules.drone_planning import (
    Polygon, Sector, Rule, Region, Segment, closest_distance,
    review_candidate, offset_follow_candidate,
)


def box(x0=-1,x1=1,z0=-1,z1=1):
    return Polygon(((x0,z0),(x1,z0),(x1,z1),(x0,z1)))


def review(path, regions=(), crew=()):
    return review_candidate(path, regions, crew, policy_revision="set-v1",
                            crew_revision="crew-v1", clearance=.25)


class GeometryTests(unittest.TestCase):
    def test_crossing_between_outside_endpoints(self):
        r = Region("crew",box(),{Rule.NO_ENTRY})
        s = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
        self.assertTrue(r.hits(s))
        self.assertEqual(review([s],[r]).status,"blocked")

    def test_altitude_and_time(self):
        r = Region("crew",box(),{Rule.NO_ENTRY},height=(0,2),active=(4,6))
        self.assertFalse(r.hits(Segment("drone",4,6,(-2,3,0),(2,3,0))))
        self.assertFalse(r.hits(Segment("drone",0,2,(-2,1,0),(2,1,0))))
        self.assertTrue(r.hits(Segment("drone",4,6,(-2,1,0),(2,1,0))))

    def test_wraparound_wedge(self):
        s = Sector((0,0),340,40,5)
        self.assertTrue(s.contains((0,-3)))
        self.assertFalse(s.contains((0,3)))
        r = Region("wedge",s,{Rule.NO_ENTRY})
        self.assertTrue(r.hits(Segment("drone",0,1,(-2,0,-3),(2,0,-3))))

    def test_annular_hole_and_tangent(self):
        r = Region("ring",Sector((0,0),0,360,5,3),{Rule.NO_ENTRY})
        self.assertFalse(r.hits(Segment("drone",0,1,(-1,0,0),(1,0,0))))
        self.assertTrue(r.hits(Segment("drone",0,1,(-7,0,5),(7,0,5))))

    def test_concave_polygon(self):
        p = Polygon(((0,0),(4,0),(4,1),(1,1),(1,4),(0,4)))
        self.assertTrue(p.contains((.5,3)))
        self.assertFalse(p.contains((2,2)))

    def test_self_intersection_rejected(self):
        with self.assertRaises(ValueError):
            Polygon(((0,0),(3,2),(0,3),(2,0)))

    def test_boundary_is_restricted(self):
        r = Region("crew",box(),{Rule.NO_ENTRY})
        self.assertTrue(r.hits(Segment("drone",0,2,(-2,0,1),(2,0,1))))

    def test_scope(self):
        r = Region("crew",box(),{Rule.NO_ENTRY},camera_ids={"other"})
        self.assertFalse(r.hits(Segment("drone",0,2,(-2,0,0),(2,0,0))))


class PlanningTests(unittest.TestCase):
    def test_transit_vs_shooting(self):
        r = Region("crew",box(),{Rule.NO_OPERATE,Rule.NO_SHOOT_FROM})
        transit = Segment("drone",0,2,(-2,0,0),(2,0,0),False,False)
        self.assertEqual(review([transit],[r]).status,"provisional")
        shooting = Segment("drone",0,2,(-2,0,0),(2,0,0))
        self.assertEqual(len(review([shooting],[r]).violations),2)

    def test_simultaneous_crossing(self):
        a = Segment("drone",0,2,(-2,0,0),(2,0,0))
        b = Segment("other",0,2,(0,0,-2),(0,0,2))
        later = Segment("other",3,5,(0,0,-2),(0,0,2))
        self.assertAlmostEqual(closest_distance(a,b),0)
        self.assertIsNone(closest_distance(a,later))
        self.assertEqual(review([a],crew=[b]).status,"blocked")
        self.assertEqual(review([a],crew=[later]).status,"provisional")

    def test_protected_view_is_unresolved_not_approved(self):
        r = Region("protected",box(),{Rule.NO_VISIBILITY})
        s = Segment("drone",0,1,(-5,0,0),(-4,0,0))
        result = review([s],[r])
        self.assertEqual(result.status,"provisional")
        self.assertIn("view_policy:protected",result.unresolved)
        self.assertIn("director_approval",result.unresolved)

    def test_offset_candidate_distance_and_continuity(self):
        path = offset_follow_candidate("drone",[(0,(0,0,0)),(2,(3,0,4)),
                                                 (3,(3,0,5))],(0,2,1))
        self.assertEqual(path[0].start,(0,2,1))
        self.assertEqual(path[0].end,path[1].start)
        self.assertAlmostEqual(review(path).distance,6)

    def test_gap_is_blocked(self):
        a = Segment("drone",0,1,(0,0,0),(1,0,0))
        b = Segment("drone",2,3,(1,0,0),(2,0,0))
        self.assertEqual(review([a,b]).status,"blocked")

    def test_invalid_time_and_nonfinite(self):
        with self.assertRaises(ValueError):
            Segment("drone",1,1,(0,0,0),(1,0,0))
        with self.assertRaises(ValueError):
            Segment("drone",0,1,(math.nan,0,0),(1,0,0))
        with self.assertRaises(ValueError):
            Sector((0,0),0,0,1)


if __name__ == "__main__":
    unittest.main()
