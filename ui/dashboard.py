import os
import time
import uuid
import cv2
import customtkinter as ctk
import tkinter as tk
import threading
from tkinter import messagebox
from PIL import Image, ImageTk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from datetime import datetime

import database as db
import analytics as aly
from detector import DetectorThread
from alarm import AlarmSystem

class MainDashboard(ctk.CTk):
    def __init__(self, settings_manager):
        super().__init__()
        
        # 1. Core Managers & Settings
        self.settings = settings_manager
        self.db = db
        self.db.init_db()
        self.alarm = AlarmSystem()
        
        # Window attributes
        self.title("HARVIX - AI Smart Sleep & Productivity Monitor")
        self.geometry("1280x768")
        self.configure(fg_color="#FFFFFF")
        
        # Make the window light mode only
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        
        # Thread handles & session state
        self.detector_thread = None
        self.is_session_active = False
        self.session_id = None
        self.start_epoch = 0
        self.active_elapsed_sec = 0
        
        # Dynamic flashing frame references for sleeping warning
        self.flash_state = False
        self.is_flashing = False
        
        # Canvas PhotoImage references to prevent garbage collection
        self.cam_placeholder_img = None
        self.latest_frame_tk = None
        
        # 2. Build the visual hierarchy
        self.build_ui_layout()
        
        # 3. Initialize background timers
        self.update_clock_and_timers()
        
        # 4. Handle clean exit
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def build_ui_layout(self):
        """Constructs modern startup dashboard panels and layout columns."""
        # Top-level window wrapper frame to enable full screen border flashing on alerts
        self.outer_border_frame = ctk.CTkFrame(self, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=4, corner_radius=16)
        self.outer_border_frame.pack(fill="both", expand=True, padx=4, pady=4)
        
        # ==========================================
        # 1. HEADER SECTION
        # ==========================================
        self.header_frame = ctk.CTkFrame(self.outer_border_frame, fg_color="#FFFFFF", height=70, corner_radius=12, border_color="#E2E8F0", border_width=1)
        self.header_frame.pack(fill="x", padx=16, pady=(16, 8))
        self.header_frame.pack_propagate(False)
        
        # Logo + App Name
        self.logo_label = ctk.CTkLabel(self.header_frame, text="✨ HARVIX", font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), text_color="#0F82FF")
        self.logo_label.pack(side="left", padx=(20, 10))
        
        self.title_label = ctk.CTkLabel(self.header_frame, text="|  AI Smart Productivity Assistant", font=ctk.CTkFont(family="Segoe UI", size=13, weight="normal"), text_color="#64748B")
        self.title_label.pack(side="left")
        
        # Session Control Buttons
        self.btn_reset = ctk.CTkButton(self.header_frame, text="Reset Session", fg_color="#F1F5F9", hover_color="#E2E8F0", text_color="#475569", width=110, height=36, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), command=self.action_reset_session)
        self.btn_reset.pack(side="right", padx=(5, 20))
        
        self.btn_session = ctk.CTkButton(self.header_frame, text="Start Focus Session", fg_color="#0F82FF", hover_color="#006AD8", text_color="#FFFFFF", width=160, height=36, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), command=self.action_toggle_session)
        self.btn_session.pack(side="right", padx=10)
        
        # Clock & Session Duration displays
        self.time_stats_frame = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        self.time_stats_frame.pack(side="right", padx=20)
        
        self.lbl_clock = ctk.CTkLabel(self.time_stats_frame, text="00:00:00 AM", font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), text_color="#1E293B")
        self.lbl_clock.pack(side="top", anchor="e")
        
        self.lbl_timer = ctk.CTkLabel(self.time_stats_frame, text="Session Time: 00:00:00", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#64748B")
        self.lbl_timer.pack(side="bottom", anchor="e")
        
        # Main Columns Split (Left: Webcam & Analytics | Right: Focus, Controls, Settings)
        self.main_split = ctk.CTkFrame(self.outer_border_frame, fg_color="transparent")
        self.main_split.pack(fill="both", expand=True, padx=16, pady=(8, 16))
        
        # Left Side (Webcam Canvas + Bottom Analytics Panel)
        self.left_col = ctk.CTkFrame(self.main_split, fg_color="transparent")
        self.left_col.pack(side="left", fill="both", expand=True, padx=(0, 8))
        
        # Right Side (Productivity Dashboard + Alert panel + Settings Panel)
        self.right_col = ctk.CTkFrame(self.main_split, fg_color="transparent", width=460)
        self.right_col.pack(side="right", fill="both", padx=(8, 0))
        self.right_col.pack_propagate(False)
        
        # ==========================================
        # 2. LIVE CAMERA PANEL (Left Col, Top)
        # ==========================================
        self.cam_card = ctk.CTkFrame(self.left_col, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=12)
        self.cam_card.pack(fill="both", expand=True, pady=(0, 8))
        
        self.cam_header = ctk.CTkFrame(self.cam_card, fg_color="transparent", height=40)
        self.cam_header.pack(fill="x", padx=15, pady=(10, 0))
        
        self.cam_title = ctk.CTkLabel(self.cam_header, text="👁 LIVE AI MONITORING FEED", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#475569")
        self.cam_title.pack(side="left")
        
        # Dynamic State Badge inside webcam card header
        self.state_badge = ctk.CTkLabel(self.cam_header, text="SYSTEM IDLE", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#64748B", fg_color="#F1F5F9", corner_radius=6, padx=8, pady=4)
        self.state_badge.pack(side="right")
        
        # Webcam Canvas
        self.cam_canvas = tk.Canvas(self.cam_card, bg="#FFFFFF", highlightthickness=0)
        self.cam_canvas.pack(fill="both", expand=True, padx=15, pady=10)
        
        # Add resizing callback hook to scale image dynamically
        self.cam_canvas.bind("<Configure>", self.draw_camera_placeholder)
        
        # ==========================================
        # 3. PRODUCTIVITY DASHBOARD (Right Col, Top)
        # ==========================================
        self.prod_card = ctk.CTkFrame(self.right_col, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=12)
        self.prod_card.pack(fill="x", pady=(0, 8))
        
        self.prod_title = ctk.CTkLabel(self.prod_card, text="📊 PRODUCTIVITY DASHBOARD", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#475569")
        self.prod_title.pack(anchor="w", padx=15, pady=(12, 10))
        
        self.prod_content = ctk.CTkFrame(self.prod_card, fg_color="transparent")
        self.prod_content.pack(fill="x", padx=15, pady=(0, 12))
        
        # Left circular gauge frame
        self.gauge_frame = ctk.CTkFrame(self.prod_content, fg_color="transparent", width=130, height=130)
        self.gauge_frame.pack(side="left", padx=(5, 10))
        self.gauge_frame.pack_propagate(False)
        
        self.gauge_canvas = tk.Canvas(self.gauge_frame, bg="#FFFFFF", width=120, height=120, highlightthickness=0)
        self.gauge_canvas.pack(pady=5)
        self.draw_focus_gauge(100.0) # initial value
        
        # Right metrics grid (2x2 key cards)
        self.metrics_grid = ctk.CTkFrame(self.prod_content, fg_color="transparent")
        self.metrics_grid.pack(side="right", fill="both", expand=True)
        
        # Helper to construct tiny metric cards
        def create_metric_box(parent, row, col, icon_label, value_str, label_str):
            box = ctk.CTkFrame(parent, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=8, height=60)
            box.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            box.pack_propagate(False)
            
            val_lbl = ctk.CTkLabel(box, text=value_str, font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), text_color="#1E293B")
            val_lbl.pack(anchor="w", padx=10, pady=(8, 0))
            
            lbl_lbl = ctk.CTkLabel(box, text=f"{icon_label} {label_str}", font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"), text_color="#64748B")
            lbl_lbl.pack(anchor="w", padx=10, pady=(0, 8))
            return val_lbl
            
        self.metrics_grid.grid_columnconfigure(0, weight=1)
        self.metrics_grid.grid_columnconfigure(1, weight=1)
        self.metrics_grid.grid_rowconfigure(0, weight=1)
        self.metrics_grid.grid_rowconfigure(1, weight=1)
        
        self.metric_attention = create_metric_box(self.metrics_grid, 0, 0, "⚡", "100%", "Attention Level")
        self.metric_blinks = create_metric_box(self.metrics_grid, 0, 1, "👁", "0", "Blinks")
        self.metric_sleep = create_metric_box(self.metrics_grid, 1, 0, "💤", "0", "Sleep Count")
        self.metric_yawns = create_metric_box(self.metrics_grid, 1, 1, "🥱", "0", "Yawns")

        # ==========================================
        # 4. ALERT SYSTEM PANEL (Right Col, Middle)
        # ==========================================
        self.alert_card = ctk.CTkFrame(self.right_col, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=12)
        self.alert_card.pack(fill="x", pady=(0, 8))
        
        self.alert_title = ctk.CTkLabel(self.alert_card, text="🔔 SMART ALARM & HAZARD SYSTEM", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#475569")
        self.alert_title.pack(anchor="w", padx=15, pady=(12, 5))
        
        self.alert_content = ctk.CTkFrame(self.alert_card, fg_color="transparent")
        self.alert_content.pack(fill="x", padx=15, pady=(0, 12))
        
        # Audio Volume and dropdown settings row
        self.alert_ctrl_row1 = ctk.CTkFrame(self.alert_content, fg_color="transparent")
        self.alert_ctrl_row1.pack(fill="x", pady=4)
        
        self.lbl_sound = ctk.CTkLabel(self.alert_ctrl_row1, text="Alarm Profile:", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569")
        self.lbl_sound.pack(side="left", padx=(5, 5))
        
        self.combo_sound = ctk.CTkComboBox(self.alert_ctrl_row1, values=self.alarm.get_available_sounds(), width=130, height=28, font=ctk.CTkFont(family="Segoe UI", size=11), command=self.action_sound_change)
        self.combo_sound.set(self.settings.get("alarm_sound"))
        self.combo_sound.pack(side="left")
        
        self.btn_test_sound = ctk.CTkButton(self.alert_ctrl_row1, text="⚡ Test Sound", fg_color="#F1F5F9", hover_color="#E2E8F0", text_color="#475569", width=95, height=28, font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), command=self.action_test_alarm)
        self.btn_test_sound.pack(side="right", padx=5)
        
        # Volume slider
        self.alert_ctrl_row2 = ctk.CTkFrame(self.alert_content, fg_color="transparent")
        self.alert_ctrl_row2.pack(fill="x", pady=6)
        
        self.lbl_vol = ctk.CTkLabel(self.alert_ctrl_row2, text="Volume:", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569")
        self.lbl_vol.pack(side="left", padx=(5, 10))
        
        self.slider_vol = ctk.CTkSlider(self.alert_ctrl_row2, from_=0.0, to=1.0, number_of_steps=10, height=16, progress_color="#0F82FF", command=self.action_volume_change)
        self.slider_vol.set(float(self.settings.get("volume")))
        self.slider_vol.pack(side="left", fill="x", expand=True, padx=5)
        
        # Switches row
        self.alert_ctrl_row3 = ctk.CTkFrame(self.alert_content, fg_color="transparent")
        self.alert_ctrl_row3.pack(fill="x", pady=4)
        
        self.switch_alarm = ctk.CTkSwitch(self.alert_ctrl_row3, text="Enable Audio", font=ctk.CTkFont(family="Segoe UI", size=11, weight="normal"), progress_color="#0F82FF", command=self.action_toggle_alarms)
        if self.settings.get("enable_alarms"):
            self.switch_alarm.select()
        self.switch_alarm.pack(side="left", padx=5)
        
        self.switch_flash = ctk.CTkSwitch(self.alert_ctrl_row3, text="Enable Border Flash", font=ctk.CTkFont(family="Segoe UI", size=11, weight="normal"), progress_color="#0F82FF", command=self.action_toggle_flashing)
        if self.settings.get("enable_flashing"):
            self.switch_flash.select()
        self.switch_flash.pack(side="left", padx=15)
        
        # Hazard bar meter
        self.hazard_row = ctk.CTkFrame(self.alert_content, fg_color="transparent")
        self.hazard_row.pack(fill="x", pady=(8, 2))
        
        self.lbl_hazard = ctk.CTkLabel(self.hazard_row, text="FATIGUE HAZARD METER:", font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), text_color="#64748B")
        self.lbl_hazard.pack(side="left", padx=5)
        
        self.lbl_hazard_state = ctk.CTkLabel(self.hazard_row, text="SAFE", font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), text_color="#00C853")
        self.lbl_hazard_state.pack(side="right", padx=5)
        
        self.hazard_progress = ctk.CTkProgressBar(self.alert_content, height=8, corner_radius=4, progress_color="#00C853", fg_color="#F1F5F9")
        self.hazard_progress.set(0)
        self.hazard_progress.pack(fill="x", padx=5, pady=(2, 5))

        # ==========================================
        # 5. SETTINGS PANEL (Right Col, Bottom)
        # ==========================================
        self.settings_card = ctk.CTkFrame(self.right_col, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=12)
        self.settings_card.pack(fill="both", expand=True)
        
        self.settings_title = ctk.CTkLabel(self.settings_card, text="⚙ SYSTEM PARAMETER CALIBRATION", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#475569")
        self.settings_title.pack(anchor="w", padx=15, pady=(12, 5))
        
        self.settings_scroll = ctk.CTkScrollableFrame(self.settings_card, fg_color="transparent", bg_color="transparent")
        self.settings_scroll.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Camera Index setting
        self.set_row_cam = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
        self.set_row_cam.pack(fill="x", pady=3)
        ctk.CTkLabel(self.set_row_cam, text="Camera Port Index:", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569").pack(side="left", padx=5)
        self.combo_cam = ctk.CTkComboBox(self.set_row_cam, values=["0", "1", "2", "3"], width=80, height=24, font=ctk.CTkFont(family="Segoe UI", size=11), command=self.action_camera_change)
        self.combo_cam.set(str(self.settings.get("camera_index")))
        self.combo_cam.pack(side="right", padx=5)
        
        # EAR Threshold
        self.set_row_ear = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
        self.set_row_ear.pack(fill="x", pady=3)
        self.lbl_ear_txt = ctk.CTkLabel(self.set_row_ear, text=f"EAR Limit Sensitivity: {self.settings.get('ear_threshold')}", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569")
        self.lbl_ear_txt.pack(side="left", padx=5)
        self.slider_ear = ctk.CTkSlider(self.set_row_ear, from_=0.15, to=0.30, number_of_steps=30, width=140, height=14, progress_color="#0F82FF", command=self.action_ear_change)
        self.slider_ear.set(float(self.settings.get("ear_threshold")))
        self.slider_ear.pack(side="right", padx=5)
        
        # Sleep timer threshold
        self.set_row_sleep_t = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
        self.set_row_sleep_t.pack(fill="x", pady=3)
        self.lbl_sleep_txt = ctk.CTkLabel(self.set_row_sleep_t, text=f"Sleep Trigger Sec: {self.settings.get('sleep_time_threshold')}s", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569")
        self.lbl_sleep_txt.pack(side="left", padx=5)
        self.slider_sleep_t = ctk.CTkSlider(self.set_row_sleep_t, from_=1.0, to=5.0, number_of_steps=40, width=140, height=14, progress_color="#0F82FF", command=self.action_sleep_time_change)
        self.slider_sleep_t.set(float(self.settings.get("sleep_time_threshold")))
        self.slider_sleep_t.pack(side="right", padx=5)
        
        # MAR Yawn Threshold
        self.set_row_mar = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
        self.set_row_mar.pack(fill="x", pady=3)
        self.lbl_mar_txt = ctk.CTkLabel(self.set_row_mar, text=f"MAR Yawn Limit: {self.settings.get('mar_threshold')}", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#475569")
        self.lbl_mar_txt.pack(side="left", padx=5)
        self.slider_mar = ctk.CTkSlider(self.set_row_mar, from_=0.35, to=0.75, number_of_steps=40, width=140, height=14, progress_color="#0F82FF", command=self.action_mar_change)
        self.slider_mar.set(float(self.settings.get("mar_threshold")))
        self.slider_mar.pack(side="right", padx=5)
        
        # Switches in settings: dynamic screenshots
        self.set_row_switches = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
        self.set_row_switches.pack(fill="x", pady=5)
        
        self.switch_screenshot = ctk.CTkSwitch(self.set_row_switches, text="Auto Debug Screenshot on Sleep Event", font=ctk.CTkFont(family="Segoe UI", size=11, weight="normal"), progress_color="#0F82FF", command=self.action_toggle_screenshots)
        if self.settings.get("enable_screenshots"):
            self.switch_screenshot.select()
        self.switch_screenshot.pack(side="left", padx=5)
        
        # ==========================================
        # 6. ANALYTICS PANEL (Left Col, Bottom)
        # ==========================================
        self.charts_card = ctk.CTkFrame(self.left_col, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=1, corner_radius=12, height=240)
        self.charts_card.pack(fill="x", side="bottom")
        self.charts_card.pack_propagate(False)
        
        self.charts_header = ctk.CTkFrame(self.charts_card, fg_color="transparent", height=40)
        self.charts_header.pack(fill="x", padx=15, pady=(10, 0))
        
        self.charts_title = ctk.CTkLabel(self.charts_header, text="📈 REAL-TIME FOCUS & fatigue ANALYTICS", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#475569")
        self.charts_title.pack(side="left")
        
        # Export options and manual refresh inside analytics card header
        self.btn_export_json = ctk.CTkButton(self.charts_header, text="JSON", fg_color="#F1F5F9", hover_color="#E2E8F0", text_color="#475569", width=60, height=26, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), command=self.action_export_json)
        self.btn_export_json.pack(side="right", padx=(5, 5))
        
        self.btn_export_csv = ctk.CTkButton(self.charts_header, text="CSV Export", fg_color="#F1F5F9", hover_color="#E2E8F0", text_color="#475569", width=80, height=26, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), command=self.action_export_csv)
        self.btn_export_csv.pack(side="right", padx=(5, 0))
        
        self.btn_refresh_charts = ctk.CTkButton(self.charts_header, text="🔄 Refresh Charts", fg_color="#E0F2FE", hover_color="#BAE6FD", text_color="#0369A1", width=110, height=26, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), command=self.action_refresh_charts)
        self.btn_refresh_charts.pack(side="right", padx=10)
        
        # Matplotlib widgets containers
        self.plots_frame = ctk.CTkFrame(self.charts_card, fg_color="transparent")
        self.plots_frame.pack(fill="both", expand=True, padx=15, pady=(5, 10))
        
        self.plot1_container = ctk.CTkFrame(self.plots_frame, fg_color="transparent")
        self.plot1_container.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        self.plot2_container = ctk.CTkFrame(self.plots_frame, fg_color="transparent")
        self.plot2_container.pack(side="right", fill="both", expand=True, padx=(5, 0))
        
        self.canvas_matplotlib1 = None
        self.canvas_matplotlib2 = None
        
        # Load initial empty plots placeholders
        self.action_refresh_charts()

    # ==========================================
    # UI VECTOR DRAWING METHODS
    # ==========================================
    def draw_camera_placeholder(self, event=None):
        """Draws a beautiful flat design visual placeholder in case camera feed is not initialized."""
        if self.is_session_active and self.detector_thread and not self.detector_thread.no_face_detected:
            return # A dynamic frame is currently updating the canvas
            
        canvas_w = self.cam_canvas.winfo_width()
        canvas_h = self.cam_canvas.winfo_height()
        
        if canvas_w < 50 or canvas_h < 50:
            return # Canvas has not been rendered fully yet
            
        self.cam_canvas.delete("all")
        
        # Sleek Apple-inspired background card
        self.cam_canvas.create_rectangle(0, 0, canvas_w, canvas_h, fill="#F8FAFC", outline="")
        
        # Draw central circle icon
        r = 45
        cx, cy = canvas_w // 2, canvas_h // 2 - 20
        self.cam_canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#E0F2FE", outline="")
        self.cam_canvas.create_text(cx, cy, text="👁", fill="#0F82FF", font=("Segoe UI", 32))
        
        # Placeholder descriptions
        if not self.is_session_active:
            title_text = "AI Eye Tracker Standby"
            desc_text = "Click 'Start Focus Session' above to boot the camera feed."
        else:
            title_text = "Locating Face Mesh..."
            desc_text = "Please ensure your face is well-lit and directly in front of the lens."
            
        self.cam_canvas.create_text(cx, cy + r + 25, text=title_text, fill="#1E293B", font=("Segoe UI", 13, "bold"), justify="center")
        self.cam_canvas.create_text(cx, cy + r + 45, text=desc_text, fill="#64748B", font=("Segoe UI", 10), justify="center")

    def draw_focus_gauge(self, score):
        """Programmatically draws an extremely modern vector progress dial representing focus score."""
        self.gauge_canvas.delete("all")
        
        # Circular layout coords
        x0, y0, x1, y1 = 10, 10, 110, 110
        
        # Base ring (Track)
        self.gauge_canvas.create_arc(x0, y0, x1, y1, start=0, extent=360, outline="#F1F5F9", width=10, style="arc")
        
        # Gradient alert colors based on productivity scores
        if score > 70:
            arc_color = "#0F82FF" # Sleek Blue (Focused)
        elif score > 40:
            arc_color = "#FF9100" # Warning Orange (Fatigued)
        else:
            arc_color = "#FF3D00" # Danger Red (Sleeping/Inattentive)
            
        # Progress Arc (Fill)
        angle_extent = -(score / 100.0 * 360)
        self.gauge_canvas.create_arc(x0, y0, x1, y1, start=90, extent=angle_extent, outline=arc_color, width=10, style="arc")
        
        # Central text display
        self.gauge_canvas.create_text(60, 52, text=f"{int(score)}%", fill="#1E293B", font=("Segoe UI", 18, "bold"))
        self.gauge_canvas.create_text(60, 76, text="FOCUS LEVEL", fill="#64748B", font=("Segoe UI", 8, "bold"))

    def render_live_webcam_frame(self, frame_bgr):
        """Handles OpenCV frame parsing, scaling, and real-time Tkinter Canvas updating."""
        if not self.is_session_active:
            return
            
        try:
            canvas_w = self.cam_canvas.winfo_width()
            canvas_h = self.cam_canvas.winfo_height()
            
            if canvas_w < 50 or canvas_h < 50:
                return
                
            # Convert OpenCV BGR array to RGB array
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            
            # Crop/Scale dynamically to perfectly fit the canvas while preserving aspect ratio
            img = Image.fromarray(frame_rgb)
            img_resized = img.resize((canvas_w, canvas_h), Image.Resampling.BILINEAR)
            self.latest_frame_tk = ImageTk.PhotoImage(image=img_resized)
            
            # Update canvas draw thread
            self.cam_canvas.delete("all")
            self.cam_canvas.create_image(0, 0, anchor="nw", image=self.latest_frame_tk)
            
            # Draw dynamic UI alerts overlays directly onto the canvas to look futuristic
            if self.detector_thread:
                # Low light caution banner
                if self.detector_thread.low_light_warning:
                    self.cam_canvas.create_rectangle(10, 10, 160, 34, fill="#FEF3C7", outline="#F59E0B", width=1)
                    self.cam_canvas.create_text(85, 22, text="⚠️ Low Light Environment", fill="#D97706", font=("Segoe UI", 8, "bold"))
                    
                # Multiple users tracking status
                if self.detector_thread.multiple_faces_detected:
                    self.cam_canvas.create_rectangle(10, canvas_h - 34, 210, canvas_h - 10, fill="#E0F2FE", outline="#0F82FF", width=1)
                    self.cam_canvas.create_text(110, canvas_h - 22, text="👥 Multiple Users: Tracking Primary", fill="#0369A1", font=("Segoe UI", 8, "bold"))
                    
                # Phone detection overlay
                if getattr(self.detector_thread, "phone_detected", False):
                    self.cam_canvas.create_rectangle(canvas_w - 140, canvas_h - 34, canvas_w - 10, canvas_h - 10, fill="#FFF3E0", outline="#FF9100", width=1)
                    self.cam_canvas.create_text(canvas_w - 75, canvas_h - 22, text="📱 Phone Detected", fill="#FF9100", font=("Segoe UI", 8, "bold"))

                # Look direction estimation bubble
                self.cam_canvas.create_rectangle(canvas_w - 140, 10, canvas_w - 10, 34, fill="#F8FAFC", outline="#E2E8F0", width=1)
                self.cam_canvas.create_text(canvas_w - 75, 22, text=f"📍 {self.detector_thread.pose_label}", fill="#475569", font=("Segoe UI", 8, "bold"))
                
                # Live numeric EAR display
                self.cam_canvas.create_text(35, canvas_h - 22, text=f"EAR: {self.detector_thread.latest_ear:.2f}", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="w")
                
                # Confidence scores overlay
                self.cam_canvas.create_text(35, canvas_h - 44, text=f"Awake: {self.detector_thread.awake_confidence:.0f}%  Drowsy: {self.detector_thread.drowsy_confidence:.0f}%", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="w")
        except Exception:
            pass

    # ==========================================
    # TIMER AND CLOCK RECURSIONS
    # ==========================================
    def update_clock_and_timers(self):
        """Standard dynamic clock clock-loop update."""
        try:
            current_time = datetime.now().strftime("%I:%M:%S %p")
            self.lbl_clock.configure(text=current_time)
            
            if self.is_session_active and self.detector_thread:
                # Calculate active time
                self.active_elapsed_sec = int(time.time() - self.start_epoch)
                hrs = self.active_elapsed_sec // 3600
                mins = (self.active_elapsed_sec % 3600) // 60
                secs = self.active_elapsed_sec % 60
                self.lbl_timer.configure(text=f"Session Time: {hrs:02d}:{mins:02d}:{secs:02d}", text_color="#0F82FF")
                
                # Update key metrics boxes from active thread
                self.metric_blinks.configure(text=str(self.detector_thread.blink_count))
                self.metric_sleep.configure(text=str(self.detector_thread.sleep_count))
                self.metric_yawns.configure(text=str(self.detector_thread.yawn_count))
                
                f_score = self.detector_thread.focus_score
                self.metric_attention.configure(text=f"{int(f_score)}%")
                
                # Repaint focus gauge
                self.draw_focus_gauge(f_score)
                
                # Render Hazard Level Progress bar
                self.update_fatigue_hazard(f_score, self.detector_thread.current_state)
            else:
                self.lbl_timer.configure(text="Session Time: 00:00:00", text_color="#64748B")
                
            # Recursive looping
            self.after(1000, self.update_clock_and_timers)
        except Exception:
            pass

    def update_fatigue_hazard(self, focus_score, current_state):
        """Dynamically styles and configures hazard labels and meters based on state."""
        hazard_val = (100.0 - focus_score) / 100.0
        self.hazard_progress.set(hazard_val)
        
        # Color coding state matching
        if current_state == "Awake":
            self.lbl_hazard_state.configure(text="SAFE / ACTIVE", text_color="#00C853")
            self.hazard_progress.configure(progress_color="#00C853")
            self.state_badge.configure(text="🟢 AWAKE", text_color="#00C853", fg_color="#E8F5E9")
        elif current_state == "Drowsy":
            self.lbl_hazard_state.configure(text="FATIGUE ALERT", text_color="#FF9100")
            self.hazard_progress.configure(progress_color="#FF9100")
            self.state_badge.configure(text="🟠 DROWSY", text_color="#FF9100", fg_color="#FFF3E0")
        elif current_state == "Sleeping":
            self.lbl_hazard_state.configure(text="CRITICAL: SLEEPING", text_color="#FF3D00")
            self.hazard_progress.configure(progress_color="#FF3D00")
            # Use animated badge instead of static color
            self.state_badge.configure(text="🔴 SLEEPING", text_color="#FF3D00", fg_color="#FFEBEE")
            # Start badge animation to draw attention
            self.start_badge_animation()
            
            # Flash border alert command
            if self.settings.get("enable_flashing"):
                self.trigger_screen_flash()
        elif current_state == "Distracted":
            self.lbl_hazard_state.configure(text="DISTRACTED", text_color="#64748B")
            self.hazard_progress.configure(progress_color="#64748B")
            self.state_badge.configure(text="🟡 DISTRACTED", text_color="#475569", fg_color="#F1F5F9")

        # Automatically clear flash state if user woke up
        if current_state != "Sleeping" and self.is_flashing:
            self.is_flashing = False
            self.outer_border_frame.configure(border_color="#E2E8F0")
            # Stop badge animation if running
            self.stop_badge_animation()

    def trigger_screen_flash(self):
        """Flashes main application outer frame between red and white to gain user attention."""
        try:
            self.is_flashing = True
            self.flash_state = not self.flash_state
            flash_col = "#FF3D00" if self.flash_state else "#FFFFFF"
            self.outer_border_frame.configure(border_color=flash_col)
            # Ensure flashing stops after a short period
            self.after(300, self.stop_screen_flash)
        except Exception:
            pass

    def stop_screen_flash(self):
        """Stops the flashing effect and restores the default border color."""
        try:
            self.is_flashing = False
            self.outer_border_frame.configure(border_color="#E2E8F0")
        except Exception:
            pass

    def start_badge_animation(self):
        """Starts badge animation if not already running."""
        if getattr(self, "_badge_animating", False):
            return
        self._badge_animating = True
        self._badge_anim_state = False
        # Schedule first step and keep after id for cancellation
        self._badge_after_id = self.after(500, self._badge_animation_step)

    def _badge_animation_step(self):
        """Internal helper to continue badge animation while active.
        Wrapped in try/except to avoid errors if UI is destroyed.
        """
        if not getattr(self, "_badge_animating", False):
            return
        try:
            self._badge_anim_state = not getattr(self, "_badge_anim_state", False)
            alert_color = "#FFEBEE" if self._badge_anim_state else "#F1F5F9"
            self.state_badge.configure(fg_color=alert_color)
            # Reschedule next step
            self._badge_after_id = self.after(500, self._badge_animation_step)
        except Exception:
            # If UI has been destroyed, stop animation silently
            self._badge_animating = False

    def stop_badge_animation(self):
        """Stops badge animation and resets color to default."""
        if not getattr(self, "_badge_animating", False):
            return
        self._badge_animating = False
        # Cancel pending after if exists
        after_id = getattr(self, "_badge_after_id", None)
        if after_id:
            try:
                self.after_cancel(after_id)
            except Exception:
                pass
        self.state_badge.configure(fg_color="#F1F5F9")

    # ==========================================
    # ACTION INTERFACE & HANDLERS
    # ==========================================
    def action_toggle_session(self):
        """Starts or pauses the active monitoring session."""
        if not self.is_session_active:
            # START SESSION
            self.session_id = f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            self.start_epoch = time.time()
            self.is_session_active = True
            self.btn_session.configure(text="Pause Focus Session", fg_color="#FF9100", hover_color="#E68200")
            
            # Initialize AI monitoring thread
            self.detector_thread = DetectorThread(
                self.settings,
                self.db,
                self.alarm,
                on_frame_callback=self.render_live_webcam_frame,
                on_state_change_callback=self.event_state_change_handler
            )
            self.detector_thread.start_session(self.session_id)
            self.detector_thread.start()
            
            print(f"[UI] Focus session started successfully: {self.session_id}")
        else:
            # STOP/PAUSE SESSION
            self.action_stop_active_detector()
            self.btn_session.configure(text="Start Focus Session", fg_color="#0F82FF", hover_color="#006AD8")
            self.draw_camera_placeholder()
            self.action_refresh_charts()
            messagebox.showinfo("Session Concluded", f"Focus Session has completed! Details stored in logs.\nAverage Focus: {self.metric_attention.cget('text')}")

    def action_stop_active_detector(self):
        """Safely tears down active threads and camera connections."""
        self.is_session_active = False
        self.state_badge.configure(text="SYSTEM IDLE", text_color="#64748B", fg_color="#F1F5F9")
        self.hazard_progress.set(0)
        self.lbl_hazard_state.configure(text="SAFE", text_color="#00C853")
        if self.is_flashing:
            self.is_flashing = False
            self.outer_border_frame.configure(border_color="#E2E8F0")
            
        if self.detector_thread:
            self.detector_thread.stop()
            self.detector_thread = None
            
        self.alarm.stop()

    def action_reset_session(self):
        """Concludes the active session, clears parameters, and updates dashboards."""
        if self.is_session_active:
            confirm = messagebox.askyesno("Confirm Reset", "Are you sure you want to reset the current session? Any data logged will be completed.")
            if not confirm:
                return
            self.action_toggle_session() # Stop active
            
        # Clear stats
        self.metric_blinks.configure(text="0")
        self.metric_sleep.configure(text="0")
        self.metric_yawns.configure(text="0")
        self.metric_attention.configure(text="100%")
        self.draw_focus_gauge(100.0)
        self.draw_camera_placeholder()
        self.action_refresh_charts()

    def event_state_change_handler(self, old_state, new_state):
        """Dynamic notification callbacks for state transition events."""
        if new_state == "Sleeping":
            # Direct Warning dialog alert
            print("[UI ALERT] SLEEP EVENT DETECTED!")
            # Trigger asynchronous voice popup window
            threading.Thread(target=self.launch_critical_warning_popup, daemon=True).start()
            # Start badge pulsating animation
            self.start_badge_animation()

    def launch_critical_warning_popup(self):
        """Renders an overlay popup warning for the user."""
        popup = tk.Toplevel(self)
        popup.title("FATIGUE WARNING")
        popup.geometry("380x180")
        popup.configure(bg="#FFFFFF")
        popup.attributes("-topmost", True)
        
        # Center popup on window
        x = self.winfo_x() + (self.winfo_width() - 380) // 2
        y = self.winfo_y() + (self.winfo_height() - 180) // 2
        popup.geometry(f"+{x}+{y}")
        
        # Clean red theme layout
        frame = tk.Frame(popup, bg="#FFFFFF", highlightthickness=2, highlightbackground="#FF3D00")
        frame.pack(fill="both", expand=True, padx=5, pady=5)
        
        title = tk.Label(frame, text="⚠️ WAKE UP!", bg="#FFFFFF", fg="#FF3D00", font=("Segoe UI", 18, "bold"))
        title.pack(pady=(20, 5))
        
        body = tk.Label(frame, text="Productivity Dropping! Sleeping Detected.", bg="#FFFFFF", fg="#1E293B", font=("Segoe UI", 11, "normal"))
        body.pack(pady=(0, 15))
        
        btn = tk.Button(
            frame, 
            text="I'm Awake!", 
            bg="#FF3D00", 
            fg="#FFFFFF", 
            activebackground="#E63200", 
            activeforeground="#FFFFFF",
            font=("Segoe UI", 11, "bold"), 
            relief="flat", 
            padx=20, 
            pady=4,
            command=lambda: [self.alarm.stop(), popup.destroy()]
        )
        btn.pack()

    # ==========================================
    # SETTINGS CHANGE LISTENERS
    # ==========================================
    def action_camera_change(self, val):
        self.settings.set("camera_index", int(val))
        if self.is_session_active:
            # Restart thread with new camera index
            messagebox.showinfo("Camera Switched", "Restarting focus session to initialize newly selected camera device...")
            self.action_toggle_session() # Stop
            self.action_toggle_session() # Restart

    def action_ear_change(self, val):
        self.settings.set("ear_threshold", round(float(val), 3))
        self.lbl_ear_txt.configure(text=f"EAR Limit Sensitivity: {self.settings.get('ear_threshold'):.3f}")

    def action_sleep_time_change(self, val):
        self.settings.set("sleep_time_threshold", round(float(val), 1))
        self.lbl_sleep_txt.configure(text=f"Sleep Trigger Sec: {self.settings.get('sleep_time_threshold')}s")

    def action_mar_change(self, val):
        self.settings.set("mar_threshold", round(float(val), 3))
        self.lbl_mar_txt.configure(text=f"MAR Yawn Limit: {self.settings.get('mar_threshold'):.3f}")

    def action_sound_change(self, val):
        self.settings.set("alarm_sound", val)
        self.alarm.set_sound(val)

    def action_volume_change(self, val):
        self.settings.set("volume", round(float(val), 2))
        self.alarm.set_volume(val)

    def action_toggle_alarms(self):
        self.settings.set("enable_alarms", self.switch_alarm.get() == 1)

    def action_toggle_flashing(self):
        self.settings.set("enable_flashing", self.switch_flash.get() == 1)

    def action_toggle_screenshots(self):
        self.settings.set("enable_screenshots", self.switch_screenshot.get() == 1)

    def action_test_alarm(self):
        """Toggles the alarm playback manually for checking audio output levels."""
        if not self.alarm.is_playing:
            self.alarm.set_sound(self.combo_sound.get())
            self.alarm.set_volume(self.slider_vol.get())
            self.alarm.play(loop=False)
            self.btn_test_sound.configure(text="🛑 Mute Test", fg_color="#FEE2E2", text_color="#EF4444")
        else:
            self.alarm.stop()
            self.btn_test_sound.configure(text="⚡ Test Sound", fg_color="#F1F5F9", text_color="#475569")

    # ==========================================
    # ANALYTICS DISPLAY CONTROLLERS
    # ==========================================
    def action_refresh_charts(self):
        """Cleans and re-mounts visual analytics plots on target canvas regions."""
        # 1. Purge old canvases
        if self.canvas_matplotlib1:
            self.canvas_matplotlib1.get_tk_widget().destroy()
        if self.canvas_matplotlib2:
            self.canvas_matplotlib2.get_tk_widget().destroy()
            
        target_session = self.session_id if self.session_id else "demo"
        
        # 2. Render fresh figures from Analytics Module
        fig1 = aly.generate_focus_chart(target_session)
        fig2 = aly.generate_fatigue_chart(target_session)
        
        # 3. Mount to CustomTkinter frames
        self.canvas_matplotlib1 = FigureCanvasTkAgg(fig1, master=self.plot1_container)
        self.canvas_matplotlib1.draw()
        self.canvas_matplotlib1.get_tk_widget().pack(fill="both", expand=True)
        
        self.canvas_matplotlib2 = FigureCanvasTkAgg(fig2, master=self.plot2_container)
        self.canvas_matplotlib2.draw()
        self.canvas_matplotlib2.get_tk_widget().pack(fill="both", expand=True)

    def action_export_csv(self):
        """Converts database records into printable, spreadsheet-friendly CSV sheet."""
        if not self.session_id:
            messagebox.showwarning("Export Failed", "Please start a focus session before attempting report exports.")
            return
            
        path = aly.export_csv_report(self.session_id)
        if path:
            messagebox.showinfo("Export Successful", f"CSV Focus logs written to reports folder:\n📂 {path}")
        else:
            messagebox.showerror("Export Failed", "Could not compile SQLite tables into CSV sheet.")

    def action_export_json(self):
        """Converts database records into highly structured standard JSON file."""
        if not self.session_id:
            messagebox.showwarning("Export Failed", "Please start a focus session before attempting report exports.")
            return
            
        path = aly.export_json_report(self.session_id)
        if path:
            messagebox.showinfo("Export Successful", f"JSON data tree successfully written to reports folder:\n📂 {path}")
        else:
            messagebox.showerror("Export Failed", "Could not parse session logs into JSON hierarchy.")

    # ==========================================
    # EXIT ROUTINE CLEANUPS
    # ==========================================
    def on_closing(self):
        """Ensures threads are joined, cameras are released, and settings saved on close."""
        self.action_stop_active_detector()
        # Ensure any badge animation is stopped to avoid background errors
        try:
            self.stop_badge_animation()
        except Exception:
            pass
        self.settings.save_settings()
        self.destroy()
