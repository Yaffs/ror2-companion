"""Windows notification area integration. All Tk work is queued to its main thread."""
import threading
from pathlib import Path

class Tray:
    def __init__(self, commands, icon_path):
        self.commands=commands
        self.icon_path=Path(icon_path)
        self.ready=threading.Event()
        self.closing=threading.Event()
        self.error=''
        self.icon=None
        self.worker=None
        self.hud=True
        self.radar=True
        self.connected=False
    def start(self):
        if self.worker is not None and self.worker.is_alive():return
        self.closing.clear();self.ready.clear();self.error=''
        self.worker=threading.Thread(target=self._run,daemon=True,name='companion-tray')
        self.worker.start()
    def _run(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            if self.icon_path.is_file():
                with Image.open(self.icon_path) as source:
                    image=source.convert('RGBA').resize((64,64))
            else:
                image=Image.new('RGBA',(64,64),(0,0,0,0))
                d=ImageDraw.Draw(image)
                d.rounded_rectangle((3,3,60,60),radius=15,fill='#172538',outline='#83b8ff',width=3)
                for r in (10,19):d.ellipse((32-r,32-r,32+r,32+r),outline='#83b8ff',width=2)
                d.line((32,32,48,16),fill='#83b8ff',width=4)
                d.ellipse((29,29,35,35),fill='#edf5ff')
            def action(name):
                return lambda icon,item:self.commands.put(name)
            menu=pystray.Menu(
                pystray.MenuItem('Open Companion',action('open'),default=True),
                pystray.MenuItem('In-game overlay',action('hud'),checked=lambda item:self.hud),
                pystray.MenuItem('Stage radar',action('radar'),checked=lambda item:self.radar),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('Check for updates',action('updates')),
                pystray.MenuItem('Settings',action('settings')),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('Exit Companion',action('exit')))
            self.icon=pystray.Icon('YaffsRoR2Companion',image,'ROR2 Companion',menu)
            def setup(icon):
                try:
                    if self.closing.is_set():icon.stop();return
                    icon.visible=True
                    self.ready.set()
                except Exception as exc:
                    self.error=str(exc)
                    self.commands.put('tray_failed')
                    icon.stop()
            self.icon.run(setup=setup)
        except Exception as exc:
            self.error=str(exc)
            self.commands.put('tray_failed')
        finally:
            self.ready.clear()
            if not self.closing.is_set():self.commands.put('tray_failed')
    def update(self,hud,radar,connected):
        old=(self.hud,self.radar,self.connected)
        self.hud,self.radar,self.connected=bool(hud),bool(radar),bool(connected)
        if old!=(self.hud,self.radar,self.connected) and self.ready.is_set() and self.icon:
            try:
                self.icon.title='ROR2 Companion — '+('Game connected' if self.connected else 'Waiting for game')
                self.icon.update_menu()
            except Exception:pass
    def stop(self):
        self.closing.set()
        self.ready.clear()
        if self.icon:
            try:self.icon.stop()
            except Exception:pass
