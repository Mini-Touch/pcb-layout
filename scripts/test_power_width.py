"""Run with python -B skills/pcb-layout/scripts/test_power_width.py."""
from collections import defaultdict
import unittest

from power_width import unique_span


def span(links, start=1, end=3, vias=()):
    edges = defaultdict(list)
    for i, (a, b) in enumerate(links):
        edges[(a, 0)].append(((b, 0), i))
        edges[(b, 0)].append(((a, 0), i))
    path = unique_span(edges, {(v, 0) for v in vias}, (start, 0), (end, 0))
    return [t for _, _, t in path]


class SpanTests(unittest.TestCase):
    def test_junction_endpoints(self):
        links = [(0, 1), (1, 2), (2, 3), (3, 4), (1, 5), (3, 6)]
        self.assertEqual(span(links, vias=[1, 3]), [1, 2])
        self.assertEqual(span(links, 3, 1), [2, 1])

    def test_intermediate_boundaries(self):
        for links, vias in [([(1, 2), (2, 3)], [2]), ([(1, 2), (2, 3), (2, 4)], [])]:
            with self.assertRaises(ValueError):
                span(links, vias=vias)

    def test_ambiguous_or_missing(self):
        for links in [[(1, 3), (1, 3)], [(1, 2), (2, 3), (3, 1)],
                      [(1, 2), (2, 4), (4, 1)], [(1, 2)], []]:
            with self.assertRaises(ValueError):
                span(links)
        with self.assertRaises(ValueError):
            span([(1, 2)], end=1)


if __name__ == '__main__':
    unittest.main()
