"""Behaviour of the desktop cat.

This module knows nothing about Qt: it is given the time step, the pointer
position and the screen bounds, and tells which sprite to show where. That
keeps it testable on its own.
"""
import math
import random as _random

# Screen coordinates have positive Y pointing down.
DIRECTIONS = (
    (0, "right"), (45, "down-right"), (67.5, "south-southeast"),
    (90, "down"), (112.5, "south-southwest"), (135, "down-left"),
    (180, "left"), (225, "up-left"), (247.5, "north-northwest"),
    (270, "up"), (292.5, "north-northeast"), (315, "up-right"),
)

# Frame durations of the reactions to a click, in seconds
REACTIONS = {
    "swipe": (0.10, 0.10, 0.15, 0.08, 0.08, 0.09, 0.12, 0.16),
    "tumble": (0.11, 0.10, 0.22, 0.14, 0.10, 0.10, 0.24, 0.16),
    "roll": (0.10, 0.12, 0.13, 0.12, 0.22, 0.12, 0.12, 0.15),
    "jump": (0.09, 0.10, 0.13, 0.09, 0.15, 0.09, 0.12, 0.13),
}

# Ambient animations use their own timing; click reactions stay separate.
AMBIENT_DURATIONS = {
    "sleep-ear": (0.12, 0.09, 0.18, 0.13, 0.14),
    "stretch": (0.13, 0.13, 0.13, 0.15, 0.15, 0.15, 0.16, 0.22, 0.15, 0.13, 0.12, 0.14),
    "turn": (0.055,) * 8,
    "happy-pet": (0.15, 0.15, 0.13, 0.18, 0.18, 0.18, 0.16, 0.22),
}
HUNT_STALK_SECONDS = 0.44
HUNT_WAIT_SECONDS = 1.4
POUNCE_DURATIONS = (0.075, 0.075, 0.09, 0.09, 0.08, 0.10, 0.15)
HUNT_PAUSE = 0.75
AMBIENT_COOLDOWN = 6.0

# Number of frames of every sprite
SPRITES = {"groom": 8, "sleep": 2, "sad": 2, "held": 2, "pet": 8}
SPRITES.update({name: 4 for _, name in DIRECTIONS})
SPRITES.update({name: len(frames) for name, frames in REACTIONS.items()})
SPRITES.update({name: len(frames) for name, frames in AMBIENT_DURATIONS.items()})
SPRITES["hunt"] = 14

# The cat was drawn for this size; distances below are given for it
BASE_SIZE = 128

SPEED = 340
STOP_DISTANCE = 60
WAKE_MARGIN = 28
GROOM_FPS = 4
GROOM_LOOPS = 2
SLEEP_FPS = 1.6
REACTION_END_HOLD = 1.0
SHAKE_RADIUS = 72
SHAKE_DISTANCE = 15
SHAKE_HEIGHT = 28
SHAKE_WINDOW = 1.1
SHAKE_STROKES = 4
FLEE_SECONDS = 0.65
SAD_SECONDS = 2.5
SULK_SETTLE_ORDER = (3, 2, 1, 0)
SULK_OPEN_EYE_FRAME = 3
SULK_FRAME_SECONDS = 0.15
PET_FRAME_SECONDS = 0.18
# Frames 2-4 of the petting play twice: the hand strokes the cat again
PET_FRAME_ORDER = (0, 1, 2, 3, 4, 2, 3, 4, 5, 6, 7)
AVOID_SECONDS = 60
AVOID_DISTANCE = 175
FLEE_SPEED = 440
PICK_UP_DELAY = 0.32
HELD_OFFSET = 28
THROW_GRAVITY = 1350
THROW_DROP = 105
THROW_MAX_SPEED_X = 840
THROW_MAX_SPEED_UP = 490
THROW_MAX_SPEED_DOWN = 340
LAND_SOFT_DELAY = 0.35
# Longest time step; a longer one would make the cat jump after a stall
MAX_STEP = 0.05


