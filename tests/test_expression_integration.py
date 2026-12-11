"""Real UDP loopback with a simulated game/catalog; no commands sent to VRChat."""
import json
from pathlib import Path
import socket
import struct
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from gatofocus.engine import Engine
from gatofocus.osc import EyeOutput, read_string


class ExpressionIntegration(unittest.TestCase):
    def test_manual_roll_face_and_pause_release_over_udp(self):
        receiver=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        receiver.bind(('127.0.0.1',0));receiver.setblocking(False)
        port=receiver.getsockname()[1]
        parameters={name:{'address':'/avatar/parameters/'+name,'type':'Bool' if name.endswith('Active') else 'Float'}
                    for name in ('v2/EyeLeftX','v2/EyeLeftY','v2/BrowLowererLeft','EyeTrackingActive')}
        class Monitor:
            error=''
            avatar_id='avtr_test'
            def poll(self): return 'avtr_test'
            def close(self): pass
        packets=[]
        def collect(seconds):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                try:
                    raw=receiver.recv(65535)
                    address,offset=read_string(raw,0);tags,offset=read_string(raw,offset)
                    values=list(struct.unpack('>'+'f'*(len(tags)-1),raw[offset:])) if tags.startswith(',f') else [tags==',T']
                    packets.append((address,values))
                except BlockingIOError:time.sleep(.005)
        with tempfile.TemporaryDirectory() as directory, \
            patch('gatofocus.engine.DATA',Path(directory)), \
            patch.object(Engine,'_vision'), patch.object(Engine,'_gestures'), \
            patch('gatofocus.engine.EyeOutput',side_effect=lambda:EyeOutput(port)), \
            patch('gatofocus.engine.AvatarMonitor',Monitor), \
            patch('gatofocus.engine.avatar_catalog',return_value=[{'id':'avtr_test','parameters':parameters}]), \
            patch('gatofocus.engine.psutil.process_iter',return_value=[SimpleNamespace(info={'pid':999999,'name':'VRChat.exe'})]), \
            patch('gatofocus.engine.psutil.net_connections',return_value=[SimpleNamespace(pid=999999,laddr=SimpleNamespace(port=9000))]):
            engine=Engine(Path('.'))
            try:
                engine.manual_expression('eye_roll');collect(1.3)
                self.assertTrue(engine.threads[1].is_alive())
                self.assertTrue(any(a.endswith('BrowLowererLeft') and v[0]>.5 for a,v in packets))
                self.assertTrue(any(a.endswith('EyeLeftY') and v[0]>.2 for a,v in packets))
                self.assertTrue(any(a=='/tracking/eye/CenterPitchYaw' and v[0]<-5 for a,v in packets))
                collect(1.1)
                self.assertEqual(engine.snapshot()[0]['expression'],'neutral')
                packets.clear();engine.set_enabled(False);collect(.15)
                self.assertIn(('/avatar/parameters/EyeTrackingActive',[False]),packets)
                self.assertFalse(any(a.startswith('/tracking/eye/') for a,v in packets[-3:]))
            finally:engine.close();receiver.close()

if __name__=='__main__':unittest.main()
