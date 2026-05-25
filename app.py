from flask import Flask, render_template, request, redirect, jsonify, url_for, flash, session, Response
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os
import tempfile
from PIL import Image
import pytesseract
import pyttsx3
from googletrans import Translator
from gtts import gTTS
import threading
import pygame
import io
import cv2
import numpy as np
from gtts import gTTS
import pygame
import threading
import time
import io
import tempfile
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'abccberfdadeffed'

# Set Tesseract path (adjust as needed for your system)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# Initialize text-to-speech engine
translator = Translator()
pygame.mixer.init()

# Global variable to control speech
speech_thread = None
speech_active = False

# Language mapping
languages = {
    'English': 'en',
    'Kannada': 'kn', 
    'Telugu': 'te',
    'Hindi': 'hi'
}

language_names = {
    'en': 'English',
    'kn': 'Kannada', 
    'te': 'Telugu',
    'hi': 'Hindi'
}

# Font mapping for different languages
language_fonts = {
    'en': 'Arial, sans-serif',
    'kn': "'Noto Sans Kannada', sans-serif",
    'te': "'Noto Sans Telugu', sans-serif", 
    'hi': "'Noto Sans Devanagari', sans-serif"
}

# Database setup with SQLite3
def init_db():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def get_db_connection():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    return conn

def get_tts_engine():
    """Create a new pyttsx3 engine instance each time"""
    engine = pyttsx3.init()
    engine.setProperty('rate', 150)
    engine.setProperty('volume', 0.9)
    return engine

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

# Register route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)", 
                         (name, email, password))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Email already exists!', 'error')
        finally:
            conn.close()

    return render_template('register.html')

# Login route
@app.route('/login', methods=['GET', 'POST']) 
def login():
    error_message = None
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['logged_in'] = True
            session['user_id'] = user['id']
            session['email'] = user['email']
            session['name'] = user['name']
            flash('Login successful!', 'success')
            return redirect(url_for('predict_text'))
        else:
            error_message = "Invalid credentials, please try again!"

    return render_template('login.html', error_message=error_message)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

