"""
Simple feature extraction utilities for webcam/frame-based cheating detection.
Uses MediaPipe FaceMesh when available, otherwise falls back to simple haarcascades.
Exports: `extract_features_from_frame(frame)` -> dict of numeric features
"""
from typing import Dict
import numpy as np
try:
    import mediapipe as mp
    HAS_MEDIAPIPE = True
    mp_face = mp.solutions.face_mesh
except Exception:
    HAS_MEDIAPIPE = False

import cv2


def _norm(x, denom):
    return float(x) / float(denom) if denom else 0.0


def extract_features_from_frame(frame: np.ndarray) -> Dict[str, float]:
    """Return a small vector of features from an RGB/BGR frame.

    Features (approx):
      - face_present: 0/1
      - face_center_x: normalized [0..1]
      - face_width_ratio: normalized width of face box
      - eyes_detected: 0/1
      - avg_eye_openess: approximate openness metric (0..1)
    """
    features = {
        # Core features
        "face_present": 0.0,
        "face_center_x": 0.5,
        "face_width_ratio": 0.0,
        "eyes_detected": 0.0,
        "avg_eye_openess": 0.0,
        # Expanded numeric schema (defaults)
        "no_of_face": 0.0,
        "face_x": np.nan,
        "face_y": np.nan,
        "face_w": np.nan,
        "face_h": np.nan,
        "left_eye_x": np.nan,
        "left_eye_y": np.nan,
        "right_eye_x": np.nan,
        "right_eye_y": np.nan,
        "nose_tip_x": np.nan,
        "nose_tip_y": np.nan,
        "mouth_x": np.nan,
        "mouth_y": np.nan,
        "face_conf": np.nan,
        "hand_count": 0.0,
        "left_hand_x": np.nan,
        "left_hand_y": np.nan,
        "right_hand_x": np.nan,
        "right_hand_y": np.nan,
        "hand_obj_interaction": np.nan,
        "head_pitch": np.nan,
        "head_yaw": np.nan,
        "head_roll": np.nan,
        "phone_present": 0.0,
        "phone_loc_x": np.nan,
        "phone_loc_y": np.nan,
        "phone_conf": np.nan,
        "gaze_on_script": np.nan,
        "gazePoint_x": np.nan,
        "gazePoint_y": np.nan,
        "pupil_left_x": np.nan,
        "pupil_left_y": np.nan,
        "pupil_right_x": np.nan,
        "pupil_right_y": np.nan,
        # categorical defaults
        "head_pose": 'None',
        "gaze_direction": 'center',
    }

    img = frame.copy()
    if img is None:
        return features

    h, w = img.shape[:2]

    if HAS_MEDIAPIPE:
        with mp_face.FaceMesh(static_image_mode=True, max_num_faces=1) as fm:
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            results = fm.process(img_rgb)
            if not results.multi_face_landmarks:
                return features
            lm = results.multi_face_landmarks[0]
            # compute bounding box from landmarks
            xs = [p.x for p in lm.landmark]
            ys = [p.y for p in lm.landmark]
            min_x, max_x = min(xs), max(xs)
            min_y, max_y = min(ys), max(ys)
            face_w = (max_x - min_x) * w
            face_h = (max_y - min_y) * h
            center_x = (min_x + max_x) / 2.0

            features["face_present"] = 1.0
            features["face_center_x"] = _norm(center_x * w, w)
            features["face_width_ratio"] = _norm(face_w, w)
            features["no_of_face"] = 1.0
            features["face_x"] = min_x * w
            features["face_y"] = min_y * h
            features["face_w"] = face_w
            features["face_h"] = face_h

            # Eye openness: use a few eye-related landmark pairs (approx indices)
            # Mediapipe face mesh indexes vary; use a small heuristic subset
            try:
                # Left eye vertical distance (upper - lower)
                l_upper = lm.landmark[386]
                l_lower = lm.landmark[374]
                r_upper = lm.landmark[159]
                r_lower = lm.landmark[145]
                l_open = abs(l_upper.y - l_lower.y) * h
                r_open = abs(r_upper.y - r_lower.y) * h
                avg_open = (l_open + r_open) / 2.0
                # normalize by face_h
                features["avg_eye_openess"] = _norm(avg_open, face_h) if face_h > 0 else 0.0
                features["eyes_detected"] = 1.0
                # approximate eye positions
                try:
                    features["left_eye_x"] = l_upper.x * w
                    features["left_eye_y"] = l_upper.y * h
                    features["right_eye_x"] = r_upper.x * w
                    features["right_eye_y"] = r_upper.y * h
                except Exception:
                    pass
                # approximate nose/mouth if available
                try:
                    features["nose_tip_x"] = lm.landmark[1].x * w
                    features["nose_tip_y"] = lm.landmark[1].y * h
                except Exception:
                    pass
                try:
                    features["mouth_x"] = lm.landmark[13].x * w
                    features["mouth_y"] = lm.landmark[13].y * h
                except Exception:
                    pass
            except Exception:
                features["avg_eye_openess"] = 0.0
                features["eyes_detected"] = 0.0

            return features

    # Fallback: Haar cascades
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
    if len(faces) == 0:
        # no face found -> return defaults (face_present = 0)
        return features
    x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
    features["face_present"] = 1.0
    features["face_center_x"] = _norm(x + fw / 2.0, w)
    features["face_width_ratio"] = _norm(fw, w)
    features["no_of_face"] = float(len(faces))
    features["face_x"] = float(x)
    features["face_y"] = float(y)
    features["face_w"] = float(fw)
    features["face_h"] = float(fh)
    eyes = eye_cascade.detectMultiScale(gray[y : y + fh // 2, x : x + fw], scaleFactor=1.1, minNeighbors=5)
    features["eyes_detected"] = 1.0 if len(eyes) > 0 else 0.0
    # approximate openness by average eye box height
    if len(eyes) > 0:
        avg_h = sum([e[3] for e in eyes]) / len(eyes)
        features["avg_eye_openess"] = _norm(avg_h, fh)
        try:
            le = eyes[0]
            features["left_eye_x"] = float(x + le[0])
            features["left_eye_y"] = float(y + le[1])
        except Exception:
            pass

    return features


if __name__ == "__main__":
    # quick test harness (requires OpenCV webcam)
    cap = cv2.VideoCapture(0)
    import time
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        f = extract_features_from_frame(frame)
        print(f)
        cv2.imshow('frame', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
