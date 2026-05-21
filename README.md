# 🌟 AURA: AI Smart Sleep Detection & Productivity Monitoring System

A highly modern, visually attractive, and scalable desktop AI application built using Python, MediaPipe, OpenCV, SQLite, and CustomTkinter. 

AURA tracks user focus in real-time, monitors fatigue markers (blinks, yawns, eye closure), calculates continuous productivity metrics, sounds smart alarms when you sleep, and produces beautiful integrated analytics graphs—running 100% offline and optimized to run smoothly on standard laptops.

---

## 📸 Main Dashboard Features

✔ **Sleek Light-Mode Apple Aesthetic**: Rounded glassmorphism card panels with soft borders and crisp Segoe UI typography.  
✔ **Live AI Computer Vision Feed**: Real-time facial landmark mapping using **MediaPipe FaceMesh**, showcasing active iris tracking, eye aspect ratios (EAR), and yawning metrics (MAR).  
✔ **Dynamic State Indicators**: Dynamically color-coded status badges: `🟢 AWAKE` (Green), `🟠 DROWSY` (Orange), `🔴 SLEEPING` (Red), and `🟡 DISTRACTED` (Gray).  
✔ **Continuous Focus Gauges**: Programmatic vector circle graphs calculating focus scores in real-time.  
✔ **Hazard Alerts & Screen Flasher**: Asynchronous window-border alerts flashing red during sleep events, combined with customizable sound profiles.  
✔ **Embedded Analytical Charts**: Real-time Matplotlib subplots displaying Focus Scores and Fatigue categories directly on the GUI dashboard.  
✔ **Custom Calibration Controls**: Configurable camera indices, EAR/MAR threshold sliders, custom sleep time durations, and audio volume mixers.

---

## 📐 System Architecture Diagram

```mermaid
graph TD
    A[Webcam Capture Thread] -->|Raw Frame| B[MediaPipe FaceMesh Pipeline]
    B -->|468 landmarks & Irises| C[AI Detector Engine]
    C -->|EAR / MAR / Head Pose| D[Productivity Scoring Engine]
    C -->|State Transitions| E[Smart Alarm Controller]
    C -->|Live Metrics & Diagnostics| F[CustomTkinter Dashboard UI]
    D -->|Timeseries Logs| G[SQLite Database]
    F -->|Calibration Values| C
    E -->|Pygame Mixer Channel| H[Synthetic WAV Sound Generators]
    G -->|Historical Aggregations| I[Matplotlib Analytics Engine]
    I -->|Focus / Fatigue Charts| F
    G -->|CSV / JSON Exports| J[Reports Output Directory]
```

### State Machine Flowchart

```mermaid
stateDiagram-v2
    [*] --> Idle: Launch AURA Application
    Idle --> Tracking_Active: Toggle "Start Focus Session"
    
    state Tracking_Active {
        [*] --> Awake_State : Detects Face
        Awake_State --> Drowsy_State : Eye aspect ratio (EAR) < threshold for > 0.8s
        Drowsy_State --> Sleeping_State : Eye aspect ratio (EAR) < threshold for > 2.0s
        Drowsy_State --> Awake_State : Eyes Open (EAR >= threshold)
        
        Awake_State --> Distracted_State : Head turned away or looking down for > 3.0s
        Distracted_State --> Awake_State : Head returned center
        
        Sleeping_State --> Awake_State : Eyes Open (EAR >= threshold)
        
        note right of Sleeping_State : Triggers red screen-border flashing, plays audio alarm, & popups notification.
    }
    
    Tracking_Active --> Idle : Toggle "Pause Focus Session"
```

---

## 📁 Project Structure

