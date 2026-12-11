"""MimoTrack's local Face Landmarker model, applied only to the selected game image."""
from pathlib import Path
import time
import cv2
import numpy as np

FACE_PARTS = {'face_eyes': 'Centro dos olhos', 'face_image_left_eye': 'Olho à esquerda da imagem',
              'face_image_right_eye': 'Olho à direita da imagem', 'face_nose': 'Nariz', 'face_mouth': 'Boca'}


def face_features(points, shapes):
    """Reject incomplete geometry; never invent an eye from a person rectangle."""
    p = np.asarray(points, dtype=float)
    if p.shape != (478, 2) or not np.isfinite(p).all():
        return None
    eyes = sorted([p[468], p[473]], key=lambda v: v[0])
    separation = np.linalg.norm(eyes[1] - eyes[0])
    if separation < .006 or separation > .6:
        return None
    regions = {'face_eyes': np.mean(eyes, axis=0).tolist(),
               'face_image_left_eye': eyes[0].tolist(), 'face_image_right_eye': eyes[1].tolist(),
               'face_nose': p[1].tolist(), 'face_mouth': ((p[13] + p[14]) / 2).tolist()}
    if any(not (0 <= x <= 1 and 0 <= y <= 1) for x, y in regions.values()):
        return None
    values = {str(k): float(np.clip(v, 0, 1)) for k, v in shapes.items() if np.isfinite(v)}
    return {'points': p.tolist(), 'regions': regions, 'blendshapes': values, 'method': 'face_landmarker'}


def fresh_face(faces, identifier, box, now, max_age=.65):
    result = faces.get(identifier)
    if not result or now - result.get('time', 0) > max_age:
        return None
    # Old observations must not survive a crossing/reacquisition of a different person.
    old = np.asarray(result['box'], dtype=float)
    box = np.asarray(box, dtype=float)
    if np.linalg.norm((old[:2] + old[2:] - box[:2] - box[2:]) / 2) > .12:
        return None
    delta = np.maximum(old[2:]-old[:2], .001)
    def project(point):
        return (box[:2]+(np.asarray(point)-old[:2])/delta*(box[2:]-box[:2])).tolist()
    return {**result, 'regions': {k: project(p) for k,p in result['regions'].items()},
            'points': [project(p) for p in result['points']], 'box': box.tolist()}


class FacePerception:
    def __init__(self, root):
        import mediapipe as mp
        self.mp = mp
        self.model = mp.tasks.vision.FaceLandmarker.create_from_options(
            mp.tasks.vision.FaceLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(Path(root)/'models/face_landmarker.task')),
                # Independent crops/people must not share temporal tracking state.
                running_mode=mp.tasks.vision.RunningMode.IMAGE, num_faces=1,
                min_face_detection_confidence=.6, min_face_presence_confidence=.6,
                output_face_blendshapes=True))

    def detect(self, frame, target):
        h, w = frame.shape[:2]
        a, b, c, d = np.asarray(target) * [w, h, w, h]
        pad = (c-a)*.08
        x1, y1 = max(0, int(a-pad)), max(0, int(b))
        x2, y2 = min(w, int(c+pad)), min(h, int(b+(d-b)*.55))
        crop = frame[y1:y2, x1:x2]
        if not crop.size or min(crop.shape[:2]) < 32:
            return None
        ratio = min(1., 384/max(crop.shape[:2]))
        rgb = cv2.cvtColor(cv2.resize(crop, None, fx=ratio, fy=ratio), cv2.COLOR_BGR2RGB)
        result = self.model.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        if not result.face_landmarks:
            return None
        points = [[(p.x*(x2-x1)+x1)/w, (p.y*(y2-y1)+y1)/h] for p in result.face_landmarks[0]]
        shapes = {p.category_name: p.score for p in result.face_blendshapes[0]} if result.face_blendshapes else {}
        measured = face_features(points, shapes)
        if measured:
            x, y = measured['regions']['face_eyes']
            if not (target[0] <= x <= target[2] and target[1] <= y <= target[1]+.5*(target[3]-target[1])):
                return None
            measured.update(box=list(target), time=time.monotonic())
        return measured

    def close(self):
        self.model.close()


def draw_face(draw, size, face, color):
    w, h = size
    for key, point in face.get('regions', {}).items():
        if key == 'face_eyes':
            continue
        x, y = point[0]*w, point[1]*h
        draw.ellipse((x-3, y-3, x+3, y+3), outline=color, width=2)
    for a, b in ((33,133),(362,263),(61,291)):
        points = face['points']
        draw.line((points[a][0]*w,points[a][1]*h,points[b][0]*w,points[b][1]*h), fill=color, width=1)
