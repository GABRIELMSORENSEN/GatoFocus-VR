"""Controlled WGC window + real models; not a VRChat/headset validation.

Requires .work/detector-sample.jpg. Process identity alone is mocked to let
Windows Graphics Capture select this owned test window. OSC is disabled.
"""
import os
from pathlib import Path
import sys
import time
import json
import tkinter as tk
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image, ImageTk
import psutil
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gatofocus.engine import Engine
from gatofocus.skeleton import draw_skeleton
from PIL import ImageDraw

window = tk.Tk()
window.title('VRChat')
window.geometry('480x640')
photo = ImageTk.PhotoImage(Image.open(ROOT/'.work/detector-sample.jpg').resize((480,640)))
label = tk.Label(window,image=photo)
label.pack(fill='both',expand=True)
counter = tk.Label(window,text='Controlled capture test')
counter.place(x=5,y=5)
process = psutil.Process()
engine = None
report = dict(controlled_test=True,real_vrchat=False,headset_validated=False)


def tick(seconds):
    end = time.monotonic()+seconds
    while time.monotonic() < end:
        counter.configure(text=f'Controlled capture {time.monotonic():.2f}')
        window.update()
        time.sleep(.01)


try:
    with patch('gatofocus.engine.psutil.process_iter',return_value=[SimpleNamespace(info=dict(pid=os.getpid(),name='VRChat.exe'))]), \
         patch('gatofocus.engine.psutil.net_connections',return_value=[]):
        engine = Engine(ROOT)
        with engine.lock:
            engine.config.update(source='desktop',fps=10,confidence=.27,focus_radius=40,gestures=True,reactions=False,eye_separate=True)
        engine.set_enabled(True)
        tick(3.)
        state=engine.snapshot()[0]
        track_ids=[entry['id'] for entry in state.get('people_tracks',[])]
        report['detected_track_ids']=track_ids
        if len(track_ids)>=2:
            with engine.lock:
                engine.config.update(center_target=track_ids[0]+'/head',
                                     left_eye_target=track_ids[0]+'/left_hand',
                                     right_eye_target=track_ids[1]+'/right_hand')
            tick(2.5)
        start_frames = engine.snapshot()[0]['frames']
        process.cpu_percent()
        start = time.monotonic()
        tick(4.)
        elapsed = time.monotonic()-start
        state = engine.snapshot()[0]
        report.update(frames=state['frames'],measured_frame_hz=round((state['frames']-start_frames)/elapsed,2),
                      detector_ms=state['inference_ms'],flow_ms=state['flow_ms'],gesture_ms=state['gesture_ms'],
                      cpu_one_core_percent=process.cpu_percent(),ram_mb=round(process.memory_info().rss/1024**2),
                      target_found=state['target'] is not None,people=state['people'],
                      skeleton_visible_points=sum(p is not None for p in state['skeleton']['points']) if state['skeleton'] else 0,
                      hand_landmark_count=sum(len(p) for p in state['hands']),pose_ms=state['pose_ms'],
                      independent_eye_targets=isinstance(engine.desired,dict),
                      separate_eye_angles_finite=bool(isinstance(engine.desired,dict) and all(v is None or np.isfinite(v).all() for v in (engine.desired['left'],engine.desired['right']))),
                      worker_threads_alive=all(t.is_alive() for t in engine.threads),osc_packets=state['packets'])
        assert report['frames'] > 30 and report['target_found'] and report['worker_threads_alive']
        if len(track_ids)>=2:
            assert report['independent_eye_targets'] and report['separate_eye_angles_finite']
        assert report['osc_packets'] == 0
        frame = engine.snapshot()[1]
        if frame is not None:
            image = Image.fromarray(frame[:,:,::-1])
            draw_skeleton(ImageDraw.Draw(image),image.size,state['skeleton'],state['hands'],'#9BC4FF','#F5CB80')
            image.save(ROOT/'.work/skeleton-02.png')
        window.iconify(); tick(.6)
        report['minimize_paused'] = not engine.snapshot()[0]['capture']
        assert report['minimize_paused']
        window.deiconify(); tick(1.)
        report['restore_resumed'] = engine.snapshot()[0]['capture']
        assert report['restore_resumed']
        engine.set_enabled(False); tick(.3)
        report['pause_cleared_target'] = engine.snapshot()[0]['target'] is None
        assert report['pause_cleared_target']
        engine.close()
finally:
    if engine:
        engine.close()
    window.destroy()
(ROOT/'.work/pipeline-02.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
