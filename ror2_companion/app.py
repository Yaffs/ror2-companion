import os, json, time, threading, queue, subprocess, sys, argparse, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import updater
import launcher
import bridge_setup
import keybindings
from tray import Tray
from telemetry import decode, display, changes, FIELDS

ROOT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Yaffs' / 'RoR2Companion'
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'run.json'
VERSION = updater.VERSION
BG='#0c1321'; PANEL='#172538'; FG='#edf5ff'; MUTED='#9cafc9'; ACCENT='#83b8ff'; BORDER='#2b4059'; SOFT='#263f62'; HEADER='#121d2e'

def rounded_shape(canvas,x1,y1,x2,y2,r,**kw):
    r=max(0,min(r,(x2-x1)/2,(y2-y1)/2))
    # Repeated tangent points keep the straight edges straight.
    points=(x1+r,y1,x2-r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y1+r,
            x2,y2-r,x2,y2-r,x2,y2,x2-r,y2,x2-r,y2,
            x1+r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y2-r,
            x1,y1+r,x1,y1+r,x1,y1,x1+r,y1)
    return canvas.create_polygon(*points,smooth=True,splinesteps=32,**kw)

def blend(a,b,t):
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))

class Rounded(tk.Canvas):
    def __init__(self,parent,fill=PANEL,radius=26,**kw):
        super().__init__(parent,bg=parent.cget('bg'),highlightthickness=0,bd=0,**kw)
        self.fill=fill;self.radius=radius
        self.bind('<Configure>',self.redraw)
    def redraw(self,e=None):
        w,h=self.winfo_width(),self.winfo_height()
        self.delete('shape')
        if min(w,h)<8:return
        rounded_shape(self,1,1,w-2,h-2,self.radius,fill=self.fill,outline=BORDER,tags='shape')
        self.tag_lower('shape')

class Card(Rounded):
    def __init__(self,parent):
        super().__init__(parent)
        self.body=tk.Frame(self,bg=PANEL)
        self.window=self.create_window(22,20,anchor='nw',window=self.body)
        self.body.bind('<Configure>',self.fit)
        self.bind('<Configure>',self.resize,add='+')
    def fit(self,e=None):
        h=self.body.winfo_reqheight()+40
        if int(self.cget('height'))!=h:self.configure(height=h)
    def resize(self,e):
        self.itemconfigure(self.window,width=max(1,e.width-44))
        self.fit()

class Pill(Rounded):
    def __init__(self,parent,text,command,selected=False,nav_icon=None):
        self.text=text;self.command=command;self.selected=selected;self.nav_icon=nav_icon
        self.hover=False;self.pressed=False;self.level=0.;self.job=None
        super().__init__(parent,fill=PANEL,radius=24,height=44,width=max(100,len(text)*8+32),takefocus=True)
        self.bind('<Motion>',self.motion)
        self.bind('<Leave>',lambda e:self.state(False))
        self.bind('<ButtonPress-1>',self.press)
        self.bind('<ButtonRelease-1>',self.release)
        self.bind('<space>',lambda e:self.command())
        self.bind('<Return>',lambda e:self.command())
        self.bind('<FocusIn>',self.redraw);self.bind('<FocusOut>',self.redraw)
    def inside(self,e):
        w,h=self.winfo_width(),self.winfo_height()
        r=min(21,(w-6)/2,(h-6)/2)
        if r<=0 or not (3<=e.x<=w-3 and 3<=e.y<=h-3):return False
        cx=max(3+r,min(w-3-r,e.x));cy=max(3+r,min(h-3-r,e.y))
        return (e.x-cx)**2+(e.y-cy)**2<=r*r
    def motion(self,e):
        self.state(self.inside(e))
    def state(self,value):
        if value==self.hover:return
        self.hover=value;self.configure(cursor='hand2' if value else '')
        if self.job is None:self.animate()
    def animate(self):
        target=float(self.hover)
        self.level+=(target-self.level)*.3
        if abs(target-self.level)<.015:self.level=target
        self.redraw()
        self.job=self.after(16,self.animate) if self.level!=target else None
    def press(self,e):
        if self.inside(e):
            self.focus_set();self.pressed=True;self.redraw()
    def release(self,e):
        was=self.pressed;self.pressed=False;self.redraw()
        if was and self.inside(e):self.command()
    def redraw(self,e=None):
        self.delete('all');w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<8:return
        active=self.selected or self.focus_get()==self
        fill=blend(SOFT if self.selected else PANEL,'#35567c',self.level)
        edge=blend(ACCENT if active else BORDER,ACCENT,self.level*.8)
        if self.pressed:fill='#3a6089'
        rounded_shape(self,3,3,w-3,h-3,24,fill=fill,outline=edge,width=2 if active else 1)
        if self.nav_icon:
            ink=ACCENT if self.selected else MUTED
            draw_icon(self,20,h/2,self.nav_icon,ink)
            self.create_text(37,h/2,anchor='w',text=self.text,fill=ACCENT if self.selected else FG,font=('Segoe UI',10,'bold'))
        else:self.create_text(w/2,h/2,text=self.text,fill=ACCENT if self.selected else FG,font=('Segoe UI',10,'bold'))

