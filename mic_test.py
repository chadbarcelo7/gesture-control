"""
mic_test.py
Shows live microphone volume so you can calibrate the snap threshold.
Snap near your mic and watch the peak value — set that in config.yaml threshold.
Press Ctrl+C to quit.
"""

import sounddevice as sd
import numpy as np
import time

print("Listening to mic... snap near it and watch the PEAK value.")
print("Set config.yaml  snap.threshold  to ~80% of your peak snap value.")
print("Press Ctrl+C to quit.\n")

BLOCK = 1024
SR    = 44100
peak  = 0.0

def callback(indata, frames, time_info, status):
    global peak
    vol = float(np.linalg.norm(indata) / np.sqrt(len(indata)))
    peak = max(peak, vol)
    bar  = int(vol * 200)
    bar  = min(bar, 50)
    filled = '█' * bar
    empty  = '░' * (50 - bar)
    print(f"\r  vol: {vol:.4f}  peak: {peak:.4f}  [{filled}{empty}]", end="", flush=True)

with sd.InputStream(samplerate=SR, channels=1, blocksize=BLOCK, callback=callback):
    try:
        while True:
            time.sleep(0.05)
    except KeyboardInterrupt:
        print(f"\n\nRecommended threshold: {round(peak * 0.8, 3)}")
