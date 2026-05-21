import os
import json

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

DEFAULT_SETTINGS = {
    "ear_threshold": 0.22,
    "mar_threshold": 0.55,
    "sleep_time_threshold": 2.0,      # Seconds of eyes closed to declare SLEEPING
    "drowsy_time_threshold": 0.8,     # Seconds of eyes closed to declare DROWSY
    "volume": 0.7,
    "alarm_sound": "Digital Beep",
    "camera_index": 0,
    "enable_alarms": True,
    "enable_flashing": True,
    "enable_screenshots": False,
    "session_duration_minutes": 25,
    "low_light_threshold": 40,
    "head_pose_deviation_threshold": 2.5 # Pose deviation before flag inattentive
}

class SettingsManager:
    def __init__(self):
        self.settings = DEFAULT_SETTINGS.copy()
        self.load_settings()

    def load_settings(self):
        """Loads configuration from JSON file or creates defaults."""
        if os.path.exists(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r") as f:
                    loaded = json.load(f)
                    # Merge with default settings to handle missing keys dynamically
                    for k, v in DEFAULT_SETTINGS.items():
                        if k not in loaded:
                            loaded[k] = v
                    self.settings = loaded
            except Exception as e:
                print(f"[SETTINGS ERROR] Failed to parse settings.json: {e}. Reverting to defaults.")
                self.settings = DEFAULT_SETTINGS.copy()
        else:
            self.save_settings()

    def save_settings(self):
        """Serializes current configurations back to JSON file."""
        try:
            with open(SETTINGS_PATH, "w") as f:
                json.dump(self.settings, f, indent=4)
        except Exception as e:
            print(f"[SETTINGS ERROR] Failed to write settings.json: {e}")

    def get(self, key):
        """Returns the value for a config key."""
        return self.settings.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key, value):
        """Updates a configuration value and immediately commits to disk."""
        if key in self.settings:
            # Type cast appropriately
            target_type = type(DEFAULT_SETTINGS[key])
            try:
                self.settings[key] = target_type(value)
                self.save_settings()
            except (ValueError, TypeError):
                self.settings[key] = value
                self.save_settings()
        else:
            self.settings[key] = value
            self.save_settings()
            
    def get_all(self):
        """Returns the entire configuration dictionary."""
        return self.settings