# Store extracted text in session to preserve it
@app.route('/predict_text', methods=['GET', 'POST'])
def predict_text():
    global speech_active
    
    if not session.get('logged_in'):
        flash('Please login first!', 'error')
        return redirect(url_for('login'))
    
    # Initialize session variables if not exists
    if 'extracted_text' not in session:
        session['extracted_text'] = ""
    if 'current_language' not in session:
        session['current_language'] = 'en'
    
    extracted_text = session['extracted_text']
    current_language = session['current_language']
    text_display_class = f"text-display-{current_language}"
    
    if request.method == 'POST':
        # Handle file upload for OCR
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename != '':
                try:
                    # Stop any ongoing speech
                    speech_active = False
                    pygame.mixer.music.stop()
                    
                    # Save uploaded file temporarily
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as tmp_file:
                        file.save(tmp_file.name)
                        
                    # Extract text using OCR with proper configuration
                    try:
                        # Preprocess image for better OCR
                        image = Image.open(tmp_file.name)
                        
                        # Convert to RGB if necessary
                        if image.mode != 'RGB':
                            image = image.convert('RGB')
                            
                        # Use Tesseract with better configuration
                        custom_config = r'--oem 3 --psm 6 -c preserve_interword_spaces=1'
                        extracted_text = pytesseract.image_to_string(image, config=custom_config)
                        extracted_text = extracted_text.strip()
                        
                        if not extracted_text:
                            # Try with different PSM mode
                            custom_config = r'--oem 3 --psm 3 -c preserve_interword_spaces=1'
                            extracted_text = pytesseract.image_to_string(image, config=custom_config)
                            extracted_text = extracted_text.strip()
                            
                    except Exception as ocr_error:
                        print(f"OCR Error: {ocr_error}")
                        extracted_text = "Error in text extraction. Please try with a clearer image."
                    
                    # Clean up temporary file
                    os.unlink(tmp_file.name)
                    
                    if not extracted_text or extracted_text.isspace():
                        flash('No text could be extracted from the image. Please try with a clearer image.', 'warning')
                        extracted_text = ""
                    else:
                        flash('Text extracted successfully!', 'success')
                        current_language = 'en'  # Reset to English after new extraction
                        text_display_class = "text-display-english"
                        
                except Exception as e:
                    flash(f'Error processing image: {str(e)}', 'error')
        
        # Handle translation
        elif 'translate_to' in request.form:
            target_lang = request.form['translate_to']
            text_to_translate = session['extracted_text']
            
            if text_to_translate and text_to_translate.strip():
                try:
                    # Stop any ongoing speech
                    speech_active = False
                    pygame.mixer.music.stop()
                    
                    translated = translator.translate(text_to_translate, dest=target_lang)
                    extracted_text = translated.text
                    current_language = target_lang
                    text_display_class = f"text-display-{target_lang}"
                    flash(f'Text translated to {language_names[target_lang]}!', 'success')

                    # ✅ Save translated text and language to session
                    session['extracted_text'] = extracted_text
                    session['current_language'] = current_language
                except Exception as e:
                    flash(f'Translation failed: {str(e)}', 'error')
        
        # Handle text-to-speech - FIXED with proper stopping
        elif 'speak' in request.form:
            text_to_speak = session['extracted_text']
            lang = session['current_language']
            
            if text_to_speak and text_to_speak.strip():
                try:
                    # Stop any existing speech first
                    speech_active = False
                    pygame.mixer.music.stop()
                    
                    def speak_text():
                        global speech_active
                        speech_active = True
                        try:
                            if lang == 'en':
                                # Use pyttsx3 for English
                                engine = get_tts_engine()
                                if speech_active:
                                    engine.say(text_to_speak)
                                    engine.runAndWait()
                            else:
                                # Use gTTS for other languages
                                tts = gTTS(text=text_to_speak, lang=lang, slow=False)
                                
                                # Create in-memory audio file
                                audio_bytes = io.BytesIO()
                                tts.write_to_fp(audio_bytes)
                                audio_bytes.seek(0)
                                
                                # Load and play from memory
                                pygame.mixer.music.load(audio_bytes)
                                pygame.mixer.music.play()
                                
                                # Wait for playback to complete
                                while pygame.mixer.music.get_busy() and speech_active:
                                    pygame.time.wait(100)
                                    
                        except Exception as e:
                            print(f"Speech error: {e}")
                        finally:
                            speech_active = False
                    
                    # Start speech in a thread
                    speech_thread = threading.Thread(target=speak_text)
                    speech_thread.daemon = True
                    speech_thread.start()
                    flash('Speaking text... Click "Stop Speaking" to stop.', 'info')
                    
                except Exception as e:
                    flash(f'Speech failed: {str(e)}', 'error')
            
            # Keep the same text and language
            extracted_text = session['extracted_text']
            current_language = session['current_language']
        
        # Handle stop speaking - FIXED
        elif 'stop_speak' in request.form:
            try:
                # Stop pygame mixer and set flag
                speech_active = False
                pygame.mixer.music.stop()
                
                # Also stop pyttsx3 if running
                try:
                    engine = pyttsx3.init()
                    engine.stop()
                except:
                    pass
                    
                flash('Speech stopped.', 'info')
            except Exception as e:
                flash(f'Error stopping speech: {str(e)}', 'error')
            
            # Keep the same text and language
            extracted_text = session['extracted_text']
            current_language = session['current_language']
        
        # Handle clear text
        elif 'clear_text' in request.form:
            # Stop any ongoing speech
            speech_active = False
            pygame.mixer.music.stop()
            
            extracted_text = ""
            current_language = 'en'
            text_display_class = "text-display-english"
            flash('Text cleared!', 'info')
    
    # Update session with current values
    session['extracted_text'] = extracted_text
    session['current_language'] = current_language
    
    return render_template('predict_text.html', 
                         extracted_text=extracted_text, 
                         current_language=current_language,
                         text_display_class=text_display_class,
                         languages=languages,
                         language_names=language_names,
                         language_fonts=language_fonts)

# Object Detection Model Setup
model_folder = r"C:\Users\OMEN\Desktop\ML_Obj\models"

prototxt_path = os.path.join(model_folder, "yolov5s.prototxt")
caffemodel_path = os.path.join(model_folder, "yolov5s.caffemodel")

# Initialize detection variables
net = None
last_spoken_objects = set()
last_speak_time = 0
speak_cooldown = 5  # seconds

# Object Classes with Descriptions
CLASSES = [
    "background", "aeroplane", "bicycle", "bird", "boat",
    "bottle", "bus", "car", "cat", "chair", "cow", "diningtable",
    "dog", "horse", "motorbike", "person", "pottedplant", "sheep",
    "sofa", "train", "tvmonitor"
]

