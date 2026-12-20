"""清宵隔離版唯讀預覽。只列既有層和待查部件，不輸出 Finish。"""

import json
from pathlib import Path

MODES = ('冰露油亮', '關閉', '沿用舊版', '冰露均光')


def active_layers(mode, style, strength):
    """強度只做範圍檢查，不參與選層。"""
    if (mode not in MODES or type(style) is not int or not 0 <= style <= 7
            or type(strength) not in (float, int) or not 0 <= strength <= 10):
        raise ValueError('清宵控制值超出已知範圍')
    legacy = style if mode == '沿用舊版' and style else None
    return legacy, mode == '冰露油亮'


def check_audit(review, audit):
    groups = audit['explicit_groups']
    ids = [i for group in groups for i in group]
    if (audit['source_sha256'] != review['source_sha256']
            or len(groups) != 14 or not all(groups)
            or any(type(i) is not int or not 0 <= i < 43 for i in ids)
            or len(ids) != 18 or len(set(ids)) != 18
            or any([i] not in groups for i in (21, 27, 28))):
        raise ValueError('顯式材質分組或來源異常')
    counts = dict(total=0, legacy=0, native=0, neither=0, overlap=0)
    for mode in review['isolated_modes']:
        for style in [0, *review['legacy_styles']]:
            for strength in range(11):
                legacy, native = active_layers(mode, style, strength)
                counts['total'] += 1
                counts['legacy'] += legacy is not None
                counts['native'] += native
                counts['neither'] += legacy is None and not native
                counts['overlap'] += legacy is not None and native
    if counts != audit['existing_counts'] or counts['overlap'] or counts['total'] != 264:
        raise ValueError('既有控制統計異常')
    if audit['id21_square_edges'] != dict(diffuse=[4096]*3, normal=4096,
                                          material=4096, lightmap=256):
        raise ValueError('ID 21 貼圖尺寸異常')
    return dict(explicit_groups=groups, unspecified_ids=sorted(set(range(43)) - set(ids)),
                existing_counts=counts, id21_square_edges=audit['id21_square_edges'],
                runtime_mask_isolation=None)


def preview(q, review):
    if (not q['source_sha256'] or q['source_sha256'] != review['source_sha256']
            or review['review_required'] is not True or len(q['pieces']) != 43
            or any(type(p['id']) is not int or p['id'] != i or p['decision'] != 'review'
                   for i, p in enumerate(q['pieces']))
            or not {'OilStyle', 'OilStrength'} <= set(q['controls'])):
        raise ValueError('清宵來源或審查狀態不符')

    # 固定此版已核對的控制與材質證據，新增綁定必須另審。
    expected = {
        'candidate': 21, 'explicit_material_users': [21], 'diffuse_variants': 3,
        'verified_distinct_material_ids': [27, 28], 'legacy_styles': list(range(1, 8)),
        'strength_range': [0, 10], 'isolated_modes': list(MODES[:3]), 'legacy_gate': MODES[2],
    }
    for key, value in expected.items():
        actual = review[key]
        if (actual != value or type(actual) is not type(value)
                or isinstance(value, list) and any(type(a) is not type(b)
                                                   for a, b in zip(actual, value))):
            raise ValueError(f'清宵摘要異動：{key}')

    audit = json.loads(Path(__file__).with_name('qingxiao_audit.json').read_text(encoding='utf8'))
    static = check_audit(review, audit)
    # 本機去識別量測摘要。雲端沒有原始角點，不重建分類。
    mirror = dict(source='local_summary', pairs=14836, repeated_uv_pairs=22,
                  x_plane=0, tolerance=1e-4, max_residual=7.69e-6,
                  grid_size=1024, occupied=152186, multi_covered=152186,
                  peak=6, extra_overlap_risk=True, alpha_identical=False,
                  decision='review')
    mirror['strict_intersections'] = dict(unique=14836, degenerate=42, nondegenerate=14794,
                                          aabb_pairs=28877, positive_pairs=37, involved=24)
    mirror['centre_histograms'] = {
        '1024': {'2': 152185, '6': 1}, '2048': {'2': 608868}, '4096': {'2': 2436287},
    }
    if review['triangles'] != 2 * mirror['pairs']:
        raise ValueError('ID 21 三角形數與鏡像摘要不符')
    grids = review['uv0_centres']
    if grids.keys() != {'128', '256'}:
        raise ValueError('UV0 解析度缺漏或異動')
    others = set(range(43)) - {21}
    distinct = set(review['verified_distinct_material_ids'])
    unknown = sorted(others - distinct)
    overlaps = {}
    for size, grid in grids.items():
        occupied, counts = grid['occupied'], grid['overlap']
        if (type(occupied) is not int or not 0 < occupied <= int(size)**2
                or counts.keys() != set(map(str, others))
                or any(type(n) is not int or not 0 <= n <= occupied for n in counts.values())):
            raise ValueError(f'UV0 {size} 格數或部件異常')
        overlaps[size] = {i: counts[str(i)] for i in sorted(others) if counts[str(i)]}

    # 任一解析度命中就列出。未命中也不能推定安全，不合計逐對交集。
    hits = set().union(*overlaps.values())
    return {
        'static_audit': static, 'id21_mirror': mirror,
        'status': 'BLOCKED', 'approved': [],
        'review_only': [21], 'variants_to_review': review['diffuse_variants'],
        'distinct_materials': sorted(distinct), 'unknown_materials': unknown,
        'unknown_with_overlap': sorted(hits - distinct),
        'pairwise_uv0': overlaps,
        'existing_layers': {mode: [active_layers(mode, style, 0) for style in range(8)]
                            for mode in MODES},
    }
