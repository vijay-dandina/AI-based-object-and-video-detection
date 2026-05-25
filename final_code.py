import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox
from gtts import gTTS
import pygame
import threading
import time
import io

# -----------------------------
# Model setup
# -----------------------------
model_folder = r"C:\Users\Edify\Desktop\ML_Obj\models"

prototxt_path = os.path.join(model_folder, "yolov5s.prototxt")
caffemodel_path = os.path.join(model_folder, "yolov5s.caffemodel")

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
# Object Classes
# -----------------------------
CLASSES = [
    "background", "aeroplane", "bicycle", "bird", "boat",
    "bottle", "bus", "car", "cat", "chair", "cow", "diningtable",
    "dog", "horse", "motorbike", "person", "pottedplant", "sheep",
    "sofa", "train", "tvmonitor"
]
COLORS = np.random.uniform(0, 255, size=(len(CLASSES), 3))

# -----------------------------
# Global Speech Control
# -----------------------------
last_spoken_objects = set()
last_speak_time = 0
speak_cooldown = 5  # seconds


def speak_object_names(object_names):
    """Instant speech with gTTS directly from memory (no file save)."""
    def _speak():
        try:
            if not object_names:
                return
            text = "Detected " + ", ".join(object_names)
            tts = gTTS(text=text, lang='en')

            # Save speech to in-memory bytes
            mp3_fp = io.BytesIO()
            tts.write_to_fp(mp3_fp)
            mp3_fp.seek(0)

            # Play directly from memory
            pygame.mixer.init()
            pygame.mixer.music.load(mp3_fp, "mp3")
            pygame.mixer.music.play()
        except Exception as e:
            print(f"[WARN] Speech error: {e}")

    threading.Thread(target=_speak, daemon=True).start()


# -----------------------------
# Detection Function
# -----------------------------
def detect_objects(frame, confidence_threshold=0.5):
    global last_spoken_objects, last_speak_time

    h, w = frame.shape[:2]
    blob = cv2.dnn.blobFromImage(
        cv2.resize(frame, (300, 300)),
        0.007843, (300, 300), 127.5
    )
    net.setInput(blob)
    detections = net.forward()

    detected_objects = set()

    for i in range(detections.shape[2]):
        confidence = detections[0, 0, i, 2]
        if confidence > confidence_threshold:
            idx = int(detections[0, 0, i, 1])
            if idx >= len(CLASSES):
                continue

            label = CLASSES[idx]
            detected_objects.add(label)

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
    new_objects = detected_objects - last_spoken_objects
    if new_objects and (current_time - last_speak_time > speak_cooldown):
        speak_object_names(list(new_objects))
        last_spoken_objects = detected_objects.copy()
        last_speak_time = current_time

    return frame


# -----------------------------
# Detect from Image
# -----------------------------
def detect_from_image():
    root = tk.Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename(
        title="Select Image for Detection",
        filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp")]
    )
    if not file_path:
        print("No image selected.")
        return

    frame = cv2.imread(file_path)
    if frame is None:
        print("Error: Could not read image.")
        return

    frame = detect_objects(frame)
    resized_frame = cv2.resize(frame, (800, 600))
    cv2.imshow("Detected Image", resized_frame)
    print("[INFO] Press 's' to save or any key to quit.")
    key = cv2.waitKey(0) & 0xFF

    if key == ord('s'):
        save_path = filedialog.asksaveasfilename(
            title="Save Detected Image As",
            defaultextension=".jpg",
            filetypes=[("JPEG files", "*.jpg"), ("PNG files", "*.png")]
        )
        if save_path:
            cv2.imwrite(save_path, frame)
            messagebox.showinfo("Saved", f"Image saved to: {save_path}")

    cv2.destroyAllWindows()


# -----------------------------
# Detect from Video
# -----------------------------
def detect_from_video():
    root = tk.Tk()
    root.withdraw()
    file_path = filedialog.askopenfilename(
        title="Select Video for Detection",
        filetypes=[("Video files", "*.mp4 *.avi *.mov *.mkv")]
    )
    if not file_path:
        print("No video selected.")
        return

    cap = cv2.VideoCapture(file_path)
    if not cap.isOpened():
        print("Error: Could not open video.")
        return

    print("[INFO] Starting video detection... Press 'q' to quit, 's' to save output video.")

    fourcc = cv2.VideoWriter_fourcc(*"XVID")
    out = None
    save_path = None
    display_width, display_height = 800, 600

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        detected_frame = detect_objects(frame)
        display_frame = cv2.resize(detected_frame, (display_width, display_height))

        if out is None and save_path:
            h, w = frame.shape[:2]
            out = cv2.VideoWriter(save_path, fourcc, 20.0, (w, h))

        cv2.imshow("Video Detection (Voice + Large Text)", display_frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            print("[INFO] Exiting video detection.")
            break
        elif key == ord('s') and not save_path:
            save_path = filedialog.asksaveasfilename(
                title="Save Detected Video As",
                defaultextension=".avi",
                filetypes=[("AVI files", "*.avi"), ("MP4 files", "*.mp4")]
            )
            if save_path:
                h, w = frame.shape[:2]
                out = cv2.VideoWriter(save_path, fourcc, 20.0, (w, h))
                print(f"[INFO] Saving video output to: {save_path}")
        if out:
            out.write(detected_frame)

    cap.release()
    if out:
        out.release()
        messagebox.showinfo("Saved", f"Video saved to: {save_path}")
    cv2.destroyAllWindows()


# -----------------------------
# Main Menu
# -----------------------------
if __name__ == "__main__":
    print("==============================================")
    print("   🧠 Object Detection with Direct Voice Output (No Files)")
    print("==============================================")
    print("1. Detect Objects in Uploaded Image")
    print("2. Detect Objects in Uploaded Video")
    choice = input("Enter choice (1 or 2): ").strip()

    if choice == '1':
        detect_from_image()
    elif choice == '2':
        detect_from_video()
    else:
        print("Invalid choice. Exiting.")
