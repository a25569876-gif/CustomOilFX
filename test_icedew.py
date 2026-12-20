"""冰露均光離線比對規約。僅使用合成代號，不含角色快照。"""
from itertools import product
import unittest

from body_mask import envelope, sample_grid


def compare_existing(before, after, expected):
    """鍵為選項組合，值為該組的可比輸出摘要。"""
    if not before or before.keys() != expected or after.keys() != expected:
        raise ValueError("組合缺漏或多出未預期組合")
    for key in expected:
        if not before[key] or after[key] != before[key]:
            raise ValueError(f"缺少摘要或既有輸出變動：{key}")


def compare_lupa(before, after, original, options):
    # 新選項獨立檢查，不將其列為第 15 套已驗收服裝。
    compare_existing(before, after, set(product(range(14), range(2), range(2))))
    if options[:14] != original:
        raise ValueError("既有選項順序或內容改變")
    if len(options) != 15 or options[14] != "冰露均光" or options.count("冰露均光") != 1:
        raise ValueError("冰露均光須唯一且位於索引 14")


class SnapshotContract(unittest.TestCase):
    def test_lupa_existing_and_index(self):
        options = [f"合成{i}" for i in range(14)] + ["冰露均光"]
        baseline = {(i, j, k): f"合成{i}-{j}-{k}"
                    for i in range(14) for j in range(2) for k in range(2)}
        self.assertEqual(len(baseline), 56)
        compare_lupa(baseline, baseline.copy(), options[:14], options)
        for key in baseline:
            changed = baseline.copy()
            changed[key] = "異動"
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare_lupa(baseline, changed, options[:14], options)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                compare_lupa(baseline, changed, options[:14], options)
        for invalid in (options[:-1], options[:14][::-1] + options[14:], ["冰露均光"] + options[1:]):
            with self.assertRaises(ValueError):
                compare_lupa(baseline, baseline, options[:14], invalid)

    def test_independent_reference(self):
        # 珂萊塔 RC2 須另取自己的組合清冊，不能套用露帕的 56 組。
        reference = {"合成甲": "甲", "合成乙": "乙"}
        compare_existing(reference, reference.copy(), set(reference))
        for result in ({}, dict(reference, 合成丙="丙"), dict(reference, 合成乙="甲")):
            with self.assertRaises(ValueError):
                compare_existing(reference, result, set(reference))


class MixedMaterial(unittest.TestCase):
    def test_shared_uv(self):
        # qingxiao 待查情境。模擬共用一格與完全重疊，並交換部件順序。
        skin = [(0, 0), (1, 0), (0, 1)]
        for piece, full, reverse in product(("衣物", "飾品", "未知"), (False, True), (False, True)):
            other = skin if full else [(0, 0), (2, 0), (2, 1)]
            parts = [("candidate", skin), (piece, other)]
            if reverse:
                parts.reverse()
            runs = [{"at": [3 * i, 3], "piece": name}
                    for i, (name, _) in enumerate(parts)]
            doc = {"schema": "synthetic-grid-1", "size": 4,
                   "mesh": {"main": {"component": {"0": {"runs": runs}}}},
                   "uv0_cells": parts[0][1] + parts[1][1]}
            with self.subTest(piece=piece, full=full, reverse=reverse):
                grid = sample_grid(doc)
                for stage in (grid, envelope(grid)):
                    active = {(x, y) for y, row in enumerate(stage)
                              for x, value in enumerate(row) if value}
                    self.assertEqual(active, set(skin) - set(other))