# Object descriptions in different languages
OBJECT_DESCRIPTIONS = {
    'en': {
        "background": "General background scene",
        "aeroplane": "A flying vehicle with wings and engines",
        "bicycle": "A two-wheeled vehicle powered by pedaling",
        "bird": "A feathered animal that can fly",
        "boat": "A small vessel for traveling on water",
        "bottle": "A container typically used for liquids",
        "bus": "A large vehicle that carries many passengers",
        "car": "A four-wheeled motor vehicle for transportation",
        "cat": "A small domesticated carnivorous mammal",
        "chair": "A piece of furniture for sitting",
        "cow": "A large farm animal that produces milk",
        "diningtable": "A table used for eating meals",
        "dog": "A domesticated carnivorous mammal, often a pet",
        "horse": "A large four-legged animal used for riding",
        "motorbike": "A two-wheeled motor vehicle",
        "person": "A human being",
        "pottedplant": "A plant grown in a pot or container",
        "sheep": "A farm animal raised for wool and meat",
        "sofa": "A long upholstered seat with back and arms",
        "train": "A connected series of railway cars",
        "tvmonitor": "A device for displaying television signals"
    },
    'kn': {  # Kannada
        "background": "ಸಾಮಾನ್ಯ ಹಿನ್ನೆಲೆಯ ದೃಶ್ಯ",
        "aeroplane": "ರೆಕ್ಕೆಗಳು ಮತ್ತು ಎಂಜಿನ್ಗಳನ್ನು ಹೊಂದಿರುವ ಹಾರುವ ವಾಹನ",
        "bicycle": "ಪೆಡಲಿಂಗ್ ಮೂಲಕ ಚಾಲಿತ ಎರಡು ಚಕ್ರದ ವಾಹನ",
        "bird": "ಹಾರಬಲ್ಲ ಪಕ್ಷಿ",
        "boat": "ನೀರಿನಲ್ಲಿ ಪ್ರಯಾಣಿಸಲು ಚಿಕ್ಕ ನೌಕೆ",
        "bottle": "ದ್ರವಗಳಿಗೆ ಬಳಸುವ ಧಾರಕ",
        "bus": "ಹಲವಾರು ಪ್ರಯಾಣಿಕರನ್ನು ಸಾಗಿಸುವ ದೊಡ್ಡ ವಾಹನ",
        "car": "ಸಾಗಣೆಗಾಗಿ ನಾಲ್ಕು ಚಕ್ರದ ಮೋಟಾರು ವಾಹನ",
        "cat": "ಸಣ್ಣ ಪಳಗಿದ ಮಾಂಸಹಾರಿ ಸಸ್ತನಿ",
        "chair": "ಕುಳಿತುಕೊಳ್ಳಲು ಪೀಠೋಪಕರಣ",
        "cow": "ಹಾಲನ್ನು ನೀಡುವ ದೊಡ್ಡ ಕೃಷಿ ಪ್ರಾಣಿ",
        "diningtable": "ಊಟ ಮಾಡಲು ಬಳಸುವ ಮೇಜು",
        "dog": "ಪಳಗಿದ ಮಾಂಸಹಾರಿ ಸಸ್ತನಿ, ಸಾಮಾನ್ಯವಾಗಿ ಸಾಕುಪ್ರಾಣಿ",
        "horse": "ಸವಾರಿಗೆ ಬಳಸುವ ದೊಡ್ಡ ನಾಲ್ಕು ಕಾಲಿನ ಪ್ರಾಣಿ",
        "motorbike": "ಎರಡು ಚಕ್ರದ ಮೋಟಾರು ವಾಹನ",
        "person": "ಮಾನವ",
        "pottedplant": "ಮಡಿಕೆ ಅಥವಾ ಧಾರಕದಲ್ಲಿ ಬೆಳೆಸಿದ ಸಸ್ಯ",
        "sheep": "ಉಣ್ಣೆ ಮತ್ತು ಮಾಂಸಕ್ಕಾಗಿ ಬೆಳೆಸುವ ಕೃಷಿ ಪ್ರಾಣಿ",
        "sofa": "ಹಿಂಬದಿ ಮತ್ತು ಕೈಗಳನ್ನು ಹೊಂದಿರುವ ಉದ್ದನೆಯ ಮೆತ್ತೆಕುರ್ಚಿ",
        "train": "ರೈಲ್ವೆ ಕಾರುಗಳ ಸರಣಿ",
        "tvmonitor": "ಟೆಲಿವಿಷನ್ ಸಂಕೇತಗಳನ್ನು ಪ್ರದರ್ಶಿಸುವ ಸಾಧನ"
    },
    'te': {  # Telugu
        "background": "సాధారణ నేపథ్యం",
        "aeroplane": "రెక్కలు మరియు ఇంజిన్లు ఉన్న ఫ్లయింగ్ వెహికల్",
        "bicycle": "పెడలింగ్ ద్వారా శక్తితో నడిచే రెండు చక్రాల వాహనం",
        "bird": "పట్టు ఉన్న జంతువు, ఎగురగలదు",
        "boat": "నీటిపై ప్రయాణించడానికి చిన్న నౌక",
        "bottle": "ద్రవాలను ఉపయోగించే కంటైనర్",
        "bus": "అనేక మంది ప్రయాణికులను మోసుకెళ్లే పెద్ద వాహనం",
        "car": "రవాణా కోసం నాలుగు చక్రాల మోటారు వాహనం",
        "cat": "చిన్న గృహపాలిత మాంసాహారి సస్తని",
        "chair": "కూర్చోవడానికి ఫర్నిచర్ ముక్క",
        "cow": "పాలు ఇచ్చే పెద్ద పొలం జంతువు",
        "diningtable": "భోజనం చేయడానికి ఉపయోగించే టేబుల్",
        "dog": "గృహపాలిత మాంసాహారి సస్తని, తరచుగా పెంపుడు జంతువు",
        "horse": "స్వారీ కోసం ఉపయోగించే పెద్ద నాలుగు కాళ్ల జంతువు",
        "motorbike": "రెండు చక్రాల మోటారు వాహనం",
        "person": "మానవుడు",
        "pottedplant": "కుండ లేదా కంటైనర్లో పెరిగిన మొక్క",
        "sheep": "బొచ్చు మరియు మాంసం కోసం పెంచే పొలం జంతువు",
        "sofa": "వెనుక మరియు చేతులు ఉన్న పొడవాటి అప్హోల్స్టర్డ్ సీటు",
        "train": "రైల్వే కార్ల శ్రేణి",
        "tvmonitor": "టెలివిజన్ సిగ్నల్లను ప్రదర్శించే పరికరం"
    },
    'hi': {  # Hindi
        "background": "सामान्य पृष्ठभूमि का दृश्य",
        "aeroplane": "पंखों और इंजनों वाला एक उड़ने वाला वाहन",
        "bicycle": "पेडल से चलने वाला दो पहियों का वाहन",
        "bird": "एक पंख वाला जानवर जो उड़ सकता है",
        "boat": "पानी पर यात्रा करने के लिए एक छोटा जहाज",
        "bottle": "आमतौर पर तरल पदार्थों के लिए उपयोग किया जाने वाला कंटेनर",
        "bus": "एक बड़ा वाहन जो कई यात्रियों को ले जाता है",
        "car": "परिवहन के लिए चार पहियों वाला मोटर वाहन",
        "cat": "एक छोटा पालतू मांसाहारी स्तनपायी",
        "chair": "बैठने के लिए फर्नीचर का टुकड़ा",
        "cow": "एक बड़ा फार्म जानवर जो दूध देता है",
        "diningtable": "भोजन करने के लिए उपयोग की जाने वाली मेज",
        "dog": "एक पालतू मांसाहारी स्तनपायी, अक्सर पालतू जानवर",
        "horse": "सवारी के लिए इस्तेमाल होने वाला एक बड़ा चौपाया जानवर",
        "motorbike": "दो पहियों वाला मोटर वाहन",
        "person": "एक मानव",
        "pottedplant": "एक बर्तन या कंटेनर में उगाया गया पौधा",
        "sheep": "ऊन और मांस के लिए पाला जाने वाला फार्म जानवर",
        "sofa": "पीठ और हाथों वाली लंबी गद्देदार सीट",
        "train": "रेलवे कारों की एक जुड़ी हुई श्रृंखला",
        "tvmonitor": "टेलीविजन संकेतों को प्रदर्शित करने वाला उपकरण"
    }
}