def draw_icon(c,x,y,kind,ink):
    if kind=='home':
        c.create_polygon(x-9,y-1,x,y-9,x+9,y-1,fill='',outline=ink,width=2)
        c.create_rectangle(x-6,y-1,x+6,y+8,outline=ink,width=2)
    elif kind=='hud':
        c.create_rectangle(x-9,y-6,x+9,y+6,outline=ink,width=2);c.create_line(x-4,y+9,x+4,y+9,fill=ink,width=2)
    elif kind=='radar':
        for r in (4,9):c.create_oval(x-r,y-r,x+r,y+r,outline=ink,width=1.5)
        c.create_line(x,y,x+8,y-8,fill=ink,width=2)
    elif kind=='pulse':c.create_line(x-10,y,x-5,y,x-2,y-7,x+2,y+7,x+5,y,x+10,y,fill=ink,width=2)
    elif kind=='download':
        c.create_line(x,y-9,x,y+3,x-5,y-2,x,y+3,x+5,y-2,fill=ink,width=2)
        c.create_line(x-8,y+5,x-8,y+9,x+8,y+9,x+8,y+5,fill=ink,width=2)
    else:
        c.create_oval(x-8,y-8,x+8,y+8,outline=ink,width=2);c.create_oval(x-3,y-3,x+3,y+3,outline=ink,width=2)

class StatusPill(tk.Canvas):
    def __init__(self,parent,var):
        super().__init__(parent,bg=parent.cget('bg'),height=38,width=228,highlightthickness=0)
        self.var=var;self.fill='#443229';self.fg='#ffc78a'
        self.bind('<Configure>',self.draw)
        var.trace_add('write',lambda *args:self.draw())
    def set_colors(self,bg,fg):
        self.fill=bg;self.fg=fg;self.draw()
    def draw(self,e=None):
        self.delete('all');w,h=self.winfo_width(),self.winfo_height()
        if min(w,h)<8:return
        rounded_shape(self,1,2,w-2,h-2,19,fill=self.fill,outline='')
        self.create_oval(13,h/2-4,21,h/2+4,fill=self.fg,outline='')
        self.create_text(29,h/2,anchor='w',text=self.var.get(),fill=self.fg,font=('Segoe UI',10,'bold'))

class Toggle(tk.Canvas):
    def __init__(self,parent,text,var):
        super().__init__(parent,bg=PANEL,height=32,highlightthickness=0,takefocus=True,cursor='hand2')
        self.text=text;self.var=var
        self.bind('<Configure>',self.draw);self.bind('<Button-1>',self.flip);self.bind('<space>',self.flip)
        self.bind('<FocusIn>',self.draw);self.bind('<FocusOut>',self.draw)
        var.trace_add('write',lambda *args:self.draw())
    def flip(self,e=None):
        self.focus_set();self.var.set(not self.var.get())
    def draw(self,e=None):
        self.delete('all');w=self.winfo_width()
        if w<60:return
        self.create_text(0,16,anchor='w',text=self.text,fill=FG,font=('Segoe UI',10))
        self.create_line(w-35,16,w-12,16,width=20,capstyle='round',fill=ACCENT if self.var.get() else BORDER)
        x=w-12 if self.var.get() else w-35
        self.create_oval(x-7,9,x+7,23,fill=PANEL if self.var.get() else MUTED,outline=FG if self.focus_get()==self else '')

