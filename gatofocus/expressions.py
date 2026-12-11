"""Camera-free facial animation estimated from visible scene cues, or chosen manually.

The vision model supplies visible geometry/coefficients. This controller makes
explicit, limited reaction choices; it does not infer the user's actual emotion.
"""
import re
import time
from .gestures import GestureDebouncer

EXPRESSIONS = {'neutral': 'Neutro', 'smile': 'Sorriso', 'surprised': 'Surpresa',
               'sad': 'Triste', 'blink': 'Piscar', 'heart': 'Carinho / coração',
               'eye_roll': 'Deboche · giro dos olhos', 'angry': 'Bravo',
               'shy': 'Tímido · olhar de lado', 'curious': 'Curioso'}
NEUTRAL = {**{name: 0. for name in ('JawOpen','MouthCornerPullLeft','MouthCornerPullRight',
    'SmileFrownLeft','SmileFrownRight','MouthFrownLeft','MouthFrownRight',
    'BrowInnerUpLeft','BrowInnerUpRight','BrowOuterUpLeft','BrowOuterUpRight',
    'BrowLowererLeft','BrowLowererRight','EyeWideLeft','EyeWideRight',
    'EyeSquintLeft','EyeSquintRight','MouthPressLeft','MouthPressRight')},
    'EyeLidLeft': .75, 'EyeLidRight': .75, 'EyeLid': .75,
    **{k:0. for k in ('EyeLeftX','EyeLeftY','EyeRightX','EyeRightY','EyeX','EyeY')}}


def estimated_face(expression, intensity=.75):
    values = dict(NEUTRAL)
    level = max(0., min(1., float(intensity)))
    if expression in ('smile', 'heart', 'shy'):
        for side in ('Left', 'Right'):
            values['MouthCornerPull'+side] = level
            values['SmileFrown'+side] = level
            values['BrowOuterUp'+side] = .18*level
            values['EyeSquint'+side] = .18*level
        values['JawOpen'] = .12*level
    elif expression == 'surprised':
        values['JawOpen'] = .7*level
        for side in ('Left', 'Right'):
            values['BrowInnerUp'+side] = level
            values['EyeWide'+side] = level
            values['EyeLid'+side] = .75+.25*level
    elif expression == 'sad':
        for side in ('Left', 'Right'):
            values['MouthFrown'+side] = .6*level
            values['SmileFrown'+side] = -.6*level
            values['BrowInnerUp'+side] = .4*level
    elif expression == 'blink':
        values['EyeLidLeft'] = values['EyeLidRight'] = 0.
    elif expression in ('angry', 'eye_roll'):
        for side in ('Left', 'Right'):
            values['BrowLowerer'+side] = .8*level
            values['EyeSquint'+side] = .3*level
            values['MouthPress'+side] = .45*level
            values['SmileFrown'+side] = -.25*level
    elif expression == 'curious':
        values['BrowOuterUpLeft'] = .6*level
        values['BrowInnerUpLeft'] = .35*level
    values['EyeLid']=(values['EyeLidLeft']+values['EyeLidRight'])/2
    return values


def gaze_channels(left, right):
    def clip(v): return max(-1., min(1., float(v)))
    values={}
    for side,angles in (('Left',left),('Right',right)):
        values['Eye'+side+'X']=clip(angles[1]/35.)
        values['Eye'+side+'Y']=clip(-angles[0]/25.)
    values['EyeX']=(values['EyeLeftX']+values['EyeRightX'])/2
    values['EyeY']=(values['EyeLeftY']+values['EyeRightY'])/2
    return values


def scene_expression(face, gesture):
    if gesture == 'heart' or gesture == 'love': return 'heart', 'Gesto de carinho visível'
    if gesture in ('peace', 'open_palm', 'thumb_up'): return 'smile', 'Gesto amigável visível'
    if gesture == 'thumb_down': return 'sad', 'Polegar para baixo visível'
    shapes = face.get('blendshapes', {}) if face else {}
    if min(shapes.get('browDownLeft', 0), shapes.get('browDownRight', 0)) > .5:
        return 'angry', 'Sobrancelhas franzidas no alvo'
    if shapes.get('jawOpen', 0) > .5 and max(shapes.get('eyeWideLeft', 0), shapes.get('eyeWideRight', 0), shapes.get('browInnerUp', 0)) > .28:
        return 'surprised', 'Boca aberta e olhos/sobrancelhas elevados no alvo'
    if (shapes.get('mouthSmileLeft', 0)+shapes.get('mouthSmileRight', 0))/2 > .42:
        return 'smile', 'Sorriso detectado no alvo'
    if (shapes.get('mouthFrownLeft', 0)+shapes.get('mouthFrownRight', 0))/2 > .48:
        return 'sad', 'Cantos da boca abaixados no alvo'
    return 'neutral', 'Sem pista visual suficiente; expressão neutra'