# Object names in different languages
OBJECT_NAMES_LANGUAGES = {
    'en': CLASSES,  # English uses the original names
    'kn': [  # Kannada
        "ಹಿನ್ನೆಲೆ", "ವಿಮಾನ", "ಸೈಕಲ್", "ಹಕ್ಕಿ", "ಪಡವ", 
        "ಬಾಟಲಿ", "ಬಸ್", "ಕಾರು", "ಬೆಕ್ಕು", "ಕುರ್ಚಿ", "ಹಸು", "ಊಟದ ಮೇಜು",
        "ನಾಯಿ", "ಕುದುರೆ", "ಮೋಟಾರ್ಬೈಕ್", "ವ್ಯಕ್ತಿ", "ಗಿಡದ ಕುಂಡ", "ಕುರಿ",
        "ಸೋಫಾ", "ರೈಲು", "ಟಿವಿ ಮಾನಿಟರ್"
    ],
    'te': [  # Telugu
        "పరిసరం", "విమానం", "సైకిల్", "పక్షి", "పడవ", 
        "బాటిల్", "బస్సు", "కారు", "పిల్లి", "కుర్చీ", "ఆవు", "డైనింగ్ టేబుల్",
        "కుక్క", "గుర్రం", "మోటార్ సైకిల్", "వ్యక్తి", "గమ్ము చెట్టు", "గొర్రె",
        "సోఫా", "రైలు", "టీవీ మానిటర్"
    ],
    'hi': [  # Hindi
        "पृष्ठभूमि", "हवाई जहाज", "साइकिल", "पक्षी", "नाव", 
        "बोतल", "बस", "कार", "बिल्ली", "कुर्सी", "गाय", "डाइनिंग टेबल",
        "कुत्ता", "घोड़ा", "मोटरसाइकिल", "व्यक्ति", "गमले का पौधा", "भेड़",
        "सोफा", "ट्रेन", "टीवी मॉनिटर"
    ]
}

COLORS = np.random.uniform(0, 255, size=(len(CLASSES), 3))

def init_object_detection():
    """Initialize the object detection model"""
    global net
    try:
        if not os.path.exists(prototxt_path) or not os.path.exists(caffemodel_path):
            print(f"Model files not found at: {model_folder}")
            return False
        
        print("[INFO] Loading object detection model...")
        net = cv2.dnn.readNetFromCaffe(prototxt_path, caffemodel_path)
        print("[INFO] Object detection model loaded successfully ✅")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to load object detection model: {e}")
        return False

