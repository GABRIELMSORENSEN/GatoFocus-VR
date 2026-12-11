import socket
import struct
import tempfile
import json
from pathlib import Path
import unittest
import cv2
import numpy as np
from gatofocus.vision import MotionFollower, Person, MultiPersonTracker
from gatofocus.gestures import GestureDebouncer, classify_hands, validate_mapping, ReactionOutput, avatar_catalog
from gatofocus.osc import EyeOutput, AvatarMonitor, parameter_packet, osc_string, osc_eyes_packet
from gatofocus.skeleton import visible_points, anatomical_centers, draw_skeleton, body_target, approximate_skeleton, hand_target
from types import SimpleNamespace
from PIL import Image,ImageDraw


class SkeletonTests(unittest.TestCase):
    def test_each_hand_and_finger_tip_can_be_selected(self):
        left=np.zeros((21,2));right=np.zeros((21,2))
        left[9],right[9]=[.2,.5],[.8,.5]
        for i in (0,4,8,12,16,20):
            left[i]=[.1+i/100,.3+i/100]
            right[i]=[.7+i/100,.3+i/100]
        for part,index in [('palm',9),('wrist',0),('thumb',4),('index',8),
                           ('middle',12),('ring',16),('pinky',20)]:
            np.testing.assert_allclose(hand_target([left.tolist(),right.tolist()],f'image_left_{part}'),left[index])
            np.testing.assert_allclose(hand_target([right.tolist(),left.tolist()],f'image_right_{part}'),right[index])
        self.assertIsNone(hand_target([], 'image_left_index'))

    def test_occluded_parts_are_not_invented_and_crop_preserves_coordinates(self):
        landmarks = [SimpleNamespace(x=.5,y=.5,visibility=.9,presence=.9),
                     SimpleNamespace(x=.1,y=.1,visibility=.1,presence=.9)]
        self.assertEqual(visible_points(landmarks,(20,40,60,80),(100,100)),[[.4,.6],None])

    def test_chest_and_pelvis_require_visible_anchors(self):
        points = [None]*33
        points[11],points[12],points[23],points[24] = [.3,.3],[.7,.3],[.4,.7],[.6,.7]
        centers = anatomical_centers(points)
        np.testing.assert_allclose(centers['chest'],[.5,.4])
        np.testing.assert_allclose(centers['pelvis'],[.5,.7])
        self.assertIsNone(centers['head'])
        points[23] = None
        self.assertIsNone(anatomical_centers(points)['chest'])
        image = Image.new('RGB',(200,200))
        draw_skeleton(ImageDraw.Draw(image),image.size,dict(points=points,regions=centers),[], '#9BC4FF','#F5CB80')
        self.assertIsNotNone(image.getbbox())

    def test_parts_can_be_selected_independently(self):
        points=[None]*33
        points[0]=[.4,.2];points[15]=[.2,.5];points[16]=[.8,.5];points[23]=[.4,.6];points[24]=[.6,.6]
        skeleton=dict(points=points,regions={'head':[.4,.2],'chest':[.5,.4],'pelvis':[.5,.6]})
        np.testing.assert_allclose(body_target(skeleton,'head'),[.4,.2])
        np.testing.assert_allclose(body_target(skeleton,'left_hand'),[.2,.5])
        np.testing.assert_allclose(body_target(skeleton,'right_hand'),[.8,.5])
        self.assertIsNone(body_target({},'left_hand'))

    def test_stylized_person_box_still_supplies_distinct_body_targets(self):
        skeleton=approximate_skeleton([.2,.1,.6,.9])
        left=body_target(skeleton,'left_hand')
        right=body_target(skeleton,'right_hand')
        self.assertEqual(skeleton['method'],'box')
        self.assertGreater(left[0],right[0])
        self.assertNotEqual(tuple(left),tuple(body_target(skeleton,'head')))


