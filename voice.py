"""
gesture-control / voice.py
Always-on offline voice command listener using Vosk.
Downloads the small English model on first run (~50 MB).
"""

import json
import os
import queue
import threading
import time
import urllib.request
import zipfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR  = os.path.join(SCRIPT_DIR, "vosk-model-small-en-us-0.15")
MODEL_ZIP  = os.path.join(SCRIPT_DIR, "vosk-model-small-en-us-0.15.zip")
MODEL_URL  = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
SAMPLE_RATE = 16000


def ensure_model():
    if os.path.exists(MODEL_DIR):
        return
    print("[voice] Vosk model not found — downloading (~50 MB)…")
    urllib.request.urlretrieve(MODEL_URL, MODEL_ZIP)
    print("[voice] Extracting model…")
    with zipfile.ZipFile(MODEL_ZIP, "r") as z:
        z.extractall(SCRIPT_DIR)
    os.remove(MODEL_ZIP)
    print("[voice] Model ready.")


class VoiceListener:
    """
    Listens continuously on the microphone and fires on_command(action_name)
    when a configured phrase is heard.

    commands: dict mapping spoken phrase -> action name
              e.g. {"lock": "lock_screen", "shutdown": "shutdown"}
    """

    def __init__(self, commands: dict, on_command, cooldown_seconds: float = 5.0, gain: float = 2.0):
        self._commands    = {k.lower().strip(): v for k, v in commands.items()}
        self._on_command  = on_command
        self._cooldown    = cooldown_seconds
        self._gain        = gain
        self._last_fired: dict[str, float] = {}
        self._stop_evt    = threading.Event()
        self._thread      = None

    def start(self):
        ensure_model()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        print("[voice] Listener started — commands: " +
              ", ".join(f'"{p}"' for p in self._commands))

    def stop(self):
        self._stop_evt.set()

    def _run(self):
        try:
            import vosk
            import sounddevice as sd
        except ImportError as e:
            print(f"[voice] Missing dependency: {e}. Run: pip install vosk sounddevice")
            return

        vosk.SetLogLevel(-1)
        model = vosk.Model(MODEL_DIR)
        rec   = vosk.KaldiRecognizer(model, SAMPLE_RATE)
        q: queue.Queue[bytes] = queue.Queue()
        gain = self._gain

        def _cb(indata, frames, time_info, status):
            if gain != 1.0:
                import numpy as np
                audio = np.frombuffer(bytes(indata), dtype=np.int16)
                audio = np.clip(audio * gain, -32768, 32767).astype(np.int16)
                q.put(audio.tobytes())
            else:
                q.put(bytes(indata))

        try:
            stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                blocksize=8000,
                dtype="int16",
                channels=1,
                callback=_cb,
            )
        except Exception as e:
            print(f"[voice] Could not open microphone: {e}")
            return

        with stream:
            while not self._stop_evt.is_set():
                try:
                    data = q.get(timeout=0.5)
                except queue.Empty:
                    continue

                if rec.AcceptWaveform(data):
                    text = json.loads(rec.Result()).get("text", "").lower()
                else:
                    text = json.loads(rec.PartialResult()).get("partial", "").lower()

                if not text:
                    continue

                for phrase, action in self._commands.items():
                    if phrase in text:
                        now  = time.time()
                        last = self._last_fired.get(phrase, 0.0)
                        if now - last < self._cooldown:
                            print(f"[voice] Heard '{phrase}' but cooldown active.")
                            break
                        self._last_fired[phrase] = now
                        print(f"[voice] Heard '{phrase}' -> firing: {action}")
                        self._on_command(action)
                        break
