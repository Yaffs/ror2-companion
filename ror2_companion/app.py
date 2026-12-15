import os, json, time, threading, queue, subprocess, sys, argparse, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import updater
import launcher
from telemetry import decode, display, changes, FIELDS

ROOT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Yaffs' / 'RoR2Companion'
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'run.json'
VERSION = updater.VERSION
BG='#090f1b'; PANEL='#141f30'; FG='#eef4ff'; MUTED='#9aaec7'; ACCENT='#69f0d1'; BORDER='#25354a'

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
    def __init__(self,parent,text,command,selected=False):
        self.text=text;self.command=command;self.selected=selected
        self.hover=False;self.pressed=False;self.level=0.;self.job=None
        super().__init__(parent,fill='#1d2c40',radius=24,height=44,width=max(100,len(text)*8+32),takefocus=True)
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
        fill=blend('#204b49' if self.selected else '#1d2c40','#315c64',self.level)
        edge=blend(ACCENT if active else '#2a3b50',ACCENT,self.level*.8)
        if self.pressed:fill='#366c65'
        rounded_shape(self,3,3,w-3,h-3,24,fill=fill,outline=edge,width=2 if active else 1)
        self.create_text(w/2,h/2,text=self.text,fill=ACCENT if self.selected else FG,font=('Segoe UI',10,'bold'))

class Choices(tk.Frame):
    def __init__(self,parent,var,options):
        super().__init__(parent,bg=PANEL)
        self.var=var;self.buttons={}
        for option in options:
            b=Pill(self,option,lambda v=option:var.set(v),selected=var.get()==option)
            b.configure(width=62,height=38)
            b.pack(side='left',fill='x',expand=True,padx=2)
            self.buttons[option]=b
        var.trace_add('write',self.sync)
    def sync(self,*args):
        for option,b in self.buttons.items():
            b.selected=self.var.get()==option;b.redraw()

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

class SmoothSlider(tk.Canvas):
    def __init__(self,parent,title,var,lo,hi):
        super().__init__(parent,bg=PANEL,height=51,highlightthickness=0,takefocus=True,cursor='hand2')
        self.title=title;self.var=var;self.lo=lo;self.hi=hi
        self.bind('<Configure>',self.draw)
        self.bind('<Button-1>',self.move);self.bind('<B1-Motion>',self.move)
        self.bind('<Left>',lambda e:self.step(-.01));self.bind('<Right>',lambda e:self.step(.01))
        self.bind('<Home>',lambda e:self.var.set(self.lo));self.bind('<End>',lambda e:self.var.set(self.hi))
        self.bind('<FocusIn>',self.draw);self.bind('<FocusOut>',self.draw)
        var.trace_add('write',lambda *args:self.draw())
    def step(self,d):
        self.var.set(round(max(self.lo,min(self.hi,self.var.get()+d)),2))
    def move(self,e):
        if self.focus_get()!=self:self.focus_set()
        fraction=max(0,min(1,(e.x-12)/max(1,self.winfo_width()-24)))
        value=round(self.lo+fraction*(self.hi-self.lo),2)
        if value!=self.var.get():self.var.set(value)
    def draw(self,e=None):
        self.delete('all');w=self.winfo_width()
        if w<25:return
        x=12+(w-24)*max(0,min(1,(self.var.get()-self.lo)/(self.hi-self.lo)))
        self.create_text(1,10,anchor='w',text=self.title,fill=MUTED,font=('Segoe UI',10))
        self.create_text(w-1,10,anchor='e',text=f'{self.var.get():.0%}',fill=FG,font=('Segoe UI',10,'bold'))
        self.create_line(12,34,w-12,34,fill='#24364b',width=7,capstyle='round')
        self.create_line(12,34,x,34,fill=ACCENT,width=7,capstyle='round')
        self.create_oval(x-8,26,x+8,42,fill=ACCENT,outline=FG if self.focus_get()==self else ACCENT)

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
        self.create_line(w-35,16,w-12,16,width=20,capstyle='round',fill='#287d6a' if self.var.get() else '#34445a')
        x=w-12 if self.var.get() else w-35
        self.create_oval(x-7,9,x+7,23,fill=ACCENT if self.var.get() else MUTED,outline=FG if self.focus_get()==self else '')

