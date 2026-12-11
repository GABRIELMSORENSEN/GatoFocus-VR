"""Stable bounded eye motion and short expressive trajectories, in degrees.

This is animation, not a measurement of the user's eyes. No random jitter is added.
"""
import math
import numpy as np


class EyeMotion:
    def __init__(self, dimensions=2, deadband=.4, speed=240., acceleration=1800.):
        self.current = np.zeros(dimensions, dtype=float)
        self.velocity = np.zeros(dimensions, dtype=float)
        self.goal = None
        self.last = None
        self.deadband, self.speed, self.acceleration = deadband, speed, acceleration

    def update(self, goal, now, smooth=.07):
        goal = np.asarray(goal, dtype=float)
        if goal.shape != self.current.shape or not np.isfinite(goal).all():
            raise ValueError('Eye target must contain finite angle pairs')
        limits = np.tile([25., 35.], len(goal)//2)
        goal = np.clip(goal, -limits, limits)
        dt = 1/30 if self.last is None else max(.001, min(.07, now-self.last))
        self.last = now
        if self.goal is None: self.goal = goal.copy()
        for i in range(0, len(goal), 2):
            if np.linalg.norm(goal[i:i+2]-self.goal[i:i+2]) > self.deadband:
                self.goal[i:i+2] = goal[i:i+2]
        difference = self.goal-self.current
        tau = max(.045, min(.25, smooth)) * (1.5 if np.max(np.abs(difference)) < 2 else 1.)
        desired = np.clip(difference/tau, -self.speed, self.speed)
        self.velocity += np.clip(desired-self.velocity, -self.acceleration*dt, self.acceleration*dt)
        step = self.velocity*dt
        crossed = (step*difference >= 0) & (np.abs(step) >= np.abs(difference))
        step[crossed] = difference[crossed]
        self.velocity[crossed] = 0
        self.current = np.clip(self.current+step, -limits, limits)
        return self.current.copy()

    def reset(self):
        self.current[:] = 0
        self.velocity[:] = 0
        self.goal = self.last = None


def expressive_offset(expression, elapsed, intensity=.75):
    """Pitch positive down; yaw positive right, following VRChat OSC conventions."""
    level = float(np.clip(intensity, 0, 1))
    if expression == 'eye_roll':
        if elapsed < 0 or elapsed > 2.:
            return np.zeros(2)
        # Ease into an upward arc, sweep sideways and return to the tracked target.
        phase = elapsed/2.
        envelope = math.sin(math.pi*phase)**2
        return np.array([-15.*envelope, 13.*math.sin(2*math.pi*phase)*envelope])*level
    offsets = {'sad': (7., 0.), 'shy': (5., -8.), 'curious': (-2., 4.),
               'angry': (1., 0.), 'smile': (0., 0.), 'surprised': (-2., 0.)}
    ramp = min(1., max(0., elapsed/.35))
    return np.asarray(offsets.get(expression, (0., 0.)))*level*ramp
