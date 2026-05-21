import customtkinter as ctk
import tkinter as tk
import time
import threading

class SplashScreen(ctk.CTkToplevel):
    def __init__(self, parent, on_load_complete_callback):
        super().__init__(parent)
        self.parent = parent
        self.on_load_complete = on_load_complete_callback
        
        # Make borderless
        self.overrideredirect(True)
        
        # Configure window dimensions and center dynamically
        self.width = 520
        self.height = 360
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = (screen_w - self.width) // 2
        y = (screen_h - self.height) // 2
        self.geometry(f"{self.width}x{self.height}+{x}+{y}")
        
        # Force white theme
        self.configure(fg_color="#FFFFFF")
        
        # Glassmorphic style fine border simulating a sleek card shadow
        self.border_frame = ctk.CTkFrame(self, fg_color="#FFFFFF", border_color="#E2E8F0", border_width=2, corner_radius=16)
        self.border_frame.pack(fill="both", expand=True, padx=4, pady=4)
        
        # Title Label with modern typography
        self.title_label = ctk.CTkLabel(
            self.border_frame, 
            text="HARVIX SYSTEM",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"), 
            text_color="#1E293B"
        )
        self.title_label.pack(pady=(45, 5))
        
        # Subtitle
        self.subtitle_label = ctk.CTkLabel(
            self.border_frame, 
            text="AI Smart Sleep & Productivity Assistant",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="normal"), 
            text_color="#64748B"
        )
        self.subtitle_label.pack(pady=(0, 20))
        
        # Glowing Canvas loading ring
        self.canvas = tk.Canvas(self.border_frame, width=90, height=90, bg="#FFFFFF", highlightthickness=0)
        self.canvas.pack(pady=10)
        self.angle = 0
        self.glow_val = 0
        self.glow_dir = 1
        
        # Dynamic Loading Details
        self.status_label = ctk.CTkLabel(
            self.border_frame, 
            text="Initializing core engines...", 
            font=ctk.CTkFont(family="Segoe UI", size=11, slant="italic"), 
            text_color="#0F82FF"
        )
        self.status_label.pack(pady=(15, 5))
        
        # Progress Bar
        self.progress = ctk.CTkProgressBar(
            self.border_frame, 
            width=320, 
            height=6, 
            corner_radius=3,
            progress_color="#0F82FF",
            fg_color="#F1F5F9"
        )
        self.progress.set(0)
        self.progress.pack(pady=(0, 20))
        
        # Start animations
        self.animate_ring()
        self.animate_glow()
        
        # Execute background load operations
        threading.Thread(target=self.load_application_data, daemon=True).start()

    def animate_ring(self):
        """Draws and updates a rotating double-accent circular loading arc."""
        try:
            if not self.winfo_exists():
                return
            self.canvas.delete("all")
            
            # Draw soft background guide circle
            self.canvas.create_oval(10, 10, 80, 80, outline="#F1F5F9", width=4)
            
            # Draw two elegant sweeping arcs
            self.canvas.create_arc(10, 10, 80, 80, start=self.angle, extent=80, outline="#0F82FF", width=5, style="arc")
            self.canvas.create_arc(10, 10, 80, 80, start=self.angle+180, extent=80, outline="#0F82FF", width=5, style="arc")
            
            self.angle = (self.angle + 8) % 360
            self.after(25, self.animate_ring)
        except Exception:
            pass

    def animate_glow(self):
        """Animates a soft orange/blue light breathing effect to resemble a responsive AI sensor."""
        try:
            if not self.winfo_exists():
                return
            self.glow_val += 2 * self.glow_dir
            if self.glow_val >= 25 or self.glow_val <= 0:
                self.glow_dir *= -1
                
            color_val = int(130 + self.glow_val * 4) # oscillate BGR colors
            hex_color = f"#0F82{color_val:02X}"
            self.status_label.configure(text_color=hex_color)
            
            self.after(50, self.animate_glow)
        except Exception:
            pass

    def load_application_data(self):
        """Runs the boot sequence and simulated pre-loads."""
        steps = [
            ("Connecting database & checking logs...", 0.2, 0.6),
            ("Loading AI FaceMesh geometry models...", 0.4, 0.4),
            ("Initializing low-latency Audio mixers...", 0.6, 0.5),
            ("Calibrating camera devices & frame pipelines...", 0.8, 0.4),
            ("HARVIX system active and running!", 1.0, 0.3)
        ]
        
        try:
            for msg, progress_val, sleep_dur in steps:
                time.sleep(sleep_dur)
                if self.winfo_exists():
                    self.status_label.configure(text=msg)
                    self.progress.set(progress_val)
                    
            # Fade away window and complete
            time.sleep(0.3)
            if self.winfo_exists():
                self.destroy()
                self.on_load_complete()
        except Exception:
            pass
