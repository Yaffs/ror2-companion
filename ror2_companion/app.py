import os, json, time, threading, queue, subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import updater

ROOT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Yaffs' / 'RoR2Companion'
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'run.json'
VERSION = updater.VERSION
BG='#08111d'; PANEL='#132236'; FG='#eef4ff'; MUTED='#a6b6cc'; ACCENT='#69f0d1'

class App:
    def __init__(self, root):
        self.root=root; root.title('ROR2 Companion | '+VERSION); root.geometry('900x620'); root.minsize(740,550); root.configure(bg=BG)
        self.update_queue=queue.Queue(); self.updating=False
        self.status=tk.StringVar(value='Waiting for game')
        self.summary=tk.StringVar(value='Start Risk of Rain 2 through Thunderstore.')
        self.enabled=tk.BooleanVar(value=True); self.rules=tk.BooleanVar(value=True)
        self.side=tk.StringVar(value='Right'); self.opacity=tk.DoubleVar(value=.85); self.scale=tk.DoubleVar(value=1); self.picks=tk.StringVar(value='2')
        self.load()
        style=ttk.Style(); style.theme_use('clam')
        style.configure('TCheckbutton',background=PANEL,foreground=FG)
        style.map('TCheckbutton',background=[('active',PANEL)],foreground=[('active',FG)])
        style.configure('TCombobox',fieldbackground=PANEL,foreground=FG)
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)])
        top=tk.Frame(root,bg=BG); top.pack(fill='x',padx=20,pady=15)
        tk.Label(top,text='ROR2 / COMPANION',font=('Segoe UI',23,'bold'),bg=BG,fg=ACCENT).pack(side='left')
        self.button(top,'Check for updates',self.update_check).pack(side='right')
        body=tk.Frame(root,bg=BG); body.pack(fill='both',expand=True,padx=20)
        left=tk.Frame(body,bg=PANEL,padx=20,pady=16);left.pack(side='left',fill='both',expand=True,padx=(0,10))
        right=tk.Frame(body,bg=PANEL,padx=20,pady=16);right.pack(side='left',fill='both',expand=True)
        self.label(left,'In-game HUD settings',17,ACCENT)
        ttk.Checkbutton(left,text='Enable native in-game HUD',variable=self.enabled).pack(anchor='w',pady=8)
        ttk.Checkbutton(left,text='Display expansions and artifacts',variable=self.rules).pack(anchor='w',pady=8)
        self.label(left,'Position'); ttk.Combobox(left,textvariable=self.side,values=['Left','Right'],state='readonly').pack(fill='x')
        self.label(left,'Opacity'); tk.Scale(left,from_=.35,to=1,resolution=.05,orient='horizontal',variable=self.opacity,bg=PANEL,fg=FG,highlightthickness=0).pack(fill='x')
        self.label(left,'Scale'); tk.Scale(left,from_=.75,to=1.5,resolution=.05,orient='horizontal',variable=self.scale,bg=PANEL,fg=FG,highlightthickness=0).pack(fill='x')
        self.label(left,'Recommendations per rarity'); ttk.Combobox(left,textvariable=self.picks,values=['1','2','3'],state='readonly').pack(fill='x')
        self.button(left,'Save HUD settings',self.save).pack(fill='x',pady=14)
        self.label(right,'Live run status',17,ACCENT)
        tk.Label(right,textvariable=self.status,bg=PANEL,fg=ACCENT,font=('Segoe UI',12,'bold'),wraplength=310,justify='left').pack(anchor='w',pady=10)
        tk.Label(right,textvariable=self.summary,bg=PANEL,fg=FG,font=('Segoe UI',11),wraplength=310,justify='left').pack(anchor='w')
        self.button(right,'Install / update game bridge',self.install_bridge).pack(fill='x',pady=12)
        self.button(right,'Open data folder',lambda:os.startfile(ROOT)).pack(fill='x')
        tk.Label(root,text='F8 toggles the HUD in-game. Desktop app may be closed after saving.',bg=BG,fg=MUTED).pack(pady=12)
        self.poll()
    def label(self,p,t,size=11,color=FG):
        tk.Label(p,text=t,bg=p.cget('bg'),fg=color,font=('Segoe UI',size,'bold')).pack(anchor='w',pady=(7,3))
    def button(self,p,t,cmd):
        return tk.Button(p,text=t,command=cmd,bg='#24435b',fg=FG,activebackground='#355970',activeforeground=FG,relief='flat',padx=12,pady=9)
    def load(self):
        try:
            d=dict(line.split('=',1) for line in (ROOT/'hud.cfg').read_text().splitlines() if '=' in line)
            self.enabled.set(d.get('enabled','1')=='1');self.rules.set(d.get('rules','1')=='1')
            self.side.set('Right' if d.get('right','1')=='1' else 'Left')
            self.opacity.set(float(d.get('opacity','.85')));self.scale.set(float(d.get('scale','1')));self.picks.set(d.get('picks','2'))
        except (OSError,ValueError): pass
    def save(self):
        try:
            tmp=ROOT/'hud.cfg.tmp'
            tmp.write_text('\n'.join([f'enabled={int(self.enabled.get())}',f'rules={int(self.rules.get())}',f'right={int(self.side.get()=="Right")}',f'opacity={self.opacity.get()}',f'scale={self.scale.get()}',f'picks={self.picks.get()}']),encoding='ascii')
            os.replace(tmp,ROOT/'hud.cfg')
            messagebox.showinfo('HUD','Settings saved. The game reads them automatically.',parent=self.root)
        except OSError as e: messagebox.showerror('HUD',str(e),parent=self.root)
    def install_bridge(self):
        if messagebox.askyesno('Bridge','Close Risk of Rain 2 before continuing. Is it closed?',parent=self.root):
            try: os.startfile(Path(__file__).resolve().parent/'Install_Bridge.bat')
            except OSError as e: messagebox.showerror('Bridge',str(e),parent=self.root)
    def poll(self):
        self.update_poll()
        if not self.updating:
            try:
                if time.time()-STATE.stat().st_mtime>6: raise FileNotFoundError()
                d=json.loads(STATE.read_text(encoding='utf-8'))
                self.status.set('Connected' if d.get('bridge_version')==VERSION else 'Bridge update required')
                known=d.get('rules_known',False)
                self.summary.set('\n\n'.join([f"Phase: {d.get('phase','run' if d.get('active') else 'menu')}",f"Survivor: {d.get('survivor','Not in run')}",f"Stage: {d.get('stage','—')}",f"Difficulty: {d.get('difficulty','Unknown')}",'Expansions: '+((', '.join(d.get('expansions',[])) or 'None') if known else 'Unknown'),'Artifacts: '+((', '.join(d.get('artifacts',[])) or 'None') if known else 'Unknown')]))
            except (OSError,ValueError,TypeError): self.status.set('Waiting for game');self.summary.set('Launch the modded game. Install the latest bridge if no connection appears.')
        self.root.after(1000,self.poll)

    def update_check(self):
        if self.updating:
            return
        cfg = ROOT / 'update_repo.txt'
        initial = cfg.read_text().strip() if cfg.exists() else 'Yaffs/ror2-companion'
        repo = simpledialog.askstring('GitHub updates', 'Public GitHub repository (owner/repository):',
                                      initialvalue=initial, parent=self.root)
        if not repo:
            return
        cfg.write_text(repo.strip(), encoding='utf-8')
        self.updating = True
        self.status.set('Checking GitHub for updates...')

        def work():
            try:
                self.update_queue.put(('check', updater.check(repo.strip())))
            except Exception as exc:
                self.update_queue.put(('error', str(exc)))

        threading.Thread(target=work, daemon=True).start()

    def update_poll(self):
        try:
            kind, value = self.update_queue.get_nowait()
        except queue.Empty:
            return

        self.updating = False
        if kind == 'error':
            self.status.set('Update check failed')
            messagebox.showerror('Update', value, parent=self.root)
        elif kind == 'check':
            if value is None:
                self.status.set('You are up to date')
                messagebox.showinfo('Update', 'You are up to date.', parent=self.root)
                return
            tag, asset = value
            self.status.set(f'Update found: {tag}')
            if not messagebox.askyesno('Update', f'Install {tag}? Your previous version will be retained.', parent=self.root):
                return
            self.updating = True
            self.status.set(f'Downloading and installing {tag}...')

            def work():
                try:
                    self.update_queue.put(('installed', updater.install(tag, asset, ROOT)))
                except Exception as exc:
                    self.update_queue.put(('error', str(exc)))

            threading.Thread(target=work, daemon=True).start()
        elif kind == 'installed':
            self.status.set('Update installed successfully')
            if messagebox.askyesno('Update', f'Update installed at {value}. Launch it now? Python is required.', parent=self.root):
                try:
                    subprocess.Popen(['py', '-3', str(value / 'app.py')], cwd=value)
                    self.root.after_idle(self.root.destroy)
                except OSError as exc:
                    messagebox.showerror('Update', str(exc), parent=self.root)


if __name__ == '__main__':
    App(tk.Tk()).root.mainloop()
