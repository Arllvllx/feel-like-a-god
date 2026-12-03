"""Delta-time driven HUD state, assembly, and repulsor shockwave effects."""

from dataclasses import dataclass, field
import math

from config import (
    ASSEMBLY_DURATION,
    CHARGING_SPREAD_RATIO,
    DISCHARGE_COOLDOWN,
    DISCHARGE_DURATION,
    FIST_HOLD_DURATION,
    PINCH_MAX_DURATION,
    PINCH_RELEASE_RATIO,
    PINCH_START_RATIO,
    PALETTES,
    PULL_RECTANGLE_CLOSE_RATIO,
    PULL_RECTANGLE_COOLDOWN,
    PULL_RECTANGLE_DURATION,
    PULL_RECTANGLE_MAX_GESTURE_TIME,
    PULL_RECTANGLE_MIN_SPEED,
    PULL_RECTANGLE_OPEN_RATIO,
    RING_BASE_SPEED,
    RING_CHARGE_SPEED,
    CLAP_COOLDOWN,
    CLAP_DISTANCE_RATIO,
    CLAP_MIN_APPROACH_SPEED,
    SPREAD_FULL_RATIO,
)


def lerp(start: float, end: float, amount: float) -> float:
    """Blend between two values, clamping the blend amount to 0..1."""
    amount = max(0.0, min(1.0, amount))
    return start + (end - start) * amount


def smooth_toward(current: float, target: float, speed: float, dt: float) -> float:
    """Frame-rate independent easing toward a target value."""
    blend = 1.0 - math.exp(-speed * dt)
    return lerp(current, target, blend)


@dataclass
class Shockwave:
    age: float = 0.0


@dataclass
class HudEffects:
    state: str = "STANDBY"
    charge_level: float = 0.0
    inner_angle: float = 0.0
    outer_angle: float = 0.0
    assembly_elapsed: float = 0.0
    elapsed: float = 0.0
    discharge_remaining: float = 0.0
    cooldown_remaining: float = 0.0
    pinch_started: float | None = None
    fist_started: float | None = None
    flash: float = 0.0
    shockwaves: list[Shockwave] = field(default_factory=list)

    def update(self, hand, dt: float) -> None:
        """Advance the gesture state and every animation by elapsed seconds."""
        dt = max(0.0, min(dt, 0.1))
        self.elapsed += dt
        self.assembly_elapsed = min(ASSEMBLY_DURATION, self.assembly_elapsed + dt)
        self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
        self.discharge_remaining = max(0.0, self.discharge_remaining - dt)
        self.flash = max(0.0, self.flash - dt * 2.5)

        target_charge = max(
            0.0,
            min(1.0, (hand.spread_ratio - 1.65) / (SPREAD_FULL_RATIO - 1.65)),
        )
        self.charge_level = smooth_toward(
            self.charge_level, target_charge, speed=5.0, dt=dt
        )

        charging = hand.spread_ratio >= CHARGING_SPREAD_RATIO
        speed = RING_BASE_SPEED + RING_CHARGE_SPEED * self.charge_level
        self.inner_angle = (self.inner_angle + speed * dt) % 360.0
        self.outer_angle = (self.outer_angle - speed * 0.62 * dt) % 360.0

        self._update_pinch(hand.pinch_distance)
        self._update_fist(hand.finger_count)
        if self.discharge_remaining > 0:
            self.state = "DISCHARGE"
        else:
            self.state = "CHARGING" if charging else "STANDBY"

        alive = []
        for wave in self.shockwaves:
            wave.age += dt
            if wave.age < DISCHARGE_DURATION * 1.8:
                alive.append(wave)
        self.shockwaves = alive

    def _update_pinch(self, pinch_distance: float) -> None:
        if pinch_distance <= PINCH_START_RATIO:
            if self.pinch_started is None:
                self.pinch_started = self.elapsed
        elif pinch_distance >= PINCH_RELEASE_RATIO and self.pinch_started is not None:
            pinch_duration = self.elapsed - self.pinch_started
            self.pinch_started = None
            if (
                pinch_duration <= PINCH_MAX_DURATION
                and self.cooldown_remaining <= 0
            ):
                self.trigger_discharge()

    def _update_fist(self, finger_count: int) -> None:
        if finger_count == 0:
            if self.fist_started is None:
                self.fist_started = self.elapsed
        elif finger_count >= 3 and self.fist_started is not None:
            if (
                self.elapsed - self.fist_started >= FIST_HOLD_DURATION
                and self.cooldown_remaining <= 0
            ):
                self.trigger_discharge()
            self.fist_started = None

    def trigger_discharge(self) -> None:
        self.discharge_remaining = DISCHARGE_DURATION
        self.cooldown_remaining = DISCHARGE_COOLDOWN
        self.flash = 1.0
        self.shockwaves.append(Shockwave())

    @property
    def assembly_progress(self) -> float:
        return min(1.0, self.assembly_elapsed / ASSEMBLY_DURATION)