def _angle_difference(a, b):
    return abs((a - b + 180) % 360 - 180)


def direction_for(dx, dy):
    angle = math.degrees(math.atan2(dy, dx)) % 360
    return min(DIRECTIONS, key=lambda item: _angle_difference(angle, item[0]))[1]


def _clamp(value, low, high):
    return min(high, max(low, value))


class CatBrain:
    """The cat's state machine.

    size          size of a sprite on the screen in pixels
    stop_distance how far from the pointer the cat sits down, in pixels;
                  by default it grows with the cat
    x, y          where the cat starts
    bounds_at     function (x, y) returning (left, top, right, bottom): the
                  area the center of the cat may be in on that screen
    choice        picks one item of a list, replaceable in tests
    """

    def __init__(self, size, x, y, bounds_at, stop_distance=None, choice=_random.choice,
                 *, ambient_animations=True):
        # All distances and speeds grow with the cat
        self._k = size / BASE_SIZE
        self._stop_distance = STOP_DISTANCE * self._k if stop_distance is None else stop_distance
        self._bounds_at = bounds_at
        self._choice = choice

        self.x = x
        self.y = y
        self.state = "run"
        self.sprite = "right"
        self.frame = 0

        self._direction = "right"
        self._facing_left = False
        self._phase = 0.0
        self._rest_time = 0.0
        self._reaction = ""
        self._reaction_time = 0.0
        self._last_reaction = ""
        self._avoid_time = 0.0
        self._pet_time = 0.0
        self._escape_angle = None
        self._last_escape_angle = None
        self.pressing = False
        self._press_time = 0.0
        self._drag_x = 0.0
        self._drag_y = 0.0
        self._velocity_x = 0.0
        self._velocity_y = 0.0
        self._throw_time = 0.0
        self._throw_streak = 0
        self._throw_floor = 0.0
        self._reset_shake(None)
        self._ambient_enabled = ambient_animations
        self._ambient_time = 0.0
        self._ambient_mirror = False
        self._ambient_cooldown = 0.0
        self._ear_cooldown = 0.0
        self._cursor_sample = None
        self._still_time = 0.0
        self._run_time = 0.0
        self._turn_heading = None
        self._turn_grace = 0.0
        self._hunt_cursor = (x, y)
        self._pounce_origin = (x, y)
        self._pounce_target = (x, y)

    @property
    def mirrored(self):
        """Grooming and sleeping are drawn facing right."""
        if self.state in AMBIENT_DURATIONS or self.state in ("hunt", "pounce"):
            return self._ambient_mirror
        if self.state == "sulk-sleep":
            return self.sprite != "sad" and self._facing_left
        return self.state in ("groom", "sleep") and self._facing_left

    def _show(self, sprite, frame):
        self.sprite = sprite
        self.frame = frame

    def _reset_shake(self, cursor):
        self._shake_origin = cursor
        self._shake_extreme = cursor[0] if cursor else 0
        self._shake_direction = 0
        self._shake_strokes = 0
        self._shake_time = 0.0

    def _cursor_shook(self, cursor, distance, dt):
        """Four quick horizontal strokes of the pointer next to the cat scare it."""
        if distance > SHAKE_RADIUS * self._k:
            self._reset_shake(None)
            return False
        self._shake_time += dt
        if (self._shake_origin is None or self._shake_time > SHAKE_WINDOW
                or abs(cursor[1] - self._shake_origin[1]) > SHAKE_HEIGHT * self._k):
            self._reset_shake(cursor)
            return False

        displacement = cursor[0] - self._shake_extreme
        if self._shake_direction and displacement * self._shake_direction >= 0:
            self._shake_extreme = cursor[0]
        elif abs(displacement) >= SHAKE_DISTANCE * self._k:
            self._shake_direction = 1 if displacement > 0 else -1
            self._shake_extreme = cursor[0]
            self._shake_strokes += 1
        return self._shake_strokes >= SHAKE_STROKES

    def _flee(self, cursor, dt):
        """One step away from the pointer. False when there is nowhere to go."""
        left, top, right, bottom = self._bounds_at(self.x, self.y)
        cursor_distance = (self.x - cursor[0]) ** 2 + (self.y - cursor[1]) ** 2
        step = FLEE_SPEED * self._k * dt
        options = {}
        for angle, _ in DIRECTIONS:
            radians = math.radians(angle)
            x = _clamp(self.x + step * math.cos(radians), left, right)
            y = _clamp(self.y + step * math.sin(radians), top, bottom)
            distance = (x - cursor[0]) ** 2 + (y - cursor[1]) ** 2
            if distance > cursor_distance and math.hypot(x - self.x, y - self.y) > step / 2:
                options[angle] = (distance, x, y)
        if not options:
            self._escape_angle = None
            return False

        if self._escape_angle not in options:
            farthest = max(option[0] for option in options.values())
            min_gain = (farthest - cursor_distance) * 0.35
            safe = [angle for angle, option in options.items()
                    if option[0] - cursor_distance >= min_gain]
            # Prefer a direction other than the previous one
            if self._last_escape_angle is None:
                alternatives = safe
            else:
                alternatives = [angle for angle in safe
                                if _angle_difference(angle, self._last_escape_angle) >= 45]
            self._escape_angle = self._choice(alternatives or safe)
            self._last_escape_angle = self._escape_angle

        _, x, y = options[self._escape_angle]
        self._direction = direction_for(x - self.x, y - self.y)
        self.x = x
        self.y = y
        self._phase = (self._phase + dt * 15) % 4
        self._show(self._direction, int(self._phase))
        return True

    def _follow_held_cursor(self, cursor, dt):
        if dt > 0:
            self._velocity_x = self._velocity_x * 0.65 + (cursor[0] - self._drag_x) / dt * 0.35
            self._velocity_y = self._velocity_y * 0.65 + (cursor[1] - self._drag_y) / dt * 0.35
        self._drag_x, self._drag_y = cursor
        # The cat hangs by the scruff of its neck
        self.x = cursor[0]
        self.y = cursor[1] + HELD_OFFSET * self._k
        time = max(0.0, self._press_time - PICK_UP_DELAY)
        self._show("held", int(time * 5) % SPRITES["held"])

    def _update_throw(self, dt):
        self._throw_time += dt
        if self.state == "thrown":
            left, top, right, _ = self._bounds_at(self.x, self.y)
            self._velocity_y += THROW_GRAVITY * self._k * dt
            next_x = self.x + self._velocity_x * dt
            next_y = self.y + self._velocity_y * dt
            self.x = _clamp(next_x, left, right)
            self.y = min(self._throw_floor, max(top, next_y))
            self._show("tumble", 4 + min(1, int(self._throw_time * 7)))
            if next_y >= self._throw_floor and self._velocity_y >= 0:
                self.state = "landed"
                self._throw_time = 0.0
                self._show("tumble", 6)
        elif self._throw_time >= LAND_SOFT_DELAY:
            self.state = "sulk-sleep" if self._throw_streak >= 2 else "avoid"
            self._avoid_time = 0.0 if self.state == "sulk-sleep" else FLEE_SECONDS
            self._escape_angle = None
            self._show("sad", 0)
        else:
            self._show("tumble", 6 + int(self._throw_time >= 0.24))

    def _start_ambient(self, name, mirrored=None):
        self.state = name
        self._ambient_time = 0.0
        self._ambient_mirror = self._facing_left if mirrored is None else mirrored
        self._show(name, 0)

    def _move_toward(self, cursor, step, separation=0):
        dx, dy = cursor[0] - self.x, cursor[1] - self.y
        distance = math.hypot(dx, dy)
        step = min(step, distance - separation)
        if step > 0:
            left, top, right, bottom = self._bounds_at(self.x, self.y)
            self.x = _clamp(self.x + dx * step / distance, left, right)
            self.y = _clamp(self.y + dy * step / distance, top, bottom)

    def _tick_ambient(self, dt, cursor):
        if self.state == "hunt":
            self._ambient_time += dt
            movement = math.dist(cursor, self._hunt_cursor)
            if movement >= 11 * self._k:
                if movement > 120 * self._k or math.dist(cursor, (self.x, self.y)) > 190 * self._k:
                    # Lost interest
                    self._end_ambient()
                    return False
                else:
                    self.state = "pounce"
                    self._ambient_time = 0.0
                    self._pounce_origin = (self.x, self.y)
                    self._pounce_target = self._hunt_cursor
                    self._show("hunt", 7)
                return True
            if self._ambient_time < HUNT_STALK_SECONDS:
                self._move_toward(self._hunt_cursor, 46 * self._k * dt, 26 * self._k)
                frame = min(3, int(self._ambient_time / HUNT_STALK_SECONDS * 4))
            elif self._ambient_time < HUNT_STALK_SECONDS + HUNT_WAIT_SECONDS:
                frame = 4 + int((self._ambient_time - HUNT_STALK_SECONDS) * 8) % 3
            else:
                # Waited in vain
                self._end_ambient()
                return False
            self._show("hunt", frame)
            return True

        if self.state == "pounce":
            self._ambient_time += dt
            remaining = self._ambient_time
            for index, duration in enumerate(POUNCE_DURATIONS):
                if remaining < duration:
                    progress = _clamp((self._ambient_time - 0.075) / 0.335, 0, 1)
                    x, y = self._pounce_origin
                    tx, ty = self._pounce_target
                    left, top, right, bottom = self._bounds_at(x, y)
                    self.x = _clamp(x + (tx - x) * progress, left, right)
                    self.y = _clamp(y + (ty - y) * progress - 22 * self._k * 4 * progress * (1-progress), top, bottom)
                    self._show("hunt", 7 + index)
                    return True
                remaining -= duration
            self._end_ambient()
            return False

        name = self.state
        if name not in AMBIENT_DURATIONS:
            return False
        self._ambient_time += dt
        remaining = self._ambient_time
        for index, duration in enumerate(AMBIENT_DURATIONS[name]):
            if remaining < duration:
                self._show(name, index)
                return True
            remaining -= duration
        if name == "sleep-ear":
            self.state = "sleep"
            self._show("sleep", 0)
        elif name in ("turn", "stretch"):
            self.state = "run"
            self._run_time = 0.0
            self._turn_heading = None
            self._turn_grace = 0.0
        else:
            self._end_ambient()
        return False

    def _end_ambient(self):
        """Back to grooming, with a pause before the next ambient animation."""
        self.state = "groom"
        self._rest_time = 0.0
        self._ambient_cooldown = AMBIENT_COOLDOWN
        self._show("groom", 0)

    def _ambient_event(self, dt, cursor, dx, dy, distance):
        self._ambient_cooldown = max(0.0, self._ambient_cooldown - dt)
        self._ear_cooldown = max(0.0, self._ear_cooldown - dt)
        previous = self._cursor_sample
        self._cursor_sample = cursor
        speed = math.dist(previous, cursor) / dt if previous is not None and dt > 0 else 0.0
        self._still_time = self._still_time + dt if speed <= 5 * self._k else 0.0
        if self._tick_ambient(dt, cursor):
            return True

        if self.state == "sleep":
            wake = self._stop_distance + WAKE_MARGIN * self._k
            asleep = self._rest_time - SPRITES["groom"] * GROOM_LOOPS / GROOM_FPS
            if distance > wake and asleep >= 10:
                self._start_ambient("stretch", dx < 0)
                return True
            if distance <= wake and 20 * self._k <= speed and self._ear_cooldown == 0:
                self._ear_cooldown = 4.0
                self._start_ambient("sleep-ear")
                return True

        if self.state == "groom" and self._ambient_cooldown == 0:
            if self._still_time >= HUNT_PAUSE and 24 * self._k <= distance <= self._stop_distance + 14 * self._k:
                self._hunt_cursor = cursor
                self._start_ambient("hunt", dx < 0)
                return True

        if self.state == "run" or (self.state == "groom" and self._turn_grace > 0):
            target = math.degrees(math.atan2(dy, dx))
            if self._turn_heading is None:
                self._turn_heading = target
            heading = self._turn_heading
            if (self._run_time >= 0.10 and distance > self._stop_distance + 8 * self._k
                    and _angle_difference(heading, target) >= 110):
                self._start_ambient("turn", math.cos(math.radians(heading)) < 0)
                return True
            if self.state == "run" and distance > self._stop_distance:
                self._run_time += dt
                self._turn_grace = 0.24
                # Use a recent running heading, so a sweep past the cat over
                # several samples still counts as a reversal.
                change = (target - heading + 180) % 360 - 180
                self._turn_heading += _clamp(change, -220 * dt, 220 * dt)
            else:
                self._turn_grace -= dt
        else:
            self._run_time = 0.0
            self._turn_heading = None
            self._turn_grace = 0.0
        return False

    def _tick_sulk_sleep(self, dt, hovered):
        self._avoid_time += dt
        if self._avoid_time < SAD_SECONDS:
            self._show("sad", int(self._avoid_time % 2.4 >= 2.25))
            return
        time = self._avoid_time - SAD_SECONDS
        settle = int(time / SULK_FRAME_SECONDS)
        if settle < len(SULK_SETTLE_ORDER):
            self._show("stretch", SULK_SETTLE_ORDER[settle])
            return
        time -= len(SULK_SETTLE_ORDER) * SULK_FRAME_SECONDS
        if hovered:
            self._show("sleep-ear", SULK_OPEN_EYE_FRAME)
        else:
            self._show("sleep", int(time * SLEEP_FPS) % SPRITES["sleep"])

    def tick(self, dt, cursor, *, hovered=False):
        """Advances the cat by dt seconds; cursor is (x, y)."""
        dt = min(dt, MAX_STEP)

        if self.pressing:
            self._press_time += dt
            if self._press_time >= PICK_UP_DELAY:
                if self.state != "held":
                    self.state = "held"
                    self._reset_shake(None)
                self._follow_held_cursor(cursor, dt)
            return
        if self.state in ("thrown", "landed"):
            self._update_throw(dt)
            return
        if self.state == "sulk-sleep":
            self._tick_sulk_sleep(dt, hovered)
            return
        if self.state == "pet":
            self._pet_time += dt
            frame = int(self._pet_time / PET_FRAME_SECONDS)
            if frame < len(PET_FRAME_ORDER):
                self._show("pet", PET_FRAME_ORDER[frame])
                return
            self.state = "run"

        dx = cursor[0] - self.x
        dy = cursor[1] - self.y
        distance = math.hypot(dx, dy)

        if self.state != "avoid" and self._cursor_shook(cursor, distance, dt):
            self.state = "avoid"
            self._avoid_time = 0.0
            self._escape_angle = None
            self._reset_shake(None)

        if self.state == "avoid":
            self._avoid_time += dt
            avoid_start = FLEE_SECONDS + SAD_SECONDS
            if self._avoid_time < avoid_start + AVOID_SECONDS:
                should_flee = self._avoid_time < FLEE_SECONDS or (
                    self._avoid_time >= avoid_start and distance < AVOID_DISTANCE * self._k)
                if not should_flee:
                    self._escape_angle = None
                if not should_flee or not self._flee(cursor, dt):
                    # The sad cat blinks now and then
                    self._show("sad", int(self._avoid_time % 2.4 >= 2.25))
                return
            self.state = "run"
            self._throw_streak = 0

        if self.state == "reaction":
            self._reaction_time += dt
            durations = REACTIONS[self._reaction]
            remaining = self._reaction_time
            for frame, duration in enumerate(durations):
                if remaining < duration:
                    self._show(self._reaction, frame)
                    return
                remaining -= duration
            if remaining < REACTION_END_HOLD:
                self._show(self._reaction, len(durations) - 1)
                return
            self.state = "run"

        if self._ambient_enabled and self._ambient_event(dt, cursor, dx, dy, distance):
            return

        stop_distance = self._stop_distance
        if self.state != "run" and distance > stop_distance + WAKE_MARGIN * self._k:
            self.state = "run"

        if self.state == "run":
            remaining = distance - stop_distance
            step = min(SPEED * self._k * dt, max(0.0, remaining))
            if step > 0:
                self._direction = direction_for(dx, dy)
                if abs(dx) > 4 * self._k:
                    self._facing_left = dx < 0
                self.x += dx / distance * step
                self.y += dy / distance * step

            # Stop on the tick that reaches the target radius. Recomputing
            # the distance on the next tick can leave it just above the limit.
            if step >= remaining:
                self.state = "groom"
                self._rest_time = 0.0
                self._show("groom", 0)
            else:
                self._phase = (self._phase + dt * 12) % 4
                self._show(self._direction, int(self._phase))
        else:
            self._rest_time += dt
            groom_duration = SPRITES["groom"] * GROOM_LOOPS / GROOM_FPS
            if self._rest_time >= groom_duration:
                self.state = "sleep"
                self._show("sleep",
                           int((self._rest_time - groom_duration) * SLEEP_FPS) % SPRITES["sleep"])
            else:
                self._show(self.state, int(self._rest_time * GROOM_FPS) % SPRITES["groom"])

    def press(self, cursor):
        """The left mouse button went down on the cat."""
        if self.state in ("thrown", "landed", "pet", "happy-pet"):
            return
        self.pressing = True
        self._press_time = 0.0
        self._drag_x, self._drag_y = cursor
        self._velocity_x = 0.0
        self._velocity_y = 0.0

    def release(self, cursor):
        """The button pressed on the cat was released."""
        if not self.pressing:
            return
        self.pressing = False

        if self.state == "held":
            # Held long enough to be picked up: throw the cat
            if cursor[0] != self._drag_x or cursor[1] != self._drag_y:
                self._follow_held_cursor(cursor, 0.016)
            _, top, _, bottom = self._bounds_at(self.x, self.y)
            self._velocity_x = _clamp(self._velocity_x,
                                      -THROW_MAX_SPEED_X * self._k, THROW_MAX_SPEED_X * self._k)
            self._velocity_y = _clamp(self._velocity_y,
                                      -THROW_MAX_SPEED_UP * self._k, THROW_MAX_SPEED_DOWN * self._k)
            self._throw_floor = _clamp(self.y + THROW_DROP * self._k, top, bottom)
            self._throw_time = 0.0
            self._throw_streak += 1
            self.state = "thrown"
            self._show("tumble", 4)
            return

        if self.state == "sulk-sleep" and self.sprite != "sad":
            self._throw_streak = 0
            self._avoid_time = 0.0
            self._reset_shake(None)
            self._start_ambient("stretch")
            return
        if self.state in ("avoid", "sulk-sleep"):
            # Stroking the sad cat makes up with it; a fleeing cat ignores the click
            if self.sprite == "sad":
                self._throw_streak = 0
                self.state = "pet"
                self._pet_time = 0.0
                self._avoid_time = 0.0
                self._escape_angle = None
                self._reset_shake(None)
                self._show("pet", 0)
            return
        if (self._ambient_enabled and self.state == "groom"
                and abs(cursor[0] - self.x) < 34 * self._k
                and cursor[1] < self.y - 3 * self._k):
            self._start_ambient("happy-pet")
            return
        # A short click starts a reaction
        if self.state == "reaction" and self._reaction_time < sum(REACTIONS[self._reaction]):
            return
        self._reaction = self._choice([name for name in REACTIONS if name != self._last_reaction])
        self._last_reaction = self._reaction
        self._reaction_time = 0.0
        self.state = "reaction"
        self._show(self._reaction, 0)
