import math
import unittest
import numpy as np
from gatofocus.face import face_features, fresh_face
from gatofocus.eye_motion import EyeMotion, expressive_offset
from gatofocus.expressions import (ExpressionDecision, scene_expression, estimated_face,
    face_routes, routed_values, gaze_channels, EstimatedFaceOutput, NEUTRAL, EXPRESSIONS)


class FaceTrackingTests(unittest.TestCase):
    def face(self):
        points = np.full((478,2), .5)
        points[468],points[473] = [.4,.4],[.6,.4]
        return face_features(points, {'mouthSmileLeft': .8,'mouthSmileRight':.8})

    def test_face_requires_valid_iris_geometry(self):
        self.assertIsNone(face_features([[0,0]]*33, {}))
        self.assertIsNone(face_features([[math.nan,0]]*478, {}))
        self.assertIsNone(face_features([[.5,.5]]*478, {}))
        self.assertEqual(self.face()['regions']['face_eyes'], [.5,.4])

    def test_face_cache_expiry_and_transport(self):
        face = self.face(); face.update(time=1.,box=[.2,.1,.8,.9])
        self.assertIsNone(fresh_face({'p1':face},'p1',[.2,.1,.8,.9],2.))
        self.assertIsNone(fresh_face({'p1':face},'p2',[.2,.1,.8,.9],1.1))
        self.assertIsNone(fresh_face({'p1':face},'p1',[.6,.1,1.,.9],1.1))
        moved = fresh_face({'p1':face},'p1',[.25,.1,.85,.9],1.1)
        self.assertAlmostEqual(moved['regions']['face_eyes'][0],.55)

    def test_scene_decision_is_visible_cues_not_random_emotion(self):
        self.assertEqual(scene_expression(None,None)[0],'neutral')
        self.assertEqual(scene_expression(self.face(),None)[0],'smile')
        self.assertEqual(scene_expression(None,'thumb_down')[0],'sad')
        self.assertEqual(scene_expression(None,'heart')[0],'heart')
        self.assertEqual(scene_expression({'blendshapes':{'jawOpen':.9}},None)[0],'neutral')
        self.assertEqual(scene_expression({'blendshapes':{'jawOpen':.9,'eyeWideLeft':.8}},None)[0],'surprised')

    def test_reactions_debounce_release_and_change_person(self):
        controller=ExpressionDecision()
        self.assertEqual(controller.update(self.face(),None,'p1',10)[0],'neutral')
        self.assertEqual(controller.update(self.face(),None,'p1',10.5)[0],'smile')
        self.assertEqual(controller.update(None,None,'p1',11.2)[0],'neutral')
        controller.update(self.face(),None,'p1',12)
        controller.update(self.face(),None,'p1',12.5)
        self.assertEqual(controller.update(self.face(),None,'p2',12.6)[0],'neutral')

    def test_presets_are_bounded_and_combine_eyes_face(self):
        for expression in EXPRESSIONS:
            for intensity in (0,.5,1):
                self.assertTrue(all(-1<=v<=1 for v in estimated_face(expression,intensity).values()))
                for age in np.linspace(0,3,100):
                    offset=expressive_offset(expression,age,intensity)
                    self.assertTrue(np.isfinite(offset).all())
                    self.assertLessEqual(np.max(np.abs(offset)),15.01)
        self.assertGreater(estimated_face('eye_roll')['BrowLowererLeft'],.5)
        np.testing.assert_allclose(expressive_offset('eye_roll',2.1),[0,0])

    def test_motion_suppresses_jitter_and_limits_speed(self):
        motion=EyeMotion()
        for i in range(90):motion.update([10.,15.],i/30)
        samples=[]
        for i in range(90,210):
            samples.append(motion.update([10+.12*math.sin(i*2.1),15+.12*math.cos(i*2.1)],i/30))
        self.assertLess(np.std(samples,axis=0).max(),.02)
        samples=[]
        for i in range(210,240):samples.append(motion.update([-15.,-25.],i/30))
        self.assertLessEqual(np.abs(np.diff(samples,axis=0)).max()*30,240.01)
        np.testing.assert_allclose(samples[-1],[-15,-25],atol=.2)
        with self.assertRaises(ValueError):motion.update([math.nan,0],10)

    def test_routes_use_only_known_unique_channels(self):
        params={'v2/JawOpen':{'type':'Float','address':'/avatar/parameters/v2/JawOpen'},
                'SmileMenu':{'type':'Int','address':'/avatar/parameters/SmileMenu'},
                'v2/SmileFrownLeft1':{'type':'Bool','address':'/avatar/parameters/v2/SmileFrownLeft1'},
                'v2/SmileFrownLeft2':{'type':'Bool','address':'/avatar/parameters/v2/SmileFrownLeft2'},
                'v2/SmileFrownLeftNegative':{'type':'Bool','address':'/avatar/parameters/v2/SmileFrownLeftNegative'}}
        routes=face_routes(params)
        self.assertEqual(set(routes),{'JawOpen','SmileFrownLeft'})
        packets=routed_values(routes,{'JawOpen':.5,'SmileFrownLeft':-1})
        self.assertEqual(packets['/avatar/parameters/v2/SmileFrownLeftNegative'],('Bool',True))
        params['Other/v2/JawOpen']={'type':'Float','address':'/avatar/parameters/Other/v2/JawOpen'}
        self.assertNotIn('JawOpen',face_routes(params))

    def test_eye_and_face_coordinate_conventions_match(self):
        values=gaze_channels([-25,35],[25,-35])
        self.assertEqual(values['EyeLeftX'],1.)
        self.assertEqual(values['EyeLeftY'],1.)
        self.assertEqual(values['EyeRightX'],-1.)
        self.assertEqual(values['EyeRightY'],-1.)
        self.assertEqual(values['EyeY'],0.)

    def test_output_releases_persistent_expression(self):
        class Recorder:
            def __init__(self):self.values=[]
            def parameter(self,*args):self.values.append(args)
        recorder=Recorder(); output=EstimatedFaceOutput(recorder)
        routes=face_routes({'v2/JawOpen':{'type':'Float','address':'/avatar/parameters/v2/JawOpen'}})
        output.apply(routes,'surprised',1,now=10,flags={'/avatar/parameters/LipTrackingActive':('Bool',True)})
        self.assertTrue(output.previous)
        output.clear()
        self.assertIn(('/avatar/parameters/v2/JawOpen','Float',0.),recorder.values)
        self.assertIn(('/avatar/parameters/LipTrackingActive','Bool',False),recorder.values)
        self.assertFalse(output.previous)

if __name__=='__main__':unittest.main()
