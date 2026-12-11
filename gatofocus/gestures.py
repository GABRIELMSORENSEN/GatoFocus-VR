"""Optional local hand perception. No webcam, scene hooks or identity inference."""
import json
import os
from pathlib import Path
import time
import numpy as np
import cv2

GESTURES = {"heart": "Coração com duas mãos", "peace": "Sinal de paz",
            "open_palm": "Palma aberta", "near_face": "Mão perto do rosto",
            "fist": "Punho fechado", "point_up": "Indicador para cima", "thumb_down": "Polegar para baixo",
            "thumb_up": "Polegar para cima", "love": "Eu te amo"}
MODEL_GESTURES = {"Closed_Fist":"fist", "Open_Palm":"open_palm", "Pointing_Up":"point_up",
                  "Thumb_Down":"thumb_down", "Thumb_Up":"thumb_up", "Victory":"peace", "ILoveYou":"love"}


def classify_hands(hands):
    """Conservative geometry on real 21-point landmarks, not a trained heart class.

    Heart means two separated palms whose index tips AND thumb tips meet.
    All distances use image pixels, preserving aspect ratio.
    """
    if len(hands) >= 2:
        a,b = hands[:2]
        scale = (np.linalg.norm(a[0]-a[9])+np.linalg.norm(b[0]-b[9])) / 2
        if scale > 8 and np.linalg.norm(a[8]-b[8]) < scale*.55 and np.linalg.norm(a[4]-b[4]) < scale*.55:
            if np.linalg.norm(a[0]-b[0]) > scale*.9 and np.linalg.norm((a[8]+b[8]-a[4]-b[4])/2) > scale*.35:
                return "heart"
    for p in hands:
        scale = np.linalg.norm(p[0]-p[9])
        if scale < 8:
            continue
        extended = [np.linalg.norm(p[tip]-p[0]) > 1.18*np.linalg.norm(p[pip]-p[0])
                    for tip,pip in ((8,6),(12,10),(16,14),(20,18))]
        if extended[:2] == [True, True] and not any(extended[2:]) and np.linalg.norm(p[8]-p[12]) > scale*.25:
            return "peace"
        if all(extended):
            return "open_palm"
    return None


class GestureDebouncer:
    def __init__(self, dwell=.35, release=.65):
        self.dwell, self.release = dwell, release
        self.candidate = self.active = None
        self.since = self.last_seen = 0.

    def update(self, gesture, now):
        if gesture:
            if gesture != self.candidate:
                self.candidate, self.since = gesture, now
            if now-self.since >= self.dwell:
                self.active, self.last_seen = gesture, now
        else:
            self.candidate = None
        if now-self.last_seen > self.release:
            self.active = None
        return self.active


