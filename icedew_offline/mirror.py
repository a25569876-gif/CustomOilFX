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


def _positive_area(a, b):
    """非退化凸三角形在每條邊的法向量上均須有正長度交集。"""
    for triangle in (a, b):
        for (x, y), (u, v) in combinations(triangle, 2):
            dx, dy = y - v, u - x
            left = [s*dx + t*dy for s, t in a]
            right = [s*dx + t*dy for s, t in b]
            if max(left) <= min(right) or max(right) <= min(left):
                return False
    return True


def intersection_stats(triangles):
    """統計單一材質的 UV 三角形，保留輸入二進位座標的精確值。"""
    unique = set()
    scale = 1
    for triangle in triangles:
        points = tuple(tuple(p) for p in triangle)
        if len(points) != 3 or any(len(p) != 2 for p in points):
            raise ValueError('需要三個 UV 角點')
        for point in points:
            for n in point:
                if type(n) not in (float, int) or (type(n) is float and not isfinite(n)):
                    raise ValueError('UV 必須為有限數值')
                # int 和 float 的分母均為 2 的冪，最大值即公分母。
                scale = max(scale, n.as_integer_ratio()[1])
        unique.add(tuple(sorted(points)))

    def integer(n):
        numerator, denominator = n.as_integer_ratio()
        return numerator * (scale // denominator)

    boxes = []
    for points in unique:
        tri = tuple((integer(x), integer(y)) for x, y in points)
        (x, y), (u, v), (s, t) = tri
        if (u-x)*(t-y) == (v-y)*(s-x):
            continue
        boxes.append((x, s, min(y, v, t), max(y, v, t), tri))

    active = []
    involved = set()
    candidates = hits = 0
    for box in sorted(boxes):
        xmin, _, ymin, ymax, tri = box
        active = [other for other in active if other[1] > xmin]
        for _, _, low, high, previous in active:
            if high <= ymin or ymax <= low:
                continue
            candidates += 1
            if _positive_area(previous, tri):
                hits += 1
                involved.update((previous, tri))
        active.append(box)
    return dict(unique=len(unique), degenerate=len(unique)-len(boxes),
                nondegenerate=len(boxes), aabb_pairs=candidates,
                positive_pairs=hits, involved=len(involved))
