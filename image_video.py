import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk
from gtts import gTTS
import pygame
import threading
import time
import io
from googletrans import Translator

# -----------------------------
# Model setup
# -----------------------------
model_folder = r"C:\Users\Edify\Desktop\ML_Obj\models"

prototxt_path = os.path.join(model_folder, "rl_boundary_making.prototxt")
caffemodel_path = os.path.join(model_folder, "dqn_learning.caffemodel")

if not os.path.exists(prototxt_path) or not os.path.exists(caffemodel_path):
    raise FileNotFoundError(
        f"\n Model files not found!\n"
        f"Expected files:\n"
        f"  • {prototxt_path}\n"
        f"  • {caffemodel_path}\n\n"
        f"Please ensure both files exist in: {model_folder}"
    )

print("[INFO] Loading model...")
net = cv2.dnn.readNetFromCaffe(prototxt_path, caffemodel_path)
print("[INFO] Model loaded successfully ✅")

# -----------------------------
# Object Classes with Descriptions
# -----------------------------
CLASSES = [
    "background", "aeroplane", "bicycle", "bird", "boat",
    "bottle", "bus", "car", "cat", "chair", "cow", "diningtable",
    "dog", "horse", "motorbike", "person", "pottedplant", "sheep",
    "sofa", "train", "tvmonitor"
]

CLASS_DESCRIPTIONS = {
    "background": "Background or no specific object",
    "aeroplane": "A powered flying vehicle with fixed wings and a weight greater than that of the air it displaces",
    "bicycle": "A vehicle composed of two wheels held in a frame one behind the other, propelled by pedals and steered with handlebars attached to the front wheel",
    "bird": "A warm-blooded egg-laying vertebrate animal distinguished by the possession of feathers, wings, a beak, and typically the ability to fly",
    "boat": "A small vessel for traveling on water, propelled by oars, sails, or an engine",
    "bottle": "A container, typically made of glass or plastic, with a narrow neck, used for storing drinks or other liquids",
    "bus": "A large motor vehicle carrying passengers by road, typically one serving the public on a fixed route and for a fare",
    "car": "A road vehicle, typically with four wheels, powered by an internal combustion engine and able to carry a small number of people",
    "cat": "A small domesticated carnivorous mammal with soft fur, a short snout, and retractable claws",
    "chair": "A separate seat for one person, typically with a back and four legs",
    "cow": "A fully grown female animal of a domesticated breed of ox, kept to produce milk or beef",
    "diningtable": "A table on which meals are served in a dining room",
    "dog": "A domesticated carnivorous mammal that typically has a long snout, an acute sense of smell, and a barking, howling, or whining voice",
    "horse": "A large plant-eating domesticated mammal with solid hoofs and a flowing mane and tail, used for riding, racing, and to carry and pull loads",
    "motorbike": "A two-wheeled vehicle that is powered by a motor and has no pedals",
    "person": "A human being regarded as an individual",
    "pottedplant": "A plant growing in a flowerpot or other container",
    "sheep": "A domesticated ruminant animal with a thick woolly coat and (typically only in the male) curving horns",
    "sofa": "A long upholstered seat with a back and arms, for two or more people",
    "train": "A series of railroad cars moved as a unit by a locomotive or by integral motors",
    "tvmonitor": "A device with a screen for receiving television signals"
}

COLORS = np.random.uniform(0, 255, size=(len(CLASSES), 3))

class ObjectDetectionApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Advanced Object Detection with Multilingual Voice Output")
        self.root.geometry("1200x800")
        self.root.configure(bg='#2c3e50')
        
        # Initialize components
        self.translator = Translator()
        self.current_language = 'en'
        self.detected_objects = []
        self.is_playing_video = False
        self.cap = None
        self.out = None
        
        # Initialize pygame mixer
        pygame.mixer.init()
        
        # Language codes
        self.languages = {
            'English': 'en',
            'Kannada': 'kn', 
            'Telugu': 'te',
            'Hindi': 'hi'
        }
        
        # Global speech control
        self.last_spoken_objects = set()
        self.last_speak_time = 0
        self.speak_cooldown = 5
        
        self.setup_ui()
        
    def setup_ui(self):
        # Create main paned window for resizable sections
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left frame for image/video and controls
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=2)
        
        # Right frame for object list and descriptions
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)
        
        self.setup_left_frame(left_frame)
        self.setup_right_frame(right_frame)
        
    def setup_left_frame(self, parent):
        # Upload section
        upload_frame = ttk.LabelFrame(parent, text="Upload Media", padding="10")
        upload_frame.pack(fill=tk.X, padx=5, pady=5)
        
        upload_btn_frame = ttk.Frame(upload_frame)
        upload_btn_frame.pack(fill=tk.X, pady=5)
        
        self.image_btn = tk.Button(upload_btn_frame, text="📷 Upload Image", 
                                  command=self.upload_image,
                                  font=('Arial', 11, 'bold'), 
                                  bg='#3498db', fg='white',
                                  padx=15, pady=8, cursor="hand2")
        self.image_btn.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        self.video_btn = tk.Button(upload_btn_frame, text="🎥 Upload Video", 
                                  command=self.upload_video,
                                  font=('Arial', 11, 'bold'), 
                                  bg='#9b59b6', fg='white',
                                  padx=15, pady=8, cursor="hand2")
        self.video_btn.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # Media display section with scrollbars
        self.media_frame = ttk.LabelFrame(parent, text="Detection Output", padding="10")
        self.media_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Create canvas with scrollbars for media
        self.canvas = tk.Canvas(self.media_frame, bg='#34495e', highlightthickness=1)
        
        v_scrollbar_media = ttk.Scrollbar(self.media_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        h_scrollbar_media = ttk.Scrollbar(self.media_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=v_scrollbar_media.set, xscrollcommand=h_scrollbar_media.set)
        
        # Pack scrollbars and canvas
        v_scrollbar_media.pack(side=tk.RIGHT, fill=tk.Y)
        h_scrollbar_media.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Current language display
        lang_frame = ttk.LabelFrame(parent, text="Current Language", padding="10")
        lang_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.lang_var = tk.StringVar()
        self.lang_var.set("Current Language: English")
        lang_label = tk.Label(lang_frame, textvariable=self.lang_var, 
                             font=('Arial', 11, 'bold'), bg='#34495e', fg='white')
        lang_label.pack(pady=5)
        
        # Video control section (initially hidden)
        self.video_control_frame = ttk.LabelFrame(parent, text="Video Controls", padding="10")
        
        video_btn_frame = ttk.Frame(self.video_control_frame)
        video_btn_frame.pack(fill=tk.X, pady=5)
        
        self.play_btn = tk.Button(video_btn_frame, text="▶️ Play Video", 
                                 command=self.play_video,
                                 font=('Arial', 10, 'bold'), 
                                 bg='#27ae60', fg='white',
                                 padx=12, pady=6, cursor="hand2")
        self.play_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.pause_btn = tk.Button(video_btn_frame, text="⏸️ Pause", 
                                  command=self.pause_video,
                                  font=('Arial', 10, 'bold'), 
                                  bg='#f39c12', fg='white',
                                  padx=12, pady=6, cursor="hand2")
        self.pause_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.stop_btn = tk.Button(video_btn_frame, text="⏹️ Stop", 
                                 command=self.stop_video,
                                 font=('Arial', 10, 'bold'), 
                                 bg='#e74c3c', fg='white',
                                 padx=12, pady=6, cursor="hand2")
        self.stop_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
    def setup_right_frame(self, parent):
        # Detected objects section
        objects_frame = ttk.LabelFrame(parent, text="Detected Objects", padding="10")
        objects_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Objects list with scrollbar
        objects_container = ttk.Frame(objects_frame)
        objects_container.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.objects_listbox = tk.Listbox(objects_container, 
                                         font=('Arial', 11), 
                                         bg='#ecf0f1',
                                         selectbackground='#3498db')
        
        objects_scrollbar = ttk.Scrollbar(objects_container, orient=tk.VERTICAL, command=self.objects_listbox.yview)
        self.objects_listbox.configure(yscrollcommand=objects_scrollbar.set)
        
        self.objects_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        objects_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Bind selection event
        self.objects_listbox.bind('<<ListboxSelect>>', self.on_object_select)
        
        # Object description section
        desc_frame = ttk.LabelFrame(parent, text="Object Description", padding="10")
        desc_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.desc_text = scrolledtext.ScrolledText(desc_frame, 
                                                  height=8,
                                                  font=('Arial', 10), 
                                                  bg='#f8f9fa',
                                                  wrap=tk.WORD,
                                                  padx=10,
                                                  pady=10)
        self.desc_text.pack(fill=tk.BOTH, expand=True)
        self.desc_text.config(state=tk.DISABLED)
        
        # Voice control section
        voice_frame = ttk.LabelFrame(parent, text="Voice Controls", padding="10")
        voice_frame.pack(fill=tk.X, padx=5, pady=5)
        
        voice_btn_frame = ttk.Frame(voice_frame)
        voice_btn_frame.pack(fill=tk.X, pady=5)
        
        self.speak_btn = tk.Button(voice_btn_frame, text="🔊 Speak Detected Objects", 
                                  command=self.speak_detected_objects,
                                  font=('Arial', 10, 'bold'), 
                                  bg='#27ae60', fg='white',
                                  state=tk.DISABLED,
                                  padx=12, pady=6, cursor="hand2")
        self.speak_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.stop_speak_btn = tk.Button(voice_btn_frame, text="⏹️ Stop Speaking", 
                                       command=self.stop_speaking,
                                       font=('Arial', 10, 'bold'), 
                                       bg='#e74c3c', fg='white',
                                       padx=12, pady=6, cursor="hand2")
        self.stop_speak_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        # Translation section
        trans_frame = ttk.LabelFrame(parent, text="Translation", padding="10")
        trans_frame.pack(fill=tk.X, padx=5, pady=5)
        
        trans_buttons_frame = ttk.Frame(trans_frame)
        trans_buttons_frame.pack(fill=tk.X, pady=5)
        
        self.english_btn = tk.Button(trans_buttons_frame, text="English", 
                                    command=lambda: self.translate_content('en'),
                                    font=('Arial', 9, 'bold'), 
                                    bg='#2980b9', fg='white',
                                    state=tk.DISABLED,
                                    padx=8, pady=4, cursor="hand2")
        self.english_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.hindi_btn = tk.Button(trans_buttons_frame, text="Hindi", 
                                  command=lambda: self.translate_content('hi'),
                                  font=('Arial', 9, 'bold'), 
                                  bg='#8e44ad', fg='white',
                                  state=tk.DISABLED,
                                  padx=8, pady=4, cursor="hand2")
        self.hindi_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.kannada_btn = tk.Button(trans_buttons_frame, text="Kannada", 
                                    command=lambda: self.translate_content('kn'),
                                    font=('Arial', 9, 'bold'), 
                                    bg='#8e44ad', fg='white',
                                    state=tk.DISABLED,
                                    padx=8, pady=4, cursor="hand2")
        self.kannada_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.telugu_btn = tk.Button(trans_buttons_frame, text="Telugu", 
                                   command=lambda: self.translate_content('te'),
                                   font=('Arial', 9, 'bold'), 
                                   bg='#8e44ad', fg='white',
                                   state=tk.DISABLED,
                                   padx=8, pady=4, cursor="hand2")
        self.telugu_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready to upload image or video")
        status_bar = ttk.Label(parent, textvariable=self.status_var, 
                              relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def upload_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Image for Detection",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp")]
        )
        if not file_path:
            return
        
        self.stop_video()  # Stop any running video
        
        try:
            self.status_var.set("Processing image...")
            frame = cv2.imread(file_path)
            if frame is None:
                messagebox.showerror("Error", "Could not read the image file")
                return
            
            # Perform detection
            detected_frame, detected_objects = self.detect_objects(frame)
            self.detected_objects = detected_objects
            
            # Display results
            self.display_image_on_canvas(detected_frame)
            self.update_objects_list()
            self.enable_controls()
            
            self.status_var.set(f"Image processed! Detected {len(detected_objects)} objects")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to process image: {str(e)}")
    
    def upload_video(self):
        file_path = filedialog.askopenfilename(
            title="Select Video for Detection",
            filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv")]
        )
        if not file_path:
            return
        
        self.stop_video()  # Stop any previous video
        
        try:
            self.cap = cv2.VideoCapture(file_path)
            if not self.cap.isOpened():
                messagebox.showerror("Error", "Could not open the video file")
                return
            
            # Show video control frame
            self.video_control_frame.pack(fill=tk.X, padx=5, pady=5)
            self.play_btn.config(state=tk.NORMAL)
            
            self.status_var.set("Video loaded. Click 'Play Video' to start detection")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load video: {str(e)}")
    
    def play_video(self):
        if self.cap is None:
            return
        
        self.is_playing_video = True
        self.play_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        
        def video_loop():
            while self.is_playing_video and self.cap is not None:
                ret, frame = self.cap.read()
                if not ret:
                    break
                
                # Perform detection
                detected_frame, detected_objects = self.detect_objects(frame)
                self.detected_objects = detected_objects
                
                # Update UI in main thread
                self.root.after(0, self.update_video_display, detected_frame, detected_objects)
                
                # Small delay to control playback speed
                time.sleep(0.03)
            
            if self.cap is not None:
                self.root.after(0, self.video_ended)
        
        threading.Thread(target=video_loop, daemon=True).start()
    
    def pause_video(self):
        self.is_playing_video = False
        self.play_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
    
    def stop_video(self):
        self.is_playing_video = False
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        
        # Hide video controls
        self.video_control_frame.pack_forget()
        self.play_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
    
    def video_ended(self):
        self.stop_video()
        self.status_var.set("Video playback ended")
    
    def update_video_display(self, frame, detected_objects):
        self.display_image_on_canvas(frame)
        self.update_objects_list()
        self.enable_controls()
        self.status_var.set(f"Detected {len(detected_objects)} objects - Video playing...")
    
    def detect_objects(self, frame, confidence_threshold=0.5):
        h, w = frame.shape[:2]
        blob = cv2.dnn.blobFromImage(
            cv2.resize(frame, (300, 300)),
            0.007843, (300, 300), 127.5
        )
        net.setInput(blob)
        detections = net.forward()

        detected_objects = set()
        current_frame_objects = []

        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            if confidence > confidence_threshold:
                idx = int(detections[0, 0, i, 1])
                if idx >= len(CLASSES):
                    continue

                label = CLASSES[idx]
                detected_objects.add(label)
                current_frame_objects.append(label)

                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                (x1, y1, x2, y2) = box.astype("int")

                color = COLORS[idx]
                text = f"{label.upper()} ({confidence * 100:.1f}%)"

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
                y_text = y1 - 15 if y1 - 15 > 15 else y1 + 25
                cv2.putText(frame, text, (x1, y_text),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3, cv2.LINE_AA)

        # Speak only if new object detected or cooldown elapsed
        current_time = time.time()
        new_objects = detected_objects - self.last_spoken_objects
        if new_objects and (current_time - self.last_speak_time > self.speak_cooldown):
            self.speak_object_names(list(new_objects))
            self.last_spoken_objects = detected_objects.copy()
            self.last_speak_time = current_time

        return frame, current_frame_objects
    
    def display_image_on_canvas(self, frame):
        # Convert BGR to RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(frame_rgb)
        
        # Calculate scaling to fit canvas
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width < 10:  # Canvas not yet rendered
            canvas_width = 600
            canvas_height = 400
        
        img_width, img_height = image.size
        
        # Calculate ratio to fit within canvas
        ratio = min(canvas_width/img_width, canvas_height/img_height) * 0.95
        new_width = int(img_width * ratio)
        new_height = int(img_height * ratio)
        
        # Resize image
        image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(image)
        
        # Clear canvas and display image
        self.canvas.delete("all")
        self.canvas.create_image(canvas_width//2, canvas_height//2, 
                                image=self.photo, anchor=tk.CENTER)
        
        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def update_objects_list(self):
        self.objects_listbox.delete(0, tk.END)
        unique_objects = list(set(self.detected_objects))
        for obj in unique_objects:
            self.objects_listbox.insert(tk.END, obj.capitalize())
    
    def on_object_select(self, event):
        if not self.objects_listbox.curselection():
            return
        
        selected_index = self.objects_listbox.curselection()[0]
        object_name = self.objects_listbox.get(selected_index).lower()
        
        description = CLASS_DESCRIPTIONS.get(object_name, "No description available.")
        
        self.desc_text.config(state=tk.NORMAL)
        self.desc_text.delete(1.0, tk.END)
        self.desc_text.insert(1.0, f"{object_name.upper()}\n\n{description}")
        self.desc_text.config(state=tk.DISABLED)
    
    def enable_controls(self):
        self.speak_btn.config(state=tk.NORMAL)
        self.english_btn.config(state=tk.NORMAL)
        self.hindi_btn.config(state=tk.NORMAL)
        self.kannada_btn.config(state=tk.NORMAL)
        self.telugu_btn.config(state=tk.NORMAL)
    
    def speak_object_names(self, object_names):
        """Instant speech with gTTS directly from memory."""
        def _speak():
            try:
                if not object_names:
                    return
                text = "Detected " + ", ".join(object_names)
                tts = gTTS(text=text, lang=self.current_language)

                # Save speech to in-memory bytes
                mp3_fp = io.BytesIO()
                tts.write_to_fp(mp3_fp)
                mp3_fp.seek(0)

                # Play directly from memory
                pygame.mixer.music.load(mp3_fp, "mp3")
                pygame.mixer.music.play()
                
                # Update status
                self.root.after(0, lambda: self.status_var.set(f"Speaking in {self.get_language_name()}..."))
                
            except Exception as e:
                print(f"[WARN] Speech error: {e}")

        threading.Thread(target=_speak, daemon=True).start()
    
    def speak_detected_objects(self):
        if not self.detected_objects:
            return
        
        unique_objects = list(set(self.detected_objects))
        self.speak_object_names(unique_objects)
    
    def stop_speaking(self):
        pygame.mixer.music.stop()
        self.status_var.set("Speech stopped")
    
    def translate_content(self, target_lang):
        if not self.detected_objects:
            return
        
        try:
            self.status_var.set(f"Translating to {self.get_language_name(target_lang)}...")
            self.current_language = target_lang
            
            # Update language display
            self.lang_var.set(f"Current Language: {self.get_language_name(target_lang)}")
            
            self.status_var.set(f"Content translated to {self.get_language_name(target_lang)}")
            messagebox.showinfo("Success", f"Language set to {self.get_language_name(target_lang)}!\n\nNow when you speak, it will use {self.get_language_name(target_lang)} voice.")
            
        except Exception as e:
            messagebox.showerror("Error", f"Translation failed: {str(e)}")
    
    def get_language_name(self, lang_code=None):
        if lang_code is None:
            lang_code = self.current_language
        language_names = {
            'en': 'English',
            'kn': 'Kannada', 
            'te': 'Telugu',
            'hi': 'Hindi'
        }
        return language_names.get(lang_code, 'Unknown')

def main():
    root = tk.Tk()
    app = ObjectDetectionApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