class HandPerception:
    def __init__(self, root):
        import mediapipe as mp
        self.mp = mp
        options = mp.tasks.vision.GestureRecognizerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(Path(root)/"models/gesture_recognizer.task")),
            running_mode=mp.tasks.vision.RunningMode.IMAGE, num_hands=2,
            min_hand_detection_confidence=.65, min_hand_presence_confidence=.65,
            min_tracking_confidence=.6)
        self.model = mp.tasks.vision.GestureRecognizer.create_from_options(options)
        self.timestamp = 0
        self.last_hands = []

    def detect(self, frame, target):
        self.last_hands = []
        h,w = frame.shape[:2]
        # Restrict to the selected person's upper body, expanded for outstretched
        # hands. Without a target, permit only large hands in the central view.
        x1,y1,x2,y2 = 0,0,w,h
        if target is not None:
            a,b,c,d = np.asarray(target)*[w,h,w,h]
            pad = (c-a)*.65
            x1,x2 = max(0,int(a-pad)),min(w,int(c+pad))
            y1,y2 = max(0,int(b)),min(h,int(b+(d-b)*.75))
        crop = frame[y1:y2,x1:x2]
        if not crop.size:
            return None, None
        ratio = min(1., 384/max(crop.shape[:2]))
        rgb = cv2.cvtColor(cv2.resize(crop, None, fx=ratio, fy=ratio), cv2.COLOR_BGR2RGB)
        self.timestamp = max(self.timestamp+1, int(time.monotonic()*1000))
        result = self.model.recognize(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                            data=np.ascontiguousarray(rgb)))
        hands, predictions = [], []
        for index, landmarks in enumerate(result.hand_landmarks):
            p = np.array([[v.x*(x2-x1)+x1,v.y*(y2-y1)+y1] for v in landmarks])
            if not np.isfinite(p).all() or not ((p >= 0) & (p <= [w,h])).all():
                continue
            if target is None:
                if not (np.linalg.norm(p[0]-p[9]) > min(w,h)*.08 and .18*w < p[9,0] < .82*w and .1*h < p[9,1] < .9*h):
                    continue
            elif not (a <= p[0,0] <= c and b <= p[0,1] <= d):
                # Do not borrow a nearby person's gesture from the expanded crop.
                continue
            hands.append(p)
            categories = result.gestures[index] if index < len(result.gestures) else []
            if categories and categories[0].score >= .65:
                predictions.append((categories[0].score, MODEL_GESTURES.get(categories[0].category_name)))
        self.last_hands = [(p/[w,h]).tolist() for p in hands]
        gesture = classify_hands(hands)
        learned = max(predictions, default=(0, None), key=lambda item: item[0])[1]
        if gesture != "heart": gesture = learned  # Heart remains an explicitly geometric custom cue.
        if gesture is None and any(np.linalg.norm(p[0]-p[9]) > min(w,h)*.10
                                   and np.linalg.norm((p[9]-[w*.5,h*.5])/[w,h]) < .32 for p in hands):
            gesture = "near_face"  # Image-space proximity only, never physical contact.
        point = None
        if hands and gesture:
            point = np.mean([p[9] for p in hands], axis=0)/[w,h]
        return gesture, point

    def close(self):
        self.model.close()


def avatar_catalog(base=None):
    base = Path(base) if base else Path(os.environ["USERPROFILE"])/"AppData/LocalLow/VRChat/VRChat/OSC"
    catalog = []
    for path in base.glob("usr_*/Avatars/avtr_*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            parameters = {p["name"]: p["input"] for p in data.get("parameters", [])
                          if p.get("input",{}).get("type") in ("Bool","Int","Float")
                          and p["input"].get("address", "").startswith("/avatar/parameters/")}
            catalog.append({"id": data["id"], "name": data.get("name",path.stem), "parameters": parameters})
        except (OSError,ValueError,KeyError):
            continue
    return sorted(catalog, key=lambda a: (a["name"].casefold(), a["id"]))


def validate_mapping(mapping):
    if mapping.get("type") not in ("Bool","Int","Float") or not mapping.get("address", "").startswith("/avatar/parameters/"):
        raise ValueError("Escolha um parâmetro OSC do avatar.")
    result = dict(mapping)
    for key in ("on","off"):
        number = float(mapping[key])
        if not np.isfinite(number):
            raise ValueError("Use valores numéricos finitos.")
        if mapping["type"] == "Bool":
            if number not in (0,1):
                raise ValueError("Bool aceita apenas 0 ou 1.")
            result[key] = bool(number)
        elif mapping["type"] == "Int":
            if not number.is_integer() or not 0 <= number <= 255:
                raise ValueError("Int aceita inteiros de 0 a 255.")
            result[key] = int(number)
        else:
            if not -1 <= number <= 1:
                raise ValueError("Float aceita valores entre -1 e 1.")
            result[key] = number
    return result


class ReactionOutput:
    """Writes only explicitly mapped expressions, then releases its own output.

    Selected-avatar mappings are armed manually for the current session; they
    are disarmed on VRChat restart or explicit pause. No guessed parameter values.
    """
    def __init__(self, output):
        self.output, self.active = output, None

    def apply(self, mapping):
        if mapping == self.active:
            return
        self.clear()
        if mapping:
            mapping = validate_mapping(mapping)
            self.output.parameter(mapping["address"], mapping["type"], mapping["on"])
            self.active = mapping

    def clear(self):
        if self.active:
            self.output.parameter(self.active["address"], self.active["type"], self.active["off"])
            self.active = None
