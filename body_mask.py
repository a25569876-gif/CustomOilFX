"""只處理合成方格。每個索引對應一個取樣點，不作三角形光柵化。"""
from heapq import heapify, heappop, heappush
from math import isfinite


def sample_grid(doc):
    """同格只要有其他部件就否決。拒絕未知格式、缺段及越界。"""
    if doc.get("schema") != "synthetic-grid-1" or set(doc) != {
        "schema", "mesh", "size", "uv0_cells"
    }:
        raise ValueError("僅接受合成格式")
    size = doc["size"]
    if type(size) is not int or not 2 <= size <= 128 or size & (size - 1):
        raise ValueError("邊長須為 2 到 128 的二次冪")
    cells = doc["uv0_cells"]
    component = doc["mesh"]["main"]["component"]
    if set(component) != {"0"} or not cells:
        raise ValueError("需要單一合成部件群與非空取樣")
    allowed, hazards = set(), set()
    cursor = 0
    for run in component["0"]["runs"]:
        start, length = run["at"]
        if (type(start) is not int or type(length) is not int or start != cursor
                or length <= 0 or length % 3 or start + length > len(cells)):
            raise ValueError("索引範圍不連續或不完整")
        cursor += length
        group = allowed if run["piece"] == "candidate" else hazards
        for x, y in cells[start:cursor]:
            if any(type(v) is not int or not 0 <= v < size for v in (x, y)):
                raise ValueError("取樣越界")
            group.add((x, y))
    if cursor != len(cells):
        raise ValueError("未分類索引")
    return [[int((x, y) in allowed and (x, y) not in hazards)
             for x in range(size)] for y in range(size)]


def envelope(grid, cap=0.25):
    """以多源最短路徑計算環繞八鄰域下不高於原權重的最大斜率受限曲面。"""
    n = len(grid)
    if not n or any(len(row) != n for row in grid):
        raise ValueError("需要非空方格")
    if not 0 < cap <= 1 or any(not isfinite(v) or not 0 <= v <= 1
                               for row in grid for v in row):
        raise ValueError("權重或斜率超出範圍")
    out = [list(row) for row in grid]
    queue = [(v, y, x) for y, row in enumerate(out) for x, v in enumerate(row)]
    heapify(queue)
    while queue:
        v, y, x = heappop(queue)
        if v != out[y][x]:
            continue
        for j in ((y - 1) % n, y, (y + 1) % n):
            for i in ((x - 1) % n, x, (x + 1) % n):
                if v + cap < out[j][i]:
                    out[j][i] = v + cap
                    heappush(queue, (out[j][i], j, i))
    return out
