"""33 body landmarks plus anatomical centers; image-space estimates only."""
from pathlib import Path
import time
import cv2
import numpy as np

BODY_EDGES = ((0,1),(1,2),(2,3),(3,7),(0,4),(4,5),(5,6),(6,8),
              (9,10),(11,12),(11,13),(13,15),(15,17),(15,19),(15,21),
              (12,14),(14,16),(16,18),(16,20),(16,22),(11,23),(12,24),
              (23,24),(23,25),(25,27),(27,29),(29,31),(27,31),
              (24,26),(26,28),(28,30),(30,32),(28,32))
HAND_EDGES = ((0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),
              (5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),
              (13,17),(0,17),(17,18),(18,19),(19,20))

# MediaPipe hand landmarks: wrist 0, palm center 9, and fingertip indices.
HAND_TARGETS = {
    'palm': 9, 'wrist': 0, 'thumb': 4, 'index': 8,
    'middle': 12, 'ring': 16, 'pinky': 20,
}


def hand_target(hands, part):
    """Return a selected hand landmark from normalized image-space detections.

    `part` uses `image_left_*` / `image_right_*`; side refers to the captured
    image so it remains predictable for mirrored avatars and cameras.
    """
    if not hands or not part.startswith('image_'):
        return None
    side, finger = part[len('image_'):].split('_', 1)
    if side not in ('left', 'right') or finger not in HAND_TARGETS:
        return None
    valid = [hand for hand in hands if len(hand) > 9 and np.isfinite(hand).all()]
    if not valid:
        return None
    valid.sort(key=lambda hand: hand[9][0])
    chosen = valid[0] if side == 'left' else valid[-1]
    index = HAND_TARGETS[finger]
    return np.asarray(chosen[index], dtype=float) if len(chosen) > index else None


def visible_points(landmarks, crop, size):
    x1,y1,x2,y2 = crop
    w,h = size
    points = []
    for p in landmarks:
        x,y = (p.x*(x2-x1)+x1)/w, (p.y*(y2-y1)+y1)/h
        visibility = float(p.visibility or 0)
        presence = float(p.presence or 0)
        points.append([float(x),float(y)] if visibility >= .55 and presence >= .55
                      and np.isfinite([x,y]).all() and 0 <= x <= 1 and 0 <= y <= 1 else None)
    return points


def anatomical_centers(points):
    def middle(a,b):
        if len(points) <= max(a,b) or points[a] is None or points[b] is None:
            return None
        return ((np.asarray(points[a])+points[b])*.5).tolist()
    head = middle(2,5) or (points[0] if points else None)
    shoulders, pelvis = middle(11,12),middle(23,24)
    chest = (np.asarray(shoulders)*.75+np.asarray(pelvis)*.25).tolist() if shoulders and pelvis else None
    return dict(head=head,neck=shoulders,chest=chest,pelvis=pelvis)


BODY_PARTS = {
    'head':('Cabeça',(0,1,2,3,4,5,6,7,8)),
    'left_hand':('Mão esquerda',(15,17,19,21)),
    'right_hand':('Mão direita',(16,18,20,22)),
    'chest':('Peito',(11,12)),
    'pelvis':('Quadril',(23,24)),
    'left_elbow':('Cotovelo esquerdo',(13,)),
    'right_elbow':('Cotovelo direito',(14,)),
    'left_knee':('Joelho esquerdo',(25,)),
    'right_knee':('Joelho direito',(26,)),
    'left_foot':('Pé esquerdo',(31,29,27)),
    'right_foot':('Pé direito',(32,30,28)),
}


