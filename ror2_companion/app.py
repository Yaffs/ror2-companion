import json, os, time, threading, subprocess, queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

import updater
from engine import ITEMS, SURVIVORS, rank

ROOT = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Yaffs' / 'RoR2Companion'
ROOT.mkdir(parents=True, exist_ok=True)
STATE = ROOT / 'run.json'

VERSION = '0.2.1'

BG = '#08111d'
HEADER_BG = '#0b1626'
PANEL = '#101b2b'
PANEL_2 = '#132236'
BORDER = '#29435f'
FG = '#eef4ff'
MUTED = '#a6b6cc'
ACCENT = '#69f0d1'
ACCENT_2 = '#2cc8d3'
GOOD = '#38d39f'
BTN = '#21364d'
BTN_ACTIVE = '#2f4a67'
OVERLAY_BG = '#07111e'

class App:
    def __init__(self, root):
        self.root = root
        self.root.title(f'Risk of Rain 2 Companion • {VERSION}')
        self.root.geometry('1180x760')
        self.root.minsize(980, 650)
        self.root.configure(bg=BG)

        self.update_queue = queue.Queue()
        self.updating = False
        self.stage = 1
        self.inv = {}
        self.rows = []
        self.last = None
        self.overlay = None

        self.survivor = tk.StringVar(value='Commando')
        self.tier = tk.StringVar(value='All')
        self.item = tk.StringVar(value=sorted(ITEMS)[0])
        self.dlc = tk.BooleanVar(value=False)
        self.live = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value='Waiting for bridge • manual inventory available')
        self.reason = tk.StringVar(value='Choose an item for its reasoning.')
        self.connection_label = tk.StringVar(value='Waiting for bridge')

        self.configure_style()
        self.build_ui()
        self.refresh()
        self.poll()

    def configure_style(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Dark.TCombobox', fieldbackground=PANEL_2, background=PANEL_2, foreground=FG,
                        arrowcolor=FG, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                        insertcolor=FG, padding=8)
        style.map('Dark.TCombobox', fieldbackground=[('readonly', PANEL_2)], foreground=[('readonly', FG)])
        style.configure('App.Treeview', background=PANEL, fieldbackground=PANEL, foreground=FG,
                        rowheight=38, borderwidth=0, relief='flat')
        style.configure('App.Treeview.Heading', background=PANEL_2, foreground=FG,
                        borderwidth=1, relief='flat', padding=(12, 10))
        style.map('App.Treeview', background=[('selected', '#1f3850')], foreground=[('selected', FG)])
        style.configure('Card.TCheckbutton', background=PANEL, foreground=FG)
        style.map('Card.TCheckbutton', background=[('active', PANEL)], foreground=[('active', FG)])

    def build_ui(self):
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill='both', expand=True, padx=18, pady=18)

        self.build_header(outer)

        content = tk.Frame(outer, bg=BG)
        content.pack(fill='both', expand=True, pady=(16, 0))

        left = tk.Frame(content, bg=BG)
        left.pack(side='left', fill='y')
        right = tk.Frame(content, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(16, 0))

        self.run_card = self.card(left, 'Run Configuration', 'Tune the current run state and bridge behavior.')
        self.run_card.pack(fill='x')
        self.build_run_card(self.run_card)

        self.inventory_card = self.card(left, 'Inventory', 'Track picked items or let the live bridge fill them in.')
        self.inventory_card.pack(fill='both', expand=True, pady=(16, 0))
        self.build_inventory_card(self.inventory_card)

        self.reco_card = self.card(right, 'Recommended Items', 'Best pickups based on survivor, run stage, and current build.')
        self.reco_card.pack(fill='both', expand=True)
        self.build_recommendation_card(self.reco_card)

        footer = tk.Frame(outer, bg=BG)
        footer.pack(fill='x', pady=(14, 0))
        self.overlay_button = self.accent_button(footer, 'Toggle in-game overlay', self.toggle_overlay, big=True)
        self.overlay_button.pack(fill='x')
        tk.Label(outer, textvariable=self.status, bg=BG, fg=MUTED, anchor='w', font=('Segoe UI', 10)).pack(fill='x', pady=(10, 0))

    def build_header(self, parent):
        frame = tk.Frame(parent, bg=HEADER_BG, highlightbackground=BORDER, highlightthickness=1)
        frame.pack(fill='x')

        top = tk.Frame(frame, bg=HEADER_BG)
        top.pack(fill='x', padx=24, pady=(18, 8))

        left = tk.Frame(top, bg=HEADER_BG)
        left.pack(side='left', fill='x', expand=True)
        tk.Label(left, text='ROR2 / COMPANION', bg=HEADER_BG, fg=FG, font=('Segoe UI', 30, 'bold')).pack(anchor='w')
        tk.Label(left, text='Adaptive item advisor  •  Live bridge', bg=HEADER_BG, fg=MUTED,
                 font=('Segoe UI', 15, 'bold')).pack(anchor='w', pady=(2, 0))

        self.small_button(top, 'Check for updates', self.update_check).pack(side='right', pady=4)

        chips = tk.Frame(frame, bg=HEADER_BG)
        chips.pack(fill='x', padx=24, pady=(6, 20))
        self.connection_chip = self.header_chip(chips, self.connection_label, accent=GOOD)
        self.connection_chip.pack(side='left')

        self.survivor_chip = tk.Frame(chips, bg=BTN, highlightbackground=BORDER, highlightthickness=1)
        self.survivor_chip.pack(side='left', padx=(14, 0))
        tk.Label(self.survivor_chip, text='Survivor', bg=BTN, fg=MUTED, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(12, 8), pady=10)
        self.header_survivor = ttk.Combobox(self.survivor_chip, textvariable=self.survivor, values=SURVIVORS,
                                            state='readonly', width=16, style='Dark.TCombobox')
        self.header_survivor.pack(side='left', padx=(0, 10), pady=6)
        self.header_survivor.bind('<<ComboboxSelected>>', lambda e: self.refresh())

    def build_run_card(self, parent):
        form = parent.body
        self.field_label(form, 'Survivor').pack(anchor='w')
        self.combo(form, self.survivor, SURVIVORS)
        self.field_label(form, 'Rarity / Filter').pack(anchor='w', pady=(10, 0))
        self.combo(form, self.tier, ['All', 'White', 'Green', 'Red', 'Void'])

        ttk.Checkbutton(form, text='Include Survivors of the Void items', variable=self.dlc,
                        command=self.refresh, style='Card.TCheckbutton').pack(anchor='w', pady=(14, 6))
        ttk.Checkbutton(form, text='Follow live bridge', variable=self.live,
                        command=self.toggle_live, style='Card.TCheckbutton').pack(anchor='w')

    def build_inventory_card(self, parent):
        body = parent.body
        self.combo(body, self.item, sorted(ITEMS), refresh=False, width=26)

        row = tk.Frame(body, bg=PANEL)
        row.pack(fill='x', pady=(10, 10))
        self.accent_button(row, '+ Add', lambda: self.change(1)).pack(side='left', fill='x', expand=True)
        self.soft_button(row, '− Remove', lambda: self.change(-1)).pack(side='left', fill='x', expand=True, padx=(10, 0))

        list_shell = tk.Frame(body, bg=PANEL_2, highlightbackground=BORDER, highlightthickness=1)
        list_shell.pack(fill='both', expand=True)

        self.list = tk.Listbox(list_shell, bg=PANEL_2, fg=FG, selectbackground='#244764', selectforeground=FG,
                               activestyle='none', relief='flat', highlightthickness=0, borderwidth=0,
                               font=('Segoe UI', 11))
        self.list.pack(fill='both', expand=True, padx=8, pady=8)

        self.empty_inventory = tk.Label(list_shell, text='No items in inventory\n\nAdd items manually or start a live run.',
                                        bg=PANEL_2, fg=MUTED, justify='center', font=('Segoe UI', 11))
        self.empty_inventory.place(relx=0.5, rely=0.5, anchor='center')

        self.soft_button(body, 'Reset manual run', self.reset).pack(fill='x', pady=(12, 0))

    def build_recommendation_card(self, parent):
        body = parent.body
        tk.Label(body, text='Select a rarity to compare available choices.', bg=PANEL, fg=MUTED,
                 font=('Segoe UI', 11)).pack(anchor='w', pady=(0, 12))

        table_shell = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        table_shell.pack(fill='both', expand=True)

        self.tree = ttk.Treeview(table_shell, columns=('name', 'tier', 'score'), show='headings',
                                 style='App.Treeview', height=12)
        self.tree.heading('name', text='Item')
        self.tree.heading('tier', text='Tier')
        self.tree.heading('score', text='Priority')
        self.tree.column('name', width=410)
        self.tree.column('tier', width=120, anchor='center', stretch=False)
        self.tree.column('score', width=110, anchor='center', stretch=False)
        self.tree.pack(fill='both', expand=True, padx=1, pady=1)
        self.tree.bind('<<TreeviewSelect>>', self.detail)

        reason_shell = tk.Frame(body, bg=PANEL_2, highlightbackground=BORDER, highlightthickness=1)
        reason_shell.pack(fill='x', pady=(12, 0))
        tk.Label(reason_shell, text='Reasoning', bg=PANEL_2, fg=ACCENT, font=('Segoe UI', 11, 'bold')).pack(anchor='w', padx=12, pady=(10, 2))
        tk.Label(reason_shell, textvariable=self.reason, bg=PANEL_2, fg=FG, wraplength=560,
                 justify='left', anchor='w', font=('Segoe UI', 11)).pack(fill='x', padx=12, pady=(0, 12))

    def card(self, parent, title, subtitle):
        frame = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        header = tk.Frame(frame, bg=PANEL)
        header.pack(fill='x', padx=16, pady=(16, 8))
        tk.Label(header, text=title, bg=PANEL, fg=FG, font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        tk.Label(header, text=subtitle, bg=PANEL, fg=MUTED, font=('Segoe UI', 10)).pack(anchor='w', pady=(2, 0))
        body = tk.Frame(frame, bg=PANEL)
        body.pack(fill='both', expand=True, padx=16, pady=(0, 16))
        frame.body = body
        return frame

    def field_label(self, parent, text):
        return tk.Label(parent, text=text, bg=PANEL, fg=MUTED, font=('Segoe UI', 10, 'bold'))

    def combo(self, parent, variable, values, refresh=True, width=24):
        cb = ttk.Combobox(parent, textvariable=variable, values=values, state='readonly', width=width, style='Dark.TCombobox')
        cb.pack(fill='x', pady=(4, 0))
        if refresh:
            cb.bind('<<ComboboxSelected>>', lambda e: self.refresh())
        return cb

    def accent_button(self, parent, text, command, big=False):
        return tk.Button(parent, text=text, command=command, bg=ACCENT_2 if big else '#1eacb7', fg=FG,
                         activebackground='#39d5de', activeforeground=FG, relief='flat', borderwidth=0,
                         font=('Segoe UI', 11 if not big else 14, 'bold'), padx=14, pady=12 if big else 9,
                         cursor='hand2')

    def soft_button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, bg=BTN, fg=FG,
                         activebackground=BTN_ACTIVE, activeforeground=FG, relief='flat', borderwidth=0,
                         font=('Segoe UI', 11, 'bold'), padx=12, pady=9, cursor='hand2')

    def small_button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, bg=BTN, fg=FG,
                         activebackground=BTN_ACTIVE, activeforeground=FG, relief='flat', borderwidth=0,
                         font=('Segoe UI', 11, 'bold'), padx=16, pady=12, cursor='hand2')

    def header_chip(self, parent, textvar, accent=GOOD):
        chip = tk.Frame(parent, bg='#0e2230', highlightbackground=accent, highlightthickness=1)
        dot = tk.Canvas(chip, width=14, height=14, bg='#0e2230', highlightthickness=0)
        dot.create_oval(2, 2, 12, 12, fill=accent, outline=accent)
        dot.pack(side='left', padx=(12, 6), pady=10)
        tk.Label(chip, textvariable=textvar, bg='#0e2230', fg=FG, font=('Segoe UI', 11, 'bold')).pack(side='left', padx=(0, 14), pady=10)
        return chip

    def toggle_live(self):
        self.last = None
        if self.live.get():
            self.connection_label.set('Waiting for bridge')
            self.status.set('Waiting for bridge • manual inventory available')
        else:
            self.connection_label.set('Manual mode')
            self.status.set('Manual mode enabled')
        self.refresh()

    def change(self, delta):
        self.live.set(False)
        self.toggle_live()
        key = self.item.get()
        self.inv[key] = max(0, self.inv.get(key, 0) + delta)
        self.refresh()

    def reset(self):
        self.live.set(False)
        self.toggle_live()
        self.inv = {}
        self.stage = 1
        self.refresh()

    def refresh(self):
        self.header_survivor.set(self.survivor.get())
        self.list.delete(0, 'end')
        visible = [(k, v) for k, v in sorted(self.inv.items()) if v]
        for name, count in visible:
            self.list.insert('end', f'{name}  ×{count}')
        if visible:
            self.empty_inventory.place_forget()
        else:
            self.empty_inventory.place(relx=0.5, rely=0.5, anchor='center')

        self.rows = rank(self.inv, self.survivor.get(), self.tier.get(), self.dlc.get(), self.stage)
        self.tree.delete(*self.tree.get_children())
        self.reason.set('Choose an item for its reasoning.')
        for i, (score, name, reason, tier) in enumerate(self.rows):
            self.tree.insert('', 'end', iid=str(i), values=(name, tier, score))

        if self.overlay and self.overlay.winfo_exists():
            self.overlay_text.set(self.overlay_content())

    def detail(self, _event):
        selected = self.tree.selection()
        if selected:
            self.reason.set(self.rows[int(selected[0])][2])

    def overlay_content(self):
        lines = [f'{self.survivor.get()}  •  Stage {self.stage}']
        for tier in ('White', 'Green', 'Red', 'Void'):
            picks = [row[1] for row in self.rows if row[3] == tier]
            if picks:
                lines.append(f'{tier}: {picks[0]}')
        return '\n'.join(lines)

    def toggle_overlay(self):
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy()
            self.overlay = None
            return
        w = tk.Toplevel(self.root)
        self.overlay = w
        w.overrideredirect(True)
        w.attributes('-topmost', True)
        w.attributes('-alpha', 0.92)
        w.geometry('380x220+40+100')
        w.configure(bg=OVERLAY_BG)
        self.overlay_text = tk.StringVar(value=self.overlay_content())

        header = tk.Frame(w, bg='#0d1d30', highlightbackground=BORDER, highlightthickness=1)
        header.pack(fill='x', padx=8, pady=8)
        tk.Label(header, text='ROR2 COMPANION OVERLAY', bg='#0d1d30', fg=ACCENT,
                 font=('Segoe UI', 12, 'bold')).pack(side='left', padx=12, pady=10)
        tk.Label(header, text='×', bg='#0d1d30', fg=FG, font=('Segoe UI', 14, 'bold')).pack(side='right', padx=12)
        header.bind('<Double-Button-1>', lambda e: self.toggle_overlay())
        header.bind('<Button-1>', lambda e: setattr(self, 'drag', (e.x_root - w.winfo_x(), e.y_root - w.winfo_y())))
        header.bind('<B1-Motion>', lambda e: w.geometry(f'+{e.x_root - self.drag[0]}+{e.y_root - self.drag[1]}'))

        inner = tk.Frame(w, bg=OVERLAY_BG, highlightbackground=BORDER, highlightthickness=1)
        inner.pack(fill='both', expand=True, padx=8, pady=(0, 8))
        tk.Label(inner, textvariable=self.overlay_text, bg=OVERLAY_BG, fg=FG,
                 font=('Segoe UI', 12), justify='left', anchor='w').pack(fill='both', expand=True, padx=14, pady=14)
        tk.Label(w, text='Drag header • double-click to close', bg=OVERLAY_BG, fg=MUTED,
                 font=('Segoe UI', 9)).pack(pady=(0, 6))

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

    def poll(self):
        self.update_poll()
        if self.live.get():
            try:
                stamp = STATE.stat().st_mtime
                if time.time() - stamp > 6:
                    self.connection_label.set('Bridge offline')
                    self.status.set('Bridge offline • last inventory retained')
                elif stamp != self.last:
                    data = json.loads(STATE.read_text(encoding='utf-8'))
                    if not data.get('active', True):
                        self.last = stamp
                        self.inv = {}
                        self.stage = 1
                        self.connection_label.set('Game connected')
                        self.status.set('Game connected • waiting for run')
                        self.refresh()
                        self.root.after(1000, self.poll)
                        return
                    stage = data.get('stage', 1)
                    self.stage = int(stage) if str(stage).isdigit() else 1
                    inv = data['inventory']
                    assert isinstance(inv, dict)
                    self.inv = {str(k): max(0, int(v)) for k, v in inv.items()}
                    self.survivor.set(str(data.get('survivor', 'Other')))
                    self.dlc.set(self.dlc.get() or any(k in ITEMS and len(ITEMS[k]) > 4 for k in self.inv))
                    self.last = stamp
                    self.connection_label.set('Live bridge connected')
                    self.status.set(f'Live bridge • Stage {self.stage} • {self.survivor.get()}')
                    self.refresh()
            except FileNotFoundError:
                self.connection_label.set('Waiting for bridge')
                self.status.set('Waiting for bridge • manual inventory available')
            except (ValueError, KeyError, TypeError, AssertionError, OSError):
                self.connection_label.set('Bridge data invalid')
                self.status.set('Bridge data invalid • last inventory retained')
        self.root.after(1000, self.poll)


if __name__ == '__main__':
    App(tk.Tk()).root.mainloop()