```
/SleepDetectAlarm
    /assets
        /sounds/        <- Dynamically synthesized alarm files (.wav)
    /database/          <- sqlite3 database storing focus scores & events
    /reports/           <- Exported CSV and JSON metrics sheets
    /screenshots/       <- Saved screenshots of sleep incidents
    /ui/
        __init__.py     <- Packages setup file
        dashboard.py    <- Main CustomTkinter layout and widget controller
        splash.py       <- Borderless startup splash window and loading animations
    alarm.py            <- Low-latency pygame audio triggers & synthetic WAV wave makers
    analytics.py        <- Matplotlib graphing builders and Excel/JSON exporters
    database.py         <- SQLite database schema, inserts, and daily reports
    detector.py         <- Multithreaded OpenCV camera feed & MediaPipe AI engine
    main.py             <- Application entry point coordinating startup sequence
    requirements.txt    <- Python library dependencies definitions
    settings.py         <- JSON configuration storage manager
    README.md           <- User installation and guide manual (This file)
```

---

## 🧠 AI Detection Metrics

### 1. Eye Aspect Ratio (EAR)
We evaluate the proximity of eyelids by taking 6 specific landmark coordinate vectors from the Face Mesh output:
$$\text{EAR} = \frac{\|p_2 - p_6\| + \|p_3 - p_5\|}{2 \|p_1 - p_4\|}$$
*   **Blink**: Drop in EAR for $< 0.4$ seconds.
*   **Drowsy**: Continuous drop below threshold (default `0.22`) for $\ge 0.8$ seconds.
*   **Sleeping**: Continuous drop below threshold for $\ge 2.0$ seconds.

### 2. Mouth Aspect Ratio (MAR) & Yawn
$$\text{MAR} = \frac{\|m_2 - m_8\| + \|m_3 - m_7\| + \|m_4 - m_6\|}{2 \|m_1 - m_5\|}$$
If $\text{MAR} \ge 0.55$ for 1.5+ seconds, a Yawn event is recorded, deducting Focus points.

### 3. Head Pose Tracking
By monitoring the relative distances from the Nose tip to the inner left/right eye nodes and forehead/chin landmarks, we calculate look-direction ratios. Tilted heads or looking away registers as `Distracted` status, gradually decaying productivity.

---

## 🛠 Beginner Setup & Installation Guide

### Prerequisites
- **Python 3.11** (Recommended, but supports Python 3.9+)
- Laptop with a functional Webcam.

### Step 1: Install Dependencies
Open your Command Prompt (CMD) or PowerShell and navigate to the project directory, then run:
```bash
pip install -r requirements.txt
```

### Step 2: Running the Application
Start the system by executing the `main.py` entry point:
```bash
python main.py
```

### Step 3: Calibrate Sensitivities
1. The app will launch with a **Modern Splash Loader** doing initialization tasks before starting.
2. Click **Start Focus Session** to boot your webcam feed.
3. If the default settings are too sensitive (e.g. tracking drowsiness while reading), use the **System Parameter Calibration** sliders on the bottom-right:
    - **EAR Limit**: Increase if eyes closed are missed; decrease if squinting triggers alarms.
    - **MAR Limit**: Adjust to capture yawns without triggering on standard talking.
    - **Sleep Trigger**: Increase if you want longer warnings before active alarm sound play.

---

## 🛡 Robust Error Handling

- **Camera Disconnection**: Safe timeouts and re-connection threads. If index 0 fails, AURA continuously retries in a background loop without locking up the UI thread.
- **Multiple Faces**: Handles tracking of the primary user closest to the camera (the largest face mesh region) and displays a header caution if other individuals are detected.
- **Low Ambient Light**: Constantly tracks frame brightness. When it falls below threshold, a warning overlay appears, and a fast contrast CLAHE algorithm enhances the frames before landmark calculation.
- **Failsafe Audio**: Synthesizes standard `.wav` wave files using python's built-in `wave` module at startup if `/assets/sounds/` folder is empty.

---

## 🏆 Hackathon & Review Pitch Highlights

- **Dynamic Vector GUI**: Demonstrates extreme Tkinter capability using custom-drawn canvas gauge indicators and integrated high-speed PIL canvas wrappers.
- **Zero Cloud Costs**: 100% offline edge processing. Zero APIs or server endpoints required.
- **Lightweight Architecture**: Downsampled OpenCV processing capped at 30 FPS saves CPU and runs flawlessly on low-tier laptops with 8GB RAM.
- **SQLite Database Integration**: Keeps active track logs, allowing users to inspect historical trends.
