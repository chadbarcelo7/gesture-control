"""
gesture-control / main.py
Entry point — reads camera, detects gestures, fires actions.
Uses MediaPipe Tasks API (mediapipe 0.10+).

Script runs indefinitely:
  - Voice / snap fire actions and keep running
  - "open gesture" voice command (or left-click the dot) opens the camera window
  - Gesture in camera window fires action then closes the window
  - Right-click the dot to quit
"""

import os
import time
import urllib.request
import yaml
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

import gestures
import actions
from snap import SnapDetector
from voice import VoiceListener
from overlay import StatusOverlay


MODEL_PATH = "gesture_recognizer.task"
MODEL_URL  = (
    "https://storage.googleapis.com/mediapipe-models/"
    "gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task"
)


def ensure_model():
    if not os.path.exists(MODEL_PATH):
        print(f"[setup] Downloading gesture model (~25 MB)...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("[setup] Model downloaded.")
    else:
        print(f"[setup] Model found: {MODEL_PATH}")


def load_config(path="config.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


COLORS = {
    "green": (50, 220, 80),
    "amber": (30, 180, 240),
    "red":   (60, 60, 230),
    "white": (240, 240, 240),
    "gray":  (120, 120, 120),
}


def draw_overlay(frame, gesture, hold_pct, action_name, cooldown_active, test_mode):
    h, w    = frame.shape[:2]
    bar_w   = 240
    panel_h = 130 if test_mode else 115

    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (10 + bar_w, panel_h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    if test_mode:
        cv2.putText(frame, "TEST MODE", (18, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (30, 180, 240), 1, cv2.LINE_AA)
        offset = 20
    else:
        offset = 0

    label = gesture.replace("_", " ").upper() if gesture else "-"
    color = COLORS["amber"] if gesture else COLORS["gray"]
    cv2.putText(frame, label, (18, 42 + offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)

    act_label = f"-> {action_name.replace('_', ' ')}" if action_name and action_name != 'none' else ""
    cv2.putText(frame, act_label, (18, 66 + offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS["white"], 1, cv2.LINE_AA)

    bar_x, bar_y, bar_h = 18, 80 + offset, 12
    cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w - 20, bar_y + bar_h), (60, 60, 60), -1)
    if hold_pct > 0:
        fill_color = COLORS["red"] if hold_pct >= 1.0 else COLORS["green"]
        cv2.rectangle(frame, (bar_x, bar_y),
                      (bar_x + int((bar_w - 20) * min(hold_pct, 1.0)), bar_y + bar_h),
                      fill_color, -1)

    if cooldown_active:
        cv2.putText(frame, "COOLDOWN", (18, 108 + offset),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, COLORS["gray"], 1, cv2.LINE_AA)

    cv2.putText(frame, "Q to close", (w - 100, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, COLORS["gray"], 1, cv2.LINE_AA)


def main():
    ensure_model()
    cfg = load_config()

    cam_cfg     = cfg.get("camera", {})
    gesture_cfg = cfg.get("gestures", {})
    snap_cfg    = cfg.get("snap", {})
    voice_cfg   = cfg.get("voice", {})
    test_mode   = cfg.get("test_mode", True)

    # camera window toggle — shared mutable flag across threads
    window_open:   list[bool] = [False]
    quit_flag:     list[bool] = [False]

    hold_start:   dict[str, float] = {}
    last_fired:   dict[str, float] = {}
    prev_gesture: str | None       = None

    # ── Desktop dot overlay ────────────────────────────────────
    def toggle_camera():
        window_open[0] = not window_open[0]
        if not window_open[0]:
            cv2.destroyAllWindows()

    def quit_app():
        quit_flag[0] = True

    overlay = StatusOverlay(on_toggle_camera=toggle_camera, on_quit=quit_app)
    overlay.start()

    # ── Snap detector ──────────────────────────────────────────
    snap_action   = snap_cfg.get("action", "shutdown")
    snap_cooldown = snap_cfg.get("cooldown_seconds", 10)
    snap_last     = [0.0]

    def on_snap():
        now = time.time()
        if now - snap_last[0] < snap_cooldown:
            print("[snap] Cooldown active, ignoring.")
            return
        snap_last[0] = now
        print(f"[snap] Firing action: {snap_action}")
        extra = {"app_path": snap_cfg.get("app_path", "")}
        overlay.flash()
        actions.run(snap_action, cfg, extra)

    if snap_cfg.get("enabled", True):
        detector = SnapDetector(
            threshold        = snap_cfg.get("threshold", 0.25),
            count            = snap_cfg.get("count", 2),
            window_seconds   = snap_cfg.get("window_seconds", 0.9),
            cooldown_seconds = snap_cooldown,
            on_snap          = on_snap,
        )
        detector.start()

    # ── Voice listener ─────────────────────────────────────────
    if voice_cfg.get("enabled", False):
        voice_commands = voice_cfg.get("commands", {})

        def on_voice_command(action_name):
            # special: open/close camera window
            if action_name == "open_gesture":
                window_open[0] = not window_open[0]
                if not window_open[0]:
                    cv2.destroyAllWindows()
                overlay.flash(color="#50dc50", duration_ms=500)
                return

            extra = {}
            for gcfg in gesture_cfg.values():
                if gcfg.get("action") == action_name and "app_path" in gcfg:
                    extra["app_path"] = gcfg["app_path"]
                    break
            overlay.flash()
            actions.run(action_name, cfg, extra)

        voice_listener = VoiceListener(
            commands         = voice_commands,
            on_command       = on_voice_command,
            cooldown_seconds = voice_cfg.get("cooldown_seconds", 5.0),
            gain             = voice_cfg.get("gain", 2.0),
        )
        voice_listener.start()

    # ── Build GestureRecognizer ────────────────────────────────
    options = mp_vision.GestureRecognizerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
        running_mode=mp_vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )

    cap = cv2.VideoCapture(cam_cfg.get("index", 0))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  cam_cfg.get("width",  1280))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg.get("height", 720))

    mode_str = "TEST MODE" if test_mode else "LIVE MODE"
    print(f"\n[main] Gesture control running ({mode_str}).")
    print("       Dot: left-click = camera, right-click = quit\n")

    def open_camera():
        c = cv2.VideoCapture(cam_cfg.get("index", 0))
        c.set(cv2.CAP_PROP_FRAME_WIDTH,  cam_cfg.get("width",  1280))
        c.set(cv2.CAP_PROP_FRAME_HEIGHT, cam_cfg.get("height", 720))
        return c

    with mp_vision.GestureRecognizer.create_from_options(options) as recognizer:
        start_ts     = time.time()
        fail_count   = 0
        MAX_FAILS    = 30   # ~1 second of failed reads before reconnect

        while not quit_flag[0]:
            ok, frame = cap.read()
            if not ok:
                fail_count += 1
                if fail_count >= MAX_FAILS:
                    print("[main] Camera lost — reconnecting...")
                    cap.release()
                    time.sleep(2)
                    cap = open_camera()
                    fail_count = 0
                    start_ts = time.time()   # reset timestamp after reconnect
                time.sleep(0.03)
                continue
            fail_count = 0

            frame     = cv2.flip(frame, 1)
            rgb       = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            timestamp = int((time.time() - start_ts) * 1000)

            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result   = recognizer.recognize_for_video(mp_image, timestamp)

            now         = time.time()
            gesture     = gestures.classify(result)
            hold_pct    = 0.0
            action_name = None
            cooldown_on = False

            gestures.draw_skeleton(frame, result)

            # ── Hold-timer logic ───────────────────────────────
            if gesture:
                gcfg        = gesture_cfg.get(gesture, {})
                action_name = gcfg.get("action", "none")
                hold_req    = gcfg.get("hold_seconds", 1.0)
                cooldown    = gcfg.get("cooldown_seconds", 5.0)

                if gesture != prev_gesture:
                    hold_start[gesture] = now

                elapsed  = now - hold_start.get(gesture, now)
                hold_pct = elapsed / hold_req if hold_req > 0 else 1.0

                last = last_fired.get(gesture, 0.0)
                if now - last < cooldown:
                    cooldown_on = True
                elif hold_pct >= 1.0 and action_name != "none":
                    last_fired[gesture] = now
                    hold_start[gesture] = now
                    print(f"[gesture] '{gesture}' held -- firing: {action_name}")
                    extra = {"app_path": gcfg.get("app_path", "")}
                    overlay.flash()
                    actions.run(action_name, cfg, extra)
                    # close camera window after gesture fires
                    window_open[0] = False
                    cv2.destroyAllWindows()

            prev_gesture = gesture

            # ── Show / hide camera window ──────────────────────
            if window_open[0]:
                draw_overlay(frame, gesture, hold_pct, action_name, cooldown_on, test_mode)
                display = cv2.resize(frame, (480, 270))
                cv2.imshow("Gesture Control", display)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    window_open[0] = False
                    cv2.destroyAllWindows()
            else:
                time.sleep(0.01)   # reduce CPU when camera window is hidden

    cap.release()
    cv2.destroyAllWindows()
    print("[main] Exited.")


if __name__ == "__main__":
    main()