@dataclass
class ClapPaletteSelector:
    """Cycle palettes when two tracked hands quickly clap together."""

    selected: int = 0
    previous_separation: float | None = None
    cooldown_remaining: float = 0.0

    def update(self, hands, dt: float) -> int:
        dt = max(0.0, min(dt, 0.1))
        self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
        if len(hands) != 2:
            self.previous_separation = None
            return self.selected

        first, second = hands
        average_palm_size = (first.palm_size + second.palm_size) / 2.0
        if average_palm_size <= 0:
            self.previous_separation = None
            return self.selected

        separation = math.dist(first.center, second.center) / average_palm_size
        if self.previous_separation is not None and dt > 0:
            approach_speed = (self.previous_separation - separation) / dt
            if (
                self.previous_separation > CLAP_DISTANCE_RATIO
                and separation <= CLAP_DISTANCE_RATIO
                and approach_speed >= CLAP_MIN_APPROACH_SPEED
                and self.cooldown_remaining <= 0
            ):
                self.selected = (self.selected + 1) % len(PALETTES)
                self.cooldown_remaining = CLAP_COOLDOWN

        self.previous_separation = separation
        return self.selected


@dataclass
class PullRectangleEffect:
    """Show a short-lived portal when two index fingertips pull apart."""

    elapsed: float = 0.0
    cooldown_remaining: float = 0.0
    close_started: float | None = None
    close_distance: float = 0.0
    endpoints: tuple[tuple[int, int], tuple[int, int]] | None = None
    palm_size: float = 0.0
    age: float = 0.0

    def update(self, hands, dt: float) -> None:
        dt = max(0.0, min(dt, 0.1))
        self.elapsed += dt
        self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
        if self.endpoints is not None:
            self.age += dt
            if self.age >= PULL_RECTANGLE_DURATION:
                self.endpoints = None

        if len(hands) != 2:
            self.close_started = None
            return

        first, second = sorted(hands, key=lambda hand: hand.center[0])
        first_tip = first.fingertips["index"]
        second_tip = second.fingertips["index"]
        average_palm_size = (first.palm_size + second.palm_size) / 2.0
        if average_palm_size <= 0:
            self.close_started = None
            return

        distance_ratio = math.dist(first_tip, second_tip) / average_palm_size
        if distance_ratio <= PULL_RECTANGLE_CLOSE_RATIO:
            if self.close_started is None:
                self.close_started = self.elapsed
                self.close_distance = distance_ratio
            return

        if self.close_started is not None:
            gesture_duration = self.elapsed - self.close_started
            distance_change = distance_ratio - self.close_distance
            pull_speed = distance_change / max(gesture_duration, 1e-6)
            if (
                PULL_RECTANGLE_OPEN_RATIO <= distance_ratio
                and gesture_duration <= PULL_RECTANGLE_MAX_GESTURE_TIME
                and pull_speed >= PULL_RECTANGLE_MIN_SPEED
                and self.cooldown_remaining <= 0
            ):
                self.endpoints = (first_tip, second_tip)
                self.palm_size = average_palm_size
                self.age = 0.0
                self.cooldown_remaining = PULL_RECTANGLE_COOLDOWN
            self.close_started = None

    @property
    def visible(self) -> bool:
        return self.endpoints is not None and self.age < PULL_RECTANGLE_DURATION

    @property
    def opacity(self) -> float:
        if not self.visible:
            return 0.0
        fade_in = min(1.0, self.age / 0.16)
        fade_out = min(1.0, (PULL_RECTANGLE_DURATION - self.age) / 0.3)
        return min(fade_in, fade_out)
