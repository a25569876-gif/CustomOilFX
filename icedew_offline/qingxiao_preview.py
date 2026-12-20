"""清宵隔離版唯讀預覽。只列既有層和待查部件，不輸出 Finish。"""

MODES = ('冰露油亮', '關閉', '沿用舊版', '冰露均光')


def active_layers(mode, style, strength):
    """強度只做範圍檢查，不參與選層。"""
    if (mode not in MODES or type(style) is not int or not 0 <= style <= 7
            or type(strength) not in (float, int) or not 0 <= strength <= 10):
        raise ValueError('清宵控制值超出已知範圍')
    legacy = style if mode == '沿用舊版' and style else None
    return legacy, mode == '冰露油亮'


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
        'status': 'BLOCKED', 'approved': [],
        'review_only': [21], 'variants_to_review': review['diffuse_variants'],
        'distinct_materials': sorted(distinct), 'unknown_materials': unknown,
        'unknown_with_overlap': sorted(hits - distinct),
        'pairwise_uv0': overlaps,
        'existing_layers': {mode: [active_layers(mode, style, 0) for style in range(8)]
                            for mode in MODES},
    }
