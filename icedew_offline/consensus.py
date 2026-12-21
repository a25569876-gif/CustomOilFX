"""合成 UV 分區稽核。只讀明確標註，不讀色彩或 alpha。"""
from itertools import product
import json

SLOTS = tuple(product(('A', 'B', 'C'), ('left', 'right')))


def classify(owners, evidence):
    """同一分區的所有覆蓋組都必須逐配色、逐側提供獨立標記。"""
    issues = []
    labels = set()
    materials = set()
    if not owners or len(set(owners)) != len(owners):
        issues.append('invalid_owners')
    for owner in owners:
        group = evidence.get(owner) or {}
        if group.get('degenerate') is not False:
            issues.append(f'{owner}:degenerate_or_unknown')
        if group.get('mirror_confirmed') is not True:
            issues.append(f'{owner}:mirror_unconfirmed')
        samples = group.get('samples') or {}
        if samples.keys() != set(SLOTS):
            issues.append(f'{owner}:incomplete_slots')
        for variant, side in SLOTS:
            row = samples.get((variant, side)) or {}
            key = f'{owner}/{variant}/{side}'
            if row.get('orientation_confirmed') is not True:
                issues.append(key + ':orientation')
            material = row.get('material')
            if (row.get('material_confirmed') is not True
                    or not isinstance(material, str) or not material.strip()):
                issues.append(key + ':material')
            else:
                materials.add(material)
            label = row.get('label')
            if label not in ('skin', 'non_skin'):
                issues.append(key + ':mixed_or_unknown')
            else:
                labels.add(label)
    if len(materials) > 1:
        issues.append('material_conflict')
    if len(labels) > 1:
        issues.append('class_conflict')
    return dict(label=None if issues else labels.pop(), issues=issues)


def evaluate(regions, evidence, reference, candidate):
    """regions 將每個合成格映射到完整覆蓋組清單。reference 是獨立真值。"""
    cells = set(regions)
    if not cells or cells != reference.keys() or not set(candidate) <= cells:
        raise ValueError('分區、參考或候選格域不符')
    if any(label not in ('skin', 'non_skin') for label in reference.values()):
        raise ValueError('缺少獨立合成真值')
    results = {cell: classify(owners, evidence) for cell, owners in regions.items()}
    skin = {cell for cell in cells if reference[cell] == 'skin'}
    active = set(candidate)
    allowed = {cell for cell in cells if results[cell]['label'] == 'skin'}
    blocked = {cell for cell in cells if results[cell]['issues']}
    for cell, result in results.items():
        result.update(active=cell in active, reference=reference[cell],
                      lost=cell in skin and cell not in active,
                      leak=cell in active and cell not in skin)
    covered = len(active & skin)
    lost = len(skin - active)
    leaks = len(active - skin)
    unsafe = len(active - allowed)
    if blocked or not skin or not (cells - skin):
        status = 'BLOCKED'
    elif not covered or lost or leaks or unsafe or allowed != skin:
        status = 'FAIL'
    else:
        status = 'PASS'
    return dict(scope='synthetic', status=status, decision='review', regions=results,
                blocked=len(blocked), unsafe_active=unsafe, skin=len(skin), non_skin=len(cells - skin),
                covered=covered,
                lost=lost, loss_rate=lost/len(skin) if skin else None,
                leaks=leaks, leak_rate=leaks/len(cells-skin) if cells-skin else None)


def sample(label):
    return dict(degenerate=False, mirror_confirmed=True, samples={
        slot: dict(label=label, material='M', orientation_confirmed=True,
                   material_confirmed=True) for slot in SLOTS})


if __name__ == '__main__':
    # 兩個皮膚格、一個非皮膚格。第二格由兩組鏡像面共同覆蓋。
    regions = {'a': ['u'], 'b': ['u', 'v'], 'c': ['w']}
    evidence = {'u': sample('skin'), 'v': sample('skin'), 'w': sample('non_skin')}
    truth = dict(a='skin', b='skin', c='non_skin')
    reports = {name: evaluate(regions, evidence, truth, mask) for name, mask in
               [('full', 'ab'), ('partial', 'a'), ('spill', 'abc'), ('empty', '')]}
    evidence['v']['samples']['C', 'right']['label'] = 'non_skin'
    reports['conflict'] = evaluate(regions, evidence, truth, 'ab')
    print(json.dumps(reports, indent=2))