def approximate_skeleton(box):
    """Image-space body map for stylized avatars that defeat the pose model.

    These are geometry estimates from the person box, not detected joints.
    """
    x1,y1,x2,y2=np.asarray(box,dtype=float)
    w,h=x2-x1,y2-y1
    if w<=0 or h<=0:return None
    def p(x,y):return [float(x1+x*w),float(y1+y*h)]
    points=[None]*33
    locations={0:p(.5,.12),1:p(.47,.105),2:p(.46,.10),3:p(.45,.105),4:p(.53,.10),5:p(.54,.105),6:p(.55,.11),
               7:p(.4,.14),8:p(.6,.14),9:p(.47,.12),10:p(.53,.12),
               11:p(.66,.28),12:p(.34,.28),13:p(.78,.4),14:p(.22,.4),
               15:p(.83,.53),16:p(.17,.53),17:p(.86,.52),18:p(.14,.52),19:p(.84,.52),20:p(.16,.52),21:p(.82,.52),22:p(.18,.52),
               23:p(.59,.55),24:p(.41,.55),25:p(.62,.76),26:p(.38,.76),27:p(.64,.94),28:p(.36,.94),
               29:p(.66,.96),30:p(.34,.96),31:p(.69,.98),32:p(.31,.98)}
    for index,point in locations.items():points[index]=point
    centers=anatomical_centers(points)
    return {'points':points,'regions':centers,'method':'box'}


def body_target(skeleton,part):
    if not skeleton:
        return None
    if part in skeleton.get('regions',{}):
        value=skeleton['regions'][part]
        return np.asarray(value,dtype=float) if value is not None else None
    indices=BODY_PARTS.get(part,(None,()))[1]
    points=skeleton.get('points',[])
    visible=[points[index] for index in indices if index<len(points) and points[index] is not None]
    return np.mean(visible,axis=0) if visible else None


class SkeletonPerception:
    def __init__(self,root):
        import mediapipe as mp
        self.mp = mp
        self.model = mp.tasks.vision.PoseLandmarker.create_from_options(
            mp.tasks.vision.PoseLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(Path(root)/'models/pose_landmarker_lite.task')),
                running_mode=mp.tasks.vision.RunningMode.IMAGE,num_poses=1,
                min_pose_detection_confidence=.6,min_pose_presence_confidence=.6,
                min_tracking_confidence=.6,output_segmentation_masks=False))
        self.timestamp = 0

    def detect(self,frame,target):
        if target is None:
            return None
        h,w = frame.shape[:2]
        a,b,c,d = np.asarray(target)*[w,h,w,h]
        pad = (c-a)*.15
        x1,y1,x2,y2 = max(0,int(a-pad)),max(0,int(b-.05*(d-b))),min(w,int(c+pad)),min(h,int(d+.05*(d-b)))
        crop = frame[y1:y2,x1:x2]
        if not crop.size:
            return None
        ratio = min(1.,384/max(crop.shape[:2]))
        rgb = cv2.cvtColor(cv2.resize(crop,None,fx=ratio,fy=ratio),cv2.COLOR_BGR2RGB)
        self.timestamp = max(self.timestamp+1,int(time.monotonic()*1000))
        result = self.model.detect(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,
                                           data=np.ascontiguousarray(rgb)))
        if not result.pose_landmarks:
            return None
        points = visible_points(result.pose_landmarks[0],(x1,y1,x2,y2),(w,h))
        if sum(p is not None for p in points) < 6:
            return None
        regions = anatomical_centers(points)
        head = regions['head']
        if head is not None and not (target[0] <= head[0] <= target[2] and target[1] <= head[1] <= target[1]+.45*(target[3]-target[1])):
            return None
        return dict(points=points,regions=regions,method='pose')

    def close(self):
        self.model.close()


def draw_skeleton(draw,size,skeleton,hands,body_color,hand_color):
    w,h = size
    def lines(points,edges,color):
        for a,b in edges:
            if len(points) > max(a,b) and points[a] is not None and points[b] is not None:
                draw.line((points[a][0]*w,points[a][1]*h,points[b][0]*w,points[b][1]*h),fill=color,width=2)
        for point in points:
            if point is not None:
                x,y = point[0]*w,point[1]*h
                draw.ellipse((x-2,y-2,x+2,y+2),fill=color)
    if skeleton:
        lines(skeleton['points'],BODY_EDGES,body_color)
        regions = skeleton['regions']
        for key,label in [('head','Cabeça'),('chest','Peito'),('pelvis','Quadril')]:
            point = regions.get(key)
            if point:
                x,y = point[0]*w,point[1]*h
                draw.text((x+5,y),label,fill=body_color,stroke_width=1,stroke_fill='#101722')
    for hand in hands or []:
        lines(hand,HAND_EDGES,hand_color)
