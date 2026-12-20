"""冰露均光縮減快照回歸與獨立合成測試。"""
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


class ReducedRegression(unittest.TestCase):
    def test_snapshots(self):
        from icedew_offline.verify import load, verify
        for name, index in [('carlotta', 3), ('lupa', 14)]:
            d = load(name)
            verify(name, d)
            choices = d['choices']['原生光澤']
            self.assertEqual(choices.index('冰露均光'), index)
            choices[0], choices[index] = choices[index], choices[0]
            with self.assertRaises(ValueError):
                verify(name, d)

    def test_each_matrix_key(self):
        from icedew_offline.verify import load, check_rows
        for name in ['carlotta', 'lupa']:
            rows = load(name)['matrix']
            for i, row in enumerate(rows):
                rest = rows[:i] + rows[i+1:]
                for replacement in [[], [rest[0]], [row[:3] + [False]],
                                    [[False] + row[1:]], [row + [True]]]:
                    with self.subTest(name=name, row=i), self.assertRaises(ValueError):
                        check_rows(name, rest + replacement)

    def test_rule_drift_and_overlap(self):
        from icedew_offline.verify import load, verify
        for name in ['carlotta', 'lupa']:
            d = load(name)
            p = d['profile']
            rule = d['rules'][p['prefix'] + '_Sync']
            rule['mirror'] = .09
            with self.assertRaises(ValueError):
                verify(name, d)
            rule['mirror'] = .08
            p['excluded'].append(p['body'][0])
            with self.assertRaises(ValueError):
                verify(name, d)

    def test_qingxiao_review_only(self):
        from icedew_offline.verify import load, review_qingxiao
        q = load('qingxiao')
        self.assertIn('BLOCKED', review_qingxiao(q))
        for key, value in [('id', 0), ('decision', 'body')]:
            q = load('qingxiao')
            q['pieces'][21][key] = value
            with self.assertRaises(ValueError):
                review_qingxiao(q)


class SyntheticPlanner(unittest.TestCase):
    def test_plan_and_input_guard(self):
        from icedew_offline import carlotta_core, lupa_core
        desc = """[option.mode]
choices=["冰露均光"]
[option.sync]
choices=["关闭","开启"]
[slider.level]
range=[0,2]
default=1""".encode()
        export = """[option.mode]
values=["冰露均光"]
[option.sync]
values=["关闭","开启"]
[mesh.main.component.0]
runs=[{piece="Body"},{piece="Face"},{piece="Hair"}]""".encode()
        texture = b'DDS synthetic marker'
        for core in (carlotta_core, lupa_core):
            inputs = (desc, export, texture)
            profile = dict(body=['Body'], face=['Face'], excluded=['Hair'],
                           controls=['mode', 'sync', 'level'], matcap='sample.dds',
                           prefix='Demo', hashes=[core.digest(x) for x in inputs],
                           verified_global_sync=core is carlotta_core)
            rules = core.plan(*inputs, profile)
            self.assertEqual(rules['Demo_Body']['on'], ['Body'])
            if core is carlotta_core:
                self.assertNotIn('on', rules['Demo_Sync'])
            else:
                self.assertEqual(rules['Demo_Sync']['on'], ['Body', 'Face'])
            for i in range(3):
                changed = list(inputs)
                changed[i] += b' '
                with self.assertRaisesRegex(ValueError, 'unreviewed'):
                    core.plan(*changed, profile)
            if core is lupa_core:
                profile['verified_global_sync'] = True
                with self.assertRaisesRegex(ValueError, 'global sync'):
                    core.plan(*inputs, profile)


class FinishExport(unittest.TestCase):
    def cli(self, *args):
        import subprocess
        import sys
        return subprocess.run([sys.executable, '-B', '-m', 'icedew_offline.generate', *args],
                              capture_output=True)

    def test_roundtrip_and_rows(self):
        import hashlib
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import tomllib
        from icedew_offline.verify import load
        with TemporaryDirectory() as root:
            for name, version in [('carlotta', 'RC2'), ('lupa', 'RC1')]:
                folder = Path(root) / name
                result = self.cli(name, '--export-dir', folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                stem = folder / (name + '-' + version)
                raw = stem.with_suffix('.toml').read_bytes()
                self.assertEqual(self.cli(name).stdout, raw)
                data = load(name)
                self.assertEqual(tomllib.loads(raw.decode()), {'finish': data['rules']})
                report = json.loads(stem.with_suffix('.json').read_bytes())
                self.assertEqual(report['toml_sha256'], hashlib.sha256(raw).hexdigest())
                self.assertEqual(report['draw'], 'NOT RUN')
                rows = report['rows']
                expected = (set(product(['裸足', '高跟鞋'], range(4), range(2)))
                            if name == 'carlotta' else set(product(range(-1, 13), (-1, 0), (0, 1))))
                self.assertEqual({tuple(r['key']) for r in rows}, expected)
                self.assertEqual(len(rows), len(expected))
                for row in rows:
                    first, second, sync = row['key']
                    active = name == 'lupa' or second == 3
                    rule = data['profile']['prefix'] + ('_Sync' if sync else '_Body')
                    self.assertEqual(row['rules'], [rule] if active else [])
                    if name == 'lupa':
                        target = 'Body' if first == -1 else 'Body 3/Body NoNipples'
                        self.assertEqual(row['show_hits'], [target])
                        self.assertEqual(row['targets'], sorted(data['rules'][rule]['on']))
                    elif not active:
                        self.assertEqual(row['show_hits'], [])
                    elif sync:
                        self.assertIsNone(row['targets'])
                        self.assertIsNone(row['show_hits'])
                    else:
                        part = 'Part 1.002' if first == '裸足' else 'Part 1.003'
                        self.assertEqual(row['show_hits'], [part])
                self.assertNotEqual(self.cli(name, '--export-dir', folder).returncode, 0)
                self.assertEqual(stem.with_suffix('.toml').read_bytes(), raw)

    def test_reject_unreviewed_and_incomplete(self):
        from icedew_offline.generate import generate
        from icedew_offline.verify import load
        for args in [(), ('qingxiao',), ('lupa', '--export-dir', 'icedew_offline/no-export')]:
            result = self.cli(*args)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b'')
        for name in ['carlotta', 'lupa']:
            for key in ('profile', 'options', 'choices', 'matrix', 'mesh', 'rules'):
                d = load(name)
                del d[key]
                with self.assertRaises(ValueError):
                    generate(name, d)
            d = load(name)
            d['profile']['hashes'].clear()
            with self.assertRaises(ValueError):
                generate(name, d)

    def test_wrong_toml_type_is_rejected(self):
        from unittest.mock import patch
        from icedew_offline import carlotta_core
        from icedew_offline.generate import generate
        from icedew_offline.verify import load
        data = load('carlotta')
        bad = carlotta_core.render(data['rules']).replace('darken = 0.0', 'darken = false')
        with patch.object(carlotta_core, 'render', return_value=bad), self.assertRaises(ValueError):
            generate('carlotta', data)
