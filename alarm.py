import winsound
import threading
import time

class AlarmSystem:
    """Simplified alarm system using Windows winsound beep.
    Provides non-blocking alarm playback in a daemon thread.
    Compatible with existing UI code expecting methods: play, stop,
    set_volume, set_sound, get_available_sounds, play_voice_alert.
    """

    def __init__(self):
        self.alarm_active = False
        # Verify speaker at startup
        try:
            winsound.Beep(1000, 300)
            print("[HARVIX] Startup speaker test successful.")
        except Exception:
            print("[HARVIX WARNING] Speaker/Audio device unavailable.")
            self._show_warning_popup()

    def _show_warning_popup(self):
        # Placeholder for UI warning; simply logs for now.
        print("[HARVIX] Windows audio output unavailable.")

    def _play_alarm_thread(self, loop: bool = True):
        print("[HARVIX] Alarm Started")
        try:
            if loop:
                while self.alarm_active:
                    print("[HARVIX] PLAYING BEEP")
                    winsound.Beep(2500, 700)  # frequency Hz, duration ms
                    # Check active state during the sleep gap
                    for _ in range(10):
                        if not self.alarm_active:
                            break
                        time.sleep(0.01)
            else:
                print("[HARVIX] PLAYING BEEP")
                winsound.Beep(2500, 700)
        except Exception as e:
            print(f"[HARVIX] Alarm playback error: {e}")
        finally:
            self.alarm_active = False
            print("[HARVIX] Alarm Finished")

    def play(self, loop: bool = True):
        """Public method to trigger the alarm if not already active."""
        if self.alarm_active:
            print("[HARVIX] Alarm already active, ignoring duplicate trigger.")
            return
        self.alarm_active = True
        threading.Thread(target=self._play_alarm_thread, args=(loop,), daemon=True).start()

    def stop(self):
        """Sets alarm_active to False to stop the playback loop."""
        self.alarm_active = False
        print("[HARVIX] Alarm Stopped")

    # Compatibility stubs – UI may call these but they are no‑ops in this simple implementation.
    def set_volume(self, value):
        pass

    def set_sound(self, name):
        pass

    def get_available_sounds(self):
        return []

    def play_voice_alert(self):
        # Placeholder for TTS; not implemented.
        pass
