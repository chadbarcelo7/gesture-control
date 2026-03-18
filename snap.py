"""
snap.py
Listens to the microphone in a background thread and detects double-snaps.
"""

import time
import threading
import numpy as np


class SnapDetector:
    def __init__(self, threshold: float, count: int, window_seconds: float,
                 cooldown_seconds: float, on_snap):
        self.threshold        = threshold
        self.required_count   = count
        self.window           = window_seconds
        self.cooldown         = cooldown_seconds
        self.on_snap          = on_snap          # callback fired when snaps detected

        self._snap_times: list[float] = []
        self._last_fired    = 0.0
        self._running       = False
        self._thread        = None

    def start(self):
        try:
            import sounddevice as sd
        except ImportError:
            print("[snap] sounddevice not installed — snap detection disabled.")
            return

        self._running = True
        self._thread  = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()
        print("[snap] Microphone listener started.")

    def stop(self):
        self._running = False

    def _listen(self):
        import sounddevice as sd

        block_size = 1024
        sample_rate = 44100

        def callback(indata, frames, time_info, status):
            if not self._running:
                return
            volume = float(np.linalg.norm(indata) / np.sqrt(len(indata)))
            if volume > self.threshold:
                self._on_spike()

        with sd.InputStream(samplerate=sample_rate, channels=1,
                            blocksize=block_size, callback=callback):
            while self._running:
                time.sleep(0.05)

    def _on_spike(self):
        now = time.time()

        # Ignore spikes too close together (debounce 150ms)
        if self._snap_times and now - self._snap_times[-1] < 0.15:
            return

        self._snap_times.append(now)

        # Keep only snaps within the time window
        self._snap_times = [t for t in self._snap_times if now - t <= self.window]

        if len(self._snap_times) >= self.required_count:
            if now - self._last_fired >= self.cooldown:
                self._last_fired = now
                self._snap_times = []
                print("[snap] Double-snap detected!")
                self.on_snap()
