"""Offline Finish planner. Never writes into a mod."""
import hashlib,json,re,sys,tomllib
from pathlib import Path

def digest(data):
    return hashlib.sha256(data).hexdigest()

def pieces(node):
    if isinstance(node,dict):
        if 'piece' in node: yield node['piece']
        for child in node.values(): yield from pieces(child)
    elif isinstance(node,list):
        for child in node: yield from pieces(child)

def scan(export):
    refs=[(mesh,idx,n) for mesh,m in export['mesh'].items()
          for idx,c in m.get('component',{}).items() for n in pieces(c)]
    if not refs: refs=[('',0,n) for n in pieces(export['mesh'])]
    from collections import Counter
    counts=Counter(n for _,_,n in refs)
    names=[f'{mesh} {idx}/{n}' if mesh and counts[n]>1 else n for mesh,idx,n in refs]
    if not names or len(set(names))!=len(names): raise ValueError('missing or ambiguous pieces')
    return {name:next((role for role,pattern in [
        ('exclude',r'hair|eye|shoe|shirt|dress|cloth|outfit|boot|accessor|髮|发|眼|鞋|衣'),
        ('face candidate',r'face|臉|脸'),
        ('body candidate',r'body|skin|leg|arm|foot|皮膚|皮肤|身體|身体')
    ] if re.search(pattern,name.split("/")[-1],re.I)),'review') for name in names}

def plan(desc,export,texture,profile):
    a,z=[tomllib.loads(x.decode('utf-8-sig')) for x in (desc,export)]
    inventory=scan(z)
    if [digest(x) for x in (desc,export,texture)]!=profile['hashes']:
        raise ValueError('unreviewed description, mesh export or texture')
    body=profile['body']
    face=profile['face']
    excluded=profile['excluded']
    allnames=body+face+excluded
    if not body or not face or len(set(allnames))!=len(allnames) or set(allnames)!=set(inventory):
        raise ValueError('incomplete or overlapping roles')
    if any(inventory[n]=='exclude' for n in body+face): raise ValueError('protected piece')
    if any(inventory[n]=='face candidate' for n in body): raise ValueError('face in body')
    if not texture.startswith(b'DDS '): raise ValueError('missing DDS')
    mode,sync,strength=profile['controls']
    for key in (mode,sync):
        if list(a['option'][key]['choices'])!=list(z['option'][key]['values']):
            raise ValueError('choice mismatch')
    if '冰露均光' not in a['option'][mode]['choices'] or a['option'][sync]['choices']!=['关闭','开启']:raise ValueError('controls missing')
    if a['slider'][strength]!={'range':[0,2],'default':1}:raise ValueError('slider mismatch')
    rules={}
    for suffix,value,targets in [('Body','关闭',body),('Sync','开启',body+face)]:
        rule=dict(like='oil',where='skin',strength=strength,shine=profile['matcap'],
                  crisp=.02,mirror=.08,darken=0.,blend='screen',fresnel=.70,
                  when=f'{mode} is 冰露均光 and {sync} is {value}')
        if suffix=='Body' or not profile.get('verified_global_sync',False):rule['on']=targets
        rules[profile['prefix']+'_'+suffix]=rule
    for key,rule in a.get('finish',{}).items():
        if key in rules:
            if rules[key]!=rule:raise ValueError('existing finish differs')
        elif key not in profile['reviewed_other']:raise ValueError('unreviewed finish')
    return rules

def render(rules):
    lines=[]
    for key,rule in rules.items():
        lines.append('[finish.'+json.dumps(key)+']')
        lines.extend(k+' = '+json.dumps(v,ensure_ascii=False) for k,v in rule.items())
    text='\n'.join(lines)+'\n'
    if tomllib.loads(text)['finish']!=rules:raise ValueError('roundtrip')
    return text

if __name__=='__main__':
    folder=Path(sys.argv[1])
    export=(folder/'.overtone/export.toml').read_bytes()
    if len(sys.argv)==2:
        print(json.dumps(scan(tomllib.loads(export.decode('utf-8-sig'))),ensure_ascii=False,indent=2))
    else:
        profile=json.loads(Path(sys.argv[2]).read_text(encoding='utf8'))
        desc=(folder/'overtone.mod.toml').read_bytes()
        tex=(folder/profile['matcap']).resolve()
        if not tex.is_relative_to(folder.resolve()):raise ValueError('texture outside mod')
        print(render(plan(desc,export,tex.read_bytes(),profile)))
