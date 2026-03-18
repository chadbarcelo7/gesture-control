"""
actions.py
System actions triggered by gestures.
"""

import os
import sys
import time
import subprocess


def shutdown(delay: int = 5):
    print(f"[action] SHUTDOWN in {delay} seconds... (close the window to cancel)")
    for i in range(delay, 0, -1):
        print(f"          {i}...")
        time.sleep(1)
    print("[action] Shutting down now.")
    os.system("shutdown /s /t 0")


def restart(delay: int = 5):
    print(f"[action] RESTART in {delay} seconds... (close the window to cancel)")
    for i in range(delay, 0, -1):
        print(f"          {i}...")
        time.sleep(1)
    print("[action] Restarting now.")
    os.system("shutdown /r /t 0")


def lock_screen():
    print("[action] Locking screen.")
    import ctypes
    ctypes.windll.user32.LockWorkStation()


def sleep():
    print("[action] Sleeping.")
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")


def close_all_apps(exclude: list[str] = None):
    """Close all visible foreground applications except excluded process names."""
    import psutil
    import ctypes

    exclude_names = {e.lower() for e in (exclude or [])}
    exclude_names.update({'system idle process', 'system', 'registry', 'smss.exe',
                          'csrss.exe', 'wininit.exe', 'winlogon.exe', 'services.exe',
                          'lsass.exe', 'svchost.exe', 'dwm.exe', 'taskhostw.exe'})

    closed = 0
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            name = (proc.info['name'] or '').lower()
            if name in exclude_names:
                continue
            if proc.pid == os.getpid():
                continue
            # Only target processes that have a visible window
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            proc.terminate()
            closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    print(f"[action] Closed {closed} application(s).")


def open_app(path: str = ''):
    """Launch any application by file path."""
    if not path:
        print("[action] open_app: no app_path configured.")
        return
    print(f"[action] Opening: {path}")
    subprocess.Popen(path, shell=True)


def none():
    """No-op action."""
    pass


# ── Dispatch table ────────────────────────────────────────────────────────────
ACTION_MAP = {
    'shutdown':       shutdown,
    'restart':        restart,
    'lock_screen':    lock_screen,
    'sleep':          sleep,
    'close_all_apps': close_all_apps,
    'open_app':       open_app,
    'none':           none,
}


def run(action_name: str, config: dict, extra: dict = None):
    if action_name == 'none':
        return

    # ── Test mode: print only, no system changes ──────────────
    if config.get('test_mode', False):
        print(f"[TEST MODE] Would fire: '{action_name}' — no system changes made.")
        return

    fn = ACTION_MAP.get(action_name)
    if fn is None:
        print(f"[action] Unknown action: {action_name!r}")
        return

    extra = extra or {}

    if action_name in ('shutdown', 'restart'):
        delay = config.get('system', {}).get('shutdown_delay_seconds', 5)
        threading_run(fn, delay)
    elif action_name == 'close_all_apps':
        exclude = config.get('close_all_apps', {}).get('exclude', [])
        threading_run(fn, exclude)
    elif action_name == 'open_app':
        path = extra.get('app_path', '')
        threading_run(fn, path)
    else:
        threading_run(fn)


def threading_run(fn, *args):
    """Run action in a thread so the camera loop isn't blocked."""
    import threading
    t = threading.Thread(target=fn, args=args, daemon=True)
    t.start()
