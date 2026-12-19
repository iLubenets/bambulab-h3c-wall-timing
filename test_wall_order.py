import unittest
import itertools
from wall_order import propose, choose, schedule_counts
from check_example import read

class OrderTest(unittest.TestCase):
    def test_orders(self):
        for row in itertools.permutations((1,7,9)):
            for length in range(8,41,2):
                block=[row,row[::-1]]*(length//2)
                for target in (row[0], row[-1]):
                    alt=propose(block,target)
                    self.assertEqual(alt[0],block[0])
                    self.assertEqual(alt[-1],block[-1])
                    self.assertEqual(schedule_counts(alt),schedule_counts(block))
                    self.assertTrue(all(v[1]==target for v in alt[2:-2]))
                    self.assertTrue(all(sorted(v)==sorted(row) for v in alt))
                self.assertIsNone(propose(block,row[1]))

    def test_refusals(self):
        for block in ([],[(1,2)]*10,[(1,2,3)]*10,[(1,2,3),(3,2,1)]*4+[(1,2,3)]):
            self.assertIsNone(propose(block,1))

    def test_guardrails(self):
        auto=[(1,2,3),(3,2,1)]*5
        alt=propose(auto,1)
        intervals={1:([1,50,1,50],[23,24,23,24]),2:([5,6],[1,30])}
        self.assertEqual(choose(auto,alt,1,[],[50,50],intervals),alt)
        self.assertEqual(choose(auto,alt,1,[],[50,50.001],intervals),auto)
        self.assertEqual(choose(auto,alt,1,[2],[50,49],intervals),auto)
        self.assertEqual(choose(auto,alt,1,[3],[50,49],intervals),auto)
        broken=alt.copy()
        broken[2]=broken[1]
        self.assertEqual(choose(auto,broken,1,[],[50,49],intervals),auto)

    def test_studio(self):
        a,b=[read(s) for s in ('auto','priority-1')]
        self.assertEqual(propose(a[1],1),b[1])
        self.assertEqual([r[3] for r in a[0]], [r[3] for r in b[0]])

if __name__=='__main__':
    unittest.main()
