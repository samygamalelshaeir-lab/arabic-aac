"""Input adapters. Camera values are normalized; only the board can select."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from threading import Event, Lock, Thread

_CAMERA_LOCK = Lock()

from gaze import estimate

from third_party.handcontrol_gestures import (
    INDEX_TIP, detect, map_to_screen, palm_point,
)


@dataclass(frozen=True)
class Sample:
    point: tuple[float, float] | None
    stamp: float
    status: str
    preview: tuple | None = None


def hand_point(points, width, height):
    pose = detect(points, width, height, {})
    if pose.index_direction and pose.extended.get('index') and not any(
        pose.extended.get(finger) for finger in ('middle', 'ring', 'pinky')
    ) and pose.name != 'pinch':
        tip = points[INDEX_TIP]
        x, y = tip.x * width, tip.y * height
    elif pose.name in ('palm', 'four_fingers'):
        # Same stable palm landmark as HandControl, for users who cannot isolate a finger.
        x, y = palm_point(points, width, height)
    else:
        return None
    if not (0 <= x < width and 0 <= y < height):
        return None
    # Reuse its inner-frame mapping; screen dimensions 2 x 2 yield normalized output.
    return map_to_screen(x, y, width, height, 2, 2, {'mouse_margin': .15})


class HeadPointer:
    def __init__(self):
        self.center = None

    def __call__(self, face):
        nose = face.landmark[1]
        if not (0 < nose.x < 1 and 0 < nose.y < 1):
            return None
        if self.center is None:
            self.center = nose.x, nose.y
        cx, cy = self.center
        # Nose translation over a small span, rather than aiming eye gaze.
        return (min(1., max(0., .5 + (nose.x - cx) / .23)),
                min(1., max(0., .5 + (nose.y - cy) / .21)))


class Stabilizer:
    def __init__(self):
        self.previous = None

    def apply(self, point):
        if point is None or not all(math.isfinite(n) for n in point):
            self.previous = None
            return None
        # Follow real movement quickly; reduce small landmark jitter.
        if self.previous is not None:
            px, py = self.previous
            alpha = .65 if math.dist(point, self.previous) > .12 else .38
            point = (px + alpha * (point[0] - px), py + alpha * (point[1] - py))
        self.previous = point
        return point


class CameraInput:
    def __init__(self, mode, device):
        self.mode, self.device = mode, device
        self.stop = Event()
        self.recenter = Event()
        self.lock = Lock()
        self.current = Sample(None, time.monotonic(), 'opening')
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def get(self):
        with self.lock:
            return self.current

    def emit(self, point, status, preview=None):
        with self.lock:
            self.current = Sample(point, time.monotonic(), status, preview)

    def run(self):
        cap = None
        acquired = False
        try:
            import cv2
            import mediapipe as mp

            while not self.stop.is_set():
                if _CAMERA_LOCK.acquire(timeout=.12):
                    acquired = True
                    break
            if self.stop.is_set():
                return
            cap = cv2.VideoCapture(self.device)
            if not cap.isOpened():
                self.emit(None, 'unavailable')
                return
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            stabilize, head = Stabilizer(), HeadPointer()
            if self.mode == 'hand':
                model = mp.solutions.hands.Hands(max_num_hands=2,
                    min_detection_confidence=.7, min_tracking_confidence=.6)
            else:
                # Track up to two so ambiguous frames never count toward a choice.
                model = mp.solutions.face_mesh.FaceMesh(max_num_faces=2, refine_landmarks=self.mode == 'gaze',
                    min_detection_confidence=.65, min_tracking_confidence=.6)
            misses = 0
            with model:
                while not self.stop.is_set():
                    ok, point, preview = self.frame(cap, cv2, model, head)
                    if not ok:
                        misses += 1
                        self.emit(stabilize.apply(None), 'lost' if misses < 6 else 'unavailable')
                        if misses >= 6:
                            break
                        if self.stop.wait(.09):
                            break
                        continue
                    misses = 0
                    self.emit(point if self.mode == 'gaze' else stabilize.apply(point),
                              'tracking' if point is not None else 'lost', preview)
        except Exception as exc:
            # Qt/mouse remain usable if the camera or model cannot start.
            print(f'Camera: {exc}', flush=True)
            self.emit(None, 'unavailable')
        finally:
            if cap is not None:
                cap.release()
            if acquired:
                _CAMERA_LOCK.release()

    def frame(self, cap, cv2, model, head):
        ok, frame = cap.read()
        if not ok:
            return False, None, None
        if self.recenter.is_set():
            self.recenter.clear()
            head.center = None
        point = process_frame(frame, cv2, model, self.mode, head)
        preview = None
        if self.mode == 'gaze':
            small = cv2.resize(cv2.flip(frame, 1), (128, 80), interpolation=cv2.INTER_AREA)
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            preview = (rgb.tobytes(), 128, 80)
        return True, point, preview


def process_frame(frame, cv2, model, mode, head):
    # The mirrored BGR-to-RGB pipeline from HandControl, with no OS mouse actions.
    frame = cv2.flip(frame, 1)
    h, w = frame.shape[:2]
    result = model.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    if mode == 'hand':
        tracks = result.multi_hand_landmarks or []
        return hand_point(tracks[0].landmark, w, h) if len(tracks) == 1 else None
    tracks = result.multi_face_landmarks or []
    if len(tracks) != 1:
        return None
    return estimate(tracks[0], w, h) if mode == 'gaze' else head(tracks[0])
