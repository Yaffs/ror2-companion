"""Version selection and checked launch of the packaged Windows application."""
import os, re, sys, subprocess, tempfile, time
from pathlib import Path

EXE = 'RoR2Companion.exe'

def newest(root, current, require_exe=False):
    def ver(s):
        return tuple(map(int,s.split('.')))
    candidates=[]
    for p in (root/'versions').glob('*'):
        if (re.fullmatch(r'\d+\.\d+\.\d+',p.name) and ver(p.name)>ver(current)
                and (p/'app.py').is_file() and (p/'updater.py').is_file()
                and not (p/'.launch-failed').exists()
                and (not require_exe or (p/EXE).is_file())):
            candidates.append(p)
    return max(candidates,key=lambda p:ver(p.name),default=None)

def child_command(path, frozen=None):
    if (path/EXE).is_file():
        return [str(path/EXE)]
    if frozen if frozen is not None else getattr(sys,'frozen',False):
        raise OSError('This update is missing its Windows executable.')
    return [sys.executable,str(path/'app.py')]

def child_environment():
    env=os.environ.copy()
    for key in list(env):
        if key.startswith('_PYI_'):env.pop(key,None)
    env.pop('_MEIPASS2',None)
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    return env

def spawn(path, ready):
    cmd=child_command(path)+['--ready-file',str(ready)]
    kwargs={'cwd':str(path),'env':child_environment()}
    if os.name=='nt' and getattr(sys,'frozen',False):
        import ctypes
        kernel=ctypes.windll.kernel32
        kernel.SetDllDirectoryW(None)
        try:
            return subprocess.Popen(cmd,**kwargs)
        finally:
            kernel.SetDllDirectoryW(str(sys._MEIPASS))
    return subprocess.Popen(cmd,**kwargs)

def stop_child(process):
    if process.poll() is not None:return
    try:
        if os.name=='nt':
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
                           capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
        else:process.terminate()
    except (OSError,subprocess.SubprocessError):
        try:process.terminate()
        except OSError:pass

def await_ready(process, ready, expected, timeout=30):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        code=process.poll()
        if code is not None:raise OSError(f'Updated application exited before startup (code {code}).')
        try:
            if ready.read_text(encoding='ascii').strip()==expected:return
        except OSError:pass
        time.sleep(.1)
    raise OSError('Updated application did not confirm startup within 30 seconds.')

def launch(path):
    path=Path(path).resolve()
    # Do not abandon the working window until the child has constructed its UI.
    with tempfile.TemporaryDirectory(prefix='ror2-launch-') as temp:
        ready=Path(temp)/'ready'
        process=None
        try:
            process=spawn(path,ready)
            await_ready(process,ready,path.name)
        except (OSError,ValueError) as exc:
            if process is not None:stop_child(process)
            try:(path/'.launch-failed').write_text(str(exc),encoding='utf-8')
            except OSError:pass
            raise
        try:(path/'.launch-failed').unlink(missing_ok=True)
        except OSError:pass
        return process
