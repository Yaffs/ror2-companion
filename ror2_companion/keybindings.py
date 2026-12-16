"""Desktop-owned keybindings, shared with the game via an atomic local file."""
import os
import tempfile
from pathlib import Path

DEFAULTS = {'enemies':'F5','radar':'F6','settings':'F7','hud':'F8','reset':'Home'}
LABELS = {'enemies':'Toggle enemy outlines','radar':'Toggle stage radar','settings':'Open / close in-game settings','hud':'Toggle item recommendations','reset':'Reset overlay layout (editor only)'}
ALLOWED = frozenset([f'F{i}' for i in range(1,13)] + list('ABCDEFGHIJKLMNOPQRSTUVWXYZ') + [f'Alpha{i}' for i in range(10)] + ['Home','End','Insert','Delete','PageUp','PageDown'])
def validate(bindings):
    if set(bindings)!=set(DEFAULTS) or any(v not in ALLOWED for v in bindings.values()):
        raise ValueError('Unsupported or incomplete key assignments.')
    if len(set(bindings.values()))!=len(DEFAULTS):
        raise ValueError('Each action needs a unique key.')
    return dict(bindings)
def from_event(keysym):
    key={'Prior':'PageUp','Next':'PageDown'}.get(keysym,keysym)
    if len(key)==1:
        key='Alpha'+key if key in '0123456789' else key.upper()
    return key if key in ALLOWED else None
def label(key):
    return key[5:] if key.startswith('Alpha') else key
def load(root):
    try:
        data=dict(line.split('=',1) for line in (root/'keybinds.cfg').read_text(encoding='ascii').splitlines() if '=' in line)
        return validate(data)
    except (OSError,ValueError):return DEFAULTS.copy()
def save(root,bindings):
    data=validate(bindings)
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='ascii',dir=root,delete=False) as f:
        path=Path(f.name)
        f.write(''.join(k+'='+data[k]+'\n' for k in DEFAULTS))
    try:os.replace(path,root/'keybinds.cfg')
    finally:path.unlink(missing_ok=True)
