"""Packaged inference smoke check without capture, network or game commands."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from .vision import Detector
from .gestures import HandPerception
from .skeleton import SkeletonPerception
from .face import FacePerception


def package_check(root,data):
    root = Path(root)
    manifest = json.loads((root/'assets/dependencies.json').read_text())
    from . import __version__
    report = dict(version=__version__,real_vrchat=False,headset_validated=False,checks={})
    try:
        for name in ('models/yolox_nano.onnx','models/gesture_recognizer.task','models/face_landmarker.task','models/pose_landmarker_lite.task'):
            assert hashlib.sha256((root/name).read_bytes()).hexdigest() == manifest['sha256'][name], name
        report['checks']['model_hashes'] = True
        frame = np.zeros((416,416,3),np.uint8)
        report['checks']['detector'] = Detector(root/'models/yolox_nano.onnx').detect(frame) == []
        hand = HandPerception(root)
        try:
            report['checks']['hand_model'] = hand.detect(frame,None) == (None,None)
        finally:
            hand.close()
        face = FacePerception(root)
        try:
            report['checks']['face_model'] = face.detect(frame,[0,0,1,1]) is None
        finally:
            face.close()
        pose = SkeletonPerception(root)
        try:
            report['checks']['body_model'] = pose.detect(frame,[0,0,1,1]) is None
        finally:
            pose.close()
        report['success'] = all(report['checks'].values())
    except Exception as exc:
        report.update(success=False,error=repr(exc))
    report['timestamp'] = time.time()
    (data/'package-check.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report['success']
