"""僅從已審核縮減快照產生供隔離比對的 Finish 片段。"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

if __package__:
    from .verify import load, verify
else:
    from verify import load, verify

# 4dbaa42 的縮減 JSON 語義摘要，與原件 profile.hashes 分開。
BASELINES = {
    'carlotta': ('RC2', 'ed30f8f1121f242456446860b297bbff9a38a61f437a69f8e9bdc13828399132'),
    'lupa': ('RC1', '9b68fd37e671c4b3e88571b4f509ef90899f5037556f0f9858724eef1c813642'),
}


def generate(name, data):
    if name not in BASELINES:
        raise ValueError('角色尚未審核')
    version, expected = BASELINES[name]
    digest = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    if digest != expected:
        raise ValueError(f'{name} {version} 縮減快照不完整或已異動')
    text, rows = verify(name, data)
    content = text.encode('utf-8')
    axes = (['shoe', 'style_index', 'sync'] if name == 'carlotta'
            else ['clothing', 'sandals', 'sync'])
    report = dict(character=name, version=version, snapshot_sha256=digest,
                  toml_sha256=hashlib.sha256(content).hexdigest(), draw='NOT RUN',
                  axes=axes, row_source='option_product' if name == 'carlotta' else 'matrix',
                  rows=rows)
    return content, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('character', choices=BASELINES)
    parser.add_argument('--export-dir', type=Path, help='工作樹外尚不存在的隔離子目錄')
    args = parser.parse_args()
    name = args.character
    try:
        content, report = generate(name, load(name))
        if args.export_dir is None:
            sys.stdout.buffer.write(content)
            return
        folder = args.export_dir
        parent = folder.parent.resolve(strict=True)
        if parent.is_relative_to(Path(__file__).resolve().parents[1]):
            raise ValueError('禁止匯出至專案工作樹')
        folder = parent / folder.name
        folder.mkdir(mode=0o700)
        stem = name + '-' + report['version']
        with (folder / (stem + '.toml')).open('xb') as f:
            f.write(content)
        with (folder / (stem + '.json')).open('x', encoding='utf8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
