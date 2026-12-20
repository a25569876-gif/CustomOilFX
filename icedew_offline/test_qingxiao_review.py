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
