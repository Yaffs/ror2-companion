import os, json, time, threading, queue, subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import updater
from telemetry import decode, display, changes, FIELDS

ROOT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Yaffs' / 'RoR2Companion'
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'run.json'
VERSION = updater.VERSION
BG='#090f1b'; PANEL='#141f30'; FG='#eef4ff'; MUTED='#9aaec7'; ACCENT='#69f0d1'; BORDER='#294057'

class Rounded(tk.Canvas):
    def __init__(self,parent,fill=PANEL,radius=18,**kw):
        super().__init__(parent,bg=parent.cget('bg'),highlightthickness=0,bd=0,**kw)
        self.fill=fill;self.radius=radius
        self.bind('<Configure>',self.redraw)
    def redraw(self,e=None):
        w,h=self.winfo_width(),self.winfo_height();r=min(self.radius,w/2,h/2)
        self.delete('shape')
        self.create_polygon(1+r,1,w-1-r,1,w-1,1,w-1,1+r,w-1,h-1-r,w-1,h-1,w-1-r,h-1,1+r,h-1,1,h-1,1,h-1-r,1,1+r,1,1,smooth=True,splinesteps=24,fill=self.fill,outline=BORDER,tags='shape')
        self.tag_lower('shape')
class Card(Rounded):
    def __init__(self,parent):
        super().__init__(parent)
        self.body=tk.Frame(self,bg=PANEL)
        self.window=self.create_window(16,16,anchor='nw',window=self.body)
        self.body.bind('<Configure>',self.fit)
        self.bind('<Configure>',self.resize,add='+')
    def fit(self,e=None):
        self.configure(height=self.body.winfo_reqheight()+32)
    def resize(self,e):
        self.itemconfigure(self.window,width=max(1,e.width-32))
        self.fit()

