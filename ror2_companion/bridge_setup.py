"""Local bridge presets and checked, console-free Windows installation."""
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BRIDGE_VERSION = '0.2.24'
MANAGED = Path('Risk of Rain 2_Data') / 'Managed'
DLL = 'YaffsRoR2Bridge.dll'

def validate(game, bep):
    if not str(game).strip() or not str(bep).strip():
        raise ValueError('Select both the game and BepInEx folders.')
    game, bep = Path(game).resolve(), Path(bep).resolve()
    if not (game / MANAGED / 'RoR2.dll').is_file():
        raise ValueError('Game folder must contain Risk of Rain 2_Data/Managed/RoR2.dll.')
    if not (game / MANAGED / 'com.unity.multiplayer-hlapi.Runtime.dll').is_file():
        raise ValueError('The game networking DLL is missing. Verify game files in Steam.')
    if not (bep / 'core' / 'BepInEx.dll').is_file():
        raise ValueError('Choose the BepInEx folder inside your active mod manager profile.')
    return game, bep

def suggestions():
    steam = []
    for key in ('ProgramFiles(x86)', 'ProgramFiles'):
        if os.environ.get(key):
            steam.append(Path(os.environ[key]) / 'Steam')
    if os.name == 'nt':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k:
                steam.insert(0, Path(winreg.QueryValueEx(k, 'SteamPath')[0]))
        except OSError:
            pass
    steam.extend(Path(d + r':\SteamLibrary') for d in ('D','E','F','C'))
    # Read Steam's library list without requiring a particular drive letter.
    import re
    for folder in list(steam):
        try:
            content = (folder/'steamapps'/'libraryfolders.vdf').read_text(encoding='utf-8')
            steam.extend(Path(s.replace('\\\\','\\')) for s in re.findall(r'"path"\s*"([^"]+)"', content))
        except (OSError, UnicodeError):
            pass
    games = [p/'steamapps'/'common'/'Risk of Rain 2' for p in steam]
    game = next((p for p in games if (p/MANAGED/'RoR2.dll').is_file()), None)
    profiles = []
    if os.environ.get('APPDATA'):
        root = Path(os.environ['APPDATA'])
        for manager in ('Thunderstore Mod Manager', 'r2modmanPlus-local'):
            for parent in (root/manager/'DataFolder'/'RiskOfRain2'/'profiles', root/manager/'RiskOfRain2'/'profiles'):
                profiles.extend(p/'BepInEx' for p in parent.glob('*') if (p/'BepInEx'/'core'/'BepInEx.dll').is_file())
    profiles = list(dict.fromkeys(profiles))
    # Never guess which profile is active when more than one exists.
    bep = profiles[0] if len(profiles)==1 else None
    if not profiles and game and (game/'BepInEx'/'core'/'BepInEx.dll').is_file():
        bep = game/'BepInEx'
    return str(game or ''), str(bep or '')

def load_preset(root):
    try:
        data = json.loads((root/'bridge-paths.json').read_text(encoding='utf-8'))
        if isinstance(data,dict) and all(isinstance(data.get(k),str) for k in ('game','bep')):
            return data['game'],data['bep']
    except (OSError,ValueError):
        pass
    return suggestions()

def save_preset(root, game, bep):
    game,bep = validate(game,bep)
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=root,delete=False) as f:
        tmp=Path(f.name)
        json.dump({'game':str(game),'bep':str(bep)},f,indent=2)
    try:
        os.replace(tmp,root/'bridge-paths.json')
    finally:
        tmp.unlink(missing_ok=True)
    return game,bep