class MotionTests(unittest.TestCase):
    def test_people_keep_independent_short_lived_ids(self):
        tracker=MultiPersonTracker()
        people=[Person(np.array([.1,.1,.3,.8])),Person(np.array([.65,.1,.9,.8]))]
        first=tracker.update(people,1.)
        moved=[Person(np.array([.12,.1,.32,.8])),Person(np.array([.63,.1,.88,.8]))]
        second=tracker.update(moved,1.1)
        self.assertEqual(set(first),set(second))
        later=tracker.update(moved,5.)
        self.assertTrue(all(key in ('p003','p004') for key in later))
    def test_tracks_translation_and_rejects_occlusion(self):
        rng = np.random.default_rng(43)
        frame = np.zeros((240,320,3),np.uint8)
        frame[40:200,70:220] = rng.integers(0,256,(160,150,3),dtype=np.uint8)
        follower = MotionFollower()
        box = np.array([70/320,40/240,220/320,200/240])
        follower.seed(frame, Person(box))
        moved = cv2.warpAffine(frame,np.float32([[1,0,9],[0,1,4]]),(320,240))
        result = follower.follow(moved)
        self.assertIsNotNone(result)
        np.testing.assert_allclose(result,box+[9/320,4/240,9/320,4/240],atol=.006)
        self.assertIsNone(follower.follow(np.zeros_like(frame)))

    def test_empty_and_resize_are_not_tracking(self):
        follower = MotionFollower()
        frame = np.zeros((240,320,3),np.uint8)
        follower.seed(frame,Person(np.array([.2,.2,.8,.8])))
        self.assertIsNone(follower.follow(frame))


class GestureTests(unittest.TestCase):
    def test_debounce_and_release(self):
        d = GestureDebouncer()
        self.assertIsNone(d.update('heart',1))
        self.assertIsNone(d.update('heart',1.2))
        self.assertEqual(d.update('heart',1.4),'heart')
        self.assertEqual(d.update(None,1.8),'heart')
        self.assertIsNone(d.update(None,2.1))

    def test_heart_requires_two_palms_and_both_pairs_of_tips(self):
        a = np.zeros((21,2)); b = np.zeros((21,2))
        a[0],a[9],b[0],b[9] = [20,100],[40,60],[140,100],[120,60]
        a[8],b[8],a[4],b[4] = [78,30],[82,30],[78,70],[82,70]
        self.assertEqual(classify_hands([a,b]),'heart')
        b[4] = [150,70]
        self.assertNotEqual(classify_hands([a,b]),'heart')
        self.assertNotEqual(classify_hands([a]),'heart')

    def test_mapping_validates_types_and_ranges(self):
        for kind,good,bad in [('Bool',1,2),('Int',9,1.5),('Float',.7,float('nan'))]:
            mapping = dict(address='/avatar/parameters/Eyes',type=kind,on=good,off=0)
            validate_mapping(mapping)
            with self.assertRaises(ValueError):
                validate_mapping({**mapping,'on':bad})

    def test_catalog_honors_actual_input_addresses(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'usr_test/Avatars/avtr_test.json'
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(id='avtr_test',name='Test',parameters=[
                dict(name='Eyes Heart',input=dict(address='/avatar/parameters/Eyes_Heart',type='Bool')),
                dict(name='Readonly',output=dict(address='/avatar/parameters/R',type='Float'))])))
            catalog = avatar_catalog(tmp)
            self.assertEqual(list(catalog[0]['parameters']),['Eyes Heart'])


class ReactionTransportTests(unittest.TestCase):
    def test_two_eyes_use_official_four_float_address(self):
        packet=osc_eyes_packet((-5,12),(9,-20))
        self.assertIn(b'/tracking/eye/LeftRightPitchYaw\0',packet)
        self.assertTrue(packet.endswith(struct.pack('>ffff',-5,12,9,-20)))
    def test_real_udp_activation_and_release(self):
        receiver = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        receiver.bind(('127.0.0.1',0)); receiver.settimeout(.1)
        output = EyeOutput(receiver.getsockname()[1])
        reaction = ReactionOutput(output)
        try:
            mapping = dict(address='/avatar/parameters/Heart',type='Bool',on=True,off=False)
            reaction.apply(mapping)
            self.assertEqual(receiver.recv(1024),parameter_packet(mapping['address'],'Bool',True))
            reaction.apply(mapping)
            with self.assertRaises(socket.timeout):
                receiver.recv(1024)
            reaction.apply(None)
            self.assertEqual(receiver.recv(1024),parameter_packet(mapping['address'],'Bool',False))
            self.assertEqual(parameter_packet('/avatar/parameters/E','Int',7)[-4:],struct.pack('>i',7))
        finally:
            output.close(); receiver.close()

    def test_avatar_change_and_occupied_port(self):
        monitor = AvatarMonitor(0)
        port = monitor.socket.getsockname()[1]
        sender = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        other = AvatarMonitor(port)
        try:
            self.assertIsNone(other.socket)
            sender.sendto(osc_string('/avatar/change')+osc_string(',s')+osc_string('avtr_test'),('127.0.0.1',port))
            import time
            time.sleep(.01)
            self.assertEqual(monitor.poll(),'avtr_test')
        finally:
            sender.close(); monitor.close(); other.close()