class App:
    def __init__(self,root):
        self.root=root;root.title('ROR2 Companion | '+VERSION);root.geometry('1140x740');root.minsize(1000,600);root.configure(bg=BG)
        icon=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'RoR2Companion.ico'
        if icon.exists():
            try:root.iconbitmap(str(icon))
            except tk.TclError:pass
        self.update_queue=queue.Queue();self.updating=False;self.available_update=None
        self.update_progress=tk.DoubleVar(value=0)
        self.repo_var=tk.StringVar(value=self.read_update_repo())
        self.auto_bridge=tk.BooleanVar(value=True);self.bridge_retry=None;self.last_bridge_result=None
        self.status=tk.StringVar(value='Ready');self.link=tk.StringVar(value='Waiting for bridge')
        self.heartbeat=tk.StringVar(value='No valid packets received');self.ack=tk.StringVar(value='Settings not changed')
        self.choice_status=tk.StringVar(value='Item choice: not detected');self.last_choice=None
        self.radar_status=tk.StringVar(value='Stage radar: waiting for game')
        self.last_radar_stage=None
        self.close_to_tray=tk.BooleanVar(value=True)
        self.tray_status=tk.StringVar(value='Starting notification area…')
        self.load()
        self.tray_queue=queue.Queue();self.tray=Tray(self.tray_queue,icon)
        self.hidden=False;self.closing=False;self.save_job=None
        self.previous={};self.stamp=None;self.packets=0;self.connected=False
        self.values={k:tk.StringVar(value='Not detected') for k in FIELDS}
        style=ttk.Style();style.theme_use('clam')
        style.configure('TCheckbutton',background=PANEL,foreground=FG)
        style.map('TCheckbutton',background=[('active',PANEL)],foreground=[('active',FG)])
        style.configure('TCombobox',fieldbackground=PANEL,foreground=FG,background=BORDER)
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)])
        root.option_add('*TCombobox*Listbox.background',PANEL);root.option_add('*TCombobox*Listbox.foreground',FG)
        header=Card(root)
        header.pack(fill='x',padx=16,pady=(14,8))
        header.fill=HEADER;header.body.configure(bg=HEADER)
        top=tk.Frame(header.body,bg=HEADER);top.pack(fill='x',pady=(0,8))
        tk.Label(top,text='ROR2 / COMPANION',font=('Segoe UI',19,'bold'),bg=HEADER,fg=FG).pack(side='left')
        tk.Label(top,text='v'+VERSION,bg=HEADER,fg=MUTED).pack(side='right',padx=(12,0))
        self.indicator=StatusPill(top,self.link);self.indicator.pack(side='right')
        nav=tk.Frame(header.body,bg=HEADER);nav.pack(fill='x')
        self.nav={}
        for title,ico in zip(('Live detection','Updates','Settings','Keybinds'),('pulse','download','gear','gear')):
            p=Pill(nav,title,lambda t=title:self.navigate(t),selected=title=='Live detection',nav_icon=ico)
            p.configure(height=37,width=140);p.pack(side='left',fill='x',expand=True,padx=3);self.nav[title]=p
        heading=tk.Frame(root,bg=BG);heading.pack(fill='x',padx=34,pady=(6,12))
        self.page_title=tk.StringVar(value='Live detection');self.page_sub=tk.StringVar(value='Inspect incoming game telemetry and activity')
        tk.Label(heading,textvariable=self.page_title,font=('Segoe UI',25,'bold'),bg=BG,fg=FG).pack(anchor='w')
        tk.Label(heading,textvariable=self.page_sub,font=('Segoe UI',11),bg=BG,fg=MUTED).pack(anchor='w')
        shell=tk.Frame(root,bg=BG);shell.pack(fill='both',expand=True,padx=34)
        canvas=tk.Canvas(shell,bg=BG,highlightthickness=0)
        style.configure('Quiet.Vertical.TScrollbar',background='#34475b',troughcolor=BG,bordercolor=BG,arrowcolor=MUTED,lightcolor=BG,darkcolor=BG,arrowsize=10)
        bar=ttk.Scrollbar(shell,orient='vertical',command=canvas.yview,style='Quiet.Vertical.TScrollbar');bar.pack(side='right',fill='y')
        canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
        content=tk.Frame(canvas,bg=BG);wid=canvas.create_window(0,0,window=content,anchor='nw')
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        self.scroll_target=None;self.scroll_job=None;self.canvas=canvas
        root.bind('<MouseWheel>',self.scroll)
        self.pages={p:tk.Frame(content,bg=BG) for p in self.nav}
        def make_card(parent,title,subtitle=None):
            c=Card(parent)
            self.label(c.body,title,15,FG)
            if subtitle:tk.Label(c.body,text=subtitle,bg=PANEL,fg=MUTED,font=('Segoe UI',10)).pack(anchor='w',pady=(0,10))
            return c
        def columns(parent,items):
            for i,card in enumerate(items):
                parent.columnconfigure(i,weight=1,uniform='cards')
                card.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 6,0 if i==len(items)-1 else 6),pady=(0,12))
        live=self.pages['Live detection']
        self.bindings=keybindings.load(ROOT)
        self.hotkey_hint=tk.StringVar()
        self.refresh_key_hint()
        tk.Label(live,textvariable=self.hotkey_hint,bg=BG,fg=ACCENT,font=('Segoe UI',11)).grid(row=1,column=0,columnspan=2,sticky='w',pady=8)
        a=make_card(live,'Run telemetry','Values decoded from the bridge')
        b=make_card(live,'Session diagnostics','Latest packet and activity history')
        columns(live,[a,b]);left=a.body;right=b.body
        self.field_labels={}
        for k in FIELDS:
            row=tk.Frame(left,bg=PANEL);row.pack(fill='x',pady=3)
            tk.Label(row,text=k.title(),bg=PANEL,fg=MUTED,font=('Segoe UI',10,'bold')).pack(anchor='w')
            lbl=tk.Label(row,textvariable=self.values[k],bg=PANEL,fg=FG,wraplength=400,justify='left',font=('Segoe UI',11))
            lbl.pack(anchor='w');self.field_labels[k]=lbl
        tk.Label(left,textvariable=self.choice_status,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=6)
        tk.Label(left,textvariable=self.radar_status,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=6)
        self.hud_status=tk.StringVar(value='HUD: not verified')
        tk.Label(right,textvariable=self.heartbeat,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=4)
        tk.Label(right,textvariable=self.hud_status,bg=PANEL,fg=MUTED,wraplength=400,justify='left').pack(anchor='w',pady=4)
        self.history=tk.Listbox(right,height=8,bg=HEADER,fg=FG,selectbackground=SOFT,relief='flat',highlightthickness=0,font=('Segoe UI',10))
        self.history.pack(fill='x',pady=8)
        self.history.bind('<MouseWheel>',lambda e:(self.history.yview_scroll(-int(e.delta/120),'units'),'break')[1])
        self.button(right,'Clear activity',self.clear_activity).pack(fill='x',pady=2)
        self.button(right,'Copy HUD diagnostics',self.copy_diagnostics).pack(fill='x',pady=2)
        self.bridge_queue=queue.Queue();self.bridge_building=False
        game,bep=bridge_setup.load_preset(ROOT)
        self.bridge_game=tk.StringVar(value=game);self.bridge_bep=tk.StringVar(value=bep)
        self.bridge_install_status=tk.StringVar(value='Saved paths loaded' if (ROOT/'bridge-paths.json').exists() else 'Select or confirm your installation paths once.')
        updates=self.pages['Updates']
        a=make_card(updates,'Application updates','Verified GitHub release packages')
        b=make_card(updates,'Game bridge','Manage the plugin installed in Risk of Rain 2')
        columns(updates,[a,b])
        tk.Label(a.body,text='v'+VERSION,bg=PANEL,fg=FG,font=('Segoe UI',24,'bold')).pack(anchor='w')
        tk.Label(a.body,textvariable=self.status,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=12)
        tk.Label(a.body,textvariable=self.repo_var,bg=PANEL,fg=MUTED,wraplength=400,justify='left').pack(anchor='w')
        self.button(a.body,'Check for updates',self.update_check).pack(fill='x',pady=4)
        self.button(a.body,'Install update & restart',self.install_update).pack(fill='x',pady=4)
        style.configure('Update.Horizontal.TProgressbar',troughcolor=HEADER,background=ACCENT,bordercolor=BORDER,lightcolor=ACCENT,darkcolor=ACCENT)
        ttk.Progressbar(a.body,variable=self.update_progress,maximum=100,style='Update.Horizontal.TProgressbar').pack(fill='x',pady=8)
        self.label(a.body,'Release notes')
        self.notes_box=tk.Text(a.body,height=7,wrap='word',bg=HEADER,fg=FG,relief='flat',font=('Segoe UI',10),padx=8,pady=8)
        self.notes_box.pack(fill='x',pady=4)
        self.notes_box.bind('<MouseWheel>',lambda e:(self.notes_box.yview_scroll(-int(e.delta/120),'units'),'break')[1])
        self.show_release_notes('Check for updates to view release notes.')
        self.button(a.body,'Change update repository',self.change_update_repo).pack(fill='x',pady=4)
        tk.Label(b.body,text='Required bridge: '+bridge_setup.BRIDGE_VERSION+'\nUses your saved profile. Closes no game processes; waits for the game to exit.',bg=PANEL,fg=MUTED,wraplength=400,justify='left').pack(anchor='w',pady=5)
        self.bridge_installed=tk.StringVar(value='Installed bridge: checking')
        tk.Label(b.body,textvariable=self.bridge_installed,bg=PANEL,fg=FG,wraplength=400,justify='left').pack(anchor='w')
        Toggle(b.body,'Automatically update game bridge',self.auto_bridge).pack(fill='x',pady=6)
        for title,var in [('Game directory',self.bridge_game),('BepInEx profile directory',self.bridge_bep)]:
            self.label(b.body,title)
            row=tk.Frame(b.body,bg=PANEL);row.pack(fill='x',pady=(0,6))
            tk.Entry(row,textvariable=var,bg=HEADER,fg=FG,insertbackground=FG,relief='flat',highlightthickness=1,highlightbackground=BORDER,highlightcolor=ACCENT,font=('Segoe UI',10)).pack(side='left',fill='x',expand=True,ipady=8)
            browse=self.button(row,'Browse',lambda v=var:self.browse_bridge(v));browse.configure(width=85,height=36);browse.pack(side='right',padx=(5,0))
        self.button(b.body,'Save installation preset',self.save_bridge_preset).pack(fill='x',pady=4)
        self.button(b.body,'Auto-detect folders',self.detect_bridge_paths).pack(fill='x',pady=4)
        self.button(b.body,'Install / update game bridge',self.install_bridge).pack(fill='x',pady=4)
        tk.Label(b.body,textvariable=self.bridge_install_status,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=6)
        self.button(b.body,'View bridge build log',self.open_bridge_log).pack(fill='x',pady=4)
        self.button(b.body,'Open data folder',lambda:os.startfile(ROOT)).pack(fill='x',pady=4)
        settings=self.pages['Settings']
        a=make_card(settings,'Background operation','Windows notification area')
        b=make_card(settings,'Preferences & diagnostics','Local settings and hotkeys')
        columns(settings,[a,b])
        Toggle(a.body,'Close window to system tray',self.close_to_tray).pack(fill='x',pady=6)
        tk.Label(a.body,textvariable=self.tray_status,bg=PANEL,fg=ACCENT,wraplength=400,justify='left').pack(anchor='w',pady=6)
        tk.Label(a.body,text='Use the tray icon to reopen, check updates or exit. Detection continues while hidden.',bg=PANEL,fg=MUTED,wraplength=400,justify='left').pack(anchor='w',pady=6)
        self.button(a.body,'Hide to tray',self.hide_to_tray).pack(fill='x',pady=4)
        self.button(a.body,'Exit Companion',self.exit_requested).pack(fill='x',pady=4)
        self.button(b.body,'Configure keybinds',lambda:self.navigate('Keybinds')).pack(fill='x',pady=4)
        self.button(b.body,'Open data folder',lambda:os.startfile(ROOT)).pack(fill='x',pady=4)
        self.button(b.body,'Copy diagnostics',self.copy_diagnostics).pack(fill='x',pady=4)
        keypage=self.pages['Keybinds']
        keycard=make_card(keypage,'In-game keybinds','Click a key, then press its replacement. Changes save immediately.')
        keycard.pack(fill='x',pady=(0,12))
        self.key_labels={}
        self.key_status=tk.StringVar(value='Bindings are local and apply in game within a second.')
        for action,title in keybindings.LABELS.items():
            row=tk.Frame(keycard.body,bg=PANEL);row.pack(fill='x',pady=5)
            tk.Label(row,text=title,bg=PANEL,fg=FG,font=('Segoe UI',11)).pack(side='left')
            value=tk.StringVar(value=keybindings.label(self.bindings[action]))
            self.key_labels[action]=value
            entry=tk.Button(row,textvariable=value,command=lambda k=action:self.capture_key(k),bg=HEADER,fg=ACCENT,activebackground=SOFT,activeforeground=FG,relief='flat',width=12,font=('Segoe UI',11,'bold'))
            entry.pack(side='right',ipady=5)
        tk.Label(keycard.body,textvariable=self.key_status,bg=PANEL,fg=MUTED,wraplength=700,justify='left').pack(anchor='w',pady=8)
        self.button(keycard.body,'Restore default bindings',self.reset_keys).pack(fill='x',pady=4)
        tk.Label(keycard.body,text='Function keys, letters, numbers and navigation keys supported. Avoid keys already used by the game. Escape cancels capture.',bg=PANEL,fg=MUTED,wraplength=700,justify='left').pack(anchor='w',pady=6)
        footer=tk.Frame(root,bg=BG);footer.pack(fill='x',padx=34,pady=8)
        tk.Label(footer,textvariable=self.ack,bg=BG,fg=MUTED).pack(side='left')
        tk.Label(footer,textvariable=self.hotkey_hint,bg=BG,fg=MUTED).pack(side='right')
        self.nav_target='Live detection'
        self.navigate('Live detection')
        self.root.protocol('WM_DELETE_WINDOW',self.close_window)
        self.root.bind('<Destroy>',self.on_destroy,add='+')
        for var in [self.close_to_tray,self.auto_bridge]:
            var.trace_add('write',self.schedule_save)
        if '--smoke-test' not in sys.argv:
            self.tray.start()
            self.root.after(1200,lambda:self.update_check(automatic=True))
            self.schedule_bridge_sync(2500)
        self.auto_bridge.trace_add('write',lambda *_:self.schedule_bridge_sync(500) if '--smoke-test' not in sys.argv else None)
        self.root.after(150,self.poll_tray)
        self.root.after(150,self.poll_updates)
        self.poll()
    def refresh_key_hint(self):
        self.hotkey_hint.set('In-game settings: '+keybindings.label(self.bindings['settings']))
    def apply_keys(self,bindings):
        try:keybindings.save(ROOT,bindings)
        except (OSError,ValueError) as exc:
            self.key_status.set(str(exc));return False
        self.bindings=dict(bindings)
        for k,v in self.key_labels.items():v.set(keybindings.label(self.bindings[k]))
        self.refresh_key_hint()
        self.key_status.set('Saved • applied automatically in game')
        return True
    def reset_keys(self):
        self.apply_keys(keybindings.DEFAULTS)
    def capture_key(self,action):
        dialog=tk.Toplevel(self.root);dialog.title('Assign key');dialog.transient(self.root)
        dialog.configure(bg=PANEL);dialog.resizable(False,False)
        tk.Label(dialog,text=keybindings.LABELS[action]+'\nPress a new key or Escape to cancel.',bg=PANEL,fg=FG,padx=24,pady=24).pack()
        note=tk.StringVar(value='')
        tk.Label(dialog,textvariable=note,bg=PANEL,fg=ACCENT,padx=12,pady=8).pack()
        def capture(event):
            if event.keysym=='Escape':dialog.destroy();return 'break'
            key=keybindings.from_event(event.keysym)
            if key is None or event.state & 0x000d:
                note.set('Choose a supported single key, without modifiers.');return 'break'
            if any(k!=action and v==key for k,v in self.bindings.items()):
                note.set('That key is already assigned.');return 'break'
            candidate=dict(self.bindings);candidate[action]=key
            if self.apply_keys(candidate):dialog.destroy()
            else:note.set(self.key_status.get())
            return 'break'
        dialog.bind('<KeyPress>',capture);dialog.grab_set();dialog.focus_force()
    def schedule_save(self,*args):
        if self.save_job is not None:self.root.after_cancel(self.save_job)
        self.save_job=self.root.after(250,self.save)
    def flush_settings(self):
        if self.save_job is not None:
            self.root.after_cancel(self.save_job);self.save_job=None
            self.save()
    def clear_activity(self):
        self.history.delete(0,'end')
    def restore_window(self):
        self.hidden=False;self.root.deiconify();self.root.lift()
        try:self.root.focus_force()
        except tk.TclError:pass
    def hide_to_tray(self):
        if not self.tray.ready.is_set():
            self.restore_window()
            messagebox.showwarning('System tray','The notification area is not ready. The window will remain open.',parent=self.root);return
        if self.updating:
            messagebox.showinfo('Update','Finish the current update before hiding the window.',parent=self.root);return
        self.flush_settings()
        self.hidden=True;self.root.withdraw()
    def close_window(self):
        if self.close_to_tray.get():self.hide_to_tray()
        else:self.exit_requested()
    def exit_requested(self):
        if self.bridge_building:
            self.restore_window()
            messagebox.showinfo('Bridge','Finish the bridge installation before exiting.',parent=self.root);return
        if self.updating:
            self.restore_window()
            messagebox.showinfo('Update','Finish the current update before exiting.',parent=self.root);return
        self.shutdown()
    def shutdown(self):
        if self.closing:return
        self.closing=True
        self.flush_settings();self.tray.stop();self.root.destroy()
    def on_destroy(self,event):
        if event.widget is self.root and not self.closing:
            self.closing=True;self.tray.stop()
    def poll_tray(self):
        if self.closing:return
        while True:
            try:cmd=self.tray_queue.get_nowait()
            except queue.Empty:break
            if cmd=='open':self.restore_window()
            elif cmd=='settings':self.restore_window();self.navigate('Settings')
            elif cmd=='updates':self.restore_window();self.navigate('Updates');self.update_check()
            elif cmd=='exit':self.exit_requested()
            elif cmd=='tray_failed':
                if self.hidden:self.restore_window()
        if self.closing:return
        self.tray.update(self.connected)
        self.tray_status.set('Tray icon ready • background monitoring active' if self.tray.ready.is_set() else ('Tray unavailable: '+self.tray.error if self.tray.error else 'Notification area not ready'))
        self.root.after(150,self.poll_tray)
    def scroll(self,event):
        c=self.canvas
        bounds=c.bbox('all')
        if not bounds:return
        height=max(1,bounds[3]-bounds[1]);first,last=c.yview()
        if last-first>=1:return
        target=first if self.scroll_target is None else self.scroll_target
        self.scroll_target=max(0,min(1-(last-first),target-event.delta/120*100/height))
        if self.scroll_job is None:self.animate_scroll()
        return 'break'
    def animate_scroll(self):
        first=self.canvas.yview()[0];delta=self.scroll_target-first
        if abs(delta)<.002 or abs(delta)*max(1,(self.canvas.bbox('all') or (0,0,0,1))[3])<1:
            self.canvas.yview_moveto(self.scroll_target);self.scroll_target=None;self.scroll_job=None
        else:
            self.canvas.yview_moveto(first+delta*.32)
            self.scroll_job=self.root.after(16,self.animate_scroll)
    def navigate(self,title):
        if self.scroll_job is not None:self.root.after_cancel(self.scroll_job)
        self.scroll_job=None;self.scroll_target=None;self.nav_target=title
        for page in self.pages.values():page.pack_forget()
        self.pages[title].pack(fill='x',expand=True)
        subtitles={'Live detection':'Inspect incoming game telemetry and activity','Updates':'Manage application releases and the game bridge','Settings':'Background operation and preferences','Keybinds':'Customize in-game keyboard shortcuts'}
        self.page_title.set(title);self.page_sub.set(subtitles[title])
        for name,button in self.nav.items():
            button.selected=name==title;button.redraw()
        self.canvas.update_idletasks();self.canvas.configure(scrollregion=self.canvas.bbox('all'));self.canvas.yview_moveto(0)
    def label(self,p,t,size=11,color=FG):
        tk.Label(p,text=t,bg=p.cget('bg'),fg=color,font=('Segoe UI',size,'bold')).pack(anchor='w',pady=(6,3))
    def button(self,p,t,cmd):
        return Pill(p,t,cmd)
    def log(self,text):
        self.history.insert(0,time.strftime('%H:%M:%S')+'  '+text)
        if self.history.size()>150:self.history.delete(150,'end')
    def poll(self):
        self.poll_bridge()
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
                    self.values[k].set(('✓  ' if v is not None else '')+display(v))
                    self.field_labels[k].configure(fg=ACCENT if v is not None else MUTED)
                bridge=raw.get('bridge_version','legacy')
                self.link.set('Live bridge • '+bridge)
                self.hud_status.set('HUD: '+str(raw.get('hud_status','Old bridge — reinstall recommended')))
                kind=raw.get('choice_status')
                rarity=raw.get('choice_rarity') or ''
                count=raw.get('choice_count',0)
                choice=(kind,rarity,count)
                labels={'idle':'Waiting for a drop','essence':'Command essence nearby','selection':'Selection menu open','fixed':'Fixed pickup nearby'}
                description=labels.get(kind,'Not detected')
                if rarity:description+=' • '+rarity
                if kind in ('essence','selection'):description+=f' • {count} available item choices'
                self.choice_status.set('Item choice: '+description)
                if choice!=self.last_choice and kind:
                    self.log('Item choice: '+description);self.last_choice=choice
                radar=raw.get('radar_status')
                if radar:
                    self.radar_status.set(f"Stage radar: {radar}\n{raw.get('radar_count',0)} found • {raw.get('radar_outlined',0)} outlined • {raw.get('radar_displayed',0)} icons\nScan interval: {raw.get('radar_interval','?')}s • {raw.get('radar_mode','?')}\n{raw.get('radar_summary','')}")
                    radar_stage=(raw.get('stage'),radar.startswith('Scanning'))
                    if radar_stage!=self.last_radar_stage and radar_stage[1]:
                        self.log(f"Stage radar: stage {raw.get('stage','?')} scan • {raw.get('radar_count',0)} found")
                    self.last_radar_stage=radar_stage
                else:self.radar_status.set('Stage radar: old bridge '+str(bridge)+' — required '+bridge_setup.BRIDGE_VERSION)
                details=[]
                for key,label in [('hud_error','HUD'),('data_error','Run data'),('rule_error','Rules'),('input_error','Hotkey'),('choice_error','Pickup observer')]:
                    if raw.get(key): details.append(label+': '+str(raw[key]))
                if raw.get('layout_status'): details.append('Layout: '+str(raw['layout_status']))
                if raw.get('radar_camera'): details.append('Radar camera: '+str(raw['radar_camera']))
                if raw.get('radar_scene'): details.append('Radar scene: '+str(raw['radar_scene']))
                if raw.get('radar_warnings'): details.append('Radar skipped objects/types: '+str(raw['radar_warnings']))
                if raw.get('radar_outline_error'): details.append('Outline error: '+str(raw['radar_outline_error']))
                if raw.get('keybind_error'): details.append('Keybinds: '+str(raw['keybind_error']))
                if raw.get('enemy_error'): details.append('Enemy outline: '+str(raw['enemy_error']))
                if raw.get('enemy_status'): details.append('Enemies: '+str(raw['enemy_status'])+' • '+str(raw.get('enemy_outlined',0))+' outlined')
                if raw.get('radar_error'): details.append('Radar error: '+str(raw['radar_error']))
                if raw.get('settings_error'): details.append('Game settings: '+str(raw['settings_error']))
                if raw.get('layout_error'): details.append('Layout error: '+str(raw['layout_error']))
                if raw.get('choice_detail'): details.append('Picker: '+str(raw['choice_detail']))
                if raw.get('hud_frames') is not None: details.insert(0,'Draw frames: '+str(raw['hud_frames']))
                if bridge!=bridge_setup.BRIDGE_VERSION: details.insert(0,'Required bridge: '+bridge_setup.BRIDGE_VERSION+' — see Updates.')
                if details: self.hud_status.set(self.hud_status.get()+'\n'+'\n'.join(details))
                self.indicator.set_colors(bg=SOFT,fg=ACCENT)
            self.heartbeat.set(f'Last packet {age:.1f}s ago  •  {self.packets} reads')
        except (OSError,ValueError,TypeError) as exc:
            if self.connected:self.log('Connection interrupted: '+str(exc))
            self.connected=False
            self.link.set('Waiting / stale bridge')
            self.radar_status.set('Stage radar: no fresh game data');self.last_radar_stage=None
            self.hud_status.set('HUD: no fresh game data')
            self.choice_status.set('Item choice: no fresh game data');self.last_choice=None
            self.indicator.set_colors(bg='#443229',fg='#ffc78a')
            self.heartbeat.set('No fresh valid packet')
            for k in FIELDS:
                self.values[k].set('Last known: '+display(self.previous[k]) if self.previous.get(k) is not None else 'Not detected')
                self.field_labels[k].configure(fg=MUTED)
        self.root.after(1000,self.poll)
    def load(self):
        # Legacy HUD file is read-only during migration. Never write gameplay settings.
        try:
            path=ROOT/'companion.cfg'
            source=path if path.is_file() else ROOT/'hud.cfg'
            d=dict(line.split('=',1) for line in source.read_text().splitlines() if '=' in line)
            self.close_to_tray.set(d.get('close_to_tray','1')=='1')
            self.auto_bridge.set(d.get('auto_bridge','1')=='1')
        except (OSError,ValueError):pass
    def save(self):
        if self.save_job is not None:self.root.after_cancel(self.save_job);self.save_job=None
        try:
            tmp=ROOT/'companion.cfg.tmp'
            tmp.write_text(f'close_to_tray={int(self.close_to_tray.get())}\nauto_bridge={int(self.auto_bridge.get())}\n',encoding='ascii')
            os.replace(tmp,ROOT/'companion.cfg')
            self.ack.set('Companion settings saved')
        except OSError as e:messagebox.showerror('Companion settings',str(e),parent=self.root)
    def copy_diagnostics(self):
        lines=['Companion '+VERSION,self.link.get(),self.heartbeat.get(),self.hud_status.get()]
        for name in ('run.json','bridge-build.log'):
            try:
                p=ROOT/name
                with p.open('r',encoding='utf-8',errors='replace') as f:
                    if name=='bridge-build.log':
                        from collections import deque
                        body=''.join(deque(f,maxlen=40))
                    else: body=f.read(16000)
                lines.append(name+':\n'+body)
            except OSError: lines.append(name+': missing')
        self.root.clipboard_clear();self.root.clipboard_append('\n\n'.join(lines))
        self.status.set('HUD diagnostics copied — paste into chat')
    def browse_bridge(self,var):
        path=filedialog.askdirectory(parent=self.root,initialdir=var.get() or str(Path.home()),mustexist=True)
        if path:var.set(path)
    def detect_bridge_paths(self):
        game,bep=bridge_setup.suggestions()
        if game:self.bridge_game.set(game)
        if bep:self.bridge_bep.set(bep)
        self.bridge_install_status.set('Review detected paths. Choose the active profile manually if several exist.')
    def save_bridge_preset(self,schedule=True):
        if self.bridge_building or self.updating:return None
        try:
            paths=bridge_setup.save_preset(ROOT,self.bridge_game.get(),self.bridge_bep.get())
            self.bridge_game.set(str(paths[0]));self.bridge_bep.set(str(paths[1]))
            self.bridge_install_status.set('Preset saved • ready for future updates')
            if schedule:self.schedule_bridge_sync(1500)
            return paths
        except (OSError,ValueError) as e:
            self.bridge_install_status.set(str(e))
            return None
    def open_bridge_log(self):
        try:os.startfile(ROOT/'bridge-build.log')
        except OSError:messagebox.showinfo('Bridge','No bridge build log is available yet.',parent=self.root)
    def schedule_bridge_sync(self, delay):
        if self.bridge_retry is not None:
            self.root.after_cancel(self.bridge_retry);self.bridge_retry=None
        if not self.closing and '--smoke-test' not in sys.argv:
            self.bridge_retry=self.root.after(delay,self.auto_bridge_sync)
    def auto_bridge_sync(self):
        self.bridge_retry=None
        if self.closing:return
        if self.updating or self.bridge_building:
            self.schedule_bridge_sync(3000);return
        paths=bridge_setup.confirmed_preset(ROOT)
        if paths is None:
            self.bridge_installed.set('Installed bridge: confirm a valid profile')
            if self.auto_bridge.get():self.bridge_install_status.set('Save an installation preset to enable automatic bridge updates.')
            return
        if not self.auto_bridge.get():
            current=bridge_setup.installed_version(ROOT,paths[1])
            self.bridge_installed.set('Installed bridge: '+(current or 'unverified'))
            self.bridge_install_status.set('Automatic bridge updates disabled. Manual installation is available.')
            return
        self.start_bridge_job(paths,automatic=True)
    def install_bridge(self):
        if self.bridge_building or self.updating:return
        paths=self.save_bridge_preset(schedule=False)
        if not paths:return
        if not messagebox.askyesno('Bridge','Install the bridge using your saved paths? Risk of Rain 2 must be closed.',parent=self.root):return
        if self.bridge_building or self.updating:return
        if self.bridge_retry is not None:self.root.after_cancel(self.bridge_retry);self.bridge_retry=None
        self.start_bridge_job(paths,automatic=False)
    def start_bridge_job(self,paths,automatic):
        self.bridge_building=True
        self.bridge_install_status.set('Checking installed bridge and game status…')
        source=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
        def work():
            try:
                progress=lambda msg:self.bridge_queue.put(('progress',msg))
                current=bridge_setup.installed_version(ROOT,paths[1])
                self.bridge_queue.put(('version',current or 'unverified'))
                if automatic:result=bridge_setup.reconcile(ROOT,source,paths,progress=progress)
                else:result=bridge_setup.install(ROOT,source,*paths,progress=progress)
                self.bridge_queue.put(('version',bridge_setup.installed_version(ROOT,paths[1]) or 'unverified'))
                self.bridge_queue.put(('success',result))
            except bridge_setup.GameRunning as exc:self.bridge_queue.put(('deferred',str(exc)))
            except Exception as exc:self.bridge_queue.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def poll_bridge(self):
        while True:
            try:kind,msg=self.bridge_queue.get_nowait()
            except queue.Empty:return
            if kind=='version':
                self.bridge_installed.set('Installed bridge: '+msg)
                continue
            self.bridge_install_status.set(msg)
            if kind=='progress':continue
            self.bridge_building=False
            if self.last_bridge_result!=(kind,msg):
                self.log('Bridge: '+msg);self.last_bridge_result=(kind,msg)
            if kind=='deferred' and self.auto_bridge.get():
                self.schedule_bridge_sync(15000)
    @staticmethod
    def read_update_repo():
        try:return (ROOT/'update_repo.txt').read_text(encoding='utf-8').strip() or 'Yaffs/ror2-companion'
        except OSError:return 'Yaffs/ror2-companion'
    def change_update_repo(self):
        if self.updating or self.bridge_building:return
        repo=simpledialog.askstring('GitHub updates','Public GitHub repository (owner/repository):',initialvalue=self.repo_var.get(),parent=self.root)
        if not repo:return
        import re
        repo=repo.strip()
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo):
            self.status.set('Invalid repository — expected owner/repository');return
        try:
            tmp=ROOT/'update_repo.txt.tmp';tmp.write_text(repo,encoding='utf-8');os.replace(tmp,ROOT/'update_repo.txt')
        except OSError as exc:
            self.status.set('Unable to save repository: '+str(exc));return
        self.repo_var.set(repo);self.available_update=None
        self.show_release_notes('Repository changed. Check for updates.')
        self.update_check()
    def show_release_notes(self,text):
        self.notes_box.configure(state='normal');self.notes_box.delete('1.0','end')
        self.notes_box.insert('1.0',text);self.notes_box.configure(state='disabled')
    def update_check(self,automatic=False):
        if self.updating or self.bridge_building:return
        repo=self.repo_var.get().strip()
        self.available_update=None;self.updating=True
        self.update_progress.set(0);self.status.set('Checking GitHub for updates…')
        def work():
            try:self.update_queue.put(('check',updater.check(repo)))
            except Exception as exc:self.update_queue.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def install_update(self):
        if self.updating or self.bridge_building:return
        if not self.available_update:
            self.update_check();return
        tag,asset=self.available_update
        self.flush_settings()
        self.updating=True;self.update_progress.set(0)
        self.status.set('Downloading '+tag+'…')
        def work():
            try:
                dest=updater.install(tag,asset,ROOT,progress=lambda *values:self.update_queue.put(('progress',values)))
                self.update_queue.put(('installed',dest))
            except Exception as exc:self.update_queue.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def poll_updates(self):
        if self.closing:return
        self.update_poll()
        if not self.closing:self.root.after(150,self.poll_updates)
    def update_poll(self):
        while True:
            try:kind,value=self.update_queue.get_nowait()
            except queue.Empty:return
            if kind=='progress':
                phase,done,total,speed=value
                if total:self.update_progress.set(min(100,done/total*100))
                if phase=='Downloading':
                    self.status.set(f'{phase} • {done/1048576:.1f}/{total/1048576:.1f} MB • {speed/1048576:.1f} MB/s' if total else f'{phase} • {done/1048576:.1f} MB')
                else:self.status.set(phase+'…')
                continue
            if kind=='installed':
                self.update_progress.set(100);self.status.set('Verified download • restarting…')
                def start_updated(path=value):
                    try:
                        launcher.launch(path)
                        self.update_queue.put(('launched',None))
                    except Exception as exc:self.update_queue.put(('launch_error',str(exc)))
                threading.Thread(target=start_updated,daemon=True).start()
                continue
            self.updating=False
            if kind=='check':
                if value is None:
                    self.status.set('You are up to date')
                    self.show_release_notes('No newer stable release is available.')
                else:
                    self.available_update=value
                    tag,asset=value
                    self.status.set('Available: '+tag+' — select Install update & restart')
                    self.show_release_notes(tag+'\n\n'+(asset.get('release_notes') or 'No release notes provided.'))
                    self.log('Update available: '+tag)
            elif kind in ('error','launch_error'):
                detail=('Update failed: ' if kind=='error' else 'New version failed to start — current version retained: ')+value
                self.status.set(detail);self.log(detail)
                try:
                    with (ROOT/'update-error.log').open('a',encoding='utf-8') as f:f.write(time.strftime('%Y-%m-%d %H:%M:%S')+' '+detail+'\n')
                except OSError:pass
            elif kind=='launched':
                self.root.after_idle(self.shutdown);return


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--ready-file',type=Path)
    parser.add_argument('--smoke-test',action='store_true')
    args=parser.parse_args()
    root=tk.Tk()
    root.withdraw()
    # A handoff target must start itself, rather than redirecting again.
    if not args.ready_file and not args.smoke_test:
        newer=launcher.newest(ROOT,VERSION,require_exe=True)
        if newer:
            try:
                launcher.launch(newer)
            except OSError as exc:
                messagebox.showerror('Update recovery',str(exc)+'\n\nOpening the previous working version.',parent=root)
            else:
                root.destroy()
                return
    try:
        app=App(root)
        root.deiconify()
        if args.smoke_test:
            import pystray
            from PIL import Image
            assert tuple(app.pages)==('Live detection','Updates','Settings','Keybinds')
            for page in app.pages:app.navigate(page)
            app.navigate('Live detection')
            app.tray.ready.set();app.hide_to_tray();assert app.hidden
            app.restore_window();assert not app.hidden
            app.tray.ready.clear()
        def ready():
            if args.ready_file:
                args.ready_file.write_text(VERSION,encoding='ascii')
            if args.smoke_test:root.after(250,app.shutdown)
        root.after(150,ready)
        root.mainloop()
    except Exception:
        detail=traceback.format_exc()
        try:(ROOT/'startup-error.log').write_text(detail,encoding='utf-8')
        except OSError:pass
        if not args.smoke_test:
            messagebox.showerror('Companion startup',detail,parent=root)
        raise


if __name__ == '__main__':
    main()
