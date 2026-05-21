import os
import csv
import json
import numpy as np
import matplotlib
matplotlib.use("TkAgg") # Failsafe backend to embed smoothly with CustomTkinter/Tkinter canvas
import matplotlib.pyplot as plt
from datetime import datetime
import database as db

REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")

def ensure_reports_dir():
    if not os.path.exists(REPORTS_DIR):
        os.makedirs(REPORTS_DIR)

def get_light_theme_styles():
    """Returns custom style configurations matching our soft-blue light design language."""
    return {
        "bg_color": "#FFFFFF",
        "grid_color": "#E2E8F0",
        "text_color": "#1E293B",
        "primary_blue": "#0F82FF",
        "orange_drowsy": "#FF9100",
        "red_sleep": "#FF3D00",
        "green_active": "#00C853",
        "slate_distracted": "#64748B",
        "font_family": "Segoe UI"
    }

def generate_focus_chart(session_id):
    """Generates an embedded Matplotlib Figure detailing Focus Score trend over time."""
    logs = db.get_historical_focus(session_id)
    styles = get_light_theme_styles()
    
    fig, ax = plt.subplots(figsize=(6, 3), dpi=100)
    fig.patch.set_facecolor(styles["bg_color"])
    ax.set_facecolor(styles["bg_color"])
    
    if not logs:
        # Placeholder text when there is no data to plot yet
        ax.text(0.5, 0.5, "Awaiting session data logging...", 
                ha='center', va='center', color=styles["slate_distracted"], 
                fontfamily=styles["font_family"], fontsize=12)
        ax.set_axis_off()
        return fig
        
    timestamps = [datetime.fromisoformat(row[0]) for row in logs]
    scores = [row[1] for row in logs]
    
    # Format time values relative to the session start in MM:SS
    start_time = timestamps[0]
    relative_times = [int((t - start_time).total_seconds()) for t in timestamps]
    time_labels = [f"{m//60:02d}:{m%60:02d}" for m in relative_times]
    
    # Plot line
    ax.plot(relative_times, scores, color=styles["primary_blue"], linewidth=2.5, label="Focus Score %")
    # Soft blue gradient fill under the curve
    ax.fill_between(relative_times, scores, color=styles["primary_blue"], alpha=0.12)
    
    # Set labels & aesthetics
    ax.set_title("Focus & Productivity Progression", fontsize=11, fontweight="bold", 
                 color=styles["text_color"], pad=10, fontfamily=styles["font_family"])
    ax.set_ylim(-5, 105)
    
    # Modern grid and frame spines adjustment
    ax.grid(True, linestyle="--", alpha=0.6, color=styles["grid_color"])
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(styles["grid_color"])
    ax.spines['bottom'].set_color(styles["grid_color"])
    
    ax.tick_params(colors=styles["slate_distracted"], labelsize=8)
    
    # Limit number of visible x-ticks for clean appearance
    if len(relative_times) > 8:
        indices = [int(i) for i in np.linspace(0, len(relative_times)-1, 8)]
        ax.set_xticks([relative_times[idx] for idx in indices])
        ax.set_xticklabels([time_labels[idx] for idx in indices])
    else:
        ax.set_xticks(relative_times)
        ax.set_xticklabels(time_labels)
        
    plt.tight_layout()
    return fig

