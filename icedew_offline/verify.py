"""Replay reduced snapshots without modifying profiles or needing game assets."""
from pathlib import Path
import json, itertools, tomllib
import carlotta_core, lupa_core

root = Path(__file__).resolve().parent

def load(name):
    return json.loads((root / (name + '.json')).read_text(encoding='utf8'))

def verify(name, core):
    d = load(name)
    p = d['profile']
    names = set(core.scan(d))
    assert names == set(p['body'] + p['face'] + p['excluded'])
    assert tomllib.loads(core.render(d['rules']))['finish'] == d['rules']
    assert d['choices'][p['controls'][0]][14 if name == 'lupa' else 3] == '冰露均光'
    body = set(d['rules'][p['prefix'] + '_Body']['on'])
    assert body == set(p['body'])
    sync = d['rules'][p['prefix'] + '_Sync']
    rows = d['matrix']
    assert all(row[-1] is True for row in rows)
    if name == 'lupa':
        assert len(rows) == 56
        assert {tuple(r[:3]) for r in rows} == set(itertools.product(range(-1,13), [-1,0], [0,1]))
        assert set(sync['on']) == body | set(p['face'])
        for slot, sandals, face, _ in rows:
            visible = set(d['options']['Clothingoptions'][str(slot)]['show'])
            if sandals == 0:
                visible.update(d['options']['Sandals']['on']['show'])
            targets = set(sync['on']) if face else body
            assert visible <= names
            assert visible & targets == ({'Body'} if slot == -1 else {'Body 3/Body NoNipples'})
    else:
        assert len(rows) == 16 and 'on' not in sync and p['verified_global_sync']
        for shoe, part in [('裸足','Part 1.002'), ('高跟鞋','Part 1.003')]:
            assert body & set(d['options']['鞋子'][shoe]['show']) == {part}
    print(name, len(rows), 'baseline rows OK')

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    verify('carlotta', carlotta_core)
    verify('lupa', lupa_core)
    q = load('qingxiao')
    assert len(q['pieces']) == 43 and q['uv_overlap'] is None
    print('qingxiao: 43 pieces, UV and material review pending')

