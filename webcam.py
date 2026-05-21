import cv2
import sys
import time

class WebcamHandler:
    """Encapsulates webcam initialization with fallback indexes and safe frame capture.

    Usage:
        cam = WebcamHandler()
        cam.open_camera(preferred_index=0)
        ret, frame = cam.read_frame()
        cam.release()
    """
    def __init__(self):
        self.cap = None
        self.index = None

    def open_camera(self, preferred_index=0, max_index=4):
        """Attempt to open a webcam, trying preferred_index first, then falling back to others.
        Returns True on success, False otherwise.
        """
        # Prioritize preferred_index, then try all other indices from 0 to max_index
        indexes_to_try = [preferred_index]
        for idx in range(max_index + 1):
            if idx not in indexes_to_try:
                indexes_to_try.append(idx)

        for idx in indexes_to_try:
            print(f"[DEBUG] Trying webcam index {idx}...")
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            # Give the driver a moment to initialise
            time.sleep(0.2)
            if cap.isOpened():
                # Set a modest resolution for performance
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.cap = cap
                self.index = idx
                print(f"[HARVIX] Camera Connected. Index: {idx}")
                return True
            else:
                cap.release()
        print("[ERROR] No accessible webcam found.")
        return False

    def read_frame(self):
        """Read a frame from the opened webcam.
        Returns (ret, frame) where ret is a bool.
        """
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                print("[ERROR] Frame capture failed. Attempting reconnection.")
                # Attempt to reconnect after a short delay
                self.cap.release()
                time.sleep(2)
                # Re-open camera using fallback logic
                self.open_camera(preferred_index=self.index if self.index is not None else 0)
                return False, None
            return True, frame
        print("[ERROR] read_frame called but webcam is not opened.")
        return False, None

    def release(self):
        if self.cap:
            self.cap.release()
            self.cap = None
            print(f"[DEBUG] Webcam index {self.index} released.")
            self.index = None
