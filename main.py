import customtkinter as ctk
import os
import sys

# Ensure project root is in path for absolute/relative imports
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from settings import SettingsManager
from ui.dashboard import MainDashboard
from ui.splash import SplashScreen

def main():
    """Main boot loader function of the AURA productivity monitor system."""
    # 1. Initialize calibration settings manager
    settings_manager = SettingsManager()
    
    # 2. Build master dashboard window (sub-managers like SQLite DB and pygame mixers are initialized inside)
    app = MainDashboard(settings_manager)
    
    # 3. Withdraw the main dashboard from sight while splash loader operates
    app.withdraw()
    
    # 4. Spawn borderless startup splash screen
    # Pass the dashboard's deiconify function as the callback on boot completion
    splash = SplashScreen(app, on_load_complete_callback=app.deiconify)
    
    # 5. Execute GUI main loop
    app.mainloop()

if __name__ == "__main__":
    main()