def get_object_name(class_id, language='en'):
    """Get object name in specified language"""
    if language in OBJECT_NAMES_LANGUAGES and class_id < len(OBJECT_NAMES_LANGUAGES[language]):
        return OBJECT_NAMES_LANGUAGES[language][class_id]
    return CLASSES[class_id]

def get_object_description(object_name, language='en'):
    """Get object description in specified language"""
    if language in OBJECT_DESCRIPTIONS and object_name in OBJECT_DESCRIPTIONS[language]:
        return OBJECT_DESCRIPTIONS[language][object_name]
    # Fallback to English if translation not available
    return OBJECT_DESCRIPTIONS['en'].get(object_name, 'No description available')

def speak_object_detection(detected_objects, language='en'):
    """Speak object names and descriptions in specified language using gTTS."""
    def _speak():
        try:
            if not detected_objects:
                return
            
            # Create speech text with names and descriptions
            if language == 'en':
                text = "Detected objects: "
                for obj in detected_objects:
                    text += f"{obj['name']}, which is {obj['description']}. "
            else:
                if language == 'kn':
                    text = "ಕಂಡುಹಿಡಿಯಲಾದ ವಸ್ತುಗಳು: "
                elif language == 'te':
                    text = "కనుగొనబడిన వస్తువులు: "
                elif language == 'hi':
                    text = "पाए गए ऑब्जेक्ट: "
                else:
                    text = "Detected objects: "
                
                for obj in detected_objects:
                    text += f"{obj['name']}, {obj['description']}. "
            
            # Use gTTS for speech generation
            tts = gTTS(text=text, lang=language, slow=False)

            # Save speech to in-memory bytes
            mp3_fp = io.BytesIO()
            tts.write_to_fp(mp3_fp)
            mp3_fp.seek(0)

            # Play directly from memory
            pygame.mixer.init()
            pygame.mixer.music.load(mp3_fp, "mp3")
            pygame.mixer.music.play()
            
            # Wait for playback to complete
            while pygame.mixer.music.get_busy():
                pygame.time.wait(100)
                
        except Exception as e:
            print(f"[WARN] Speech error: {e}")

    threading.Thread(target=_speak, daemon=True).start()

def detect_objects(frame, confidence_threshold=0.5, language='en'):
    global last_spoken_objects, last_speak_time

    if net is None:
        return frame, []

    h, w = frame.shape[:2]
    blob = cv2.dnn.blobFromImage(
        cv2.resize(frame, (300, 300)),
        0.007843, (300, 300), 127.5
    )
    net.setInput(blob)
    detections = net.forward()

    detected_objects = set()
    object_details = []

    for i in range(detections.shape[2]):
        confidence = detections[0, 0, i, 2]
        if confidence > confidence_threshold:
            idx = int(detections[0, 0, i, 1])
            if idx >= len(CLASSES):
                continue

            label = CLASSES[idx]
            display_name = get_object_name(idx, language)
            description = get_object_description(label, language)
            detected_objects.add(label)

            # Add object details
            obj_detail = {
                'name': display_name,
                'original_name': label,
                'description': description,
                'confidence': float(confidence)
            }
            object_details.append(obj_detail)

            box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
            (x1, y1, x2, y2) = box.astype("int")

            color = COLORS[idx]
            text = f"{display_name.upper()} ({confidence * 100:.1f}%)"

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            y_text = y1 - 15 if y1 - 15 > 15 else y1 + 25
            cv2.putText(frame, text, (x1, y_text),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3, cv2.LINE_AA)

    # Remove duplicates and keep unique objects
    unique_objects = []
    seen_names = set()
    for obj in object_details:
        if obj['original_name'] not in seen_names:
            unique_objects.append(obj)
            seen_names.add(obj['original_name'])

    # Speak only if new object detected or cooldown elapsed
    current_time = time.time()
    new_objects = detected_objects - last_spoken_objects
    if new_objects and (current_time - last_speak_time > speak_cooldown):
        new_object_details = [obj for obj in unique_objects if obj['original_name'] in new_objects]
        speak_object_detection(new_object_details, language)
        last_spoken_objects = detected_objects.copy()
        last_speak_time = current_time

    return frame, unique_objects
