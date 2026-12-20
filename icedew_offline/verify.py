"""重建縮減資料可驗證的規則，保留原始 plan 的雜湊限制。"""
import argparse
import itertools
import json
from pathlib import Path
import tomllib

if __package__:
    from . import carlotta_core, lupa_core, qingxiao_preview
else:
    import carlotta_core, lupa_core, qingxiao_preview

MODES = {
    'carlotta': ['冰露油亮', '關閉', '沿用舊版', '冰露均光'],
    'lupa': ['沿用舊版', '關閉', '油亮', '濕潤', '汗珠', '珍珠', '自然油亮',
             '絲滑油亮', '鏡面油亮', '晶潤油亮', '凝露油亮', '柔露油亮',
             '霧露油亮', '冰露油亮', '冰露均光'],
}


def load(name):
    return json.loads(Path(__file__).with_name(name + '.json').read_text(encoding='utf8'))


def check_rows(name, rows):
    axes = ((range(-1, 13), (-1, 0), (0, 1)) if name == 'lupa'
            else (range(2), range(4), range(2)))
    remaining = set(itertools.product(*axes))
    for row in rows:
        key = tuple(row[:3])
        if (len(row) != 4 or row[-1] is not True
                or any(type(x) is not int for x in key) or key not in remaining):
            raise ValueError(f'{name} 矩陣異常或重複：{row}')
        remaining.remove(key)
    if remaining:
        raise ValueError(f'{name} 缺少組合：{sorted(remaining)}')


def verify(name, d):
    core = {'carlotta': carlotta_core, 'lupa': lupa_core}[name]
    p = d['profile']
    mode, sync, _ = p['controls']
    if d['choices'][mode] != MODES[name] or d['choices'][sync] != ['关闭', '开启']:
        raise ValueError(f'{name} 選項順序或內容異動')
    if p['verified_global_sync'] is not (name == 'carlotta'):
        raise ValueError(f'{name} 同步範圍異動')
    inventory = core.scan(d)
    rules = core.build_rules(p, inventory, allow_global=name == 'carlotta')
    rendered = core.render(rules)
    parsed = tomllib.loads(rendered)
    # Python 的一般相等比較會混同 False、0、0.0。
    baseline = json.dumps({'finish': d['rules']}, sort_keys=True)
    if rules != d['rules'] or json.dumps(parsed, sort_keys=True) != baseline:
        raise ValueError(f'{name} 規則與快照不同')
    check_rows(name, d['matrix'])
    body = set(p['body'])
    options = d['options']
    rows = []

    def selected(style, face):
        condition = f"{mode} is {style} and {sync} is {d['choices'][sync][face]}"
        matches = {k: v for k, v in parsed['finish'].items() if v['when'] == condition}
        expected = {}
        if style == '冰露均光':
            key = p['prefix'] + ('_Sync' if face else '_Body')
            expected[key] = d['rules'][key]
        if matches != expected:
            raise ValueError(f'{name} 條件異動：{condition}')
        return matches

    if name == 'lupa':
        for slot, sandals, face, _ in d['matrix']:
            visible = set(options['Clothingoptions'][str(slot)]['show'])
            if sandals == 0:
                visible.update(options['Sandals']['on']['show'])
            active = selected('冰露均光', face)
            targets = set(next(iter(active.values()))['on'])
            if targets != (body | set(p['face']) if face else body):
                raise ValueError('露帕同步目標異動')
            rows.append(dict(key=[slot, sandals, face], rules=list(active),
                             targets=sorted(targets), show_hits=sorted(visible & targets)))
            expected = {'Body'} if slot == -1 else {'Body 3/Body NoNipples'}
            if not visible <= inventory.keys() or visible & targets != expected:
                raise ValueError(f'露帕顯示異動：{slot}, {sandals}, {face}')
    else:
        # 自行枚舉已知選項，保留舊矩陣的二值欄位歧義。
        for shoe, part in [('裸足', 'Part 1.002'), ('高跟鞋', 'Part 1.003')]:
            visible = set(options['鞋子'][shoe]['show'])
            if not visible <= inventory.keys() or body & visible != {part}:
                raise ValueError(f'珂萊塔顯示異動：{shoe}')

            for index, style in enumerate(d['choices'][mode]):
                for face in range(2):
                    active = selected(style, face)
                    targets = next(iter(active.values())).get('on') if active else []
                    if active and (targets != (None if face else p['body'])):
                        raise ValueError('珂萊塔同步目標異動')
                    hits = None if targets is None else sorted(visible.intersection(targets))
                    rows.append(dict(key=[shoe, index, face], rules=list(active),
                                     targets=targets, show_hits=hits))
    return rendered, rows


def review_qingxiao(q):
    pieces = q['pieces']
    if len(pieces) != 43 or any(
        type(piece['id']) is not int or piece['id'] != i or not piece['label'].strip()
        or piece['decision'] != 'review' for i, piece in enumerate(pieces)
    ):
        raise ValueError('qingxiao 部件清冊異動')
    if q['material_masks'] is not None or q['uv_overlap'] is not None:
        raise ValueError('新增材質或 UV 證據需另行審查')
    if not {'OilStrength', 'OilStyle'} <= set(q['controls']):
        raise ValueError('既有油光控制項異動')
    result = qingxiao_preview.preview(q, load('qingxiao_review'))
    return (f"qingxiao: 43 review, 0 approved, {result['status']} (ID 21 skin mask pending), "
            f"{len(result['unknown_with_overlap'])} UV0 hits in prior review set, 18 explicit references in 14 groups, 25 unspecified")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview', action='store_true', help='只輸出清宵預覽 JSON')
    args = parser.parse_args()
    for character in MODES:
        data = load(character)
        verify(character, data)
        if not args.preview:
            print(character, len(data['matrix']), 'reduced baseline rows OK')
    q = load('qingxiao')
    summary = review_qingxiao(q)
    if args.preview:
        print(json.dumps(qingxiao_preview.preview(q, load('qingxiao_review')),
                         ensure_ascii=False, indent=2))
    else:
        print(summary)
