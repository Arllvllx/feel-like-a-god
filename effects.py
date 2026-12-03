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
    PALETTE_POSE_HOLD,
    RING_BASE_SPEED,
    RING_CHARGE_SPEED,
    SNAP_COOLDOWN,
    SNAP_MAX_DURATION,
    SNAP_RELEASE_RATIO,
    SNAP_START_RATIO,
    SNAP_WAVE_DURATION,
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
    kind: str = "blast"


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
    snap_started: float | None = None
    snap_cooldown_remaining: float = 0.0
    fist_started: float | None = None
    flash: float = 0.0
    shockwaves: list[Shockwave] = field(default_factory=list)

    def update(self, hand, dt: float) -> None:
        """Advance the gesture state and every animation by elapsed seconds."""
        dt = max(0.0, min(dt, 0.1))
        self.elapsed += dt
        self.assembly_elapsed = min(ASSEMBLY_DURATION, self.assembly_elapsed + dt)
        self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
        self.snap_cooldown_remaining = max(0.0, self.snap_cooldown_remaining - dt)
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
        self._update_snap(hand.snap_distance)
        self._update_fist(hand.finger_count)
        if self.discharge_remaining > 0:
            self.state = "DISCHARGE"
        else:
            self.state = "CHARGING" if charging else "STANDBY"

        alive = []
        for wave in self.shockwaves:
            wave.age += dt
            lifetime = SNAP_WAVE_DURATION if wave.kind == "snap" else DISCHARGE_DURATION * 1.8
            if wave.age < lifetime:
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

    def _update_snap(self, snap_distance: float) -> None:
        if snap_distance <= SNAP_START_RATIO:
            if self.snap_started is None:
                self.snap_started = self.elapsed
        elif snap_distance >= SNAP_RELEASE_RATIO and self.snap_started is not None:
            snap_duration = self.elapsed - self.snap_started
            self.snap_started = None
            if (
                snap_duration <= SNAP_MAX_DURATION
                and self.snap_cooldown_remaining <= 0
                and self.discharge_remaining <= 0
            ):
                self.trigger_snap()

    def trigger_discharge(self) -> None:
        self.discharge_remaining = DISCHARGE_DURATION
        self.cooldown_remaining = DISCHARGE_COOLDOWN
        self.flash = 1.0
        self.shockwaves.append(Shockwave())

    def trigger_snap(self) -> None:
        self.snap_cooldown_remaining = SNAP_COOLDOWN
        self.flash = max(self.flash, 0.25)
        self.shockwaves.append(Shockwave(kind="snap"))

    @property
    def assembly_progress(self) -> float:
        return min(1.0, self.assembly_elapsed / ASSEMBLY_DURATION)


@dataclass
class PaletteSelector:
    """Switch themes after a steady finger pose, with blast protection."""

    selected: int = 0
    candidate: int | None = None
    candidate_elapsed: float = 0.0
    awaiting_open_hand: bool = False

    def update(self, finger_count: int, dt: float, blocked: bool = False) -> int:
        if blocked:
            self.awaiting_open_hand = True
            self.candidate = None
            self.candidate_elapsed = 0.0
            return self.selected

        if self.awaiting_open_hand:
            if finger_count in (4, 5):
                self.awaiting_open_hand = False
            self.candidate = None
            self.candidate_elapsed = 0.0
            return self.selected

        if finger_count not in (1, 2, 3):
            self.candidate = None
            self.candidate_elapsed = 0.0
            return self.selected

        if finger_count != self.candidate:
            self.candidate = finger_count
            self.candidate_elapsed = 0.0
            return self.selected

        self.candidate_elapsed += max(0.0, dt)
        if self.candidate_elapsed >= PALETTE_POSE_HOLD:
            self.selected = finger_count
            self.candidate = None
            self.candidate_elapsed = 0.0
        return self.selected
