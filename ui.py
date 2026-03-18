"""
gesture-control / ui.py
Settings UI for managing gestures, actions, snap, and voice commands.
Run with: python ui.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import sys
import yaml
import os

CONFIG_PATH = "config.yaml"

GESTURES_AVAILABLE = ["open_palm", "fist", "peace", "thumbs_up", "point", "pinch"]
ACTIONS_AVAILABLE  = [
    "shutdown", "restart", "lock_screen", "sleep",
    "close_all_apps", "open_app", "open_gesture", "none"
]

DARK  = "#1a1a2e"
PANEL = "#16213e"
ACC   = "#e94560"
FG    = "#eaeaea"


# ── Config helpers ──────────────────────────────────────────────────────────────

def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def save_config(cfg: dict):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False, sort_keys=False, allow_unicode=True)


# ── Gesture dialog ──────────────────────────────────────────────────────────────

class GestureDialog(tk.Toplevel):
    def __init__(self, parent, existing: dict = None, locked_gesture: str = None):
        super().__init__(parent)
        self.title("Edit Gesture" if existing else "Add Gesture")
        self.resizable(True, False)
        self.minsize(360, 0)
        self.configure(bg=DARK)
        self.result = None
        self._build(existing or {}, locked_gesture)
        self.grab_set()
        self.wait_window()

    def _build(self, data: dict, locked_gesture: str):
        pad = dict(padx=12, pady=6)

        tk.Label(self, text="Gesture:", bg=DARK, fg=FG, font=("Segoe UI", 10)).grid(row=0, column=0, sticky="w", **pad)
        self._gesture_var = tk.StringVar(value=locked_gesture or data.get("gesture", GESTURES_AVAILABLE[0]))
        gesture_cb = ttk.Combobox(self, textvariable=self._gesture_var,
                                  values=GESTURES_AVAILABLE, state="readonly", width=18)
        if locked_gesture:
            gesture_cb.configure(state="disabled")
        gesture_cb.grid(row=0, column=1, sticky="w", **pad)

        tk.Label(self, text="Action:", bg=DARK, fg=FG, font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", **pad)
        self._action_var = tk.StringVar(value=data.get("action", "none"))
        action_cb = ttk.Combobox(self, textvariable=self._action_var,
                                 values=ACTIONS_AVAILABLE, state="readonly", width=18)
        action_cb.grid(row=1, column=1, sticky="w", **pad)
        action_cb.bind("<<ComboboxSelected>>", self._on_action_change)

        self._app_path_label = tk.Label(self, text="App path:", bg=DARK, fg=FG, font=("Segoe UI", 10))
        self._app_path_var   = tk.StringVar(value=data.get("app_path", ""))
        self._app_path_entry = tk.Entry(self, textvariable=self._app_path_var,
                                        bg=PANEL, fg=FG, insertbackground=FG)
        self._browse_btn     = tk.Button(self, text="Browse...", command=self._browse,
                                         bg=PANEL, fg=FG, font=("Segoe UI", 9))
        self.columnconfigure(1, weight=1)

        tk.Label(self, text="Hold (seconds):", bg=DARK, fg=FG, font=("Segoe UI", 10)).grid(row=3, column=0, sticky="w", **pad)
        self._hold_var = tk.DoubleVar(value=data.get("hold_seconds", 1.0))
        tk.Spinbox(self, textvariable=self._hold_var, from_=0.2, to=10.0,
                   increment=0.1, width=8, format="%.1f",
                   bg=PANEL, fg=FG, buttonbackground=PANEL).grid(row=3, column=1, sticky="w", **pad)

        tk.Label(self, text="Cooldown (seconds):", bg=DARK, fg=FG, font=("Segoe UI", 10)).grid(row=4, column=0, sticky="w", **pad)
        self._cool_var = tk.DoubleVar(value=data.get("cooldown_seconds", 5.0))
        tk.Spinbox(self, textvariable=self._cool_var, from_=1.0, to=60.0,
                   increment=0.5, width=8, format="%.1f",
                   bg=PANEL, fg=FG, buttonbackground=PANEL).grid(row=4, column=1, sticky="w", **pad)

        btn_frame = tk.Frame(self, bg=DARK)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=10)
        tk.Button(btn_frame, text="Save", width=10, command=self._save,
                  bg="#2d6a4f", fg="white", font=("Segoe UI", 10, "bold")).pack(side="left", padx=6)
        tk.Button(btn_frame, text="Cancel", width=10, command=self.destroy,
                  bg=PANEL, fg=FG, font=("Segoe UI", 10)).pack(side="left", padx=6)

        self._toggle_app_path()

    def _on_action_change(self, _=None):
        self._toggle_app_path()

    def _toggle_app_path(self):
        if self._action_var.get() == "open_app":
            self._app_path_label.grid(row=2, column=0, sticky="w", padx=12, pady=4)
            self._app_path_entry.grid(row=2, column=1, sticky="ew", padx=12, pady=4)
            self._browse_btn.grid(row=2, column=2, padx=4, pady=4)
        else:
            self._app_path_label.grid_remove()
            self._app_path_entry.grid_remove()
            try: self._browse_btn.grid_remove()
            except: pass

    def _browse(self):
        path = filedialog.askopenfilename(title="Select application",
                                          filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self._app_path_var.set(path)

    def _save(self):
        self.result = {
            "gesture":          self._gesture_var.get(),
            "action":           self._action_var.get(),
            "app_path":         self._app_path_var.get().strip(),
            "hold_seconds":     round(self._hold_var.get(), 1),
            "cooldown_seconds": round(self._cool_var.get(), 1),
        }
        self.destroy()


# ── Voice command dialog ────────────────────────────────────────────────────────

class VoiceCommandDialog(tk.Toplevel):
    def __init__(self, parent, existing: dict = None):
        super().__init__(parent)
        self.title("Edit Voice Command" if existing else "Add Voice Command")
        self.resizable(True, False)
        self.minsize(380, 0)
        self.configure(bg=DARK)
        self.result = None
        self._build(existing or {})
        self.grab_set()
        self.wait_window()

    def _build(self, data: dict):
        pad = dict(padx=14, pady=8)

        tk.Label(self, text="Say this phrase:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).grid(row=0, column=0, sticky="w", **pad)
        self._phrase_var = tk.StringVar(value=data.get("phrase", ""))
        tk.Entry(self, textvariable=self._phrase_var, width=24,
                 bg=PANEL, fg=FG, insertbackground=FG,
                 font=("Segoe UI", 10)).grid(row=0, column=1, sticky="w", **pad)

        tk.Label(self, text="Action:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", **pad)
        self._action_var = tk.StringVar(value=data.get("action", "none"))
        action_cb = ttk.Combobox(self, textvariable=self._action_var,
                                 values=ACTIONS_AVAILABLE, state="readonly", width=22)
        action_cb.grid(row=1, column=1, sticky="w", **pad)
        action_cb.bind("<<ComboboxSelected>>", self._on_action_change)

        self._app_path_label = tk.Label(self, text="App path:", bg=DARK, fg=FG, font=("Segoe UI", 10))
        self._app_path_var   = tk.StringVar(value=data.get("app_path", ""))
        self._app_path_entry = tk.Entry(self, textvariable=self._app_path_var,
                                        bg=PANEL, fg=FG, insertbackground=FG)
        self._browse_btn     = tk.Button(self, text="Browse...", command=self._browse,
                                         bg=PANEL, fg=FG, font=("Segoe UI", 9))
        self.columnconfigure(1, weight=1)

        hint = tk.Label(self, text="Tip: use simple short phrases (e.g. \"lock\", \"go to sleep\")",
                        bg=DARK, fg="#666688", font=("Segoe UI", 8))
        hint.grid(row=3, column=0, columnspan=2, padx=14, pady=(0, 4), sticky="w")

        btn_frame = tk.Frame(self, bg=DARK)
        btn_frame.grid(row=4, column=0, columnspan=2, pady=10)
        tk.Button(btn_frame, text="Save", width=10, command=self._save,
                  bg="#2d6a4f", fg="white", font=("Segoe UI", 10, "bold")).pack(side="left", padx=6)
        tk.Button(btn_frame, text="Cancel", width=10, command=self.destroy,
                  bg=PANEL, fg=FG, font=("Segoe UI", 10)).pack(side="left", padx=6)

        self._toggle_app_path()

    def _on_action_change(self, _=None):
        self._toggle_app_path()

    def _toggle_app_path(self):
        if self._action_var.get() == "open_app":
            self._app_path_label.grid(row=2, column=0, sticky="w", padx=14, pady=4)
            self._app_path_entry.grid(row=2, column=1, sticky="ew", padx=14, pady=4)
            self._browse_btn.grid(row=2, column=2, padx=4, pady=4)
        else:
            self._app_path_label.grid_remove()
            self._app_path_entry.grid_remove()
            try: self._browse_btn.grid_remove()
            except: pass

    def _browse(self):
        path = filedialog.askopenfilename(title="Select application",
                                          filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self._app_path_var.set(path)

    def _save(self):
        phrase = self._phrase_var.get().strip().lower()
        if not phrase:
            messagebox.showwarning("Empty phrase", "Please enter a phrase to say.", parent=self)
            return
        self.result = {
            "phrase":   phrase,
            "action":   self._action_var.get(),
            "app_path": self._app_path_var.get().strip(),
        }
        self.destroy()


# ── Main UI ────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Gesture Control — Settings")
        self.resizable(True, True)
        self.minsize(520, 400)
        self.configure(bg=DARK)

        self._cfg = load_config()
        self._build()
        self._refresh_gesture_table()
        self._refresh_voice_table()

    def _build(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview",
                        background=PANEL, foreground=FG,
                        fieldbackground=PANEL, rowheight=28,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading",
                        background="#0f3460", foreground=FG,
                        font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", "#0f3460")])
        style.configure("Vertical.TScrollbar",
                        background=PANEL, troughcolor=DARK,
                        arrowcolor=FG, bordercolor=DARK)

        # ── Scrollable container ──────────────────────────────────
        container = tk.Frame(self, bg=DARK)
        container.pack(fill="both", expand=True)

        canvas = tk.Canvas(container, bg=DARK, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical",
                                  command=canvas.yview, style="Vertical.TScrollbar")
        canvas.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        outer = tk.Frame(canvas, bg=DARK, padx=16, pady=14)
        canvas_window = canvas.create_window((0, 0), window=outer, anchor="nw")

        def _on_frame_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_configure(e):
            canvas.itemconfig(canvas_window, width=e.width)

        outer.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        tk.Label(outer, text="Gesture Control", bg=DARK, fg=FG,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(outer, text="Map hand gestures and voice commands to system actions",
                 bg=DARK, fg="#888", font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))

        # ── Gestures ─────────────────────────────────────────────
        self._section(outer, "GESTURES")
        cols = ("gesture", "action", "hold", "cooldown")
        self._gesture_tree = ttk.Treeview(outer, columns=cols, show="headings", height=6)
        for col, hdr, w in [("gesture","Gesture",130),("action","Action",160),
                             ("hold","Hold (s)",80),("cooldown","Cooldown (s)",100)]:
            self._gesture_tree.heading(col, text=hdr)
            self._gesture_tree.column(col, width=w, anchor="center")
        self._gesture_tree.pack(fill="x", pady=(4, 6))
        self._gesture_tree.bind("<Double-1>", lambda _: self._edit_gesture())

        g_btn = tk.Frame(outer, bg=DARK)
        g_btn.pack(anchor="w", pady=(0, 14))
        self._btn(g_btn, "+ Add",    self._add_gesture,    "#2d6a4f").pack(side="left", padx=(0, 6))
        self._btn(g_btn, "Edit",     self._edit_gesture,   "#0f3460").pack(side="left", padx=(0, 6))
        self._btn(g_btn, "Delete",   self._delete_gesture, "#7b2d2d").pack(side="left")

        # ── Voice commands ────────────────────────────────────────
        self._section(outer, "VOICE COMMANDS")

        voice_cfg = self._cfg.get("voice", {})

        voice_top = tk.Frame(outer, bg=DARK)
        voice_top.pack(fill="x", pady=(4, 6))

        self._voice_enabled = tk.BooleanVar(value=voice_cfg.get("enabled", True))
        tk.Checkbutton(voice_top, text="Enabled", variable=self._voice_enabled,
                       bg=DARK, fg=FG, selectcolor=PANEL,
                       activebackground=DARK, activeforeground=FG,
                       font=("Segoe UI", 10)).pack(side="left")

        tk.Label(voice_top, text="  Mic gain:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).pack(side="left", padx=(18, 4))
        self._voice_gain = tk.DoubleVar(value=voice_cfg.get("gain", 3.0))
        tk.Scale(voice_top, variable=self._voice_gain, from_=1.0, to=10.0,
                 resolution=0.5, orient="horizontal", length=120,
                 bg=DARK, fg=FG, troughcolor=PANEL, highlightthickness=0).pack(side="left")

        tk.Label(voice_top, text="  Cooldown (s):", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).pack(side="left", padx=(12, 4))
        self._voice_cooldown = tk.DoubleVar(value=voice_cfg.get("cooldown_seconds", 5.0))
        tk.Spinbox(voice_top, textvariable=self._voice_cooldown, from_=1.0, to=30.0,
                   increment=0.5, width=5, format="%.1f",
                   bg=PANEL, fg=FG, buttonbackground=PANEL).pack(side="left")

        # voice table
        vcols = ("phrase", "action")
        self._voice_tree = ttk.Treeview(outer, columns=vcols, show="headings", height=5)
        self._voice_tree.heading("phrase", text="Say this...")
        self._voice_tree.column("phrase", width=200, anchor="w")
        self._voice_tree.heading("action", text="Action")
        self._voice_tree.column("action", width=180, anchor="center")
        self._voice_tree.pack(fill="x", pady=(0, 6))
        self._voice_tree.bind("<Double-1>", lambda _: self._edit_voice_cmd())

        v_btn = tk.Frame(outer, bg=DARK)
        v_btn.pack(anchor="w", pady=(0, 14))
        self._btn(v_btn, "+ Add",    self._add_voice_cmd,    "#2d6a4f").pack(side="left", padx=(0, 6))
        self._btn(v_btn, "Edit",     self._edit_voice_cmd,   "#0f3460").pack(side="left", padx=(0, 6))
        self._btn(v_btn, "Delete",   self._delete_voice_cmd, "#7b2d2d").pack(side="left")

        # ── Snap ─────────────────────────────────────────────────
        self._section(outer, "DOUBLE-SNAP (microphone)")
        snap_cfg = self._cfg.get("snap", {})
        snap_frame = tk.Frame(outer, bg=DARK)
        snap_frame.pack(fill="x", pady=(4, 14))

        self._snap_enabled = tk.BooleanVar(value=snap_cfg.get("enabled", True))
        tk.Checkbutton(snap_frame, text="Enabled", variable=self._snap_enabled,
                       bg=DARK, fg=FG, selectcolor=PANEL,
                       activebackground=DARK, activeforeground=FG,
                       font=("Segoe UI", 10)).grid(row=0, column=0, sticky="w", pady=4)

        tk.Label(snap_frame, text="Action:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", pady=4)
        self._snap_action = tk.StringVar(value=snap_cfg.get("action", "shutdown"))
        snap_cb = ttk.Combobox(snap_frame, textvariable=self._snap_action,
                               values=ACTIONS_AVAILABLE, state="readonly", width=18)
        snap_cb.grid(row=1, column=1, sticky="w", padx=8, pady=4)
        snap_cb.bind("<<ComboboxSelected>>", self._toggle_snap_app)

        tk.Label(snap_frame, text="App path:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).grid(row=2, column=0, sticky="w", pady=4)
        self._snap_app_path = tk.StringVar(value=snap_cfg.get("app_path", ""))
        self._snap_app_entry = tk.Entry(snap_frame, textvariable=self._snap_app_path, width=32,
                                        bg=PANEL, fg=FG, insertbackground=FG)
        self._snap_app_entry.grid(row=2, column=1, sticky="w", padx=8, pady=4)
        self._snap_browse = tk.Button(snap_frame, text="Browse...", command=self._browse_snap,
                                      bg=PANEL, fg=FG, font=("Segoe UI", 9))
        self._snap_browse.grid(row=2, column=2, padx=4)

        tk.Label(snap_frame, text="Sensitivity:", bg=DARK, fg=FG,
                 font=("Segoe UI", 10)).grid(row=3, column=0, sticky="w", pady=4)
        self._snap_threshold = tk.DoubleVar(value=snap_cfg.get("threshold", 0.25))
        tk.Scale(snap_frame, variable=self._snap_threshold, from_=0.05, to=1.0,
                 resolution=0.05, orient="horizontal", length=180,
                 bg=DARK, fg=FG, troughcolor=PANEL, highlightthickness=0).grid(row=3, column=1, sticky="w", padx=8)
        self._toggle_snap_app()

        # ── Bottom ────────────────────────────────────────────────
        tk.Frame(outer, bg="#333", height=1).pack(fill="x", pady=10)
        bottom = tk.Frame(outer, bg=DARK)
        bottom.pack(fill="x")

        self._test_mode = tk.BooleanVar(value=self._cfg.get("test_mode", True))
        tk.Checkbutton(bottom, text="Test mode (no real system actions)",
                       variable=self._test_mode,
                       bg=DARK, fg=FG, selectcolor=PANEL,
                       activebackground=DARK, activeforeground=FG,
                       font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 10))

        btn_bottom = tk.Frame(bottom, bg=DARK)
        btn_bottom.pack(anchor="w")
        self._btn(btn_bottom, "Save",          self._save,        "#0f3460").pack(side="left", padx=(0, 8))
        self._btn(btn_bottom, "Save & Launch", self._save_launch, "#2d6a4f").pack(side="left")

    # ── Helpers ───────────────────────────────────────────────────

    def _section(self, parent, text):
        tk.Label(parent, text=text, bg=DARK, fg=ACC,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(4, 0))

    def _btn(self, parent, text, cmd, bg="#333"):
        return tk.Button(parent, text=text, command=cmd,
                         bg=bg, fg="white", relief="flat",
                         font=("Segoe UI", 10), padx=10, pady=4,
                         activebackground=bg, activeforeground="white",
                         cursor="hand2")

    # ── Gesture table ─────────────────────────────────────────────

    def _refresh_gesture_table(self):
        for row in self._gesture_tree.get_children():
            self._gesture_tree.delete(row)
        for key, gcfg in self._cfg.get("gestures", {}).items():
            self._gesture_tree.insert("", "end", values=(
                key, gcfg.get("action","none"),
                gcfg.get("hold_seconds",1.0), gcfg.get("cooldown_seconds",5.0),
            ))

    def _add_gesture(self):
        used = set(self._cfg.get("gestures", {}).keys())
        if not [g for g in GESTURES_AVAILABLE if g not in used]:
            messagebox.showinfo("All gestures mapped", "All available gestures are already configured.")
            return
        dlg = GestureDialog(self)
        if dlg.result:
            self._apply_gesture(dlg.result)

    def _edit_gesture(self):
        sel = self._gesture_tree.selection()
        if not sel:
            return
        vals = self._gesture_tree.item(sel[0], "values")
        key  = vals[0]
        gcfg = self._cfg.get("gestures", {}).get(key, {})
        dlg  = GestureDialog(self, existing={**gcfg, "gesture": key}, locked_gesture=key)
        if dlg.result:
            self._apply_gesture(dlg.result)

    def _delete_gesture(self):
        sel = self._gesture_tree.selection()
        if not sel:
            return
        key = self._gesture_tree.item(sel[0], "values")[0]
        if messagebox.askyesno("Delete", f"Remove gesture '{key}'?"):
            self._cfg.setdefault("gestures", {}).pop(key, None)
            self._refresh_gesture_table()

    def _apply_gesture(self, result: dict):
        key   = result["gesture"]
        entry = {"action": result["action"],
                 "hold_seconds": result["hold_seconds"],
                 "cooldown_seconds": result["cooldown_seconds"]}
        if result["action"] == "open_app" and result["app_path"]:
            entry["app_path"] = result["app_path"]
        self._cfg.setdefault("gestures", {})[key] = entry
        self._refresh_gesture_table()

    # ── Voice command table ───────────────────────────────────────

    def _refresh_voice_table(self):
        for row in self._voice_tree.get_children():
            self._voice_tree.delete(row)
        for phrase, action in self._cfg.get("voice", {}).get("commands", {}).items():
            self._voice_tree.insert("", "end", values=(phrase, action))

    def _add_voice_cmd(self):
        dlg = VoiceCommandDialog(self)
        if dlg.result:
            phrase = dlg.result["phrase"]
            action = dlg.result["action"]
            self._cfg.setdefault("voice", {}).setdefault("commands", {})[phrase] = action
            self._refresh_voice_table()

    def _edit_voice_cmd(self):
        sel = self._voice_tree.selection()
        if not sel:
            return
        vals   = self._voice_tree.item(sel[0], "values")
        phrase = vals[0]
        action = vals[1]
        dlg    = VoiceCommandDialog(self, existing={"phrase": phrase, "action": action})
        if dlg.result:
            cmds = self._cfg.setdefault("voice", {}).setdefault("commands", {})
            if dlg.result["phrase"] != phrase:
                cmds.pop(phrase, None)
            cmds[dlg.result["phrase"]] = dlg.result["action"]
            self._refresh_voice_table()

    def _delete_voice_cmd(self):
        sel = self._voice_tree.selection()
        if not sel:
            return
        phrase = self._voice_tree.item(sel[0], "values")[0]
        if messagebox.askyesno("Delete", f"Remove voice command \"{phrase}\"?"):
            self._cfg.setdefault("voice", {}).get("commands", {}).pop(phrase, None)
            self._refresh_voice_table()

    # ── Snap helpers ──────────────────────────────────────────────

    def _toggle_snap_app(self, _=None):
        state = "normal" if self._snap_action.get() == "open_app" else "disabled"
        self._snap_app_entry.configure(state=state)
        self._snap_browse.configure(state=state)

    def _browse_snap(self):
        path = filedialog.askopenfilename(title="Select application",
                                          filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self._snap_app_path.set(path)

    # ── Save / Launch ─────────────────────────────────────────────

    def _collect(self):
        snap = self._cfg.get("snap", {})
        snap["enabled"]   = self._snap_enabled.get()
        snap["action"]    = self._snap_action.get()
        snap["threshold"] = round(self._snap_threshold.get(), 2)
        if self._snap_action.get() == "open_app":
            snap["app_path"] = self._snap_app_path.get().strip()
        self._cfg["snap"] = snap

        voice = self._cfg.get("voice", {})
        voice["enabled"]          = self._voice_enabled.get()
        voice["gain"]             = round(self._voice_gain.get(), 1)
        voice["cooldown_seconds"] = round(self._voice_cooldown.get(), 1)
        self._cfg["voice"]        = voice

        self._cfg["test_mode"] = self._test_mode.get()

    def _save(self):
        self._collect()
        save_config(self._cfg)
        messagebox.showinfo("Saved", "config.yaml saved successfully.")

    def _save_launch(self):
        self._collect()
        save_config(self._cfg)
        subprocess.Popen([sys.executable, "main.py"])
        self.destroy()


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    App().mainloop()