def process_video_with_detection(input_path, output_path, language='en'):
    """Process video with object detection and return detected objects with minimum 3-second duration and confidence filtering"""
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        return None, "Could not open video"
    
    # Get video properties
    fps = int(cap.get(cv2.CAP_PROP_FPS))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    if fps == 0:
        fps = 30  # Default FPS if not detected
    
    # Use H.264 codec for better browser compatibility
    fourcc = cv2.VideoWriter_fourcc(*'avc1')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    if not out.isOpened():
        return None, "Could not create video writer"
    
    # Enhanced object tracking variables
    object_tracker = {}  # {object_name: {first_seen_frame: int, last_seen_frame: int, confidence_sum: float, count: int, max_confidence: float}}
    MIN_DURATION_SECONDS = 3
    MIN_DURATION_FRAMES = MIN_DURATION_SECONDS * fps
    MIN_CONFIDENCE = 0.6  # Higher confidence threshold to reduce false positives
    MIN_CONSECUTIVE_FRAMES = 5  # Object must be detected in at least 5 consecutive frames
    
    frame_count = 0
    print(f"[INFO] Processing video: {total_frames} frames, FPS: {fps}")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        # Process every frame for accurate tracking
        processed_frame, detected_objects = detect_objects(frame, confidence_threshold=MIN_CONFIDENCE, language=language)
        
        # Update object tracker with enhanced filtering
        current_objects = set()
        for obj in detected_objects:
            obj_name = obj['original_name']
            current_objects.add(obj_name)
            
            if obj_name not in object_tracker:
                object_tracker[obj_name] = {
                    'first_seen_frame': frame_count,
                    'last_seen_frame': frame_count,
                    'confidence_sum': obj['confidence'],
                    'count': 1,
                    'max_confidence': obj['confidence'],
                    'consecutive_frames': 1,
                    'last_frame_seen': frame_count
                }
            else:
                # Check if this is consecutive detection
                if frame_count - object_tracker[obj_name]['last_frame_seen'] <= 1:
                    object_tracker[obj_name]['consecutive_frames'] += 1
                else:
                    # Reset consecutive count if gap is too large
                    object_tracker[obj_name]['consecutive_frames'] = 1
                
                object_tracker[obj_name]['last_seen_frame'] = frame_count
                object_tracker[obj_name]['confidence_sum'] += obj['confidence']
                object_tracker[obj_name]['count'] += 1
                object_tracker[obj_name]['max_confidence'] = max(object_tracker[obj_name]['max_confidence'], obj['confidence'])
                object_tracker[obj_name]['last_frame_seen'] = frame_count
        
        # Remove objects that are no longer detected
        objects_to_remove = []
        for obj_name in object_tracker:
            if obj_name not in current_objects:
                # Only remove if it hasn't been seen for a while (allow brief gaps)
                if frame_count - object_tracker[obj_name]['last_frame_seen'] > 10:  # 10 frame gap tolerance
                    objects_to_remove.append(obj_name)
        
        for obj_name in objects_to_remove:
            del object_tracker[obj_name]
            
        out.write(processed_frame)
        frame_count += 1
        
        # Progress update
        if frame_count % 30 == 0:
            progress = (frame_count / total_frames) * 100
            print(f"[INFO] Processing: {progress:.1f}% complete, Tracking {len(object_tracker)} objects")
    
    cap.release()
    out.release()
    
    # Enhanced filtering: Only include objects that meet all criteria
    final_objects = []
    for obj_name, tracker_data in object_tracker.items():
        duration_frames = tracker_data['last_seen_frame'] - tracker_data['first_seen_frame']
        duration_seconds = duration_frames / fps
        avg_confidence = tracker_data['confidence_sum'] / tracker_data['count']
        
        # Multiple criteria for reliable detection
        meets_duration = duration_seconds >= MIN_DURATION_SECONDS
        meets_confidence = avg_confidence >= MIN_CONFIDENCE
        meets_consecutive = tracker_data['consecutive_frames'] >= MIN_CONSECUTIVE_FRAMES
        has_good_max_confidence = tracker_data['max_confidence'] >= 0.7
        
        if meets_duration and meets_confidence and meets_consecutive and has_good_max_confidence:
            idx = CLASSES.index(obj_name)
            
            final_objects.append({
                'name': get_object_name(idx, language),
                'original_name': obj_name,
                'description': get_object_description(obj_name, language),
                'confidence': avg_confidence,
                'duration': round(duration_seconds, 1),
                'first_seen': tracker_data['first_seen_frame'] / fps,
                'last_seen': tracker_data['last_seen_frame'] / fps,
                'max_confidence': tracker_data['max_confidence'],
                'detection_count': tracker_data['count']
            })
    
    # Sort by duration (longest first)
    final_objects.sort(key=lambda x: x['duration'], reverse=True)
    
    print(f"[INFO] Video processing complete. Found {len(final_objects)} reliable objects")
    print(f"[INFO] Filtered objects details:")
    for obj in final_objects:
        print(f"  - {obj['name']}: {obj['duration']}s, confidence: {obj['confidence']:.3f}, max: {obj['max_confidence']:.3f}")
    
    return final_objects, None