def generate_fatigue_chart(session_id):
    """Generates an embedded Matplotlib bar chart summarizing logged fatigue events."""
    events = db.get_historical_events(session_id)
    styles = get_light_theme_styles()
    
    fig, ax = plt.subplots(figsize=(6, 3), dpi=100)
    fig.patch.set_facecolor(styles["bg_color"])
    ax.set_facecolor(styles["bg_color"])
    
    categories = ["Drowsy", "Sleeping", "Yawn", "Distracted"]
    colors = [styles["orange_drowsy"], styles["red_sleep"], styles["primary_blue"], styles["slate_distracted"]]
    
    if not events:
        # Visual placeholder when no alerts have occurred yet (which is a good sign!)
        ax.text(0.5, 0.5, "Excellent! No fatigue anomalies logged.", 
                ha='center', va='center', color=styles["green_active"], 
                fontfamily=styles["font_family"], fontsize=12, fontweight="bold")
        ax.set_axis_off()
        return fig
        
    # Count occurrences
    counts = {cat: 0 for cat in categories}
    for row in events:
        evt_type = row[1]
        if evt_type in counts:
            counts[evt_type] += 1
            
    y_pos = range(len(categories))
    y_val = [counts[cat] for cat in categories]
    
    # Bar drawing
    bars = ax.bar(categories, y_val, color=colors, width=0.5, edgecolor=styles["grid_color"], linewidth=0.5)
    
    # Aesthetics
    ax.set_title("Fatigue & Interruption Breakdown", fontsize=11, fontweight="bold", 
                 color=styles["text_color"], pad=10, fontfamily=styles["font_family"])
    
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(styles["grid_color"])
    ax.spines['bottom'].set_color(styles["grid_color"])
    ax.grid(True, axis='y', linestyle="--", alpha=0.5, color=styles["grid_color"])
    ax.tick_params(colors=styles["slate_distracted"], labelsize=8)
    
    # Set y-axis integer limit only
    max_val = max(y_val)
    ax.set_yticks(range(0, int(max_val) + 2))
    
    # Add numerical labels on top of the bars
    for bar in bars:
        height = bar.get_height()
        if height > 0:
            ax.annotate(f'{int(height)}',
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 2),  # 2 points vertical offset
                        textcoords="offset points",
                        ha='center', va='bottom', fontsize=8, 
                        color=styles["text_color"], fontweight="bold")
            
    plt.tight_layout()
    return fig

def export_csv_report(session_id):
    """Exports session metrics and focus timeline as an Excel-compatible CSV report."""
    ensure_reports_dir()
    stats = db.get_session_stats(session_id)
    logs = db.get_historical_focus(session_id)
    
    if not stats:
        return None
        
    filename = f"report_{session_id}.csv"
    filepath = os.path.join(REPORTS_DIR, filename)
    
    try:
        with open(filepath, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # 1. Summary Header
            writer.writerow(["=================================================="])
            writer.writerow(["AI SMART SLEEP & PRODUCTIVITY SYSTEM SESSION REPORT"])
            writer.writerow(["=================================================="])
            writer.writerow([])
            writer.writerow(["Session ID", stats["session_id"]])
            writer.writerow(["Start Time", stats["start_time"]])
            writer.writerow(["End Time", stats["end_time"]])
            writer.writerow(["Duration (sec)", stats["duration_seconds"]])
            writer.writerow(["Average Focus Score (%)", stats["avg_focus"]])
            writer.writerow(["Total Blinks Detected", stats["total_blinks"]])
            writer.writerow(["Total Yawns Detected", stats["total_yawns"]])
            writer.writerow(["Total Sleep Incidents", stats["total_sleeps"]])
            writer.writerow([])
            
            # 2. Raw Time Series Logs
            writer.writerow(["--------------------------------------------------"])
            writer.writerow(["TIME-SERIES FOCUS AND BIOMETRIC LOGS"])
            writer.writerow(["--------------------------------------------------"])
            writer.writerow(["Timestamp", "Focus Score (%)", "Eye Aspect Ratio (EAR)", "Mouth Aspect Ratio (MAR)", "State Classification"])
            
            for row in logs:
                writer.writerow([row[0], row[1], row[2], row[3], row[4]])
                
        return filepath
    except Exception as e:
        print(f"[ANALYTICS ERROR] Failed to export CSV: {e}")
        return None

def export_json_report(session_id):
    """Exports structured session statistics and tracking timeline in JSON format."""
    ensure_reports_dir()
    stats = db.get_session_stats(session_id)
    logs = db.get_historical_focus(session_id)
    events = db.get_historical_events(session_id)
    
    if not stats:
        return None
        
    filename = f"report_{session_id}.json"
    filepath = os.path.join(REPORTS_DIR, filename)
    
    report_data = {
        "system": "AI Smart Sleep & Productivity Monitoring System",
        "exported_at": datetime.now().isoformat(),
        "session_summary": stats,
        "fatigue_events": [
            {
                "timestamp": row[0],
                "event_type": row[1],
                "duration_seconds": row[2]
            } for row in events
        ],
        "focus_timeline": [
            {
                "timestamp": row[0],
                "focus_score": row[1],
                "ear": row[2],
                "mar": row[3],
                "state": row[4]
            } for row in logs
        ]
    }
    
    try:
        with open(filepath, 'w') as f:
            json.dump(report_data, f, indent=4)
        return filepath
    except Exception as e:
        print(f"[ANALYTICS ERROR] Failed to export JSON: {e}")
        return None
