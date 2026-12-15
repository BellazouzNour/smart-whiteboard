"""Hand tracking (subsystem 02).

Finds the user's hand in a camera image with MediaPipe Hand Landmarker (a trained
model) and returns the position of one landmark, by default the index fingertip,
in camera pixels."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from numpy.typing import NDArray

from whiteboard.common.types import FloatArray, Point


@dataclass(frozen=True)
class HandTrackerConfig:
    #configuration du model tracker
    model_path: str = "assets/models/hand_landmarker.task"
    num_hands: int = 1
    min_detection_confidence: float = 0.6  #seuil minimum de confiance pour accpeter la detection de la main (seuil tres petit : on rique de detecter des objets hors la main)
    min_presence_confidence: float = 0.5   #seuil minimum pour indiquer que la main est toujours presente avec le changement des frames
    min_tracking_confidence: float = 0.5   #permet de verifier la fiabilite du suivi de la main
    pointer_landmark: int = 8  # 8 = index fingertip

@dataclass(frozen=True)
class HandDetection:
    #resultat de la detection de la main
    found: bool
    pointer_px: Point | None  # la position pointeur (doigt) 
    landmarks_px: FloatArray | None  # la position de tous les pointeurs (x,y)  (21,2)
    confidence: float  # 0..1 score de confiance de la lateralite de la main droite u gauche


# variable qui indique que le modele ne detecte aucune main
NOT_FOUND = HandDetection(found=False, pointer_px=None, landmarks_px=None, confidence=0.0)


def extract_pointer(landmarks_px: FloatArray, index: int = 8) -> Point:
    #retourne la position du pointeur
    x, y = landmarks_px[index]
    return float(x), float(y)


def landmarks_to_pixels(landmarks: list, width: int, height: int) -> FloatArray:
    #fait la conversion des coordonnees mediapipe en pixels
    return np.array([[p.x * width, p.y * height] for p in landmarks], dtype=float)


def result_to_detection(result, width: int, height: int, pointer_landmark: int) -> HandDetection:
    #transformer le resultat de mediapipe
    if not result.hand_landmarks:  # empty list = no hand in the image
        return NOT_FOUND
    landmarks_px = landmarks_to_pixels(result.hand_landmarks[0], width, height) #conversion en pixels de la 1er main detectee
    pointer = extract_pointer(landmarks_px, pointer_landmark)   #extraire la position du pointeur
    confidence = float(result.handedness[0][0].score)   #confidence de la 1er main detectee (sa lateralite)
    return HandDetection(True, pointer, landmarks_px, confidence)


class HandTracker:
    #pour chaque frame on retourne le resultat de la detection
    def __init__(self, config: HandTrackerConfig | None = None) -> None:
        self.config = config or HandTrackerConfig() #utiliser une config specifique ou par defaut

        if not Path(self.config.model_path).exists(): #modele non dispo
            raise FileNotFoundError(
                f"Hand model not found: {self.config.model_path}. "
                "Download hand_landmarker.task and put it in assets/models/."
            )

        #generer landmarker avec la configuration choisi
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=self.config.model_path),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=self.config.num_hands,
            min_hand_detection_confidence=self.config.min_detection_confidence,
            min_hand_presence_confidence=self.config.min_presence_confidence,
            min_tracking_confidence=self.config.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)   #le detecteur mediapipe
        self._last_ms = -1  # last timestamp given to MediaPipe

    def track(self, frame_bgr: NDArray[np.uint8], timestamp: float) -> HandDetection:
        #detecte la main dans le frame
        rgb = np.ascontiguousarray(frame_bgr[:, :, ::-1])  #transformer le frame bgr en rgb (mediapipe manipule rbg)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        #mediapipe utilise le temps en milisecondes
        timestamp_ms = max(int(timestamp * 1000), self._last_ms + 1)
        self._last_ms = timestamp_ms

        # executer le modele
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)  #contient la liste des landmarks (21,2)
        height, width = frame_bgr.shape[:2]  # shape is (height, width, 3)
        return result_to_detection(result, width, height, self.config.pointer_landmark)

    def close(self) -> None:
        #release model
        self._landmarker.close()