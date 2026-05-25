import cv2
import pytesseract
import tkinter as tk
from tkinter import filedialog, ttk
from PIL import Image

# --- Set Tesseract Path (update if needed) ---
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# --- Function to extract text from uploaded image ---
def extract_text_from_image(image_path):
    image = cv2.imread(image_path)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 11, 17, 17)
    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    config = "--oem 3 --psm 6"
    text = pytesseract.image_to_string(gray, config=config)
    return text.strip()

# --- Function to show detected text in popup window ---
def show_text_popup(detected_text):
    win = tk.Tk()
    win.title("📝 Detected Text")
    win.geometry("600x400")
    win.configure(bg="white")
    win.attributes('-topmost', True)

    tk.Label(win, text="Extracted Text from Image", font=("Arial", 14, "bold"), bg="white", fg="green").pack(pady=10)

    text_box = tk.Text(win, wrap="word", font=("Arial", 11), bg="white", fg="black")
    text_box.insert("1.0", detected_text if detected_text.strip() else "No readable text found.")
    text_box.pack(fill="both", expand=True, padx=10, pady=10)

    ttk.Button(win, text="Close", command=win.destroy).pack(pady=10)
    win.mainloop()

# --- Function to open file and detect text ---
def detect_text_from_file():
    file_path = filedialog.askopenfilename(
        title="Select an Image",
        filetypes=[("Image Files", "*.jpg *.jpeg *.png *.bmp *.tif")]
    )
    if not file_path:
        return

    print(f"[INFO] Image selected: {file_path}")
    text = extract_text_from_image(file_path)
    print("\n[DETECTED TEXT]:\n", text)
    show_text_popup(text)

# --- Main GUI ---
def main_menu():
    win = tk.Tk()
    win.title("📄 Image Text Detection (Tesseract OCR)")
    win.geometry("400x250")
    win.configure(bg="white")
    win.attributes('-topmost', True)

    tk.Label(win, text="Text Detection from Image", font=("Arial", 16, "bold"), bg="white", fg="green").pack(pady=20)
    tk.Label(win, text="Upload an image to extract text", font=("Arial", 12), bg="white").pack(pady=5)

    ttk.Button(win, text="🖼️ Upload Image", command=detect_text_from_file).pack(pady=20)
    ttk.Button(win, text="❌ Exit", command=win.destroy).pack(pady=10)

    win.mainloop()

# 🚀 Start Program
if __name__ == "__main__":
    main_menu()