class App:
    def __init__(self,root):
        self.root=root;root.title('ROR2 Companion | '+VERSION);root.geometry('1080x740');root.minsize(760,510);root.configure(bg=BG)
        self.update_queue=queue.Queue();self.updating=False
        self.status=tk.StringVar(value='Ready');self.link=tk.StringVar(value='Waiting for bridge')
        self.heartbeat=tk.StringVar(value='No valid packets received');self.ack=tk.StringVar(value='Settings not changed')
        self.enabled=tk.BooleanVar(value=True);self.rules=tk.BooleanVar(value=True)
        self.side=tk.StringVar(value='Right');self.opacity=tk.DoubleVar(value=.85);self.scale=tk.DoubleVar(value=1);self.picks=tk.StringVar(value='2')
        self.load()
        self.previous={};self.stamp=None;self.packets=0;self.connected=False;self.saved_at=None
        self.values={k:tk.StringVar(value='Not detected') for k in FIELDS}
        style=ttk.Style();style.theme_use('clam')
        style.configure('TCheckbutton',background=PANEL,foreground=FG)
        style.map('TCheckbutton',background=[('active',PANEL)],foreground=[('active',FG)])
        style.configure('TCombobox',fieldbackground=PANEL,foreground=FG,background='#24364b')
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)])
        root.option_add('*TCombobox*Listbox.background',PANEL);root.option_add('*TCombobox*Listbox.foreground',FG)
        top=tk.Frame(root,bg=BG);top.pack(fill='x',padx=22,pady=(16,8))
        tk.Label(top,text='ROR2 / COMPANION',font=('Segoe UI',23,'bold'),bg=BG,fg=ACCENT).pack(side='left')
        self.button(top,'Check for updates',self.update_check).pack(side='right')
        strip=tk.Frame(root,bg=BG);strip.pack(fill='x',padx=22,pady=(0,12))
        self.indicator=tk.Label(strip,textvariable=self.link,bg='#25354a',fg=FG,font=('Segoe UI',11,'bold'),padx=12,pady=7)
        self.indicator.pack(side='left')
        tk.Label(strip,textvariable=self.heartbeat,bg=BG,fg=MUTED).pack(side='left',padx=12)
        tk.Label(strip,text='v'+VERSION,bg=BG,fg=MUTED).pack(side='right')
        # Scrollable content keeps controls accessible on smaller displays.
        shell=tk.Frame(root,bg=BG);shell.pack(fill='both',expand=True,padx=22)
        canvas=tk.Canvas(shell,bg=BG,highlightthickness=0)
        bar=ttk.Scrollbar(shell,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y')
        canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
        content=tk.Frame(canvas,bg=BG);wid=canvas.create_window(0,0,window=content,anchor='nw')
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        root.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
        content.columnconfigure(0,weight=1,uniform='columns');content.columnconfigure(1,weight=1,uniform='columns')
        a=Card(content);a.grid(row=0,column=0,sticky='new',padx=(0,8),pady=(0,12))
        b=Card(content);b.grid(row=0,column=1,sticky='new',padx=(8,0),pady=(0,12))
        left=a.body;right=b.body
        self.label(left,'Overlay settings',17,ACCENT)
        ttk.Checkbutton(left,text='Enable in-game HUD',variable=self.enabled).pack(anchor='w',pady=6)
        ttk.Checkbutton(left,text='Show expansions and artifacts',variable=self.rules).pack(anchor='w',pady=6)
        self.label(left,'Position');ttk.Combobox(left,textvariable=self.side,values=['Left','Right'],state='readonly').pack(fill='x')
        for title,var,lo,hi in [('Opacity',self.opacity,.35,1),('Scale',self.scale,.75,1.5)]:
            self.label(left,title);tk.Scale(left,from_=lo,to=hi,resolution=.05,orient='horizontal',variable=var,bg=PANEL,fg=FG,highlightthickness=0,troughcolor='#28445c',activebackground=ACCENT).pack(fill='x')
        self.label(left,'Recommendations per rarity');ttk.Combobox(left,textvariable=self.picks,values=['1','2','3'],state='readonly').pack(fill='x')
        self.button(left,'Save HUD settings',self.save).pack(fill='x',pady=(12,6))
        tk.Label(left,textvariable=self.ack,bg=PANEL,fg=MUTED,wraplength=280,justify='left').pack(anchor='w')
        self.label(right,'Live detection',17,ACCENT)
        self.field_labels={}
        for k in FIELDS:
            row=tk.Frame(right,bg=PANEL);row.pack(fill='x',pady=3)
            tk.Label(row,text=k.title(),bg=PANEL,fg=MUTED,font=('Segoe UI',10,'bold')).pack(anchor='w')
            lbl=tk.Label(row,textvariable=self.values[k],bg=PANEL,fg=FG,wraplength=290,justify='left',font=('Segoe UI',11))
            lbl.pack(anchor='w');self.field_labels[k]=lbl
        self.button(right,'Install / update game bridge',self.install_bridge).pack(fill='x',pady=(12,6))
        self.button(right,'Open data folder',lambda:os.startfile(ROOT)).pack(fill='x')
        hist=Card(content);hist.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,12))
        self.label(hist.body,'Activity / detected changes',17,ACCENT)
        self.history=tk.Listbox(hist.body,height=7,bg='#0c1524',fg=FG,selectbackground='#28445c',relief='flat',highlightthickness=0,font=('Segoe UI',10))
        self.history.pack(fill='x',pady=8)
        self.button(hist.body,'Clear activity',lambda:self.history.delete(0,'end')).pack(anchor='e')
        footer=tk.Frame(root,bg=BG);footer.pack(fill='x',padx=22,pady=8)
        tk.Label(footer,textvariable=self.status,bg=BG,fg=MUTED).pack(side='left')
        tk.Label(footer,text='F8  •  Toggle in-game HUD',bg=BG,fg=MUTED).pack(side='right')
        self.poll()
    def label(self,p,t,size=11,color=FG):
        tk.Label(p,text=t,bg=p.cget('bg'),fg=color,font=('Segoe UI',size,'bold')).pack(anchor='w',pady=(6,3))
    def button(self,p,t,cmd):
        return tk.Button(p,text=t,command=cmd,bg='#24435b',fg=FG,activebackground='#355970',activeforeground=FG,relief='flat',padx=12,pady=9,cursor='hand2')
    def log(self,text):
        self.history.insert(0,time.strftime('%H:%M:%S')+'  '+text)
        if self.history.size()>150:self.history.delete(150,'end')
    def poll(self):
        self.update_poll()
        try:
            stamp=STATE.stat().st_mtime_ns
            age=max(0,time.time()-stamp/1e9)
            if age>6: raise TimeoutError('Bridge heartbeat expired')
            if stamp!=self.stamp or not self.connected:
                raw=json.loads(STATE.read_text(encoding='utf-8'))
                decoded=decode(raw)
                if not self.connected:self.log('Bridge connected — valid packet received')
                for event in changes(self.previous,decoded):self.log(event)
                self.previous=decoded;self.stamp=stamp;self.packets+=1;self.connected=True
                for k,v in decoded.items():
                    self.values[k].set(('Detected: ' if v is not None else '')+display(v))
                    self.field_labels[k].configure(fg=ACCENT if v is not None else MUTED)
                bridge=raw.get('bridge_version','legacy')
                self.link.set('Live bridge • '+bridge)
                self.indicator.configure(bg='#164238',fg=ACCENT)
            self.heartbeat.set(f'Last packet {age:.1f}s ago  •  {self.packets} reads')
        except (OSError,ValueError,TypeError) as exc:
            if self.connected:self.log('Connection interrupted: '+str(exc))
            self.connected=False
            self.link.set('Waiting / stale bridge')
            self.indicator.configure(bg='#443229',fg='#ffc78a')
            self.heartbeat.set('No fresh valid packet')
            for k in FIELDS:
                self.values[k].set('Last known: '+display(self.previous[k]) if self.previous.get(k) is not None else 'Not detected')
                self.field_labels[k].configure(fg=MUTED)
        self.root.after(1000,self.poll)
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
            self.ack.set('Saved locally • game acknowledgement unavailable')
            self.log('HUD settings saved to disk')
        except OSError as e: messagebox.showerror('HUD',str(e),parent=self.root)
    def install_bridge(self):
        if messagebox.askyesno('Bridge','Close Risk of Rain 2 before continuing. Is it closed?',parent=self.root):
            try: os.startfile(Path(__file__).resolve().parent/'Install_Bridge.bat')
            except OSError as e: messagebox.showerror('Bridge',str(e),parent=self.root)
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