def detect_objects(frame, confidence_threshold=0.6, language='en'):  # Increased default confidence
    global last_spoken_objects, last_speak_time

    if net is None:
        return frame, []

    h, w = frame.shape[:2]
    blob = cv2.dnn.blobFromImage(
        cv2.resize(frame, (300, 300)),
        0.007843, (300, 300), 127.5
    )
    net.setInput(blob)
    detections = net.forward()

    detected_objects = set()
    object_details = []

    for i in range(detections.shape[2]):
        confidence = detections[0, 0, i, 2]
        if confidence > confidence_threshold:  # Use the passed threshold
            idx = int(detections[0, 0, i, 1])
            if idx >= len(CLASSES):
                continue

            label = CLASSES[idx]
            display_name = get_object_name(idx, language)
            description = get_object_description(label, language)
            detected_objects.add(label)

            # Add object details
            obj_detail = {
                'name': display_name,
                'original_name': label,
                'description': description,
                'confidence': float(confidence)
            }
            object_details.append(obj_detail)

            box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
            (x1, y1, x2, y2) = box.astype("int")

            color = COLORS[idx]
            text = f"{display_name.upper()} ({confidence * 100:.1f}%)"

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            y_text = y1 - 15 if y1 - 15 > 15 else y1 + 25
            cv2.putText(frame, text, (x1, y_text),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, color, 3, cv2.LINE_AA)

    # Remove duplicates and keep unique objects
    unique_objects = []
    seen_names = set()
    for obj in object_details:
        if obj['original_name'] not in seen_names:
            unique_objects.append(obj)
            seen_names.add(obj['original_name'])

    # Speak only if new object detected or cooldown elapsed
    current_time = time.time()
    new_objects = detected_objects - last_spoken_objects
    if new_objects and (current_time - last_speak_time > speak_cooldown):
        new_object_details = [obj for obj in unique_objects if obj['original_name'] in new_objects]
        speak_object_detection(new_object_details, language)
        last_spoken_objects = detected_objects.copy()
        last_speak_time = current_time

    return frame, unique_objects

# Object Detection Route - FIXED IMAGE DISPLAY
@app.route('/object_detect', methods=['GET', 'POST'])
def object_detect():
    if not session.get('logged_in'):
        flash('Please login first!', 'error')
        return redirect(url_for('login'))
    
    if request.method == 'GET':
        return render_template('object_detect.html')
    
    # Handle file upload for object detection
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file uploaded'})
    
    file = request.files['file']
    file_type = request.form.get('file_type', 'image')
    language = request.form.get('language', 'en')
    
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'})
    
    try:
        # Create uploads directory if it doesn't exist
        upload_dir = os.path.join(app.root_path, 'static', 'uploads')
        results_dir = os.path.join(app.root_path, 'static', 'results')
        os.makedirs(upload_dir, exist_ok=True)
        os.makedirs(results_dir, exist_ok=True)
        
        # Generate unique filenames
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = os.path.splitext(file.filename)[1]
        
        if file_type == 'image':
            # Process image
            upload_path = os.path.join(upload_dir, f"upload_{timestamp}_{file.filename}")
            file.save(upload_path)
            
            # Read and process image
            frame = cv2.imread(upload_path)
            if frame is None:
                return jsonify({'success': False, 'error': 'Could not read image'})
            
            # Detect objects
            processed_frame, detected_objects = detect_objects(frame, language=language)
            
            # Save result with proper image extension
            result_filename = f"detected_{timestamp}{file_extension}"
            result_path = os.path.join(results_dir, result_filename)
            
            # Ensure the image is saved in correct format
            success = cv2.imwrite(result_path, processed_frame)
            
            if not success:
                return jsonify({'success': False, 'error': 'Could not save processed image'})
            
            # Verify the image was actually created
            if not os.path.exists(result_path):
                return jsonify({'success': False, 'error': 'Processed image was not created'})
            
            # Get file size to verify it's not empty
            file_size = os.path.getsize(result_path)
            if file_size == 0:
                return jsonify({'success': False, 'error': 'Processed image is empty'})
            
            print(f"[INFO] Image saved successfully: {result_path}, Size: {file_size} bytes")
            
            # Clean up upload
            os.remove(upload_path)
            
            return jsonify({
                'success': True,
                'image_url': f"/static/results/{result_filename}",
                'download_url': f"/static/results/{result_filename}",
                'detected_objects': detected_objects
            })
            
        elif file_type == 'video':
            # Process video
            upload_path = os.path.join(upload_dir, f"upload_{timestamp}_{file.filename}")
            file.save(upload_path)
            
            # Process video with detection
            result_filename = f"processed_{timestamp}{file_extension}"
            result_path = os.path.join(results_dir, result_filename)
            
            detected_objects, error = process_video_with_detection(upload_path, result_path, language)
            
            if error:
                # Clean up upload on error
                if os.path.exists(upload_path):
                    os.remove(upload_path)
                return jsonify({'success': False, 'error': error})
            
            # Verify the output video was created
            if not os.path.exists(result_path):
                return jsonify({'success': False, 'error': 'Processed video was not created'})
            
            # Clean up upload
            os.remove(upload_path)
            
            return jsonify({
                'success': True,
                'video_url': f"/static/results/{result_filename}",
                'download_url': f"/static/results/{result_filename}",
                'detected_objects': detected_objects
            })
            
    except Exception as e:
        # Clean up on any exception
        try:
            if 'upload_path' in locals() and os.path.exists(upload_path):
                os.remove(upload_path)
        except:
            pass
        return jsonify({'success': False, 'error': str(e)})

