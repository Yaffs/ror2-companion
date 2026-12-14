"""Persistent version selection for source and frozen launchers."""
import os, sys, subprocess
from pathlib import Path
import re

def newest(root, current):
    def ver(s):
        return tuple(map(int,s.split('.')))
    candidates=[]
    for p in (root/'versions').glob('*'):
        if re.fullmatch(r'\d+\.\d+\.\d+',p.name) and ver(p.name)>ver(current) and (p/'app.py').is_file() and (p/'updater.py').is_file():
            candidates.append(p)
    return max(candidates,key=lambda p:ver(p.name),default=None)

def launch(path):
    env=os.environ.copy()
    # PyInstaller child processes must not inherit the frozen application's DLL search path.
    if getattr(sys,'frozen',False) and os.name=='nt':
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    for key in list(env):
        if key.startswith('_PYI_'):env.pop(key,None)
    env.pop('_MEIPASS2',None)
    for cmd in ([sys.executable] if not getattr(sys,'frozen',False) else ['py','-3'], ['python']):
        try:
            return subprocess.Popen([*cmd,str(path/'app.py')],cwd=path,env=env)
        except FileNotFoundError:continue
    raise OSError('Python 3 is required for source updates. Install Python or rebuild the updated EXE.')