class ExpressionDecision:
    def __init__(self):
        self.stable = GestureDebouncer(dwell=.4, release=.6)
        self.source = None
        self.active_reason = ''

    def update(self, face, gesture, person, now):
        if person != self.source:
            self.source = person
            self.stable = GestureDebouncer(dwell=.4, release=.6)
        name, reason = scene_expression(face, gesture)
        active = self.stable.update(name if name != 'neutral' else None, now)
        if active == name: self.active_reason = reason
        return (active or 'neutral'), (self.active_reason if active else reason)


def face_routes(parameters):
    """Use only catalogued float or binary VRCFaceTracking v2 channels.

    No guesswork for arbitrary Int expression menus. Custom menus remain explicit.
    Ambiguous prefixes are deliberately left for the mapping editor.
    """
    routes = {}
    for channel in NEUTRAL:
        groups = {}
        for name, spec in parameters.items():
            match = re.search(r'(?:^|/)(v2/'+re.escape(channel)+r')(Negative|1|2|4|8|16|32|64|128)?$', name)
            if not match: continue
            suffix = match.group(2)
            if not suffix and spec.get('type') == 'Float': groups.setdefault(name, []).append((spec, None))
            elif suffix and spec.get('type') == 'Bool': groups.setdefault(name[:-len(suffix)], []).append((spec, suffix))
        if len(groups) == 1: routes[channel] = next(iter(groups.values()))
    return routes


def routed_values(routes, values):
    result = {}
    for channel, specs in routes.items():
        value = values.get(channel, NEUTRAL[channel])
        bits = [int(suffix) for _, suffix in specs if suffix and suffix != 'Negative']
        maximum = sum(set(bits))
        magnitude = round(abs(value)*maximum)
        for spec, suffix in specs:
            out = value if suffix is None else (value < 0 and magnitude > 0 if suffix == 'Negative' else bool(magnitude & int(suffix)))
            result[spec['address']] = (spec['type'], out)
    return result


def tracking_flags(parameters):
    return {spec['address']: ('Bool', True) for name, spec in parameters.items()
            if spec.get('type') == 'Bool' and re.fullmatch(r'(?:(?:VF\d+_)|(?:FT/))?(EyeTrackingActive|LipTrackingActive)', name)}


class EstimatedFaceOutput:
    def __init__(self, output):
        self.output = output
        self.previous = {}
        self.neutral = {}
        self.current = dict(NEUTRAL)
        self.last = 0.

    def apply(self, routes, expression, intensity, now=None, flags=None, gaze=None):
        now = time.monotonic() if now is None else now
        if now-self.last < .05: return
        goal = estimated_face(expression, intensity)
        alpha = min(1., max(.05, (now-self.last)/.18))
        self.last = now
        self.current = {k: self.current[k]+alpha*(v-self.current[k]) for k,v in goal.items()}
        # Gaze is already stabilized together with the official OSC eye output.
        self.current.update(gaze or {})
        values = routed_values(routes, self.current)
        self.neutral.update(routed_values(routes, NEUTRAL))
        if routes:
            values.update(flags or {})
            self.neutral.update({key: ('Bool', False) for key in (flags or {})})
        for address in self.previous.keys()-values.keys():
            kind, value = self.neutral[address]
            self.output.parameter(address, kind, value)
        for address, (kind, value) in values.items():
            if kind == 'Bool' and self.previous.get(address) == (kind, value): continue
            self.output.parameter(address, kind, value)
        self.previous = values

    def clear(self, send=True):
        if send:
            for address in self.previous:
                kind, value = self.neutral[address]
                self.output.parameter(address, kind, value)
        self.previous.clear()
        self.neutral.clear()
        self.current = dict(NEUTRAL)
        self.last = 0.
