import cv2
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk

class WebcamDebugApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Webcam Debugger")
        self.geometry("800x600")
        self.configure(fg_color="#FFFFFF")
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        # Canvas for video feed
        self.video_canvas = tk.Canvas(self, bg="#000000", highlightthickness=0)
        self.video_canvas.pack(fill="both", expand=True, padx=10, pady=10)

        # Control button
        self.btn_start = ctk.CTkButton(self, text="Start Focus Session", width=200, height=40,
                                       command=self.start_session)
        self.btn_start.place(relx=0.5, rely=0.95, anchor="s")

        self.cap = None
        self.frame_image = None
        self.running = False
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def start_session(self):
        if self.running:
            return
        print("[DEBUG] Attempting to open webcam...")
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            print("[ERROR] Unable to access webcam.")
            messagebox.showerror("Webcam Error", "Unable to access webcam.")
            return
        print("[DEBUG] Webcam opened successfully.")
        self.running = True
        self.btn_start.configure(state="disabled")
        self.update_frame()

    def update_frame(self):
        if not self.running:
            return
        ret, frame = self.cap.read()
        if not ret:
            print("[ERROR] Frame capture failed.")
            self.stop_session()
            return
        print("[DEBUG] Frame captured.")
        # Convert BGR to RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        # Resize to canvas size while preserving aspect ratio
        canvas_w = self.video_canvas.winfo_width()
        canvas_h = self.video_canvas.winfo_height()
        if canvas_w > 0 and canvas_h > 0:
            img = Image.fromarray(frame_rgb)
            img_resized = img.resize((canvas_w, canvas_h), Image.Resampling.BILINEAR)
            self.frame_image = ImageTk.PhotoImage(image=img_resized)
            self.video_canvas.create_image(0, 0, anchor="nw", image=self.frame_image)
            print("[DEBUG] Frame rendered to canvas.")
        # Schedule next frame
        self.after(30, self.update_frame)  # approx 30 FPS

    def stop_session(self):
        self.running = False
        if self.cap and self.cap.isOpened():
            self.cap.release()
            print("[DEBUG] Webcam released.")
        self.btn_start.configure(state="normal")
        self.video_canvas.delete("all")
        self.video_canvas.create_text(self.video_canvas.winfo_width() // 2,
                                     self.video_canvas.winfo_height() // 2,
                                     text="Webcam not active",
                                     fill="#CCCCCC", font=("Segoe UI", 20))

    def on_close(self):
        self.stop_session()
        self.destroy()

if __name__ == "__main__":
    app = WebcamDebugApp()
    app.mainloop()
