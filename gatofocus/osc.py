import math
import socket
import struct


def osc_string(value):
    raw = value.encode("utf-8") + b"\0"
    return raw + b"\0" * (-len(raw) % 4)


def parameter_packet(address, kind, value):
    if not address.startswith('/avatar/parameters/') or '\0' in address:
        raise ValueError('Invalid avatar parameter address')
    if kind == 'Bool':
        return osc_string(address) + osc_string(',T' if value else ',F')
    if kind == 'Int':
        return osc_string(address) + osc_string(',i') + struct.pack('>i', int(value))
    if kind == 'Float' and math.isfinite(float(value)):
        return osc_string(address) + osc_string(',f') + struct.pack('>f', float(value))
    raise ValueError('Invalid parameter type or value')


def osc_packet(pitch, yaw):
    if not all(math.isfinite(v) for v in (pitch, yaw)):
        raise ValueError("Eye angles must be finite")
    def string(value):
        raw = value.encode("ascii") + b"\0"
        return raw + b"\0" * (-len(raw) % 4)
    return string("/tracking/eye/CenterPitchYaw") + string(",ff") + struct.pack(">ff", pitch, yaw)


def osc_eyes_packet(left, right):
    if not all(math.isfinite(float(v)) for v in (*left, *right)):
        raise ValueError('Eye angles must be finite')
    values = [max(-25.,min(25.,float(left[0]))),max(-35.,min(35.,float(left[1]))),
              max(-25.,min(25.,float(right[0]))),max(-35.,min(35.,float(right[1])))]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Eye angles must be finite')
    return osc_string('/tracking/eye/LeftRightPitchYaw')+osc_string(',ffff')+struct.pack('>ffff',*values)


class EyeOutput:
    def __init__(self, port=9000):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.port = port
        self.sent = 0

    def send(self, angles):
        if not all(math.isfinite(float(v)) for v in angles):
            raise ValueError("Eye angles must be finite")
        pitch = max(-25., min(25., float(angles[0])))
        yaw = max(-35., min(35., float(angles[1])))
        self.socket.sendto(osc_packet(pitch, yaw), ("127.0.0.1", self.port))
        self.sent += 1

    def close(self):
        self.socket.close()

    def parameter(self, address, kind, value):
        self.socket.sendto(parameter_packet(address, kind, value), ('127.0.0.1', self.port))
        self.sent += 1

    def send_eyes(self, left, right):
        self.socket.sendto(osc_eyes_packet(left,right),("127.0.0.1",self.port))
        self.sent += 1


class AvatarMonitor:
    """Official /avatar/change notifications. Never steals an occupied OSC port."""
    def __init__(self, port=9001):
        self.avatar_id = None
        self.error = ''
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            self.socket.bind(('127.0.0.1', port))
            self.socket.setblocking(False)
        except OSError:
            self.socket.close()
            self.socket = None
            self.error = 'Porta OSC 9001 ocupada. Reações suspensas; olhar continua.'

    def poll(self):
        if self.socket:
            for _ in range(256):
                try:
                    data, _ = self.socket.recvfrom(65535)
                except BlockingIOError:
                    break
                try:
                    address, offset = read_string(data, 0)
                    tags, offset = read_string(data, offset)
                    if address == '/avatar/change' and tags == ',s':
                        value, _ = read_string(data, offset)
                        if value.startswith('avtr_') and len(value) <= 80:
                            self.avatar_id = value
                except (ValueError, UnicodeError):
                    continue
        return self.avatar_id

    def close(self):
        if self.socket:
            self.socket.close()


def read_string(data, offset):
    end = data.index(b'\0', offset)
    return data[offset:end].decode('utf-8'), (end+4) & ~3
