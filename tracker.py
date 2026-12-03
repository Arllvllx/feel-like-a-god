"""MediaPipe hand tracking and scale-normalized palm measurements."""

from dataclasses import dataclass
import math

import cv2
import mediapipe as mp

from config import MAX_HANDS


def count_extended_fingers(points: list[tuple[float, float]]) -> int:
    """Count fingers whose tips extend farther from the wrist than their joints."""
    wrist = points[0]
    extended = sum(
        math.dist(points[tip], wrist) > math.dist(points[pip], wrist) * 1.12
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))
    )
    thumb_extended = (
        math.dist(points[4], wrist) > math.dist(points[3], wrist) * 1.12
    )
    return extended + thumb_extended


def is_peace_sign(points: list[tuple[float, float]]) -> bool:
    """Return whether the index and middle fingers are extended while ring and pinky are folded."""
    wrist = points[0]
    extended = {
        tip: math.dist(points[tip], wrist) > math.dist(points[pip], wrist) * 1.12
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))
    }
    return extended[8] and extended[12] and not extended[16] and not extended[20]


def is_middle_finger(points: list[tuple[float, float]]) -> bool:
    """Return whether only the middle finger is extended (thumb may be tucked or out)."""
    wrist = points[0]
    extended = {
        tip: math.dist(points[tip], wrist) > math.dist(points[pip], wrist) * 1.12
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))
    }
    return (
        extended[12]
        and not extended[8]
        and not extended[16]
        and not extended[20]
    )


@dataclass
class PalmData:
    """Measurements and screen coordinates for one detected hand."""

    center: tuple[int, int]
    palm_size: float
    roll_angle: float
    spread_ratio: float
    fingertips: dict[str, tuple[int, int]]
    pinch_distance: float
    finger_count: int
    peace_sign: bool
    middle_finger: bool
    handedness: str


class HandTracker:
    """Small wrapper around MediaPipe's classic solutions.hands API."""

    def __init__(self) -> None:
        self._hands = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=MAX_HANDS,
            model_complexity=0,
            min_detection_confidence=0.55,
            min_tracking_confidence=0.55,
        )

    def process(self, frame) -> list[PalmData]:
        """Find hands in a BGR frame and return measurements in pixel space."""
        height, width = frame.shape[:2]
        result = self._hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if not result.multi_hand_landmarks:
            return []

        hands = []
        handedness_results = result.multi_handedness or []
        for index, landmarks in enumerate(result.multi_hand_landmarks):
            normalized_points = [
                (point.x, point.y) for point in landmarks.landmark
            ]
            points = [
                (int(point.x * width), int(point.y * height))
                for point in landmarks.landmark
            ]

            wrist = points[0]
            middle_mcp = points[9]
            palm_size = math.dist(wrist, middle_mcp)
            if palm_size < 1:
                continue

            palm_points = (points[0], points[5], points[9], points[17])
            center = (
                round(sum(point[0] for point in palm_points) / len(palm_points)),
                round(sum(point[1] for point in palm_points) / len(palm_points)),
            )
            fingertip_indices = (4, 8, 12, 16, 20)
            spread_ratio = sum(
                math.dist(points[tip], center) / palm_size
                for tip in fingertip_indices
            ) / len(fingertip_indices)

            handedness = f"Hand {index + 1}"
            if index < len(handedness_results):
                handedness = handedness_results[index].classification[0].label

            finger_count = count_extended_fingers(normalized_points)

            hands.append(
                PalmData(
                    center=center,
                    palm_size=palm_size,
                    roll_angle=math.degrees(
                        math.atan2(middle_mcp[1] - wrist[1], middle_mcp[0] - wrist[0])
                    ),
                    spread_ratio=spread_ratio,
                    fingertips={
                        name: points[landmark_index]
                        for name, landmark_index in (
                            ("thumb", 4),
                            ("index", 8),
                            ("middle", 12),
                            ("ring", 16),
                            ("pinky", 20),
                        )
                    },
                    pinch_distance=math.dist(points[4], points[8]) / palm_size,
                    finger_count=finger_count,
                    peace_sign=is_peace_sign(normalized_points),
                    middle_finger=is_middle_finger(normalized_points),
                    handedness=handedness,
                )
            )
        return hands

    def close(self) -> None:
        self._hands.close()