class App:
    def __init__(self,root):
        self.root=root;root.title('ROR2 Companion | '+VERSION);root.geometry('1080x740');root.minsize(860,510);root.configure(bg=BG)
        icon=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'RoR2Companion.ico'
        if icon.exists():
            try:root.iconbitmap(str(icon))
            except tk.TclError:pass
        self.update_queue=queue.Queue();self.updating=False
        self.status=tk.StringVar(value='Ready');self.link=tk.StringVar(value='Waiting for bridge')
        self.heartbeat=tk.StringVar(value='No valid packets received');self.ack=tk.StringVar(value='Settings not changed')
        self.enabled=tk.BooleanVar(value=True);self.rules=tk.BooleanVar(value=True)
        self.side=tk.StringVar(value='Right');self.opacity=tk.DoubleVar(value=.85);self.scale=tk.DoubleVar(value=1);self.picks=tk.StringVar(value='2')
        self.mode=tk.StringVar(value='Auto');self.show_expansions=tk.BooleanVar(value=True);self.show_artifacts=tk.BooleanVar(value=True);self.hide_idle=tk.BooleanVar(value=False)
        self.choice_status=tk.StringVar(value='Item choice: not detected');self.last_choice=None
        self.radar_enabled=tk.BooleanVar(value=True);self.radar_labels=tk.BooleanVar(value=True);self.radar_distances=tk.BooleanVar(value=True)
        self.radar_range=tk.StringVar(value='All');self.radar_limit=tk.StringVar(value='36')
        self.radar_filters={c:tk.BooleanVar(value=True) for c in ('Chest','Shrine','Newt','Printer','Scrapper','Drone','Shop','Barrel','Teleporter','Portal','Other')}
        self.radar_status=tk.StringVar(value='Stage radar: waiting for game')
        self.last_radar_stage=None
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
        self.indicator=StatusPill(strip,self.link)
        self.indicator.pack(side='left')
        tk.Label(strip,textvariable=self.heartbeat,bg=BG,fg=MUTED).pack(side='left',padx=12)
        tk.Label(strip,text='v'+VERSION,bg=BG,fg=MUTED).pack(side='right')
        nav=tk.Frame(root,bg=BG);nav.pack(fill='x',padx=22,pady=(0,10))
        self.nav={}
        for title in ('Overview','Overlay settings','Live detection','Activity'):
            p=Pill(nav,title,lambda t=title:self.navigate(t),selected=title=='Overview')
            p.pack(side='left',padx=(0,6));self.nav[title]=p
        # Scrollable content keeps controls accessible on smaller displays.
        shell=tk.Frame(root,bg=BG);shell.pack(fill='both',expand=True,padx=22)
        canvas=tk.Canvas(shell,bg=BG,highlightthickness=0)
        style.configure('Quiet.Vertical.TScrollbar',background='#34475b',troughcolor=BG,bordercolor=BG,arrowcolor=MUTED,lightcolor=BG,darkcolor=BG,arrowsize=10)
        bar=ttk.Scrollbar(shell,orient='vertical',command=canvas.yview,style='Quiet.Vertical.TScrollbar');bar.pack(side='right',fill='y')
        canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=bar.set)
        content=tk.Frame(canvas,bg=BG);wid=canvas.create_window(0,0,window=content,anchor='nw')
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        self.scroll_target=None;self.scroll_job=None
        root.bind('<MouseWheel>',self.scroll)
        self.canvas=canvas
        content.columnconfigure(0,weight=1,uniform='columns');content.columnconfigure(1,weight=1,uniform='columns')
        a=Card(content);a.grid(row=0,column=0,sticky='new',padx=(0,8),pady=(0,12))
        b=Card(content);b.grid(row=0,column=1,sticky='new',padx=(8,0),pady=(0,12))
        left=a.body;right=b.body
        self.label(left,'⚙  Overlay settings',17,FG)
        Toggle(left,'In-game HUD',self.enabled).pack(fill='x',pady=5)
        Toggle(left,'Show run settings',self.rules).pack(fill='x',pady=5)
        self.label(left,'Overlay mode');Choices(left,self.mode,['Compact','Auto','Full']).pack(fill='x')
        Toggle(left,'Show expansions',self.show_expansions).pack(fill='x',pady=3)
        Toggle(left,'Show artifacts',self.show_artifacts).pack(fill='x',pady=3)
        Toggle(left,'Hide when idle (Auto)',self.hide_idle).pack(fill='x',pady=3)
        self.label(left,'Position');Choices(left,self.side,['Left','Right']).pack(fill='x')
        for title,var,lo,hi in [('Opacity',self.opacity,.35,1),('Scale',self.scale,.75,1.5)]:
            SmoothSlider(left,title,var,lo,hi).pack(fill='x',pady=4)
        self.label(left,'Recommendations per rarity');Choices(left,self.picks,['1','2','3','4']).pack(fill='x')
        self.label(left,'Stage radar',17,FG)
        Toggle(left,'Highlight stage interactables (F6)',self.radar_enabled).pack(fill='x',pady=3)
        Toggle(left,'Show names',self.radar_labels).pack(fill='x',pady=3)
        Toggle(left,'Show distances',self.radar_distances).pack(fill='x',pady=3)
        self.label(left,'Marker range (m)');Choices(left,self.radar_range,['100','200','All']).pack(fill='x')
        self.label(left,'Maximum visible markers');Choices(left,self.radar_limit,['18','36','60']).pack(fill='x')
        self.label(left,'Interactable categories')
        for c,var in self.radar_filters.items():
            Toggle(left,c,var).pack(fill='x',pady=1)
        self.button(left,'Save HUD settings',self.save).pack(fill='x',pady=(12,6))
        self.button(left,'Reset in-game layout',self.reset_layout).pack(fill='x',pady=(0,6))
        tk.Label(left,text='In game: F7 edit • arrows move • PgUp/PgDn resize',bg=PANEL,fg=MUTED,wraplength=300,justify='left').pack(anchor='w',pady=4)
        tk.Label(left,textvariable=self.ack,bg=PANEL,fg=MUTED,wraplength=280,justify='left').pack(anchor='w')
        self.label(right,'◉  Live detection',17,FG)
        self.field_labels={}
        for k in FIELDS:
            row=tk.Frame(right,bg=PANEL);row.pack(fill='x',pady=3)
            tk.Label(row,text=k.title(),bg=PANEL,fg=MUTED,font=('Segoe UI',10,'bold')).pack(anchor='w')
            lbl=tk.Label(row,textvariable=self.values[k],bg=PANEL,fg=FG,wraplength=290,justify='left',font=('Segoe UI',11))
            lbl.pack(anchor='w');self.field_labels[k]=lbl
        tk.Label(right,textvariable=self.choice_status,bg=PANEL,fg=ACCENT,wraplength=300,justify='left').pack(anchor='w',pady=6)
        tk.Label(right,textvariable=self.radar_status,bg=PANEL,fg=ACCENT,wraplength=300,justify='left').pack(anchor='w',pady=6)
        self.hud_status=tk.StringVar(value='HUD: not verified')
        tk.Label(right,textvariable=self.hud_status,bg=PANEL,fg=MUTED,wraplength=300,justify='left').pack(anchor='w',pady=6)
        self.button(right,'Install / update game bridge',self.install_bridge).pack(fill='x',pady=(12,6))
        self.button(right,'Open data folder',lambda:os.startfile(ROOT)).pack(fill='x')
        self.button(right,'Copy HUD diagnostics',self.copy_diagnostics).pack(fill='x',pady=(6,0))
        hist=Card(content);hist.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,12))
        self.label(hist.body,'◷  Activity / detected changes',17,FG)
        self.history=tk.Listbox(hist.body,height=7,bg='#0c1524',fg=FG,selectbackground='#28445c',relief='flat',highlightthickness=0,font=('Segoe UI',10))
        self.history.pack(fill='x',pady=8)
        self.history.bind('<MouseWheel>',lambda e:(self.history.yview_scroll(-int(e.delta/120),'units'),'break')[1])
        self.button(hist.body,'Clear activity',lambda:self.history.delete(0,'end')).pack(anchor='e')
        footer=tk.Frame(root,bg=BG);footer.pack(fill='x',padx=22,pady=8)
        tk.Label(footer,textvariable=self.status,bg=BG,fg=MUTED).pack(side='left')
        tk.Label(footer,text='F6  •  Stage radar    F8  •  HUD',bg=BG,fg=MUTED).pack(side='right')
        self.canvas=canvas;self.cards=(a,b,hist);self.nav_target='Overview'
        self.poll()
        if '--smoke-test' not in sys.argv:
            self.root.after(1200, lambda: self.update_check(automatic=True))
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
        self.scroll_job=None;self.scroll_target=None
        self.nav_target=title
        a,b,hist=self.cards
        for card in self.cards:card.grid_remove()
        if title=='Overview':
            a.grid(row=0,column=0,columnspan=1,sticky='new',padx=(0,8));b.grid(row=0,column=1,columnspan=1,sticky='new',padx=(8,0));hist.grid(row=1,column=0,columnspan=2,sticky='ew')
        else:
            card={'Overlay settings':a,'Live detection':b,'Activity':hist}[title]
            card.grid(row=0,column=0,columnspan=2,sticky='new',padx=0)
        for name,button in self.nav.items():
            button.selected=name==title;button.redraw()
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(0)
    def label(self,p,t,size=11,color=FG):
        tk.Label(p,text=t,bg=p.cget('bg'),fg=color,font=('Segoe UI',size,'bold')).pack(anchor='w',pady=(6,3))
    def button(self,p,t,cmd):
        return Pill(p,t,cmd)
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
                    self.radar_status.set(f"Stage radar: {radar}\n{raw.get('radar_count',0)} found • {raw.get('radar_displayed',0)} visible\n{raw.get('radar_summary','')}")
                    radar_stage=(raw.get('stage'),radar.startswith('Scanning'))
                    if radar_stage!=self.last_radar_stage and radar_stage[1]:
                        self.log(f"Stage radar: stage {raw.get('stage','?')} scan • {raw.get('radar_count',0)} found")
                    self.last_radar_stage=radar_stage
                else:self.radar_status.set('Stage radar: bridge update required')
                details=[]
                for key,label in [('hud_error','HUD'),('data_error','Run data'),('rule_error','Rules'),('input_error','Hotkey'),('choice_error','Pickup observer')]:
                    if raw.get(key): details.append(label+': '+str(raw[key]))
                if raw.get('layout_status'): details.append('Layout: '+str(raw['layout_status']))
                if raw.get('radar_error'): details.append('Radar error: '+str(raw['radar_error']))
                if raw.get('layout_error'): details.append('Layout error: '+str(raw['layout_error']))
                if raw.get('choice_detail'): details.append('Picker: '+str(raw['choice_detail']))
                if raw.get('hud_frames') is not None: details.insert(0,'Draw frames: '+str(raw['hud_frames']))
                if bridge!='0.2.12': details.insert(0,'Install the v0.2.12 bridge with the game closed.')
                if details: self.hud_status.set(self.hud_status.get()+'\n'+'\n'.join(details))
                self.indicator.set_colors(bg='#164238',fg=ACCENT)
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
        try:
            d=dict(line.split('=',1) for line in (ROOT/'hud.cfg').read_text().splitlines() if '=' in line)
            self.radar_enabled.set(d.get('radar_enabled','1')=='1');self.radar_labels.set(d.get('radar_labels','1')=='1');self.radar_distances.set(d.get('radar_distances','1')=='1')
            self.radar_range.set(d.get('radar_range') if d.get('radar_range') in ('100','200') else 'All')
            self.radar_limit.set(d.get('radar_limit') if d.get('radar_limit') in ('18','36','60') else '36')
            for c,var in self.radar_filters.items():var.set(d.get('radar_cat_'+c,'1')=='1')
            self.enabled.set(d.get('enabled','1')=='1');self.rules.set(d.get('rules','1')=='1')
            self.mode.set(d.get('mode','Auto') if d.get('mode','Auto') in ('Auto','Compact','Full') else 'Auto')
            self.show_expansions.set(d.get('expansions','1')=='1');self.show_artifacts.set(d.get('artifacts','1')=='1');self.hide_idle.set(d.get('hide_idle','0')=='1')
            self.side.set('Right' if d.get('right','1')=='1' else 'Left')
            self.opacity.set(float(d.get('opacity','.85')));self.scale.set(float(d.get('scale','1')));self.picks.set(d.get('picks','2'))
        except (OSError,ValueError): pass
    def save(self):
        try:
            tmp=ROOT/'hud.cfg.tmp'
            tmp.write_text('\n'.join([f'enabled={int(self.enabled.get())}',f'rules={int(self.rules.get())}',f'right={int(self.side.get()=="Right")}',f'opacity={self.opacity.get()}',f'scale={self.scale.get()}',f'picks={self.picks.get()}',f'mode={self.mode.get()}',f'expansions={int(self.show_expansions.get())}',f'artifacts={int(self.show_artifacts.get())}',f'hide_idle={int(self.hide_idle.get())}',f'radar_enabled={int(self.radar_enabled.get())}',f'radar_labels={int(self.radar_labels.get())}',f'radar_distances={int(self.radar_distances.get())}',f'radar_range={0 if self.radar_range.get()=="All" else self.radar_range.get()}',f'radar_limit={self.radar_limit.get()}',*[f'radar_cat_{c}={int(var.get())}' for c,var in self.radar_filters.items()]]),encoding='ascii')
            os.replace(tmp,ROOT/'hud.cfg')
            self.ack.set('Saved locally • game acknowledgement unavailable')
            self.log('HUD settings saved to disk')
        except OSError as e: messagebox.showerror('HUD',str(e),parent=self.root)
    def reset_layout(self):
        try:
            (ROOT/'hud-layout.cfg').unlink(missing_ok=True)
            self.ack.set('Layout reset — game will use desktop defaults (exit F7 edit mode first)')
        except OSError as e: messagebox.showerror('Layout reset',str(e),parent=self.root)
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
    def install_bridge(self):
        if messagebox.askyesno('Bridge','Close Risk of Rain 2 before continuing. Is it closed?',parent=self.root):
            try: os.startfile((Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent)/'Install_Bridge.bat')
            except OSError as e: messagebox.showerror('Bridge',str(e),parent=self.root)
    def update_check(self, automatic=False):
        if self.updating:
            return
        cfg = ROOT / 'update_repo.txt'
        initial = cfg.read_text().strip() if cfg.exists() else 'Yaffs/ror2-companion'
        repo = initial if automatic else simpledialog.askstring('GitHub updates', 'Public GitHub repository (owner/repository):', initialvalue=initial, parent=self.root)
        self.automatic_check=automatic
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
            if not self.automatic_check: messagebox.showerror('Update', value, parent=self.root)
        elif kind == 'check':
            if value is None:
                self.status.set('You are up to date')
                if not self.automatic_check: messagebox.showinfo('Update', 'You are up to date.', parent=self.root)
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
            self.status.set('Update downloaded and verified')
            if messagebox.askyesno('Update', 'Launch the updated application now? The current window will stay open until startup is confirmed.', parent=self.root):
                self.updating=True
                self.status.set('Starting updated application…')
                def start_updated():
                    try:
                        launcher.launch(value)
                        self.update_queue.put(('launched',None))
                    except Exception as exc:
                        self.update_queue.put(('launch_error',str(exc)))
                threading.Thread(target=start_updated,daemon=True).start()
        elif kind == 'launched':
            self.root.after_idle(self.root.destroy)
        elif kind == 'launch_error':
            self.status.set('Update launch failed — current version retained')
            messagebox.showerror('Update launch',value+'\n\nYour current version is still running. Check for updates to retry.',parent=self.root)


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
        def ready():
            if args.ready_file:
                args.ready_file.write_text(VERSION,encoding='ascii')
            if args.smoke_test:root.after(250,root.destroy)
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
