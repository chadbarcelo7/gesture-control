"""
gestures.py
Maps MediaPipe GestureRecognizer category names to our internal gesture keys.
"""

# MediaPipe GestureRecognizer built-in categories → our gesture keys
GESTURE_MAP = {
    'Open_Palm':   'open_palm',
    'Closed_Fist': 'fist',
    'Victory':     'peace',
    'Thumb_Up':    'thumbs_up',
    'Pointing_Up': 'point',
    'Thumb_Down':  None,
    'ILoveYou':    None,
    'None':        None,
}

# Pinch threshold — ratio of thumb-index distance to hand size
# Lower = tighter pinch required. 0.25 works well for most people.
PINCH_THRESHOLD = 0.25

# Hand connections for manual skeleton drawing
HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),          # thumb
    (0,5),(5,6),(6,7),(7,8),          # index
    (0,9),(9,10),(10,11),(11,12),     # middle
    (0,13),(13,14),(14,15),(15,16),   # ring
    (0,17),(17,18),(18,19),(19,20),   # pinky
    (5,9),(9,13),(13,17),(0,17),      # palm
]


def detect_pinch(gesture_result) -> bool:
    """
    Returns True if thumb tip and index tip are close together (pinch).
    Uses normalized landmark distance relative to hand size so it works
    at any distance from the camera.
    """
    if not gesture_result.hand_landmarks:
        return False
    lms = gesture_result.hand_landmarks[0]

    # Distance between thumb tip (4) and index tip (8)
    dx   = lms[4].x - lms[8].x
    dy   = lms[4].y - lms[8].y
    dist = (dx**2 + dy**2) ** 0.5

    # Hand size = wrist (0) to middle MCP (9) — used to normalize
    hx        = lms[0].x - lms[9].x
    hy        = lms[0].y - lms[9].y
    hand_size = (hx**2 + hy**2) ** 0.5

    if hand_size < 0.001:
        return False

    return (dist / hand_size) < PINCH_THRESHOLD


def classify(gesture_result) -> str | None:
    """
    Given a GestureRecognizerResult, return our gesture key or None.
    Pinch is checked first (landmark-based) before the model categories.
    """
    # Pinch takes priority — checked via landmarks
    if detect_pinch(gesture_result):
        return 'pinch'

    if not gesture_result.gestures:
        return None
    category = gesture_result.gestures[0][0].category_name
    return GESTURE_MAP.get(category)


def draw_skeleton(frame, gesture_result):
    """Draw hand landmarks and connections onto frame using OpenCV."""
    import cv2
    if not gesture_result.hand_landmarks:
        return
    h, w = frame.shape[:2]
    lms = gesture_result.hand_landmarks[0]
    # Connections
    for start, end in HAND_CONNECTIONS:
        sx = int(lms[start].x * w); sy = int(lms[start].y * h)
        ex = int(lms[end].x * w);   ey = int(lms[end].y * h)
        cv2.line(frame, (sx, sy), (ex, ey), (80, 220, 80), 2, cv2.LINE_AA)
    # Landmarks
    for lm in lms:
        cx = int(lm.x * w); cy = int(lm.y * h)
        cv2.circle(frame, (cx, cy), 4, (255, 255, 255), -1)
        cv2.circle(frame, (cx, cy), 4, (80, 220, 80), 1)
