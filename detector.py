try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

import winsound
import mediapipe as mp
import numpy as np
import cv2
import threading
import time
import os
from collections import deque
from datetime import datetime
from scipy.spatial import distance as dist
# Local webcam utility
from webcam import WebcamHandler

class DetectorThread(threading.Thread):
    def __init__(self, settings_manager, db_manager, alarm_system, on_frame_callback=None, on_state_change_callback=None):
        super().__init__()
        self.daemon = True
        self.settings = settings_manager
        self.db = db_manager
        self.alarm = alarm_system
        self.on_frame_callback = on_frame_callback
        self.on_state_change_callback = on_state_change_callback
        
        self.running = False
        self.paused = False
        self.cap = None
        
        # Auto Calibration System
        self.calibration_active = False
        self.calibration_start_time = None
        self.calibration_ear_samples = []
        self.baseline_ear = 0.28  # default baseline
        
        # Phone detection flag (hand landmarks)
        self.phone_detected = False
        
        # EAR Smoothing history
        self.ear_history = deque(maxlen=5)
        
        # Confidence Scores
        self.awake_confidence = 100.0
        self.drowsy_confidence = 0.0
        
        # FPS Counter
        self.last_frame_time = time.time()
        self.fps = 30.0
        
        # Voice alert tracking to avoid repeat spam
        self.last_phone_alert_time = 0.0  # timestamp of last phone alert
        self.last_voice_alert_time = 0.0  # timestamp of last voice alert for sleeping state
        self.phone_alert_cooldown = 5.0  # seconds
        # Initialize TTS engine for voice alerts
        if pyttsx3:
            self.tts_engine = pyttsx3.init()
            self.tts_engine.setProperty('rate', 150)
        else:
            self.tts_engine = None
        
        # MediaPipe initializations (deferred to run() to avoid crash in __init__)
        self.mp_face_mesh = None
        self.face_mesh = None
        self.mediapipe_available = False
        # Hand detection
        self.mp_hands = None
        self.hands = None
        
        # State & metrics
        self.current_state = "Awake"  # "Awake", "Drowsy", "Sleeping", "Distracted"
        self.focus_score = 100.0
        self.blink_count = 0
        self.yawn_count = 0
        self.sleep_count = 0
        
        # Tracking thresholds and timers
        self.eyes_closed_start_time = None
        self.yawn_start_time = None
        self.distracted_start_time = None
        
        # Blink state tracking
        self.eyes_already_closed = False
        self.yawn_already_open = False
        
        # Active session tracking
        self.session_id = None
        self.session_active_duration = 0
        self.session_start_timestamp = None
        self.total_focus_points = 0
        self.focus_log_count = 0
        
        # Thread safety locks
        self.lock = threading.Lock()
        
        # Diagnostic outputs
        self.latest_ear = 0.0
        self.latest_mar = 0.0
        self.latest_brightness = 0.0
        self.low_light_warning = False
        self.multiple_faces_detected = False
        self.no_face_detected = False
        self.pose_label = "Looking Center"

        # Indices for EAR (Eye Aspect Ratio) calculation from Face Mesh
        # Format: [outer_corner, top1, top2, inner_corner, bottom2, bottom1]
        self.R_EYE_INDICES = [33, 160, 159, 133, 145, 144]
        self.L_EYE_INDICES = [362, 385, 386, 263, 374, 373]
        
        # Mouth inner landmarks for yawn detection
        self.MOUTH_VERTICAL_INDICES = [13, 14]
        self.MOUTH_HORIZONTAL_INDICES = [78, 308]
        
        # Pose landmarks
        self.NOSE_TIP = 1
        self.FOREHEAD = 10
        self.CHIN = 152
        self.LEFT_EYE_INNER = 362
        self.RIGHT_EYE_INNER = 33

    def start_session(self, session_id):
        """Prepares a new tracking session and commits it to SQLite."""
        with self.lock:
            self.session_id = session_id
            self.session_active_duration = 0
            self.session_start_timestamp = time.time()
            self.focus_score = 100.0
            self.blink_count = 0
            self.yawn_count = 0
            self.sleep_count = 0
            self.total_focus_points = 0
            self.focus_log_count = 0
            self.eyes_closed_start_time = None
            self.yawn_start_time = None
            self.distracted_start_time = None
            self.current_state = "Awake"
        
        self.db.start_session(session_id)
        print(f"[DETECTOR] Session {session_id} started.")

    def stop_session(self):
        """Concludes tracking session and registers summary to SQLite."""
        if not self.session_id:
            return
            
        with self.lock:
            end_time = datetime.now().isoformat()
            duration = int(time.time() - self.session_start_timestamp)
            avg_focus = (self.total_focus_points / self.focus_log_count) if self.focus_log_count > 0 else 100.0
            
            # Save end state to Database
            self.db.end_session(
                self.session_id,
                end_time,
                duration,
                round(avg_focus, 1),
                self.blink_count,
                self.yawn_count,
                self.sleep_count
            )
            
            print(f"[DETECTOR] Session {self.session_id} saved. Avg Focus: {round(avg_focus, 1)}%")
            self.session_id = None

    def calculate_ear(self, landmarks, indices):
        """Calculates Eye Aspect Ratio (EAR) using Euclidean distance."""
        p = [np.array([landmarks[i].x, landmarks[i].y]) for i in indices]
        
        # Vertical distances
        A = dist.euclidean(p[1], p[5])
        B = dist.euclidean(p[2], p[4])
        # Horizontal distance
        C = dist.euclidean(p[0], p[3])
        
        # EAR formula
        ear = (A + B) / (2.0 * C + 1e-6)
        return ear

    def calculate_mar(self, landmarks):
        """Calculates Mouth Aspect Ratio (MAR) to evaluate yawns."""
        v1 = np.array([landmarks[self.MOUTH_VERTICAL_INDICES[0]].x, landmarks[self.MOUTH_VERTICAL_INDICES[0]].y])
        v2 = np.array([landmarks[self.MOUTH_VERTICAL_INDICES[1]].x, landmarks[self.MOUTH_VERTICAL_INDICES[1]].y])
        h1 = np.array([landmarks[self.MOUTH_HORIZONTAL_INDICES[0]].x, landmarks[self.MOUTH_HORIZONTAL_INDICES[0]].y])
        h2 = np.array([landmarks[self.MOUTH_HORIZONTAL_INDICES[1]].x, landmarks[self.MOUTH_HORIZONTAL_INDICES[1]].y])
        
        d_vertical = dist.euclidean(v1, v2)
        d_horizontal = dist.euclidean(h1, h2)
        
        return d_vertical / (d_horizontal + 1e-6)

    def estimate_head_pose(self, landmarks):
        """Estimates look-direction and deviations to identify inattentiveness."""
        nose = np.array([landmarks[self.NOSE_TIP].x, landmarks[self.NOSE_TIP].y])
        l_eye = np.array([landmarks[self.LEFT_EYE_INNER].x, landmarks[self.LEFT_EYE_INNER].y])
        r_eye = np.array([landmarks[self.RIGHT_EYE_INNER].x, landmarks[self.RIGHT_EYE_INNER].y])
        
        # Yaw estimate: ratio of horizontal distance from nose to each eye
        dist_l = dist.euclidean(nose, l_eye)
        dist_r = dist.euclidean(nose, r_eye)
        
        yaw_ratio = dist_l / (dist_r + 1e-6)
        
        # Pitch estimate: ratio of nose-forehead to nose-chin
        forehead = np.array([landmarks[self.FOREHEAD].x, landmarks[self.FOREHEAD].y])
        chin = np.array([landmarks[self.CHIN].x, landmarks[self.CHIN].y])
        
        dist_up = dist.euclidean(nose, forehead)
        dist_down = dist.euclidean(nose, chin)
        
        pitch_ratio = dist_up / (dist_down + 1e-6)
        
        # Categorize
        if yaw_ratio < 0.65:
            return "Looking Right", yaw_ratio
        elif yaw_ratio > 1.55:
            return "Looking Left", yaw_ratio
        elif pitch_ratio < 0.55:
            return "Looking Down", pitch_ratio
        elif pitch_ratio > 1.3:
            return "Looking Up", pitch_ratio
        else:
            return "Looking Center", 1.0

    def capture_screenshot(self, frame):
        """Saves a debug screenshot of the sleep incident to disk."""
        screenshots_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
        if not os.path.exists(screenshots_dir):
            os.makedirs(screenshots_dir)
        filename = f"sleep_event_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        filepath = os.path.join(screenshots_dir, filename)
        cv2.imwrite(filepath, frame)
        print(f"[DETECTOR] Screenshot saved to {filepath}")

    def trigger_phone_alert(self):
        """Handles phone detection alert: beep, voice, productivity penalty, logging, and orange flash."""
        current_time = time.time()
        if current_time - self.last_phone_alert_time < self.phone_alert_cooldown:
            return
        self.last_phone_alert_time = current_time
        # Reduce productivity score
        self.focus_score = max(0.0, self.focus_score - 15.0)
        # Play beep pattern in separate thread
        def play_beep():
            try:
                for _ in range(3):
                    winsound.Beep(1800, 300)
                    time.sleep(0.1)
            except Exception as e:
                print(f"[HARVIX] Phone beep error: {e}")
        threading.Thread(target=play_beep, daemon=True).start()
        # Voice alert
        try:
            if self.tts_engine:
                self.tts_engine.say("Phone distraction detected. Please stay focused.")
                self.tts_engine.runAndWait()
        except Exception as e:
            print(f"[HARVIX] TTS error: {e}")
        # Log event to database if session active
        if self.session_id:
            self.db.log_fatigue_event(self.session_id, datetime.now().isoformat(), "PHONE_DISTRACTION")
        # Trigger orange border flash via UI callback if available
        if self.on_state_change_callback:
            # Use a dummy state change to invoke UI flash (custom handling)
            try:
                self.on_state_change_callback("PHONE_DETECTED", "PHONE_ALERT")
            except Exception:
                pass

    def run(self):
        self.running = True
        # Initialize webcam handler
        self.webcam = WebcamHandler()
        opened = self.webcam.open_camera(preferred_index=int(self.settings.get("camera_index")))
        if not opened:
            print("[ERROR] Failed to open webcam. Exiting.")
            self.running = False
            return

        # Initialize FaceMesh safely - webcam still streams even if MediaPipe fails
        try:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=2,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            # Initialize Hand detection
            self.mp_hands = mp.solutions.hands
            self.hands = self.mp_hands.Hands(
                max_num_hands=2,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            self.mediapipe_available = True
            print("[DETECTOR] MediaPipe FaceMesh & Hands initialized successfully.")
        except Exception as e:
            self.mediapipe_available = False
            self.face_mesh = None
            self.hands = None
            print(f"[DETECTOR WARNING] MediaPipe unavailable: {e}. Running in webcam-only mode.")
        
        # Main monitoring loop
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
                
            # Capture frame from webcam handler
            ret, frame = self.webcam.read_frame()
            if not ret:
                print("[ERROR] Frame capture failed. Retrying...")
                time.sleep(0.5)
                continue
                
            # Flip horizontally for mirrored view
            frame = cv2.flip(frame, 1)
            h, w, c = frame.shape
            
            # Grayscale for low-light evaluation and enhancement
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            self.latest_brightness = np.mean(gray)
            
            # CLAHE contrast enhancement for robust low-light detection
            if self.latest_brightness < self.settings.get("low_light_threshold"):
                self.low_light_warning = True
                clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
                enhanced_gray = clahe.apply(gray)
                frame_rgb = cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2RGB)
            else:
                self.low_light_warning = False
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
            current_time = time.time()
            local_state = "Awake"
            
            # Draw diagnostics directly on BGR frame for UI presentation
            overlay_frame = frame.copy()
            
            # FPS Calculation (with exponential smoothing)
            dt = current_time - self.last_frame_time
            self.last_frame_time = current_time
            if dt > 0:
                instant_fps = 1.0 / dt
                self.fps = 0.95 * self.fps + 0.05 * instant_fps
            
            # Draw elegant real-time FPS counter in corner of webcam feed overlay
            cv2.putText(overlay_frame, f"FPS: {int(self.fps)}", (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 130, 15), 2, cv2.LINE_AA)
            
            # Grayscale Low-Light warning message overlay
            if self.low_light_warning:
                cv2.putText(overlay_frame, "Lighting conditions too dark.", (20, h - 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 61, 255), 2, cv2.LINE_AA)
            
            if self.mediapipe_available and self.face_mesh:
                # Run Face Mesh prediction if available
                results = self.face_mesh.process(frame_rgb) if self.mediapipe_available and self.face_mesh else None
                
                # Run Hand detection (phone detection) if available
                hand_results = self.hands.process(frame_rgb) if self.mediapipe_available and self.hands else None
                # Phone detection handling
                if self.phone_detected:
                    self.trigger_phone_alert()
                # Existing hand detection already set phone_detected flag above
                
                if results and results.multi_face_landmarks:
                    self.no_face_detected = False
                    num_faces = len(results.multi_face_landmarks)
                    self.multiple_faces_detected = num_faces > 1
                    
                    # Pick the primary face (closest to camera, based on bounding box size)
                    primary_landmarks = None
                    max_box_area = 0
                    
                    for face_landmarks in results.multi_face_landmarks:
                        xs = [lm.x for lm in face_landmarks.landmark]
                        ys = [lm.y for lm in face_landmarks.landmark]
                        box_w = (max(xs) - min(xs)) * w
                        box_h = (max(ys) - min(ys)) * h
                        area = box_w * box_h
                        if area > max_box_area:
                            max_box_area = area
                            primary_landmarks = face_landmarks.landmark
                    
                    # Draw facial mesh nodes for the primary face
                    for index, lm in enumerate(primary_landmarks):
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        if index in self.L_EYE_INDICES or index in self.R_EYE_INDICES:
                            cv2.circle(overlay_frame, (cx, cy), 1, (255, 130, 15), -1)
                        elif index in [self.NOSE_TIP, self.FOREHEAD, self.CHIN]:
                            cv2.circle(overlay_frame, (cx, cy), 2, (15, 130, 255), -1)
                            
                    # AI Calculations on primary face
                    ear_l = self.calculate_ear(primary_landmarks, self.L_EYE_INDICES)
                    ear_r = self.calculate_ear(primary_landmarks, self.R_EYE_INDICES)
                    self.latest_ear = (ear_l + ear_r) / 2.0
                    
                    # EAR Smoothing using collections.deque(maxlen=5)
                    self.ear_history.append(self.latest_ear)
                    smoothed_ear = np.mean(self.ear_history)
                    
                    self.latest_mar = self.calculate_mar(primary_landmarks)
                    self.pose_label, pose_ratio = self.estimate_head_pose(primary_landmarks)
                    
                    # Adaptive Auto Calibration System behavior
                    if self.calibration_active:
                        if self.calibration_start_time is None:
                            self.calibration_start_time = current_time
                            self.calibration_ear_samples = []
                        
                        self.calibration_ear_samples.append(self.latest_ear)
                        elapsed = current_time - self.calibration_start_time
                        secs_left = max(0, int(3.0 - elapsed))
                        
                        # Render beautiful calibration text countdown
                        calib_text = f"Calibrating... Keep eyes open ({secs_left}s)"
                        cv2.putText(overlay_frame, calib_text, (w // 2 - 190, h // 2),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 145, 255), 2, cv2.LINE_AA)
                        
                        if elapsed >= 3.0:
                            if self.calibration_ear_samples:
                                self.baseline_ear = np.mean(self.calibration_ear_samples)
                                new_thresh = self.baseline_ear * 0.75
                                self.settings.set("ear_threshold", round(new_thresh, 3))
                                print(f"[CALIBRATION SUCCESS] Baseline: {self.baseline_ear:.3f}, Threshold: {new_thresh:.3f} saved.")
                            self.calibration_active = False
                            self.calibration_start_time = None
                            self.calibration_ear_samples = []
                    
                    # 1. State Machine: Fatigue Logic (smoothed EAR & MAR)
                    ear_thresh = float(self.settings.get("ear_threshold"))
                    sleep_sec_thresh = float(self.settings.get("sleep_time_threshold"))
                    drowsy_sec_thresh = float(self.settings.get("drowsy_time_threshold"))
                    
                    # Compute Awake and Drowsy Confidence scores
                    baseline_ear = max(self.baseline_ear, ear_thresh + 0.05)
                    raw_awake = (smoothed_ear - ear_thresh) / (baseline_ear - ear_thresh + 1e-6)
                    self.awake_confidence = float(np.clip(raw_awake, 0.0, 1.0) * 100.0)
                    self.drowsy_confidence = 100.0 - self.awake_confidence
                    
                    # Determine fatigue state using smoothed EAR
                    if self.calibration_active:
                        local_state = "Awake"
                    elif smoothed_ear < ear_thresh:
                        if self.eyes_closed_start_time is None:
                            self.eyes_closed_start_time = current_time
                        closed_duration = current_time - self.eyes_closed_start_time
                        if closed_duration >= sleep_sec_thresh:
                            local_state = "Sleeping"
                        elif closed_duration >= drowsy_sec_thresh:
                            local_state = "Drowsy"
                        else:
                            local_state = "Awake"
                        if not self.eyes_already_closed:
                            self.eyes_already_closed = True
                    else:
                        if self.eyes_already_closed:
                            self.blink_count += 1
                            self.eyes_already_closed = False
                        self.eyes_closed_start_time = None
                        
                    # 2. Yawn Detection (MAR)
                    mar_thresh = float(self.settings.get("mar_threshold"))
                    if self.latest_mar > mar_thresh and not self.calibration_active:
                        if not self.yawn_already_open:
                            self.yawn_already_open = True
                            self.yawn_count += 1
                            with self.lock:
                                self.focus_score = max(0.0, self.focus_score - 10.0)
                            if self.session_id:
                                self.db.log_fatigue_event(self.session_id, datetime.now().isoformat(), "Yawn", 2.0)
                    else:
                        self.yawn_already_open = False
                        
                    # 3. Distracted Head Pose Tracking
                    if self.pose_label != "Looking Center" and not self.calibration_active:
                        if self.distracted_start_time is None:
                            self.distracted_start_time = current_time
                        elif current_time - self.distracted_start_time > 3.0:
                            if local_state == "Awake":
                                local_state = "Distracted"
                    else:
                        self.distracted_start_time = None
                        
                    # Calculate bounding box coordinates
                    xs_lm = [lm.x for lm in primary_landmarks]
                    ys_lm = [lm.y for lm in primary_landmarks]
                    min_x, max_x = int(min(xs_lm) * w), int(max(xs_lm) * w)
                    min_y, max_y = int(min(ys_lm) * h), int(max(ys_lm) * h)
                    
                    # Apply elegant bounding box padding
                    pad_x = int((max_x - min_x) * 0.08)
                    pad_y = int((max_y - min_y) * 0.08)
                    min_x = max(0, min_x - pad_x)
                    max_x = min(w, max_x + pad_x)
                    min_y = max(0, min_y - pad_y)
                    max_y = min(h, max_y + pad_y)
                    
                    # Bounding box color codes matching user states
                    if local_state == "Awake":
                        box_color = (255, 130, 15)  # Blue accent
                    elif local_state == "Drowsy":
                        box_color = (0, 145, 255)   # Orange
                    elif local_state == "Sleeping":
                        box_color = (0, 61, 255)    # Red
                    else:
                        box_color = (120, 120, 120)  # Neutral Gray (Distracted / Calibration)
                        
                    # Draw futuristic corner brackets
                    length = int((max_x - min_x) * 0.15)
                    thick = 2
                    
                    # Top-Left corner bracket
                    cv2.line(overlay_frame, (min_x, min_y), (min_x + length, min_y), box_color, thick)
                    cv2.line(overlay_frame, (min_x, min_y), (min_x, min_y + length), box_color, thick)
                    # Top-Right corner bracket
                    cv2.line(overlay_frame, (max_x, min_y), (max_x - length, min_y), box_color, thick)
                    cv2.line(overlay_frame, (max_x, min_y), (max_x, min_y + length), box_color, thick)
                    # Bottom-Left corner bracket
                    cv2.line(overlay_frame, (min_x, max_y), (min_x + length, max_y), box_color, thick)
                    cv2.line(overlay_frame, (min_x, max_y), (min_x, max_y - length), box_color, thick)
                    # Bottom-Right corner bracket
                    cv2.line(overlay_frame, (max_x, max_y), (max_x - length, max_y), box_color, thick)
                    cv2.line(overlay_frame, (max_x, max_y), (max_x, max_y - length), box_color, thick)
                        
                else:
                    self.no_face_detected = True
                    self.multiple_faces_detected = False
                    self.latest_ear = 0.3
                    self.latest_mar = 0.1
                    self.pose_label = "No Face"
                    local_state = "Distracted"
                    self.awake_confidence = 0.0
                    self.drowsy_confidence = 100.0
            else:
                # Webcam-only mode: no AI detection, just stream frames
                self.no_face_detected = False
                self.pose_label = "Webcam Only"
                local_state = "Awake"
                self.awake_confidence = 100.0
                self.drowsy_confidence = 0.0
                # Draw a label on frame so user knows AI is offline
                cv2.putText(overlay_frame, "[AI Detection Unavailable - Webcam Only]",
                            (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 160, 255), 2)
                
            # Update dynamic Focus Score
            with self.lock:
                if local_state == "Awake":
                    # Slow organic focus build
                    self.focus_score = min(100.0, self.focus_score + 0.15)
                elif local_state == "Drowsy":
                    # Gradual focus deterioration
                    self.focus_score = max(0.0, self.focus_score - 0.75)
                elif local_state == "Sleeping":
                    # Severe rapid deterioration
                    self.focus_score = max(0.0, self.focus_score - 2.5)
                elif local_state == "Distracted":
                    self.focus_score = max(0.0, self.focus_score - 0.4)
            
            # Periodic low-frequency Windows SAPI voice alert trigger when in sleeping state
            if local_state == "Sleeping" and self.settings.get("enable_alarms"):
                if current_time - self.last_voice_alert_time > 10.0:
                    self.alarm.play_voice_alert()
                    self.last_voice_alert_time = current_time
            
            # State Change Trigger Hook
            if local_state != self.current_state:
                old_state = self.current_state
                self.current_state = local_state
                
                # Trigger callback (e.g. flash screen/pop warning in GUI thread)
                if self.on_state_change_callback:
                    self.on_state_change_callback(old_state, local_state)
                
                # Alarm actions
                if self.settings.get("enable_alarms"):
                    # Only trigger alarm if NOT holding a phone and the user is truly sleeping
                    if local_state == "Sleeping" and not getattr(self, "phone_detected", False):
                        print("[HARVIX] SLEEP DETECTED")
                        print("[HARVIX] TRIGGERING ALARM")
                        self.sleep_count += 1
                        self.alarm.play()
                        print("[HARVIX] PLAYING BEEP")
                        if self.settings.get("enable_screenshots"):
                            self.capture_screenshot(frame)
                        
                        if self.session_id:
                            self.db.log_fatigue_event(self.session_id, datetime.now().isoformat(), "Sleeping")
                    elif old_state == "Sleeping" and local_state != "Sleeping":
                        # Stopped sleeping, mute alarm
                        self.alarm.stop()
                        
                if self.session_id and local_state in ["Drowsy", "Distracted"]:
                    self.db.log_fatigue_event(self.session_id, datetime.now().isoformat(), local_state)
            
            # Periodically commit data point to SQLite focus_logs (e.g., every 2 seconds)
            if self.session_id:
                # Add active duration count
                self.session_active_duration = int(time.time() - self.session_start_timestamp)
                
                if int(current_time) % 2 == 0 and self.focus_log_count < (self.session_active_duration // 2 + 2):
                    self.db.log_focus(
                        self.session_id,
                        datetime.now().isoformat(),
                        round(self.latest_ear, 3),
                        round(self.latest_mar, 3),
                        round(self.focus_score, 1),
                        self.current_state
                    )
                    self.total_focus_points += self.focus_score
                    self.focus_log_count += 1
            
            # Stream frame (with or without AI overlay) to GUI callback
            if self.on_frame_callback:
                self.on_frame_callback(overlay_frame)
            
            time.sleep(0.03)  # ~30 FPS cap

        # Cleanup when thread stops
        if self.webcam:
            self.webcam.release()
            self.webcam = None
        if self.face_mesh:
            self.face_mesh.close()
        self.alarm.stop()
        print("[DETECTOR] Monitoring thread successfully terminated.")

    def stop(self):
        """Flags thread to shut down."""
        self.running = False
        self.stop_session()
        self.join(timeout=2.0)