def run_command(args, **kwargs):
    env = os.environ.copy()
    for key in list(env):
        if key.startswith('_PYI_') or key=='_MEIPASS2':
            env.pop(key,None)
    options={'env':env,'stdin':subprocess.DEVNULL,'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
    options.update(kwargs)
    # External Windows tools must not inherit PyInstaller's bundled DLL directory.
    if os.name=='nt' and getattr(sys,'frozen',False):
        import ctypes
        kernel=ctypes.windll.kernel32
        kernel.SetDllDirectoryW(None)
        try:
            process=subprocess.Popen(args,**options)
        finally:
            kernel.SetDllDirectoryW(str(sys._MEIPASS))
    else:
        process=subprocess.Popen(args,**options)
    try:
        out,err=process.communicate(timeout=options_timeout(args))
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise OSError('Bridge installation tool timed out.')
    return subprocess.CompletedProcess(args,process.returncode,out,err)

def options_timeout(args):
    return 300 if 'build' in args else 30

class GameRunning(OSError):
    pass

def ensure_game_closed():
    if os.name!='nt':
        raise OSError('Bridge installation requires Windows.')
    tasklist=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'tasklist.exe'
    result=run_command([str(tasklist),'/FO','CSV','/NH'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,errors='replace')
    if result.returncode:
        raise OSError('Cannot verify that Risk of Rain 2 is closed.')
    if any(row and row[0].casefold() in ('risk of rain 2.exe','riskofrain2.exe') for row in csv.reader(io.StringIO(result.stdout))):
        raise GameRunning('Risk of Rain 2 is running — bridge update deferred until it closes.')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def plugin_path(bep):
    return Path(bep)/'plugins'/'YaffsCompanion'/DLL

def receipt_path(root, bep):
    key=hashlib.sha256(os.path.normcase(str(Path(bep).resolve())).encode('utf-8')).hexdigest()
    return root/'bridge-receipts'/(key+'.json')

def write_receipt(root, bep, dll):
    path=receipt_path(root,bep)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        json.dump({'version':BRIDGE_VERSION,'sha256':digest(dll)},f)
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def installed_version(root, bep):
    try:
        data=json.loads(receipt_path(root,bep).read_text(encoding='utf-8'))
        v=data['version']
        if not isinstance(v,str) or not re.fullmatch(r'\d+\.\d+\.\d+',v):return None
        if digest(plugin_path(bep))==data['sha256']:return v
    except (OSError,ValueError,KeyError,TypeError):pass
    return None

def confirmed_preset(root):
    # Auto-install never guesses a Steam folder or mod profile.
    if not (root/'bridge-paths.json').is_file():return None
    try:
        data=json.loads((root/'bridge-paths.json').read_text(encoding='utf-8'))
        if not isinstance(data,dict) or not all(isinstance(data.get(k),str) for k in ('game','bep')):return None
        return validate(data['game'],data['bep'])
    except (OSError,ValueError,TypeError):return None

def replace_plugin(source, dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,suffix='.tmp',delete=False) as f:
        tmp=Path(f.name)
    try:
        shutil.copyfile(source,tmp)
        if digest(source)!=digest(tmp):
            raise OSError('Bridge DLL verification failed. Previous plugin retained.')
        os.replace(tmp,dest)
    finally:
        tmp.unlink(missing_ok=True)

def install(root, source_dir, game, bep, progress=lambda text:None):
    game,bep=validate(game,bep)
    ensure_game_closed()
    dotnet=shutil.which('dotnet')
    if not dotnet:
        raise OSError('.NET SDK not found. Install the SDK before building the bridge.')
    project=source_dir/'bridge'
    if not (project/'Bridge.csproj').is_file():
        raise OSError('Bridge source missing. Extract the complete Companion release ZIP.')
    root.mkdir(parents=True,exist_ok=True)
    log=root/'bridge-build.log'
    progress('Building bridge '+BRIDGE_VERSION+'…')
    # Build in isolation so previous build output cannot be mistaken for success.
    with tempfile.TemporaryDirectory(prefix='ror2-bridge-') as directory:
        work=Path(directory)/'bridge'
        shutil.copytree(project,work,ignore=shutil.ignore_patterns('bin','obj','.vs'))
        with log.open('w',encoding='utf-8') as output:
            output.write('Building bridge '+BRIDGE_VERSION+'\n')
            output.flush()
            result=run_command([dotnet,'build',str(work/'Bridge.csproj'),'-c','Release',
                                '-p:GameRoot='+str(game),'-p:BepRoot='+str(bep)],
                               stdout=output,stderr=subprocess.STDOUT,cwd=work)
        if result.returncode:
            raise OSError('Bridge compilation failed. See bridge-build.log.')
        dll=work/'bin'/'Release'/'netstandard2.1'/DLL
        if not dll.is_file():
            raise OSError('Build completed without a bridge DLL. Previous plugin retained.')
        progress('Verifying and installing bridge…')
        ensure_game_closed()
        dest=plugin_path(bep)
        # Keep the last DLL outside BepInEx's plugin discovery tree.
        if dest.is_file():
            backup=receipt_path(root,bep).with_suffix('.previous.dll')
            replace_plugin(dest,backup)
        replace_plugin(dll,dest)
        try:write_receipt(root,bep,dest)
        except OSError as exc:
            return 'Bridge '+BRIDGE_VERSION+' installed, but version receipt could not be saved: '+str(exc)
    return 'Bridge '+BRIDGE_VERSION+' installed and verified. Launch the modded game.'

def reconcile(root, source_dir, paths, progress=lambda text:None):
    game,bep=validate(*paths)
    current=installed_version(root,bep)
    if current and tuple(map(int,current.split('.')))>=tuple(map(int,BRIDGE_VERSION.split('.'))):
        return 'Bridge '+current+' already verified — no rebuild needed.'
    return install(root,source_dir,game,bep,progress)
