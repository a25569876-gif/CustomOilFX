"""共用離線規則生成。來源雜湊與完整描述由各自的 plan 核對。"""


def build_rules(profile, inventory, *, allow_global=False):
    global_sync = profile.get('verified_global_sync', False)
    if type(global_sync) is not bool or (global_sync and not allow_global):
        raise ValueError('unverified global sync')
    mode, sync, strength = profile['controls']
    body, face = profile['body'], profile['face']
    names = body + face + profile['excluded']
    if not body or not face or len(set(names)) != len(names) or set(names) != set(inventory):
        raise ValueError('incomplete or overlapping roles')
    if any(inventory[n] == 'exclude' for n in body + face):
        raise ValueError('protected piece')
    if any(inventory[n] == 'face candidate' for n in body):
        raise ValueError('face in body')

    rules = {}
    for suffix, value, targets in [('Body', '关闭', body), ('Sync', '开启', body + face)]:
        rule = dict(
            like='oil', where='skin', strength=strength, shine=profile['matcap'],
            crisp=.02, mirror=.08, darken=0., blend='screen', fresnel=.70,
            when=f'{mode} is 冰露均光 and {sync} is {value}',
        )
        if suffix == 'Body' or not global_sync:
            rule['on'] = targets
        rules[profile['prefix'] + '_' + suffix] = rule
    return rules
