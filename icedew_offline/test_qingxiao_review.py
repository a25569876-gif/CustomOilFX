"""清宵隔離版離線控制規約，無遊戲寫入。"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / 'qingxiao_review.json').read_text(encoding='utf8'))


def active_layers(mode, style):
    """依本機七層條件推算。冰露均光只作未來候選，尚未啟用。"""
    if mode not in DATA['isolated_modes'] + ['冰露均光'] or style not in range(8):
        raise ValueError('unknown control')
    legacy = mode == DATA['legacy_gate'] and style in DATA['legacy_styles']
    return (style if legacy else None, mode == '冰露油亮')


class QingxiaoReview(unittest.TestCase):
    def test_inventory(self):
        q = json.loads((ROOT / 'qingxiao.json').read_text(encoding='utf8'))
        self.assertEqual(q['source_sha256'], DATA['source_sha256'])
        self.assertEqual([p['id'] for p in q['pieces']], list(range(43)))
        self.assertTrue(all(p['decision'] == 'review' for p in q['pieces']))
        self.assertTrue(DATA['review_required'])

    def test_controls(self):
        for style in range(8):
            self.assertEqual(active_layers('沿用舊版', style), (style or None, False))
            self.assertEqual(active_layers('冰露油亮', style), (None, True))
            for mode in ('關閉', '冰露均光'):
                self.assertEqual(active_layers(mode, style), (None, False))

    def test_coverage(self):
        for size, grid in DATA['uv0_centres'].items():
            counts = grid['overlap']
            self.assertEqual(set(map(int, counts)), set(range(43)) - {21})
            self.assertTrue(0 < grid['occupied'] <= int(size)**2)
            self.assertTrue(all(0 <= v <= grid['occupied'] for v in counts.values()))
            for piece in DATA['verified_distinct_material_ids']:
                self.assertGreater(counts[str(piece)], 0)


class PreviewTests(unittest.TestCase):
    def setUp(self):
        from copy import deepcopy
        from .qingxiao_preview import preview
        self.q = json.loads((ROOT / 'qingxiao.json').read_text(encoding='utf8'))
        self.data = deepcopy(DATA)
        self.preview = preview

    def test_control_matrix(self):
        from .qingxiao_preview import active_layers as select
        report = self.preview(self.q, self.data)
        for mode in ('冰露油亮', '沿用舊版', '關閉', '冰露均光'):
            for style in range(8):
                expected = active_layers(mode, style)
                self.assertEqual(report['existing_layers'][mode][style], expected)
                for strength in (*range(11), .5):
                    self.assertEqual(select(mode, style, strength), expected)

    def test_invalid_controls(self):
        from .qingxiao_preview import active_layers as select
        for style in (-1, 8, True, 1.0, None):
            with self.assertRaises(ValueError):
                select('沿用舊版', style, 0)
        for strength in (-1, 11, False, float('nan'), float('inf'), None):
            with self.assertRaises(ValueError):
                select('冰露均光', 0, strength)
        with self.assertRaises(ValueError):
            select('未知', 1, 0)

    def test_material_partition(self):
        result = self.preview(self.q, self.data)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['approved'], [])
        self.assertEqual(result['review_only'], [21])
        self.assertEqual(result['distinct_materials'], [27, 28])
        self.assertEqual(set(result['unknown_materials']), set(range(43)) - {21, 27, 28})
        self.assertEqual(len(result['unknown_with_overlap']), 33)
        self.assertNotIn(27, result['unknown_with_overlap'])
        self.assertEqual(result['pairwise_uv0']['256'][27], 485)
        self.assertNotIn(9, result['pairwise_uv0']['128'])
        self.assertIn(9, result['unknown_with_overlap'])
        self.assertEqual(self.data, DATA)
        self.assertTrue(all(p['decision'] == 'review' for p in self.q['pieces']))

    def test_unreviewed_changes(self):
        for key, value in [('source_sha256', 'other'), ('review_required', False),
                           ('explicit_material_users', [21, 22]), ('legacy_gate', '關閉'),
                           ('verified_distinct_material_ids', [27, 29]), ('uv0_centres', {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.preview(self.q, dict(DATA, **{key: value}))
        self.q['pieces'][21]['decision'] = 'body'
        with self.assertRaises(ValueError):
            self.preview(self.q, self.data)

    def test_bad_grids(self):
        grid = self.data['uv0_centres']['128']
        for value in (-1, True, 1.0, grid['occupied'] + 1):
            grid['overlap']['9'] = value
            with self.assertRaises(ValueError):
                self.preview(self.q, self.data)
        del grid['overlap']['9']
        with self.assertRaises(ValueError):
            self.preview(self.q, self.data)

    def test_static_audit(self):
        audit = self.preview(self.q, self.data)['static_audit']
        self.assertEqual(audit['explicit_groups'], [
            [4], [9, 10], [11, 12], [13], [14, 15], [16], [21], [25, 26],
            [27], [28], [29], [40], [41], [42]])
        self.assertEqual(len(audit['unspecified_ids']), 25)
        self.assertIsNone(audit['runtime_mask_isolation'])
        self.assertEqual(audit['existing_counts'],
                         dict(total=264, legacy=77, native=88, neither=99, overlap=0))
        self.assertEqual(audit['id21_square_edges']['diffuse'], [4096]*3)

    def test_audit_drift(self):
        from .qingxiao_preview import check_audit
        for field, key, value in [('explicit_groups', 0, [21]), ('explicit_groups', 1, [9, 43]),
                                  ('existing_counts', 'legacy', 70),
                                  ('id21_square_edges', 'lightmap', 4096)]:
            audit = json.loads((ROOT / 'qingxiao_audit.json').read_text(encoding='utf8'))
            audit[field][key] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_audit(DATA, audit)


class MirrorSimulation(unittest.TestCase):
    def pair(self, labels=('skin', 'skin'), uv=((0, 0), (1, 0), (0, 1)), start=0):
        left = list(zip(uv, [(1, 0, 0), (2, 1, 0), (3, 0, 1)]))
        right = [(coord, (-x, y, z)) for coord, (x, y, z) in reversed(left)]
        return [(start, 'm', labels[0], left), (start+1, 'm', labels[1], right)]

    def run_groups(self, rows):
        from .mirror import simulate
        result = simulate(rows)
        self.assertTrue(result)
        for group in result:
            self.assertEqual(group['decision'], 'review')
            if group['issues']:
                self.assertIsNone(group['consistent_class'])
        return result

    def test_same_class(self):
        for label in ('skin', 'non_skin'):
            group, = self.run_groups(self.pair((label, label)))
            self.assertEqual(group['consistent_class'], label)
            self.assertEqual(group['residual'], 0)

    def test_conflict_and_unknown(self):
        for label, reason in [('non_skin', 'conflict'), (None, 'unknown'), ('?', 'unknown')]:
            group, = self.run_groups(self.pair(('skin', label)))
            self.assertIn(reason, group['issues'])

    def test_extra_overlap_between_mirror_pairs(self):
        rows = self.pair() + self.pair(uv=((.1, .1), (.2, .1), (.1, .2)), start=2)
        for group in self.run_groups(rows):
            self.assertIn('extra_overlap', group['issues'])

    def test_repeated_corner_preserves_uv(self):
        rows = self.pair(uv=((0, 0), (0, 0), (1, 0)))
        group, = self.run_groups(rows)
        self.assertEqual(group['residual'], 0)
        self.assertEqual(group['issues'], ['degenerate_uv'])
        b = rows[1][3]
        b[0], b[1] = (b[0][0], b[1][1]), (b[1][0], b[0][1])
        self.assertIn('not_mirror', self.run_groups(rows)[0]['issues'])

    def test_tolerance(self):
        for delta in (7.69e-6, .00011):
            rows = self.pair()
            rows[1][3][0] = ((0, 1), (-3, delta, 1))
            group, = self.run_groups(rows)
            self.assertEqual('not_mirror' in group['issues'], delta > 1e-4)

    def test_material_and_count(self):
        a, b = self.pair()
        for material in (None, 'other'):
            group, = self.run_groups([a, (1, material, *b[2:])])
            self.assertIn('material_unconfirmed', group['issues'])
        for rows in ([a], [a, b, *self.pair(start=2)]):
            self.assertIn('not_pair', self.run_groups(rows)[0]['issues'])
        with self.assertRaises(ValueError):
            self.run_groups([a, a])

    def test_separate_pairs(self):
        rows = self.pair(uv=((0, 0), (.3, 0), (0, .3)))
        rows += self.pair(uv=((.8, .8), (.9, .8), (.8, .9)), start=2)
        self.assertEqual([g['issues'] for g in self.run_groups(rows)], [[], []])


class MirrorSummary(unittest.TestCase):
    def test_local_summary_only(self):
        from .qingxiao_preview import preview
        q = json.loads((ROOT / 'qingxiao.json').read_text(encoding='utf8'))
        result = preview(q, DATA)
        summary = result['id21_mirror']
        self.assertEqual(summary['source'], 'local_summary')
        self.assertEqual(summary['occupied'], summary['multi_covered'])
        self.assertGreater(summary['peak'], 2)
        self.assertFalse(summary['alpha_identical'])
        self.assertEqual(result['approved'], [])
        with self.assertRaises(ValueError):
            preview(q, dict(DATA, triangles=29670))
