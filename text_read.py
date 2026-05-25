import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk
import pytesseract
import pyttsx3
from googletrans import Translator, LANGUAGES
from gtts import gTTS
import threading
import os
import tempfile
import pygame
import io

# Set Tesseract path
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

class OCRVoiceApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Advanced OCR Text Extraction & Multi-Language Voice Reader")
        self.root.geometry("1000x800")
        self.root.configure(bg='#2c3e50')
        
        # Initialize components
        self.engine = pyttsx3.init()
        self.translator = Translator()
        self.current_text = ""
        self.is_speaking = False
        self.current_language = 'en'
        
        # Initialize pygame mixer for gTTS
        pygame.mixer.init()
        
        # Language codes with proper language names
        self.languages = {
            'English': 'en',
            'Kannada': 'kn', 
            'Telugu': 'te',
            'Hindi': 'hi'
        }
        
        # Language names for display
        self.language_names = {
            'en': 'English',
            'kn': 'Kannada', 
            'te': 'Telugu',
            'hi': 'Hindi'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        # Create main paned window for resizable sections
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left frame for image and controls
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=1)
        
        # Right frame for text display
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)
        
        self.setup_left_frame(left_frame)
        self.setup_right_frame(right_frame)
        
    def setup_left_frame(self, parent):
        # Upload section
        upload_frame = ttk.LabelFrame(parent, text="Image Upload", padding="10")
        upload_frame.pack(fill=tk.X, padx=5, pady=5)
        
        upload_btn = tk.Button(upload_frame, text="📁 Upload Image", 
                              command=self.upload_image,
                              font=('Arial', 12, 'bold'), 
                              bg='#3498db', fg='white',
                              relief=tk.RAISED, bd=3, 
                              padx=20, pady=10, cursor="hand2")
        upload_btn.pack(fill=tk.X, pady=5)
        
        # Image display section with scrollbars
        image_frame = ttk.LabelFrame(parent, text="Image Preview", padding="10")
        image_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Create canvas with scrollbars for image
        self.canvas = tk.Canvas(image_frame, bg='#34495e', highlightthickness=1)
        
        v_scrollbar_image = ttk.Scrollbar(image_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        h_scrollbar_image = ttk.Scrollbar(image_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=v_scrollbar_image.set, xscrollcommand=h_scrollbar_image.set)
        
        # Pack scrollbars and canvas
        v_scrollbar_image.pack(side=tk.RIGHT, fill=tk.Y)
        h_scrollbar_image.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Current language display
        lang_frame = ttk.LabelFrame(parent, text="Current Language", padding="10")
        lang_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.lang_var = tk.StringVar()
        self.lang_var.set("Current Language: English")
        lang_label = tk.Label(lang_frame, textvariable=self.lang_var, 
                             font=('Arial', 11, 'bold'), bg='#34495e', fg='white')
        lang_label.pack(pady=5)
        
    def setup_right_frame(self, parent):
        # Text display section
        text_frame = ttk.LabelFrame(parent, text="Extracted Text", padding="10")
        text_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready to upload image")
        status_bar = ttk.Label(text_frame, textvariable=self.status_var, 
                              relief=tk.SUNKEN, anchor=tk.W)
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Text area with proper scrollbars
        text_container = ttk.Frame(text_frame)
        text_container.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # Create Text widget with scrollbars
        self.text_area = tk.Text(text_container, 
                                height=20, 
                                width=50,
                                font=('Arial', 11), 
                                bg='#f8f9fa', 
                                fg='#2c3e50', 
                                wrap=tk.WORD,
                                padx=10,
                                pady=10,
                                selectbackground='#3498db')
        
        # Create scrollbars
        v_scrollbar = ttk.Scrollbar(text_container, orient=tk.VERTICAL, command=self.text_area.yview)
        h_scrollbar = ttk.Scrollbar(text_container, orient=tk.HORIZONTAL, command=self.text_area.xview)
        
        # Configure text area to use scrollbars
        self.text_area.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Use grid for better control
        self.text_area.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        text_container.grid_rowconfigure(0, weight=1)
        text_container.grid_columnconfigure(0, weight=1)
        
        # Voice control section
        voice_frame = ttk.LabelFrame(text_frame, text="Voice Controls", padding="10")
        voice_frame.pack(fill=tk.X, pady=10)
        
        voice_btn_frame = ttk.Frame(voice_frame)
        voice_btn_frame.pack(fill=tk.X, pady=5)
        
        self.speak_btn = tk.Button(voice_btn_frame, text="🔊 Speak Text", 
                                  command=self.speak_text,
                                  font=('Arial', 11, 'bold'), 
                                  bg='#27ae60', fg='white',
                                  state=tk.DISABLED, 
                                  padx=15, pady=8, cursor="hand2")
        self.speak_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = tk.Button(voice_btn_frame, text="⏹️ Stop Speaking", 
                                 command=self.stop_speaking,
                                 font=('Arial', 11, 'bold'), 
                                 bg='#e74c3c', fg='white',
                                 state=tk.DISABLED, 
                                 padx=15, pady=8, cursor="hand2")
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        # Translation section
        trans_frame = ttk.LabelFrame(text_frame, text="Translation", padding="10")
        trans_frame.pack(fill=tk.X, pady=10)
        
        tk.Label(trans_frame, text="Translate to:", 
                font=('Arial', 11, 'bold')).pack(anchor='w', pady=5)
        
        trans_buttons_frame = ttk.Frame(trans_frame)
        trans_buttons_frame.pack(fill=tk.X, pady=5)
        
        # Translation buttons
        self.english_btn = tk.Button(trans_buttons_frame, text="English", 
                                    command=lambda: self.translate_text('en'),
                                    font=('Arial', 10, 'bold'), 
                                    bg='#2980b9', fg='white',
                                    state=tk.DISABLED, 
                                    padx=12, pady=6, cursor="hand2")
        self.english_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.hindi_btn = tk.Button(trans_buttons_frame, text="Hindi", 
                                  command=lambda: self.translate_text('hi'),
                                  font=('Arial', 10, 'bold'), 
                                  bg='#8e44ad', fg='white',
                                  state=tk.DISABLED, 
                                  padx=12, pady=6, cursor="hand2")
        self.hindi_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.kannada_btn = tk.Button(trans_buttons_frame, text="Kannada", 
                                    command=lambda: self.translate_text('kn'),
                                    font=('Arial', 10, 'bold'), 
                                    bg='#8e44ad', fg='white',
                                    state=tk.DISABLED, 
                                    padx=12, pady=6, cursor="hand2")
        self.kannada_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        self.telugu_btn = tk.Button(trans_buttons_frame, text="Telugu", 
                                   command=lambda: self.translate_text('te'),
                                   font=('Arial', 10, 'bold'), 
                                   bg='#8e44ad', fg='white',
                                   state=tk.DISABLED, 
                                   padx=12, pady=6, cursor="hand2")
        self.telugu_btn.pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        # Action buttons frame
        action_frame = ttk.Frame(text_frame)
        action_frame.pack(fill=tk.X, pady=10)
        
        self.clear_btn = tk.Button(action_frame, text="🗑️ Clear Text", 
                                  command=self.clear_text,
                                  font=('Arial', 10), 
                                  bg='#95a5a6', fg='white',
                                  padx=10, pady=5, cursor="hand2")
        self.clear_btn.pack(side=tk.LEFT, padx=5)
        
        self.copy_btn = tk.Button(action_frame, text="📋 Copy Text", 
                                 command=self.copy_text,
                                 font=('Arial', 10), 
                                 bg='#3498db', fg='white',
                                 state=tk.DISABLED,
                                 padx=10, pady=5, cursor="hand2")
        self.copy_btn.pack(side=tk.LEFT, padx=5)
        
        self.save_btn = tk.Button(action_frame, text="💾 Save Text", 
                                 command=self.save_text,
                                 font=('Arial', 10), 
                                 bg='#27ae60', fg='white',
                                 state=tk.DISABLED,
                                 padx=10, pady=5, cursor="hand2")
        self.save_btn.pack(side=tk.LEFT, padx=5)
        
    def upload_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Image File",
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff *.gif"),
                ("JPEG files", "*.jpg *.jpeg"),
                ("PNG files", "*.png"),
                ("All files", "*.*")
            ]
        )
        
        if file_path:
            try:
                self.status_var.set("Processing image...")
                # Display image
                image = Image.open(file_path)
                
                # Display image on canvas
                self.display_image_on_canvas(image)
                
                # Extract text
                self.extract_text(file_path)
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to process image: {str(e)}")
                self.status_var.set("Error processing image")
    
    def display_image_on_canvas(self, image):
        # Clear canvas
        self.canvas.delete("all")
        
        # Calculate scaling to fit canvas
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width < 10:  # Canvas not yet rendered
            canvas_width = 400
            canvas_height = 300
        
        img_width, img_height = image.size
        
        # Calculate ratio to fit within canvas
        ratio = min(canvas_width/img_width, canvas_height/img_height) * 0.9
        new_width = int(img_width * ratio)
        new_height = int(img_height * ratio)
        
        # Resize image
        image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(image)
        
        # Display image on canvas
        self.canvas.create_image(canvas_width//2, canvas_height//2, 
                                image=self.photo, anchor=tk.CENTER)
        
        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def extract_text(self, image_path):
        try:
            # Show loading message
            self.text_area.delete(1.0, tk.END)
            self.text_area.insert(1.0, "Extracting text... Please wait...")
            self.root.update()
            
            # Extract text using Tesseract
            extracted_text = pytesseract.image_to_string(image_path)
            self.current_text = extracted_text.strip()
            self.current_language = 'en'  # Default to English after extraction
            
            if self.current_text:
                self.text_area.delete(1.0, tk.END)
                self.text_area.insert(1.0, self.current_text)
                
                # Enable all buttons
                self.enable_buttons()
                self.update_language_display()
                
                self.status_var.set(f"Text extracted successfully! ({len(self.current_text)} characters)")
            else:
                self.text_area.delete(1.0, tk.END)
                self.text_area.insert(1.0, "No text could be extracted from the image.")
                messagebox.showwarning("Warning", "No text found in the image")
                self.status_var.set("No text found in image")
                
        except Exception as e:
            error_msg = f"OCR failed: {str(e)}"
            self.text_area.delete(1.0, tk.END)
            self.text_area.insert(1.0, f"Error: {error_msg}")
            messagebox.showerror("Error", error_msg)
            self.status_var.set("OCR extraction failed")
    
    def enable_buttons(self):
        """Enable all control buttons"""
        self.speak_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self.kannada_btn.config(state=tk.NORMAL)
        self.telugu_btn.config(state=tk.NORMAL)
        self.hindi_btn.config(state=tk.NORMAL)
        self.english_btn.config(state=tk.NORMAL)
        self.copy_btn.config(state=tk.NORMAL)
        self.save_btn.config(state=tk.NORMAL)
    
    def speak_text(self):
        if not self.current_text:
            return
            
        def speak():
            self.is_speaking = True
            self.speak_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.status_var.set(f"Speaking in {self.language_names[self.current_language]}...")
            
            try:
                # Stop any ongoing speech first
                pygame.mixer.music.stop()
                
                if self.current_language == 'en':
                    # Use pyttsx3 for English (offline)
                    self.engine.stop()
                    self.engine.setProperty('rate', 150)
                    self.engine.setProperty('volume', 0.9)
                    self.engine.say(self.current_text)
                    self.engine.runAndWait()
                else:
                    # Use gTTS for Indian languages (requires internet)
                    self.speak_with_gtts()
                    
            except Exception as e:
                messagebox.showerror("Error", f"Speech failed: {str(e)}")
            
            self.is_speaking = False
            self.speak_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.status_var.set("Ready")
        
        # Run in separate thread to avoid blocking UI
        thread = threading.Thread(target=speak)
        thread.daemon = True
        thread.start()
    
    def speak_with_gtts(self):
        """Use Google Text-to-Speech for Indian languages"""
        try:
            # Create gTTS object with the current text and language
            tts = gTTS(text=self.current_text, lang=self.current_language, slow=False)
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as tmp_file:
                temp_filename = tmp_file.name
            
            # Save speech to temporary file
            tts.save(temp_filename)
            
            # Load and play the audio file
            pygame.mixer.music.load(temp_filename)
            pygame.mixer.music.play()
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.wait(100)
            
            # Clean up temporary file
            os.unlink(temp_filename)
            
        except Exception as e:
            raise Exception(f"Google TTS failed: {str(e)}")
    
    def stop_speaking(self):
        """Stop all speech"""
        try:
            # Stop pyttsx3
            self.engine.stop()
            # Stop pygame mixer
            pygame.mixer.music.stop()
        except:
            pass
        
        self.is_speaking = False
        self.speak_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.status_var.set("Speech stopped")
    
    def translate_text(self, target_lang):
        if not self.current_text:
            return
            
        try:
            self.status_var.set(f"Translating to {self.language_names[target_lang]}...")
            
            # Translate text
            translated = self.translator.translate(self.current_text, dest=target_lang)
            self.current_text = translated.text
            self.current_language = target_lang
            
            # Update text area
            self.text_area.delete(1.0, tk.END)
            self.text_area.insert(1.0, self.current_text)
            
            # Update language display
            self.update_language_display()
            
            # Show success message
            lang_name = self.language_names[target_lang]
            self.status_var.set(f"Text translated to {lang_name}")
            messagebox.showinfo("Success", f"Text translated to {lang_name}!\n\nNow when you click 'Speak Text', it will speak in {lang_name}.")
            
        except Exception as e:
            error_msg = f"Translation failed: {str(e)}"
            messagebox.showerror("Error", error_msg)
            self.status_var.set("Translation failed")
    
    def update_language_display(self):
        """Update the current language display"""
        lang_name = self.language_names.get(self.current_language, 'Unknown')
        self.lang_var.set(f"Current Language: {lang_name}")
    
    def clear_text(self):
        self.text_area.delete(1.0, tk.END)
        self.current_text = ""
        self.current_language = 'en'
        self.update_language_display()
        self.status_var.set("Text cleared")
    
    def copy_text(self):
        if self.current_text:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.current_text)
            self.status_var.set("Text copied to clipboard")
            messagebox.showinfo("Success", "Text copied to clipboard!")
    
    def save_text(self):
        if not self.current_text:
            return
            
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            title="Save Text As"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as file:
                    file.write(self.current_text)
                self.status_var.set(f"Text saved to {os.path.basename(file_path)}")
                messagebox.showinfo("Success", "Text saved successfully!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save file: {str(e)}")

def main():
    # Check if Tesseract is installed
    try:
        pytesseract.get_tesseract_version()
    except:
        messagebox.showerror("Error", 
                           "Tesseract OCR is not installed or not found in the specified path!\n\n"
                           "Please install Tesseract OCR from:\n"
                           "https://github.com/UB-Mannheim/tesseract/wiki")
        return
    
    # Create and run application
    root = tk.Tk()
    app = OCRVoiceApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
