"""小型合成樣本的同材質鏡像分組。只診斷，不核准遮罩。"""
from collections import defaultdict
from itertools import combinations, permutations
from math import dist, isfinite


def _residual(a, b):
    # 保留每一角的 UV 和位置關聯，重複 UV 也須一對一。
    return min(
        max(dist((-x, y, z), pos) for (_, (x, y, z)), (_, pos) in zip(a, order))
        for order in permutations(b)
        if all(u == v for (u, _), (v, _) in zip(a, order))
    )


def _overlap(a, b):
    # 分離軸檢查，邊界接觸亦列待查。退化線段另需座標軸。
    axes = [(1, 0), (0, 1)]
    for triangle in (a, b):
        axes.extend((y - v, u - x) for (x, y), (u, v) in combinations(triangle, 2))
    for dx, dy in axes:
        left = [x*dx + y*dy for x, y in a]
        right = [x*dx + y*dy for x, y in b]
        if max(left) < min(right) or max(right) < min(left):
            return False
    return True


def simulate(triangles):
    """輸入 (獨立面編號, 材質, 分類, 三個 (UV, XYZ) 角)，輸出逐組診斷。"""
    groups = defaultdict(list)
    seen = set()
    for index, material, label, corners in triangles:
        if type(index) is not int or index in seen or index < 0:
            raise ValueError('面編號重複或無效')
        seen.add(index)
        corners = tuple((tuple(uv), tuple(pos)) for uv, pos in corners)
        if len(corners) != 3 or any(
            len(uv) != 2 or len(pos) != 3 or
            not all(type(n) in (int, float) and isfinite(n) for n in uv + pos)
            for uv, pos in corners
        ):
            raise ValueError('角點資料無效')
        key = tuple(sorted(uv for uv, _ in corners))
        groups[key].append((index, material, label, corners))

    risks = set()
    for a, b in combinations(groups, 2):
        if _overlap(a, b):
            risks.update((a, b))
    report = []
    for uv, rows in groups.items():
        issues = []
        residual = None
        if len(rows) != 2:
            issues.append('not_pair')
        else:
            residual = _residual(rows[0][3], rows[1][3])
            if residual > 1e-4:
                issues.append('not_mirror')
        material = rows[0][1]
        if not isinstance(material, str) or not material.strip() or any(
                row[1] != material for row in rows):
            issues.append('material_unconfirmed')
        labels = [row[2] for row in rows]
        if any(label not in ('skin', 'non_skin') for label in labels):
            issues.append('unknown')
        if 'skin' in labels and 'non_skin' in labels:
            issues.append('conflict')
        if uv in risks:
            issues.append('extra_overlap')
        (x, y), (u, v), (s, t) = uv
        if (u-x)*(t-y) == (v-y)*(s-x):
            issues.append('degenerate_uv')
        report.append(dict(ids=sorted(row[0] for row in rows), residual=residual,
                           consistent_class=None if issues else labels[0],
                           issues=issues, decision='review'))
    return report
