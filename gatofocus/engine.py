import json
import logging
import os
from pathlib import Path
import threading
import time
import numpy as np
import cv2
import psutil
from .capture import SteamCapture, DesktopCapture, NoFrame
from .vision import Detector, FocusTracker, MotionFollower, MultiPersonTracker, gaze_angles, Person
from .osc import EyeOutput, AvatarMonitor
from .gestures import HandPerception, GestureDebouncer, ReactionOutput, avatar_catalog
from .face import FacePerception, fresh_face
from .expressions import ExpressionDecision, EstimatedFaceOutput, EXPRESSIONS, face_routes, tracking_flags, gaze_channels
from .eye_motion import EyeMotion, expressive_offset
from .skeleton import SkeletonPerception, body_target, hand_target, approximate_skeleton

DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GatoFocusVR"
DEFAULTS = {"fps": 10, "confidence": .27, "focus_radius": 28., "smooth": .07, "hold": False,
            "source": "desktop", "settings_version": 2, "gestures": True,
            "follow_hands": True, "skeleton": True, "show_skeleton": True,
            "face": True, "expressive_eyes": True, "reaction_mode": "automatic",
            "manual_expression": "neutral", "expression_intensity": .75,
            "eye_separate": False, "center_target": "primary/head",
            "left_eye_target": "center", "right_eye_target": "center",
            "reactions": True, "reaction_avatar": "", "reaction_maps": {}}


