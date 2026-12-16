import hashlib, json, re, zipfile, urllib.request, tempfile, os, time
from pathlib import Path

VERSION = '0.2.24'


def version(s):
    if not re.fullmatch(r'v?\d+\.\d+\.\d+', s):
        raise ValueError('Expected a stable version tag')
    return tuple(map(int, s.lstrip('v').split('.')))


def request(url):
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'Yaffs-RoR2-Companion',
            'Accept': 'application/vnd.github+json'
        }
    )
    return urllib.request.urlopen(req, timeout=30)


def check(repo):
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo):
        raise ValueError('Enter GitHub owner/repository')
    with request(f'https://api.github.com/repos/{repo}/releases/latest') as response:
        data = json.load(response)
    tag = data['tag_name']
    if version(tag) <= version(VERSION):
        return None
    asset_name = 'RoR2_Companion_v' + tag.lstrip('v') + '.zip'
    asset = next((a for a in data['assets'] if a['name'] == asset_name), None)
    if not asset:
        raise ValueError(f'Release asset missing: {asset_name}')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', asset.get('digest') or ''):
        raise ValueError('GitHub SHA-256 digest missing on release ZIP')
    asset=dict(asset)
    asset['release_notes']=str(data.get('body') or '')[:12000]
    return tag, asset


REQUIRED = ('app.py','engine.py','Launch.bat','updater.py','launcher.py','telemetry.py','Install_Bridge.bat','RoR2Companion.exe','bridge/Bridge.csproj','bridge/Bridge.cs','bridge/NativeHud.cs','bridge/StageRadar.cs','bridge/HudLayout.cs','bridge/GameSettings.cs','bridge/GameSettingsMenu.cs','bridge/Keybindings.cs','keybindings.py','bridge_setup.py','radar_preferences.py','tray.py')

def install(tag, asset, root, progress=lambda phase,done,total,speed:None):
    version(tag)
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',asset.get('digest') or ''):
        raise ValueError('Invalid release checksum')
    dest = root / 'versions' / tag.lstrip('v')
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        try:
            if ((dest/'.verified-release').read_text(encoding='ascii')==asset['digest']
                    and all((dest/name).is_file() for name in REQUIRED)):
                progress('Verified existing download',1,1,0)
                return dest
        except OSError:pass
        raise ValueError('An incomplete or older package already exists at '+str(dest)+'. Rename that version folder before retrying; your settings are stored separately.')
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        zip_path = Path(temp) / 'update.zip'
        digest = hashlib.sha256()
        total = 0
        expected=asset.get('size') or 0
        if not isinstance(expected,int) or expected<0 or expected>100_000_000:raise ValueError('Invalid release size')
        started=time.monotonic();last_report=0.0
        progress('Downloading',0,expected,0)
        with request(asset['browser_download_url']) as response, zip_path.open('wb') as fileobj:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > 100_000_000:
                    raise ValueError('Update too large')
                digest.update(chunk)
                fileobj.write(chunk)
                now=time.monotonic()
                if now-last_report>=.2:
                    progress('Downloading',total,expected,total/max(.001,now-started));last_report=now
        if expected and total!=expected:raise ValueError('Incomplete download')
        progress('Verifying checksum',total,total,0)
        if 'sha256:' + digest.hexdigest() != asset['digest']:
            raise ValueError('Checksum mismatch')

        progress('Extracting release',0,0,0)
        out = Path(temp) / 'payload'
        out.mkdir()
        with zipfile.ZipFile(zip_path) as archive:
            if sum(i.file_size for i in archive.infolist()) > 200_000_000:
                raise ValueError('Unpacked update too large')
            for info in archive.infolist():
                path = Path(info.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in info.filename or ':' in info.filename:
                    raise ValueError('Unsafe ZIP path')
                mode = (info.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    raise ValueError('Symlinks are not allowed in updates')
            archive.extractall(out)
        src = out / 'ror2_companion'
        if not all((src / name).is_file() for name in REQUIRED):
            raise ValueError('Invalid application package')
        (src/'.verified-release').write_text(asset['digest'],encoding='ascii')
        os.replace(src, dest)
        progress('Release installed',1,1,0)
    return dest
