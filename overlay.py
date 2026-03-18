"""
gesture-control / overlay.py
Tiny always-on-top green dot indicator.
Left-click  = toggle camera window
Right-click = quit
"""

import threading
import tkinter as tk


class StatusOverlay:
    SIZE = 14   # dot diameter in pixels

    GREEN = "#50dc50"
    AMBER = "#f0b030"
    RED   = "#e94560"

    def __init__(self, on_toggle_camera=None, on_quit=None):
        self._root              = None
        self._canvas            = None
        self._dot               = None
        self._on_toggle_camera  = on_toggle_camera
        self._on_quit           = on_quit
        self._drag_x            = 0
        self._drag_y            = 0
        self._drag_moved        = False
        self._thread            = threading.Thread(target=self._run, daemon=True)
        self._ready             = threading.Event()

    def start(self):
        self._thread.start()
        self._ready.wait(timeout=3)

    def flash(self, color=AMBER, duration_ms=1500):
        """Briefly change dot color then revert to green."""
        if self._root:
            self._root.after(0, lambda: self._set_color(color))
            self._root.after(duration_ms, lambda: self._set_color(self.GREEN))

    def _set_color(self, color):
        if self._canvas and self._dot:
            self._canvas.itemconfig(self._dot, fill=color)

    def _run(self):
        root = tk.Tk()
        self._root = root

        s = self.SIZE + 4   # window slightly larger than dot
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.9)
        root.configure(bg="black")
        root.wm_attributes("-transparentcolor", "black")

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry(f"{s}x{s}+{sw - s - 12}+{sh - s - 56}")

        canvas = tk.Canvas(root, width=s, height=s,
                           bg="black", highlightthickness=0, cursor="hand2")
        canvas.pack()
        self._canvas = canvas

        pad = 2
        self._dot = canvas.create_oval(pad, pad, s - pad, s - pad,
                                       fill=self.GREEN, outline="")

        canvas.bind("<ButtonPress-1>",   self._on_press)
        canvas.bind("<B1-Motion>",       self._on_drag)
        canvas.bind("<ButtonRelease-1>", self._on_release)
        canvas.bind("<Button-3>",        self._on_right_click)

        self._ready.set()
        root.mainloop()

    # ── drag / click ─────────────────────────────────────────────────────────

    def _on_press(self, e):
        self._drag_x     = e.x_root - self._root.winfo_x()
        self._drag_y     = e.y_root - self._root.winfo_y()
        self._drag_moved = False

    def _on_drag(self, e):
        self._root.geometry(f"+{e.x_root - self._drag_x}+{e.y_root - self._drag_y}")
        self._drag_moved = True

    def _on_release(self, e):
        if not self._drag_moved and self._on_toggle_camera:
            self._on_toggle_camera()

    def _on_right_click(self, e):
        if self._on_quit:
            self._on_quit()
        self._root.destroy()