class Engine:
    def __init__(self, root):
        self.root = root
        DATA.mkdir(parents=True, exist_ok=True)
        self.config = DEFAULTS.copy()
        try:
            saved = json.loads((DATA / "settings.json").read_text())
            for key in DEFAULTS:
                if key in saved:
                    self.config[key] = saved[key]
            if saved.get("settings_version", 1) < 3:
                self.config["smooth"] = .07
                self.config["fps"] = max(10, self.config["fps"])
            self.config["settings_version"] = 3
            self.config["fps"] = max(3, min(15, int(self.config["fps"])))
            self.config["confidence"] = max(.12, min(.7, float(self.config["confidence"])))
            self.config["focus_radius"] = max(12, min(40, float(self.config["focus_radius"])))
            self.config["smooth"] = max(.04, min(.6, float(self.config["smooth"])))
            if self.config["source"] not in ("desktop", "steamvr"):
                self.config["source"] = "desktop"
        except (OSError, ValueError, TypeError):
            self.config = DEFAULTS.copy()
        self.lock = threading.Lock()
        self.quit = threading.Event()
        self.enabled = False
        self.reset_requested = False
        self.frame = None
        self.desired = None
        self.desired_time = 0.
        self.osc_ready = False
        self.gesture = None
        self.gesture_point = None
        self.gesture_time = 0.
        self.vrchat_pid = 0
        self.status = {"state": "Pronto para iniciar", "detail": "Conecte o headset ao SteamVR.",
                       "people": 0, "target": None, "inference_ms": 0., "fps": 0., "packets": 0,
                       "pitch": 0., "yaw": 0., "cpu": 0., "ram_mb": 0., "osc": False,
                       "capture": False, "native_error": "", "generation": 0, "frames": 0,
                       "gesture": None, "gesture_ms": 0., "gesture_detail": "Preparando gestos locais",
                       "avatar_id": None, "reaction_detail": "Reações desativadas", "detection_hz": 0., "flow_ms": 0.}
        self.status.update(skeleton=None,hands=[],hands_by_person={},pose_ms=0.,pose_time=0.,
                           skeleton_detail="Esqueleto aguardando um alvo")
        self.status.update(skeletons={},people_tracks=[],eye_separate=False,faces={},face_ms=0.,
                           expression='neutral',expression_reason='Aguardando imagem do jogo',
                           face_detail='Rosto e olhos aguardando um alvo')
        self.manual_started = time.monotonic()
        self.manual_sequence = 0
        self.config['manual_expression'] = 'neutral'
        if self.config.get('reaction_mode') not in ('automatic','manual'): self.config['reaction_mode']='automatic'
        self.config['expression_intensity'] = max(0.,min(1.,float(self.config['expression_intensity'])))
        self.threads = [threading.Thread(target=self._vision, daemon=True, name="vision"),
                        threading.Thread(target=self._output, daemon=True, name="osc"),
                        threading.Thread(target=self._gestures, daemon=True, name="gestures")]
        for thread in self.threads:
            thread.start()

    def update(self, **values):
        with self.lock:
            self.config.update(values)
            saved = dict(self.config)
        temp = DATA / "settings.tmp"
        temp.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        temp.replace(DATA / "settings.json")

    def set_enabled(self, value):
        with self.lock:
            self.enabled = value
            self.desired = None
            self.reset_requested = True
            self.frame = None
            self.gesture = self.gesture_point = None
            self.gesture_time = 0.
            self.status.update(skeleton=None,hands=[],hands_by_person={},skeletons={},faces={},pose_time=0.)
            self.status.update(state="Iniciando…" if value else "Pausado", target=None, people=0,
                               capture=False, fps=0., boxes=[], detail="Preparando a captura." if value else "Captura e envio interrompidos. Clique em Iniciar para retomar.")

    def manual_expression(self, name):
        if name not in EXPRESSIONS: return
        with self.lock:
            self.manual_started = time.monotonic()
            self.manual_sequence += 1
        self.update(reaction_mode='manual', manual_expression=name, reactions=True)
        if not self.enabled: self.set_enabled(True)

    def snapshot(self):
        with self.lock:
            return dict(self.status), self.frame, dict(self.config), self.enabled

    def _vision(self):
        capture = None
        try:
            cv2.setNumThreads(1)
            detector = Detector(Path(self.root) / "models/yolox_nano.onnx")
            capture_mode = None
            tracker = FocusTracker()
            people_tracker = MultiPersonTracker()
            motions = {}
            next_detection, detector_cost = 0., .01
            people = []
            people_by_id = {}
            last_capture_stamp = 0.
            while not self.quit.is_set():
                with self.lock:
                    config, enabled = dict(self.config), self.enabled
                    if self.reset_requested:
                        tracker.reset()
                        people_tracker.reset()
                        for follower in motions.values(): follower.reset()
                        motions.clear(); people_by_id.clear()
                        next_detection = 0.
                        self.reset_requested = False
                if not enabled:
                    if capture and capture.opened:
                        capture.close()
                    self.quit.wait(.2)
                    continue
                started = time.monotonic()
                try:
                    if not self.vrchat_pid:
                        if capture and capture.opened:
                            capture.close()
                        tracker.reset()
                        with self.lock:
                            self.desired = None
                            self.frame = None
                            self.status.update(state="Aguardando VRChat", detail="Abra o jogo em Desktop (Non-VR)." if config["source"] == "desktop" else "Conecte o Quest e abra o jogo pelo SteamVR.",
                                               target=None, people=0, capture=False, fps=0.)
                        self.quit.wait(1.)
                        continue
                    if config["source"] == "steamvr" and not any(
                        (p.info["name"] or "").lower() == "vrcompositor.exe"
                        for p in psutil.process_iter(["name"])
                    ):
                        raise NoFrame("O SteamVR ainda não está recebendo imagem do headset.")
                    mode = (config["source"], 30)
                    if mode != capture_mode:
                        if capture:
                            capture.close()
                        capture = SteamCapture(self.root) if mode[0] == "steamvr" else DesktopCapture(mode[1])
                        capture_mode = mode
                        tracker.reset()
                        people_tracker.reset()
                        for follower in motions.values(): follower.reset()
                        motions.clear(); people_by_id.clear()
                        next_detection = 0.
                    frame, projection, rotation, scene_pid = capture.grab()
                    if config["source"] == "desktop":
                        if capture.last_frame_time == last_capture_stamp:
                            self.quit.wait(.005)
                            continue
                        last_capture_stamp = capture.last_frame_time
                    if np.percentile(frame[::8, ::8], 95) < 5:
                        raise NoFrame("O VRChat está enviando uma imagem preta. Aguarde o carregamento ou restaure a janela.")
                    if not self.vrchat_pid or scene_pid != self.vrchat_pid:
                        with self.lock:
                            self.desired = None
                            self.frame = frame
                            self.status.update(state="Aguardando VRChat em VR", detail="Abra o VRChat no modo SteamVR.",
                                               capture=True, target=None, people=0, scene_pid=scene_pid)
                        tracker.reset()
                        self.quit.wait(.5)
                        continue
                    now = time.monotonic()
                    run_detector = now >= next_detection
                    if run_detector:
                        before = time.perf_counter()
                        people = detector.detect(frame, config["confidence"])
                        elapsed = (time.perf_counter() - before) * 1000
                        people_by_id = people_tracker.update(people,now)
                        active_ids=set(people_by_id)
                        motions={key:value for key,value in motions.items() if key in active_ids}
                        for key,person in people_by_id.items():
                            if key not in motions:motions[key]=MotionFollower()
                            motions[key].seed(frame,person)
                        detector_cost = .8*detector_cost + .2*elapsed/1000
                        # Inference occupies at most ~18% of one core's wall time.
                        interval = max(1/config["fps"], detector_cost/.18)
                        next_detection = time.monotonic()+interval
                    before = time.perf_counter()
                    if not run_detector:
                        for key,person in list(people_by_id.items()):
                            follower=motions.get(key)
                            box=follower.follow(frame) if follower else None
                            if box is not None:
                                people_by_id[key]=Person(box,person.confidence,person.appearance)
                    flow_ms=(time.perf_counter()-before)*1000
                    tracker.radius, tracker.held = config["focus_radius"], config["hold"]
                    if run_detector:
                        target = tracker.update(people, now, projection, rotation)
                    else:
                        target = tracker.target
                        if target is not None:
                            key=min(people_by_id,key=lambda k:np.linalg.norm(people_by_id[k].box-target.box),default=None)
                            if key and np.linalg.norm(people_by_id[key].box-target.box)<.18:
                                target=people_by_id[key]; tracker.target=target
                    primary_key=None
                    if target is not None and people_by_id:
                        primary_key=min(people_by_id,key=lambda k:np.linalg.norm(people_by_id[k].box-target.box))
                    normalized_people=[{'id':key,'box':person.box.tolist()} for key,person in people_by_id.items()]
                    with self.lock:
                        if not self.enabled:
                            continue
                        self.status.update(people_tracks=normalized_people,primary_id=primary_key,
                                           boxes=[p.box.tolist() for p in people],eye_separate=config['eye_separate'])
                        skeletons=self.status.get('skeletons',{})
                        def selected_point(selection):
                            if selection=='primary/head':
                                if primary_key is None:return None
                                person_key,part=primary_key,'head'
                            else:
                                person_key,part=selection.split('/',1)
                                if person_key=='primary':
                                    if primary_key is None:return None
                                    person_key=primary_key
                            box=next((entry['box'] for entry in normalized_people if entry['id']==person_key),None)
                            face=fresh_face(self.status.get('faces',{}),person_key,box,now) if box is not None else None
                            if part.startswith('face_'):
                                point=face.get('regions',{}).get(part) if face else None
                                return np.asarray(point,dtype=float) if point is not None else None
                            if part=='head' and face:
                                return np.asarray(face['regions']['face_eyes'])
                            sk=skeletons.get(person_key)
                            if part.startswith('image_'):
                                if now-self.status.get('pose_time',0.)>.65:return None
                                detected_hands=self.status.get('hands_by_person',{}).get(person_key,[])
                                return hand_target(detected_hands,part)
                            if not sk or now-sk.get('time',0.)>.9:
                                box=next((entry['box'] for entry in normalized_people if entry['id']==person_key),None)
                                sk=approximate_skeleton(box) if box else None
                            if not sk:return None
                            if sk.get('method')=='box' and part!='head':return None
                            return body_target(sk,part)
                        center_spec=config['center_target']
                        center_point=selected_point(center_spec)
                        if center_point is None and target is not None:
                            center_point=target.head
                        center_angles=gaze_angles(center_point,projection,rotation) if center_point is not None else None
                        left_angles,right_angles=None,None
                        if config['eye_separate']:
                            left_spec=config['left_eye_target'];right_spec=config['right_eye_target']
                            left_point=center_point if left_spec=='center' else selected_point(left_spec)
                            right_point=center_point if right_spec=='center' else selected_point(right_spec)
                            left_angles=gaze_angles(left_point if left_point is not None else center_point,projection,rotation) if (left_point is not None or center_point is not None) else None
                            right_angles=gaze_angles(right_point if right_point is not None else center_point,projection,rotation) if (right_point is not None or center_point is not None) else None
                        if config['follow_hands'] and config['gestures'] and center_spec=='primary/head' and self.gesture_point is not None and now-self.gesture_time<.6:
                            center_angles=gaze_angles(self.gesture_point,projection,rotation)
                            if config['eye_separate']:
                                if config['left_eye_target']=='center':left_angles=center_angles
                                if config['right_eye_target']=='center':right_angles=center_angles
                        self.desired={'center':center_angles,'left':left_angles,'right':right_angles} if config['eye_separate'] else center_angles
                        self.status['eye_points']={'center':center_point.tolist() if center_point is not None else None,
                                                   'left':left_point.tolist() if config['eye_separate'] and left_point is not None else None,
                                                   'right':right_point.tolist() if config['eye_separate'] and right_point is not None else None}
                        self.desired_time=now
                        self.frame = frame
                        self.status["frames"] += 1
                        self.status.update(
                            state="Acompanhando uma pessoa" if target else "Procurando no centro",
                            detail="Mantenha outra pessoa no centro para trocar o foco." if target else "Olhe na direção de um avatar por um instante.",
                            capture=True, native_error="", people=len(people),
                            target=target.box.tolist() if target else None,
                            inference_ms=round(elapsed, 1), flow_ms=round(flow_ms, 2),
                            detection_hz=round(1/max(1/config["fps"], detector_cost/.18), 1), generation=tracker.generation,
                            projection=projection.tolist(), scene_pid=scene_pid,
                            fps=round(1 / max(1 / 30, time.monotonic() - started), 1))
                except NoFrame as exc:
                    tracker.reset()
                    people_tracker.reset();people_by_id.clear()
                    for follower in motions.values():follower.reset()
                    motions.clear()
                    next_detection = 0.
                    with self.lock:
                        self.desired = None
                        self.frame = None
                        self.status.update(state="Aguardando imagem do VRChat", capture=False, detail=str(exc),
                                           target=None, people=0, fps=0.)
                except Exception as exc:
                    if capture:
                        capture.close()
                    tracker.reset()
                    people_tracker.reset();people_by_id.clear()
                    for follower in motions.values():follower.reset()
                    motions.clear()
                    next_detection = 0.
                    with self.lock:
                        self.frame = None
                        self.desired = None
                        self.status.update(state="Aguardando imagem do SteamVR" if config["source"] == "steamvr" else "Aguardando VRChat no PC", capture=False,
                                           detail="Conecte o headset e entre no VRChat em VR." if config["source"] == "steamvr" else "Abra o VRChat em Desktop (Non-VR).",
                                           native_error=str(exc), target=None, people=0, fps=0.)
                    self.quit.wait(3.)
                self.quit.wait(max(.001, 1 / 30 - (time.monotonic() - started)))
        except Exception as exc:
            logging.exception("Vision stopped")
            with self.lock:
                self.desired = None
                self.status.update(state="Não foi possível iniciar", detail=str(exc), capture=False)
        finally:
            if capture is not None:
                capture.close()

    def _gestures(self):
        models = {}
        caches = {'pose': {}, 'face': {}}
        last_frame = -1
        last_generation = -1
        debouncer = GestureDebouncer()
        factories = {'pose': SkeletonPerception, 'face': FacePerception, 'hands': HandPerception}
        try:
            while not self.quit.is_set():
                with self.lock:
                    config = dict(self.config)
                    enabled = self.enabled and self.status['capture']
                    frame = self.frame
                    tracks = list(self.status.get('people_tracks', []))
                    primary = self.status.get('primary_id')
                    frame_id, generation = self.status['frames'], self.status['generation']
                if not enabled or frame is None:
                    with self.lock:
                        self.gesture = self.gesture_point = None
                        self.status.update(gesture=None,hands=[],hands_by_person={},skeleton=None,skeletons={},faces={},pose_time=0.)
                    caches = {'pose': {}, 'face': {}}
                    debouncer = GestureDebouncer()
                    self.quit.wait(.15)
                    continue
                if frame_id == last_frame:
                    self.quit.wait(.02)
                    continue
                if generation != last_generation:
                    debouncer = GestureDebouncer()
                    caches = {'pose': {}, 'face': {}}
                    last_generation = generation
                selected = [config['center_target']]
                if config['eye_separate']: selected += [config['left_eye_target'], config['right_eye_target']]
                identifiers = [primary] if primary else []
                for value in selected:
                    person = value.split('/')[0]
                    if person == 'primary': person = primary
                    if person not in ('center', None): identifiers.append(person)
                identifiers = list(dict.fromkeys(identifiers))[:2]
                boxes = {entry['id']:entry['box'] for entry in tracks}
                requested = {'hands':config['gestures'] or any('/image_' in v for v in selected),
                             'pose':config['skeleton'], 'face':config['face']}
                started = time.monotonic()
                for kind, use in requested.items():
                    if use and identifiers and kind not in models:
                        try: models[kind] = factories[kind](self.root)
                        except Exception as exc:
                            logging.exception('%s perception unavailable', kind)
                            models[kind] = None
                            with self.lock: self.status[kind+'_detail'] = str(exc)
                hands_by_person = {}
                gesture = point = None
                face_ms = pose_ms = 0.
                for identifier in identifiers:
                    box = boxes.get(identifier)
                    if box is None: continue
                    for kind in ('face', 'hands', 'pose'):
                        model = models.get(kind)
                        if not requested[kind] or model is None: continue
                        before = time.monotonic()
                        try: result = model.detect(frame, box)
                        except Exception:
                            logging.exception('%s frame rejected', kind)
                            result = None
                        duration = (time.monotonic()-before)*1000
                        if kind == 'hands':
                            if result:
                                found, location = result
                                hands_by_person[identifier] = model.last_hands
                                if identifier == primary: gesture, point = found, location
                        else:
                            if result:
                                result.update(box=box,time=time.monotonic(),generation=generation)
                                caches[kind][identifier] = result
                            else: caches[kind].pop(identifier,None)
                        if kind == 'face': face_ms += duration
                        if kind == 'pose': pose_ms += duration
                now = time.monotonic()
                for kind in caches:
                    caches[kind] = {k:v for k,v in caches[kind].items() if k in identifiers and requested[kind] and now-v['time']<.65}
                active = debouncer.update(gesture, now)
                elapsed = now-started
                with self.lock:
                    if self.enabled and self.status['capture'] and generation==self.status['generation'] and elapsed<.65:
                        self.gesture,self.gesture_point,self.gesture_time = active,point,now
                        self.status.update(gesture=active,gesture_ms=round(elapsed*1000,1),
                            gesture_detail='Gestos MediaPipe · mesma IA do MimoTrack',
                            skeletons=dict(caches['pose']),skeleton=caches['pose'].get(primary),
                            faces=dict(caches['face']),face_ms=round(face_ms,1),
                            face_detail='Rosto, olhos e expressões detectados' if primary in caches['face'] else 'Rosto sem leitura confiável; foco aproximado na cabeça',
                            hands=hands_by_person.get(primary,[]),hands_by_person=hands_by_person,
                            pose_ms=round(pose_ms,1),pose_time=now)
                last_frame = frame_id
                # Bounded resolution, two selected people and no frame backlog.
                self.quit.wait(max(.02, max(.2, elapsed/.18)-elapsed))
        finally:
            for model in models.values():
                if model is not None: model.close()

    def _output(self):
        output = EyeOutput()
        monitor = None
        reactions = ReactionOutput(output)
        face_output = EstimatedFaceOutput(output)
        decision = ExpressionDecision()
        eye_motion, separate_motion = EyeMotion(), EyeMotion(4)
        expression, expression_since, manual_sequence = 'neutral',time.monotonic(),-1
        catalog, routes, flags = {},{},{}
        avatar_id = None
        old_pid = 0
        process = psutil.Process()
        process.cpu_percent()
        current = np.zeros(2)
        current_eyes = np.zeros(4)
        last_eye_mode = False
        last, checked = time.monotonic(), 0.
        try:
            while not self.quit.wait(1 / 30):
                now = time.monotonic()
                with self.lock:
                    watch_avatar = self.config["reactions"]
                if watch_avatar and monitor is None:
                    monitor = AvatarMonitor()
                elif not watch_avatar and monitor is not None:
                    reactions.clear()
                    face_output.clear()
                    monitor.close()
                    monitor = None
                new_avatar = monitor.poll() if monitor else None
                if new_avatar != avatar_id:
                    # Never send the previous avatar's release into its replacement.
                    reactions.active = None
                    face_output.clear(send=False)
                    catalog = {entry['id']:entry for entry in avatar_catalog()}
                    parameters = catalog.get(new_avatar,{}).get('parameters',{})
                    routes,flags = face_routes(parameters),tracking_flags(parameters)
                    avatar_id = new_avatar
                if now - checked > 1.:
                    try:
                        ids = {p.info["pid"] for p in psutil.process_iter(["pid", "name"])
                               if (p.info["name"] or "").lower() == "vrchat.exe"}
                        self.vrchat_pid = next(iter(ids), 0)
                        if self.vrchat_pid != old_pid:
                            avatar_id = None
                            if monitor:
                                monitor.avatar_id = None
                            reactions.active = None
                            face_output.clear(send=False)
                            eye_motion.reset();separate_motion.reset()
                            old_pid = self.vrchat_pid
                        self.osc_ready = any(c.pid in ids and c.laddr.port == 9000
                                             for c in psutil.net_connections(kind="udp") if c.laddr)
                    except (psutil.Error, OSError):
                        self.osc_ready = False
                    with self.lock:
                        self.status.update(osc=self.osc_ready, cpu=round(process.cpu_percent() / (psutil.cpu_count() or 1), 1),
                                           ram_mb=round(process.memory_info().rss / 1024 ** 2), packets=output.sent, updated_at=time.time())
                        diagnostic = dict(self.status)
                    try:
                        (DATA / "status.json").write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2), encoding="utf-8")
                    except OSError:
                        pass
                    checked = now
                with self.lock:
                    desired = self.desired
                    if isinstance(desired,np.ndarray):desired=desired.copy()
                    elif isinstance(desired,dict):desired={key:value.copy() if value is not None else None for key,value in desired.items()}
                    valid = self.enabled and now - self.desired_time < .65 and self.osc_ready
                    smooth = self.config["smooth"]
                    config = dict(self.config)
                    gesture = self.gesture if now-self.gesture_time < .6 else None
                    manual = config['reaction_mode']=='manual'
                    primary = self.status.get('primary_id')
                    box = next((p['box'] for p in self.status.get('people_tracks',[]) if p['id']==primary),None)
                    face = fresh_face(self.status.get('faces',{}),primary,box,now) if box is not None else None
                    if manual:
                        chosen = config.get('manual_expression','neutral')
                        if chosen not in EXPRESSIONS: chosen='neutral'
                        age = now-self.manual_started
                        if (chosen=='blink' and age>.24) or (chosen=='eye_roll' and age>2.1):chosen='neutral'
                        reason = 'Escolha manual · sem câmera'
                    else:
                        chosen,reason = decision.update(face,gesture,primary,now)
                    if chosen!=expression or manual_sequence!=self.manual_sequence:
                        expression,expression_since,manual_sequence = chosen,now,self.manual_sequence
                    reaction_valid = bool(self.enabled and self.osc_ready and config['reactions'] and avatar_id and (manual or (valid and self.status['capture'])))
                    maps = config['reaction_maps'].get(avatar_id,{})
                    can_custom = avatar_id==config['reaction_avatar']
                    self.status.update(avatar_id=avatar_id,expression=expression,expression_reason=reason,
                        reaction_detail=(monitor.error if monitor else '') or (
                            f'Face estimada · {len(routes)} canais disponíveis' if reaction_valid and routes else
                            'Avatar sem canais faciais v2: configure as reações' if reaction_valid else
                            'Ative OSC ou recarregue seu avatar para identificar as expressões' if config['reactions'] else 'Expressões desativadas'))
                try:
                    if reaction_valid:
                        reactions.apply((maps.get(expression) or (maps.get(gesture) if not manual else None)) if can_custom else None)
                    else:
                        face_output.clear()
                        reactions.clear()
                except (ValueError,KeyError,TypeError) as exc:
                    with self.lock:self.status['reaction_detail']=f'Confira o mapeamento da expressão: {exc}'
                gaze = {}
                offset=expressive_offset(expression,now-expression_since,config['expression_intensity']) if reaction_valid and config['expressive_eyes'] else np.zeros(2)
                if manual and reaction_valid and desired is None:
                    desired=np.zeros(2)
                    valid=True
                if desired is not None and valid:
                    alpha=1-np.exp(-min(.1,now-last)/smooth)
                    if isinstance(desired,dict):
                        left=desired.get('left')
                        right=desired.get('right')
                        if left is None:left=desired.get('center')
                        if right is None:right=desired.get('center')
                        if left is not None and right is not None:
                            goals=np.concatenate((left,right))
                            current_eyes=separate_motion.update(goals+np.tile(offset,2),now,smooth)
                            output.send_eyes(current_eyes[:2],current_eyes[2:])
                            gaze=gaze_channels(current_eyes[:2],current_eyes[2:])
                            last_eye_mode=True
                            with self.lock:self.status.update(pitch=round(float(np.mean([current_eyes[0],current_eyes[2]])),1),yaw=round(float(np.mean([current_eyes[1],current_eyes[3]])),1))
                    else:
                        if last_eye_mode:current=desired.copy();last_eye_mode=False
                        current=eye_motion.update(desired+offset,now,smooth)
                        output.send(current)
                        gaze=gaze_channels(current,current)
                        with self.lock:
                            self.status.update(pitch=round(float(current[0]), 1), yaw=round(float(current[1]), 1))
                else:
                    eye_motion.reset();separate_motion.reset()
                    current *= .85
                if reaction_valid:
                    face_output.apply(routes,expression,config["expression_intensity"],now,flags,gaze)
                last = now
        except Exception:
            logging.exception("OSC stopped")
        finally:
            reactions.clear()
            face_output.clear()
            if monitor:
                monitor.close()
            output.close()

    def close(self):
        with self.lock:
            self.enabled = False
            self.desired = None
        self.quit.set()
        for thread in self.threads:
            thread.join(timeout=4)