# Add this route to serve images with proper headers
@app.route('/static/results/<filename>')
def serve_media(filename):
    try:
        results_dir = os.path.join(app.root_path, 'static', 'results')
        file_path = os.path.join(results_dir, filename)
        
        if not os.path.exists(file_path):
            return "File not found", 404
        
        # Determine content type based on file extension
        if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
            content_type = 'image/jpeg'  # Default to jpeg
            if filename.lower().endswith('.png'):
                content_type = 'image/png'
            elif filename.lower().endswith('.gif'):
                content_type = 'image/gif'
            elif filename.lower().endswith('.bmp'):
                content_type = 'image/bmp'
            
            # Serve image with proper headers
            with open(file_path, 'rb') as f:
                image_data = f.read()
            
            response = Response(image_data, content_type=content_type)
            response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
            response.headers['Pragma'] = 'no-cache'
            response.headers['Expires'] = '0'
            return response
            
        elif filename.lower().endswith(('.mp4', '.avi', '.mov', '.webm')):
            # Video serving logic (your existing code)
            file_size = os.path.getsize(file_path)
            
            range_header = request.headers.get('Range', None)
            if range_header:
                from flask import make_response
                import re
                
                byte1, byte2 = 0, None
                match = re.search(r'(\d+)-(\d*)', range_header)
                if match:
                    groups = match.groups()
                    byte1 = int(groups[0])
                    if groups[1]:
                        byte2 = int(groups[1])
                
                if byte2 is None:
                    byte2 = file_size - 1
                length = byte2 - byte1 + 1
                
                with open(file_path, 'rb') as f:
                    f.seek(byte1)
                    data = f.read(length)
                
                response = make_response(data, 206)
                response.headers['Content-Range'] = f'bytes {byte1}-{byte2}/{file_size}'
                response.headers['Accept-Ranges'] = 'bytes'
                response.headers['Content-Length'] = str(length)
                response.headers['Content-Type'] = 'video/mp4'
                return response
            else:
                response = Response()
                response.headers['Accept-Ranges'] = 'bytes'
                response.headers['Content-Length'] = str(file_size)
                response.headers['Content-Type'] = 'video/mp4'
                return response
                
    except Exception as e:
        return str(e), 500

# Speak detection results
@app.route('/speak_detection', methods=['POST'])
def speak_detection():
    try:
        data = request.get_json()
        detected_objects = data.get('detected_objects', [])
        language = data.get('language', 'en')
        
        if not detected_objects:
            return jsonify({'success': False, 'error': 'No objects to speak'})
        
        # ✅ Convert detected objects to the selected language
        localized_objects = []
        for obj in detected_objects:
            original_name = obj.get('original_name', obj.get('name', ''))
            idx = CLASSES.index(original_name) if original_name in CLASSES else None
            
            # Translate name and description properly
            if idx is not None:
                name = get_object_name(idx, language)
                description = get_object_description(original_name, language)
            else:
                # fallback
                name = obj.get('name', '')
                description = obj.get('description', '')
            
            localized_objects.append({
                'name': name,
                'original_name': original_name,
                'description': description,
                'confidence': obj.get('confidence', 0.0)
            })
        
        # ✅ Speak using translated text
        speak_object_detection(localized_objects, language)
        
        return jsonify({'success': True})
    
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


# Stop speech
@app.route('/stop_speech', methods=['POST'])
def stop_speech():
    try:
        pygame.mixer.music.stop()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

# Serve video files with proper headers
@app.route('/static/results/<filename>')
def serve_video(filename):
    try:
        results_dir = os.path.join(app.root_path, 'static', 'results')
        file_path = os.path.join(results_dir, filename)
        
        if not os.path.exists(file_path):
            return "File not found", 404
            
        # Set proper headers for video streaming
        file_size = os.path.getsize(file_path)
        
        range_header = request.headers.get('Range', None)
        if range_header:
            # Handle range requests for video seeking
            from flask import make_response
            import re
            
            byte1, byte2 = 0, None
            match = re.search(r'(\d+)-(\d*)', range_header)
            if match:
                groups = match.groups()
                byte1 = int(groups[0])
                if groups[1]:
                    byte2 = int(groups[1])
            
            if byte2 is None:
                byte2 = file_size - 1
            length = byte2 - byte1 + 1
            
            with open(file_path, 'rb') as f:
                f.seek(byte1)
                data = f.read(length)
            
            response = make_response(data, 206)
            response.headers['Content-Range'] = f'bytes {byte1}-{byte2}/{file_size}'
            response.headers['Accept-Ranges'] = 'bytes'
            response.headers['Content-Length'] = str(length)
            response.headers['Content-Type'] = 'video/mp4'
            return response
        else:
            # Full file request
            response = Response()
            response.headers['Accept-Ranges'] = 'bytes'
            response.headers['Content-Length'] = str(file_size)
            response.headers['Content-Type'] = 'video/mp4'
            return response
            
    except Exception as e:
        return str(e), 500

if __name__ == '__main__':
    init_db()
    # Initialize object detection model
    if init_object_detection():
        print("Object detection model loaded successfully")
    else:
        print("Warning: Object detection model failed to load")
    
    print("Flask has started")
    app.run(debug=True)