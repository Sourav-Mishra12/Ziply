import os
import subprocess
import sys
import tkinter as tk
import customtkinter as ctk
from pathlib import Path
from queue import Queue, Empty
from threading import Event, Thread
from tkinter import ttk, filedialog, messagebox
from tkinterdnd2 import DND_FILES, TkinterDnD
from archive import scan, create_archive, Cancelled, explain_error
from filters import search_matches, exclusion_matches
from selection import Selection
from progress import LatestProgress, percentage


def size_text(n):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or unit == 'TB':
            return f'{n:.1f} {unit}' if unit != 'B' else f'{n} B'
        n /= 1024

class Ziply:
    def __init__(self, app):
        self.app = app
        self.root = None
        self.records = {}
        self.children = {}
        self.parents = {}
        self.model = Selection(self.records, self.children, self.parents)
        self.selected = self.model.selected
        self.visible = set()
        self.search_job = None
        self.busy = False
        self.output = None
        self.events = Queue()
        self.latest_progress = LatestProgress()
        self.stop = Event()
        self.build_ui()
        self.refresh()

    def build_ui(self):
        app = self.app
        ctk.set_appearance_mode('Light')
        bg, white, ink, muted, blue = '#F5F6FA', '#FFFFFF', '#182033', '#64748B', '#4F46E5'
        app.title('Ziply — Pack what matters')
        app.geometry('1000x680')
        app.minsize(740, 540)
        app.configure(bg=bg)
        style = ttk.Style(app)
        style.theme_use('clam')
        style.configure('.', font=('Segoe UI', 10), background=bg, foreground=ink)
        style.configure('TFrame', background=bg)
        style.configure('TLabel', background=bg, foreground=ink)
        style.configure('TButton', padding=7)
        style.configure('Accent.TButton', background=blue, foreground=white)
        style.configure('Treeview', rowheight=29, font=('Segoe UI', 10), background=white,
                        fieldbackground=white, foreground=ink, borderwidth=0, relief='flat')
        style.configure('Treeview.Heading', font=('Segoe UI', 9, 'bold'), background='#F1F3F8',
                        foreground=muted, padding=(8, 8), relief='flat', borderwidth=0)
        style.map('Treeview', background=[('selected', '#E8E7FF')], foreground=[('selected', ink)])
        style.configure('Horizontal.TProgressbar', background=blue, troughcolor='#E9EAF2',
                        borderwidth=0, thickness=5, lightcolor=blue, darkcolor=blue)

        def label(parent, text, size=12, color=ink, bold=False, **kw):
            return ctk.CTkLabel(parent, text=text, text_color=color,
                                font=('Segoe UI', size, 'bold' if bold else 'normal'), **kw)

        def button(parent, text, command, primary=False, width=100):
            return ctk.CTkButton(parent, text=text, command=command, width=width, height=32,
                                 corner_radius=7, font=('Segoe UI', 12, 'bold' if primary else 'normal'),
                                 fg_color=blue if primary else '#EEF0F6',
                                 hover_color='#4338CA' if primary else '#E0E4EF',
                                 text_color=white if primary else ink, text_color_disabled='#9CA3AF')

        frame = ctk.CTkFrame(app, fg_color=bg, corner_radius=0)
        frame.pack(fill='both', expand=True, padx=20, pady=14)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(3, weight=1)
        header = ctk.CTkFrame(frame, fg_color='transparent')
        header.grid(row=0, column=0, sticky='ew', pady=(0, 10))
        label(header, 'Ziply', 25, bold=True).pack(side='left')
        label(header, 'Pack what matters.', 12, muted).pack(side='left', padx=14)
        label(header, '●  Offline & private', 11, '#15803D').pack(side='right')

        drop = ctk.CTkFrame(frame, fg_color=white, corner_radius=10, border_width=1, border_color='#DDE1EB')
        drop.grid(row=1, column=0, sticky='ew', pady=(0, 10))
        self.browse = button(drop, 'Browse folder', self.choose, True, 120)
        self.browse.pack(side='right', padx=14, pady=15)
        # Native labels preserve the TkDND target on Windows.
        icon = tk.Label(drop, text='📁', bg=white, fg=blue, font=('Segoe UI Emoji', 23))
        icon.pack(side='left', padx=14)
        drop_title = tk.Label(drop, text='Drop a folder here', bg=white, fg=ink, font=('Segoe UI', 11, 'bold'), anchor='w')
        drop_title.pack(fill='x', pady=(12, 0))
        self.path_label = tk.Label(drop, text='Choose a folder to start packing', bg=white, fg=muted,
                                   font=('Segoe UI', 9), anchor='w', justify='left', wraplength=450)
        self.path_label.pack(fill='x', pady=(2, 12))
        for widget in (drop, icon, drop_title, self.path_label):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind('<<Drop>>', self.drop)
        tk.Misc.bind(drop, '<Configure>', lambda e: self.path_label.configure(wraplength=max(150, e.width-230)))

        toolbar = ctk.CTkFrame(frame, fg_color='transparent')
        toolbar.grid(row=2, column=0, sticky='ew', pady=(0, 8))
        actions = ctk.CTkFrame(toolbar, fg_color='transparent')
        actions.pack(fill='x')
        self.all_btn = button(actions, 'Select all', lambda: self.select_all(True), width=84)
        self.all_btn.pack(side='left')
        self.none_btn = button(actions, 'Deselect all', lambda: self.select_all(False), width=96)
        self.none_btn.pack(side='left', padx=6)
        self.exclude_btn = button(actions, 'Quick exclude…', self.exclude_dialog, width=120)
        self.exclude_btn.pack(side='left')
        self.rescan_btn = button(actions, 'Refresh', self.rescan, width=80)
        self.rescan_btn.pack(side='right')
        searchbar = ctk.CTkFrame(toolbar, fg_color='transparent')
        searchbar.pack(fill='x', pady=(7, 0))
        self.query = tk.StringVar()
        self.search_entry = ctk.CTkEntry(searchbar, textvariable=self.query, height=32,
                                        fg_color=white, border_color='#DDE1EB', border_width=1, text_color=ink)
        label(searchbar, 'Search', 12, muted).pack(side='left', padx=(0, 10))
        self.search_entry.pack(side='left', fill='x', expand=True)
        self.clear_search = button(searchbar, 'Clear', lambda: self.query.set(''), width=64)
        self.clear_search.pack(side='left', padx=(6, 0))
        self.query.trace_add('write', self.schedule_search)

        treebox = ctk.CTkFrame(frame, fg_color=white, corner_radius=10, border_width=1, border_color='#DDE1EB')
        treebox.grid(row=3, column=0, sticky='nsew')
        treebox.grid_columnconfigure(0, weight=1)
        treebox.grid_rowconfigure(1, weight=1)
        self.search_status = label(treebox, 'Choose a folder to get started', 11, muted, anchor='w')
        self.search_status.grid(row=0, column=0, columnspan=2, sticky='ew', padx=12, pady=3)
        self.tree = ttk.Treeview(treebox, columns=('size',), selectmode='browse', height=3)
        self.tree.heading('#0', text='Name', anchor='w')
        self.tree.heading('size', text='Size', anchor='e')
        self.tree.column('#0', minwidth=160)
        self.tree.column('size', width=110, stretch=False, anchor='e')
        scroll = ctk.CTkScrollbar(treebox, orientation='vertical', command=self.tree.yview,
                                 fg_color=white, button_color='#C6CDDB', button_hover_color='#9AA5B8', width=12)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=1, column=0, sticky='nsew', padx=(6, 0), pady=(0, 6))
        scroll.grid(row=1, column=1, sticky='ns', padx=(0, 4), pady=(0, 6))
        self.tree.bind('<Button-1>', self.click)
        self.tree.bind('<space>', self.space)
        self.empty = ctk.CTkFrame(treebox, fg_color=white, corner_radius=0)
        label(self.empty, '▤', 32, '#A5B4FC').pack()
        self.empty_title = label(self.empty, 'No folder selected', 16, bold=True)
        self.empty_title.pack()
        self.empty_hint = label(self.empty, 'Drop a folder above to get started.', 12, muted)
        self.empty_hint.pack(pady=(3, 0))

        footer = ctk.CTkFrame(frame, fg_color=white, corner_radius=10, border_width=1, border_color='#DDE1EB')
        footer.grid(row=4, column=0, sticky='ew', pady=(10, 0))
        self.summary = label(footer, '0 files selected', 12, bold=True, anchor='w')
        self.summary.pack(fill='x', padx=12, pady=(6, 0))
        settings = ctk.CTkFrame(footer, fg_color='transparent')
        settings.pack(fill='x', padx=12, pady=5)
        label(settings, 'Compression', 11, muted).pack(side='left', padx=(0, 8))
        self.level = ctk.CTkSegmentedButton(settings, values=['Fast', 'Balanced', 'Maximum'],
                                            font=('Segoe UI', 11), selected_color='#C7D2FE',
                                            selected_hover_color='#A5B4FC', unselected_color='#EEF0F6',
                                            unselected_hover_color='#E0E4EF', text_color=ink,
                                            fg_color='#EEF0F6', height=30)
        self.level.set('Balanced')
        self.level.pack(side='left')
        self.create = button(settings, 'Create ZIP', self.save, True, 110)
        self.create.pack(side='right')
        self.cancel = button(settings, 'Cancel', self.cancel_job, width=70)
        self.cancel.pack(side='right', padx=6)
        self.cancel.configure(state='disabled')
        self.progress = ttk.Progressbar(footer, mode='determinate', maximum=100)
        self.progress.pack(fill='x', padx=12, pady=(0, 3))
        bottom = ctk.CTkFrame(footer, fg_color='transparent')
        bottom.pack(fill='x', padx=12, pady=(0, 6))
        self.status = label(bottom, 'Ready', 11, muted, anchor='w', wraplength=420, justify='left')
        self.open_btn = button(bottom, 'Open output folder', self.open_output, width=140)
        self.open_btn.pack(side='right')
        self.open_btn.configure(state='disabled')
        self.status.pack(side='left', fill='x', expand=True)
        tk.Misc.bind(bottom, '<Configure>', lambda e: self.status.configure(wraplength=max(100, e.width-160)))
        for widget, hint in ((self.all_btn, 'Include every item in the folder.'),
                             (self.none_btn, 'Remove all items from the selection.'),
                             (self.exclude_btn, 'Deselect matching names or wildcard patterns.'),
                             (self.rescan_btn, 'Reload the folder and reset selection.'),
                             (self.search_entry, 'Find items without changing the selection.'),
                             (self.create, 'Choose where to save the ZIP archive.')):
            self.tooltip(widget, hint)
        app.protocol('WM_DELETE_WINDOW', self.close)

    def tooltip(self, widget, hint):
        state = {'job': None, 'tip': None}
        def hide(event=None):
            if state['job'] is not None:
                self.app.after_cancel(state['job'])
                state['job'] = None
            if state['tip'] is not None:
                state['tip'].destroy()
                state['tip'] = None
        def show():
            state['job'] = None
            tip = tk.Toplevel(self.app)
            state['tip'] = tip
            tip.wm_overrideredirect(True)
            tk.Label(tip, text=hint, bg='#172033', fg='white', padx=10, pady=6, font=('Segoe UI', 9)).pack()
            tip.update_idletasks()
            x = min(widget.winfo_rootx(), self.app.winfo_screenwidth()-tip.winfo_reqwidth()-8)
            y = widget.winfo_rooty()+widget.winfo_height()+5
            if y+tip.winfo_reqheight() > self.app.winfo_screenheight():
                y = widget.winfo_rooty()-tip.winfo_reqheight()-5
            tip.geometry(f'+{max(0,x)}+{max(0,y)}')
        def enter(event):
            hide()
            state['job'] = self.app.after(650, show)
        widget.bind('<Enter>', enter, add='+')
        widget.bind('<Leave>', hide, add='+')
        widget.bind('<ButtonPress>', hide, add='+')
        tk.Misc.bind(widget, '<Destroy>', hide, add='+')

    def update_empty(self):
        if self.visible:
            self.empty.place_forget()
            return
        if self.root is None:
            title, hint = 'No folder selected', 'Drop a folder above to get started.'
        elif self.query.get().strip():
            title, hint = 'No matching items', 'Try another search or clear the search field.'
        else:
            title, hint = 'This folder is empty', 'Choose another folder or refresh its contents.'
        self.empty_title.configure(text=title)
        self.empty_hint.configure(text=hint)
        self.empty.place(relx=.5, rely=.5, anchor='center')

    def choose(self):
        if self.busy: return
        p = filedialog.askdirectory(parent=self.app)
        if p: self.load(p)

    def drop(self, event):
        if self.busy: return
        paths = self.app.tk.splitlist(event.data)
        if len(paths) != 1:
            messagebox.showerror('Ziply', 'Drop one folder at a time.')
        else: self.load(paths[0])

    def load(self, path):
        try:
            root = Path(path).resolve()
            if not root.is_dir() or not root.name: raise ValueError('Choose a folder other than a drive root.')
        except (OSError, ValueError) as e:
            messagebox.showerror('Ziply', str(e)); return
        self.begin('Scanning folder…', indeterminate=True)
        def worker():
            try: self.events.put(('scan', (root, *scan(root, self.stop))))
            except Cancelled: self.events.put(('cancelled', None))
            except Exception as e: self.events.put(('error', explain_error(e)))
        Thread(target=worker).start()
        self.app.after(80, self.poll)

    def begin(self, text, indeterminate=False):
        self.busy = True
        self.latest_progress.take()
        self.stop = Event()
        self.status.configure(text=text)
        self.progress.configure(mode='indeterminate' if indeterminate else 'determinate', value=0)
        if indeterminate: self.progress.start(12)
        self.cancel.configure(state='normal')
        self.refresh_controls()

    def cancel_job(self):
        self.stop.set()
        self.cancel.configure(state='disabled')
        self.status.configure(text='Cancelling…')

    def poll(self):
        while True:
            try: kind, data = self.events.get_nowait()
            except Empty: break
            self.progress.stop()
            self.progress.configure(mode='determinate', value=0)
            self.busy = False
            self.cancel.configure(state='disabled')
            if kind == 'scan':
                root, records, skipped = data
                if self.stop.is_set():
                    self.status.configure(text="Scan cancelled.")
                    self.refresh()
                else:
                    self.populate(root, records, skipped)
                return
            elif kind == 'done':
                self.output, (files, original, compressed) = data
                self.progress.configure(value=100)
                self.status.configure(text=f'Saved {files} files · {size_text(original)} → {size_text(compressed)}')
                self.open_btn.configure(state='normal')
                messagebox.showinfo('ZIP created', str(self.output))
            elif kind == 'error':
                self.status.configure(text='Operation failed.')
                messagebox.showerror('Ziply', data)
            else: self.status.configure(text='Cancelled. No new archive saved.')
            self.refresh()
            return
        update = self.latest_progress.take()
        if update is not None and not self.stop.is_set():
            phase, (done, total, files, count, name) = update
            pct = percentage(done, total, files, count)
            self.progress.configure(value=min(99.9, pct / 2 + (50 if phase == 'Verifying' else 0)))
            self.status.configure(text=f'{phase} · {pct:.1f}% · {files}/{count} items · {name}')
        self.app.after(80, self.poll)

    def populate(self, root, records, skipped):
        # Render in short batches so Tk can process window events.
        # Once rendering starts, finish the replacement rather than expose
        # a partially loaded selection. Cancellation is available during scan.
        self.busy = True
        self.cancel.configure(state='disabled')
        self.refresh_controls()
        self.status.configure(text='Loading folder contents…')
        self.progress.configure(mode='determinate', value=0)
        self.empty.place_forget()
        self.query.set('')
        if self.search_job is not None:
            self.app.after_cancel(self.search_job)
            self.search_job = None
        old_ids = iter(reversed(self.records))
        self.root = root
        self.path_label.configure(text=str(root))
        self.parents = {}
        self.records = {}
        self.children = {'': []}
        self.visible = set()
        ids = {}
        incoming = iter(enumerate(records))
        def render():
            for _ in range(350):
                iid = next(old_ids, None)
                if iid is None:
                    break
                if self.tree.exists(iid):
                    self.tree.delete(iid)
            else:
                self.app.after(1, render)
                return
            for _ in range(350):
                item = next(incoming, None)
                if item is None:
                    self.model = Selection(self.records, self.children, self.parents)
                    self.selected = self.model.selected
                    self.visible = set(self.records)
                    self.busy = False
                    self.progress.configure(value=0)
                    self.search_status.configure(text='Click a checkbox to select items')
                    self.status.configure(text=f'Ready · {len(skipped)} linked/special item(s) skipped' if skipped else 'Ready')
                    self.refresh()
                    if skipped:
                        messagebox.showwarning('Ziply', f'{len(skipped)} linked or special items were skipped.\n' + '\n'.join(map(str, skipped[:10])))
                    return
                idx, record = item
                rel, is_dir, size = record
                iid = str(idx)
                parent = ids.get(rel.parent, '')
                ids[rel] = iid
                self.records[iid] = record
                self.parents[iid] = parent
                self.children.setdefault(parent, []).append(iid)
                self.children[iid] = []
                self.tree.insert(parent, 'end', iid=iid, text='☑  '+rel.name, values=('',) if is_dir else (size_text(size),))
            self.progress.configure(value=100*len(self.records)/max(len(records), 1))
            self.app.after(1, render)
        self.app.after(1, render)

    def rescan(self):
        if self.root and not self.busy:
            if messagebox.askyesno('Rescan folder', 'Rescan this folder? All items will be selected again.', parent=self.app):
                self.load(self.root)

    def schedule_search(self, *_):
        if self.search_job is not None:
            self.app.after_cancel(self.search_job)
        self.search_job = self.app.after(200, self.apply_search)

    def apply_search(self):
        self.search_job = None
        query = self.query.get().strip()
        matches = {i for i, r in self.records.items() if search_matches(r[0], query)}
        visible = set(matches)
        for iid in matches:
            parent = self.parents[iid]
            while parent and parent not in visible:
                visible.add(parent)
                parent = self.parents[parent]
        # Restore rows only when visibility changes, keeping sibling order.
        changed_parents = {self.parents[i] for i in self.visible ^ visible}
        for parent in changed_parents:
            self.tree.set_children(parent, *(i for i in self.children[parent] if i in visible))
        if query:
            for iid in visible:
                if self.children[iid]:
                    self.tree.item(iid, open=True)
        self.visible = visible
        self.update_empty()
        self.search_status.configure(text=(f'{len(matches)} matches · selection still applies to the entire folder' if query else 'Click a checkbox to select items'))

    def exclude_dialog(self):
        if self.busy or not self.root:
            return
        dialog = tk.Toplevel(self.app)
        dialog.title('Quick exclude')
        dialog.transient(self.app)
        dialog.grab_set()
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill='both', expand=True)
        ttk.Label(panel, text='Deselect matching files and folders', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(panel, text='One pattern per line. Examples: *.tmp, *.log, node_modules', wraplength=400).pack(anchor='w', pady=8)
        field = tk.Text(panel, height=6, width=48)
        field.pack(fill='both')
        def apply():
            patterns = field.get('1.0', 'end-1c').splitlines()
            excluded = {i for i, r in self.records.items() if exclusion_matches(r[0], patterns)}
            removed = len(self.selected & excluded)
            self.refresh(self.model.exclude(excluded))
            self.status.configure(text=f'Deselected {removed} matching item(s).')
            dialog.destroy()
        buttons = ttk.Frame(panel)
        buttons.pack(fill='x', pady=(10, 0))
        ttk.Button(buttons, text='Cancel', command=dialog.destroy).pack(side='right')
        ttk.Button(buttons, text='Apply exclusions', command=apply, style='Accent.TButton').pack(side='right', padx=8)
        field.focus_set()

    def toggle(self, iid):
        if self.busy or iid not in self.records:
            return
        self.refresh(self.model.toggle(iid))

    def click(self, event):
        iid = self.tree.identify_row(event.y)
        element = self.tree.identify_element(event.x, event.y)
        if iid and self.tree.identify_column(event.x) == '#0' and 'indicator' not in element:
            self.toggle(iid)

    def space(self, event):
        self.toggle(self.tree.focus())
        return 'break'

    def select_all(self, enabled):
        if not self.busy:
            self.refresh(self.model.select_all(enabled))

    def refresh(self, changed=()):
        for iid in changed:
            rel, _, _ = self.records[iid]
            self.tree.item(iid, text=('☐  ', '☑  ', '◩  ')[self.model.states[iid]]+rel.name)
        self.summary.configure(text=f'{self.model.count} files selected · {size_text(self.model.size)} uncompressed')
        self.update_empty()
        self.refresh_controls()

    def refresh_controls(self):
        self.browse.configure(state='disabled' if self.busy else 'normal')
        for widget in (self.all_btn, self.none_btn):
            widget.configure(state='normal' if self.root and not self.busy else 'disabled')
        self.level.configure(state='disabled' if self.busy else 'normal')
        for widget in (self.exclude_btn, self.rescan_btn, self.search_entry, self.clear_search):
            widget.configure(state='normal' if self.root and not self.busy else 'disabled')
        self.create.configure(state='normal' if not self.busy and self.selected else 'disabled')

    def save(self):
        if self.busy or not self.selected: return
        dest = filedialog.asksaveasfilename(parent=self.app, initialdir=str(self.root.parent), initialfile=self.root.name+'.zip', defaultextension='.zip', filetypes=[('ZIP archive','*.zip')])
        if not dest: return
        root, destination = self.root, Path(dest)
        records = (r for i,r in self.records.items() if i in self.selected)
        level = {'Fast':1,'Balanced':6,'Maximum':9}[self.level.get()]
        self.begin('Creating ZIP…')
        def worker():
            import time
            last = {}
            def report(phase, *args):
                now = time.monotonic()
                if now - last.get(phase, -1) >= .1 or args[2] == args[3]:
                    self.latest_progress.put((phase, args))
                    last[phase] = now
            try:
                outcome = create_archive(root, destination, records, level, self.stop,
                    lambda *args: report('Compressing', *args),
                    on_verify_progress=lambda *args: report('Verifying', *args))
                self.events.put(('done', (destination, outcome)))
            except Cancelled: self.events.put(('cancelled',None))
            except Exception as e: self.events.put(('error',explain_error(e)))
        Thread(target=worker).start()
        self.app.after(80,self.poll)

    def open_output(self):
        try:
            folder = str(self.output.parent)
            if os.name == 'nt': os.startfile(folder)
            elif sys.platform == 'darwin': subprocess.Popen(['open',folder])
            else: subprocess.Popen(['xdg-open',folder])
        except OSError as e: messagebox.showerror('Ziply',str(e))

    def close(self):
        if self.busy: messagebox.showinfo('Ziply','Cancel the operation or let it finish before closing.')
        else: self.app.destroy()

def main(initial_folder=None):
    app = TkinterDnD.Tk()
    icon_path = Path(__file__).resolve().parent / "assets" / "Ziply.ico"

    if icon_path.exists():
       app.iconbitmap(str(icon_path))
       
    window = Ziply(app)
    if initial_folder is not None:
        app.after_idle(lambda: window.load(initial_folder))
    app.mainloop()
