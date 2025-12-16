#!/usr/bin/env python3
"""
Kokoro TTS - Complete Professional GUI
ALL features from codebase with Advanced fine-tuning options
"""

import os
import sys
import json
import tempfile
import threading
import time
import asyncio
import gradio as gr
import numpy as np
import soundfile as sf

# Disable signal handling before import
import signal
original_signal = signal.signal
def dummy_signal(*args, **kwargs):
    pass
signal.signal = dummy_signal

try:
    from kokoro_onnx import Kokoro
    import sounddevice as sd
except ImportError as e:
    print(f"ERROR: Missing dependency: {e}")
    print("Run: pip install kokoro-onnx sounddevice")
    sys.exit(1)

signal.signal = original_signal

# ============== CONFIGURATION ==============
DEFAULT_MODEL_PATH = "kokoro-v1.0.onnx"
DEFAULT_VOICES_PATH = "voices-v1.0.bin"
CONFIG_FILE = "kokoro_gui_config.json"

# Global state
class AppState:
    model = None
    model_path = DEFAULT_MODEL_PATH
    voices_path = DEFAULT_VOICES_PATH
    is_streaming = False
    stop_streaming = False
    processing_log = []
    
state = AppState()

# ============== MODEL MANAGEMENT ==============
def load_model(model_path=None, voices_path=None):
    """Load or reload the Kokoro model"""
    if model_path:
        state.model_path = model_path
    if voices_path:
        state.voices_path = voices_path
    
    if not os.path.exists(state.model_path):
        return False, f"Model file not found: {state.model_path}"
    if not os.path.exists(state.voices_path):
        return False, f"Voices file not found: {state.voices_path}"
    
    try:
        state.model = Kokoro(state.model_path, state.voices_path)
        return True, f"Model loaded: {len(get_voices())} voices, {len(get_languages())} languages"
    except Exception as e:
        return False, f"Failed to load model: {e}"

def get_model():
    """Get the current model instance"""
    if state.model is None:
        success, msg = load_model()
        if not success:
            raise RuntimeError(msg)
    return state.model

def get_voices():
    """Get available voices"""
    try:
        return sorted(get_model().get_voices())
    except:
        return ["af_sarah", "am_adam", "bf_emma", "bm_daniel"]

def get_languages():
    """Get available languages"""
    try:
        return sorted(get_model().get_languages())
    except:
        return ["en-us", "en-gb", "fr-fr", "ja"]

# ============== TEXT PROCESSING ==============
def chunk_text(text, chunk_size=1000):
    """Split text into chunks at sentence boundaries"""
    sentences = text.replace('\n', ' ').split('.')
    chunks = []
    current_chunk = []
    current_size = 0
    
    for sentence in sentences:
        if not sentence.strip():
            continue
        sentence = sentence.strip() + '.'
        sentence_size = len(sentence)
        
        if sentence_size > chunk_size:
            # Split long sentences by words
            words = sentence.split()
            current_piece = []
            current_piece_size = 0
            for word in words:
                word_size = len(word) + 1
                if current_piece_size + word_size > chunk_size:
                    if current_piece:
                        chunks.append(' '.join(current_piece) + '.')
                    current_piece = [word]
                    current_piece_size = word_size
                else:
                    current_piece.append(word)
                    current_piece_size += word_size
            if current_piece:
                chunks.append(' '.join(current_piece) + '.')
            continue
        
        if current_size + sentence_size > chunk_size and current_chunk:
            chunks.append(' '.join(current_chunk))
            current_chunk = []
            current_size = 0
        
        current_chunk.append(sentence)
        current_size += sentence_size
    
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks

def extract_text_from_file(file_path):
    """Extract text from various file formats"""
    if file_path.endswith('.txt'):
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read(), None
    
    elif file_path.endswith('.epub'):
        try:
            from ebooklib import epub
            from bs4 import BeautifulSoup
            
            book = epub.read_epub(file_path)
            chapters = []
            for item in book.get_items():
                if item.get_type() == 9:  # ITEM_DOCUMENT
                    soup = BeautifulSoup(item.get_content(), 'html.parser')
                    text = soup.get_text()
                    if text.strip():
                        chapters.append(text.strip())
            return '\n\n'.join(chapters), chapters
        except ImportError:
            return None, "EPUB requires: pip install ebooklib beautifulsoup4"
    
    elif file_path.endswith('.pdf'):
        try:
            import pymupdf4llm
            text = pymupdf4llm.to_markdown(file_path)
            return text, None
        except ImportError:
            return None, "PDF requires: pip install pymupdf4llm"
    
    return None, "Unsupported file format"

# ============== VOICE BLENDING ==============
def create_blended_voice(voice1, weight1, voice2, weight2):
    """Create a blended voice style"""
    model = get_model()
    total = weight1 + weight2
    if total == 0:
        raise ValueError("Weights cannot both be zero")
    
    w1 = weight1 / total
    w2 = weight2 / total
    
    style1 = model.get_voice_style(voice1)
    style2 = model.get_voice_style(voice2)
    return style1 * w1 + style2 * w2

# ============== AUDIO GENERATION ==============
def generate_audio(text, voice, speed, lang, debug=False):
    """Generate audio from text"""
    model = get_model()
    
    if debug:
        log(f"Generating audio: {len(text)} chars, voice={voice}, speed={speed}, lang={lang}")
    
    samples, sample_rate = model.create(
        text=text.strip(),
        voice=voice,
        speed=speed,
        lang=lang
    )
    
    if debug:
        log(f"Generated {len(samples)} samples at {sample_rate}Hz")
    
    return samples, sample_rate

def save_audio(samples, sample_rate, output_path, format="wav"):
    """Save audio to file"""
    sf.write(output_path, samples, sample_rate)
    return output_path

def log(message):
    """Add message to processing log"""
    timestamp = time.strftime("%H:%M:%S")
    state.processing_log.append(f"[{timestamp}] {message}")
    if len(state.processing_log) > 100:
        state.processing_log = state.processing_log[-100:]

# ============== STREAMING ==============
def stream_audio_sync(text, voice, speed, lang):
    """Stream audio while generating (synchronous)"""
    state.is_streaming = True
    state.stop_streaming = False
    
    try:
        model = get_model()
        chunks = chunk_text(text, chunk_size=500)
        
        for i, chunk in enumerate(chunks):
            if state.stop_streaming:
                break
            
            log(f"Streaming chunk {i+1}/{len(chunks)}")
            samples, sample_rate = model.create(
                text=chunk.strip(),
                voice=voice,
                speed=speed,
                lang=lang
            )
            
            if not state.stop_streaming:
                sd.play(samples, sample_rate)
                sd.wait()
        
        return "✅ Streaming completed"
    except Exception as e:
        return f"❌ Streaming error: {e}"
    finally:
        state.is_streaming = False

def stop_streaming():
    """Stop current streaming"""
    state.stop_streaming = True
    sd.stop()
    return "Streaming stopped"

# ============== GUI FUNCTIONS ==============
def simple_generate(text, voice, speed, lang, output_format):
    """Simple mode generation"""
    if not text or not text.strip():
        return "❌ Please enter some text", None
    
    try:
        state.processing_log = []
        log(f"Starting generation: voice={voice}, speed={speed}, lang={lang}")
        
        samples, sample_rate = generate_audio(text, voice, speed, lang, debug=True)
        
        suffix = f'.{output_format}'
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            output_path = f.name
        
        save_audio(samples, sample_rate, output_path, output_format)
        log(f"Saved to {output_path}")
        
        return "✅ Speech generated successfully!", output_path
    except Exception as e:
        log(f"Error: {e}")
        return f"❌ Error: {e}", None

def blend_generate(text, v1, w1, v2, w2, speed, lang, output_format):
    """Voice blending generation"""
    if not text or not text.strip():
        return "❌ Please enter some text", None
    
    if not v1 or not v2:
        return "❌ Please select both voices", None
    
    try:
        state.processing_log = []
        log(f"Blending: {v1}:{w1}% + {v2}:{w2}%")
        
        blended = create_blended_voice(v1, w1, v2, w2)
        samples, sample_rate = generate_audio(text, blended, speed, lang, debug=True)
        
        suffix = f'.{output_format}'
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            output_path = f.name
        
        save_audio(samples, sample_rate, output_path, output_format)
        
        total = w1 + w2
        return f"✅ Blended: {v1}:{w1*100/total:.0f}% + {v2}:{w2*100/total:.0f}%", output_path
    except Exception as e:
        return f"❌ Error: {e}", None

def file_generate(file, voice, speed, lang, output_format, chunk_size, split_chapters):
    """File processing generation"""
    if file is None:
        return "❌ Please upload a file", None, ""
    
    try:
        state.processing_log = []
        log(f"Processing file: {file.name}")
        
        text, chapters = extract_text_from_file(file.name)
        if text is None:
            return f"❌ {chapters}", None, ""
        
        log(f"Extracted {len(text)} characters")
        
        # Chunk the text
        chunks = chunk_text(text, chunk_size)
        log(f"Split into {len(chunks)} chunks")
        
        all_samples = []
        sample_rate = None
        
        for i, chunk in enumerate(chunks):
            log(f"Processing chunk {i+1}/{len(chunks)}")
            samples, sr = generate_audio(chunk, voice, speed, lang, debug=True)
            all_samples.extend(samples)
            sample_rate = sr
        
        if not all_samples:
            return "❌ No audio generated", None, get_log()
        
        suffix = f'.{output_format}'
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            output_path = f.name
        
        save_audio(np.array(all_samples), sample_rate, output_path, output_format)
        log(f"Saved to {output_path}")
        
        return f"✅ Processed {len(chunks)} chunks", output_path, get_log()
    except Exception as e:
        log(f"Error: {e}")
        return f"❌ Error: {e}", None, get_log()

def advanced_generate(text, voice, speed, lang, output_format, chunk_size, 
                      auto_retry, debug_mode, stream_mode):
    """Advanced mode generation with all options"""
    if not text or not text.strip():
        return "❌ Please enter some text", None, ""
    
    try:
        state.processing_log = []
        
        if debug_mode:
            log("=== DEBUG MODE ENABLED ===")
            log(f"Text length: {len(text)} characters")
            log(f"Voice: {voice}")
            log(f"Speed: {speed}")
            log(f"Language: {lang}")
            log(f"Format: {output_format}")
            log(f"Chunk size: {chunk_size}")
            log(f"Auto-retry: {auto_retry}")
            log(f"Streaming: {stream_mode}")
        
        if stream_mode:
            # Start streaming in background thread
            thread = threading.Thread(
                target=stream_audio_sync,
                args=(text, voice, speed, lang)
            )
            thread.start()
            return "🔊 Streaming started...", None, get_log()
        
        # Chunk text if needed
        if len(text) > chunk_size:
            chunks = chunk_text(text, chunk_size)
            log(f"Split into {len(chunks)} chunks")
        else:
            chunks = [text]
        
        all_samples = []
        sample_rate = None
        
        for i, chunk in enumerate(chunks):
            log(f"Processing chunk {i+1}/{len(chunks)} ({len(chunk)} chars)")
            
            try:
                samples, sr = generate_audio(chunk, voice, speed, lang, debug=debug_mode)
                all_samples.extend(samples)
                sample_rate = sr
            except Exception as e:
                if auto_retry and len(chunk) > 200:
                    log(f"Chunk failed, retrying with smaller size...")
                    sub_chunks = chunk_text(chunk, chunk_size // 2)
                    for sc in sub_chunks:
                        samples, sr = generate_audio(sc, voice, speed, lang, debug=debug_mode)
                        all_samples.extend(samples)
                        sample_rate = sr
                else:
                    raise e
        
        if not all_samples:
            return "❌ No audio generated", None, get_log()
        
        suffix = f'.{output_format}'
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            output_path = f.name
        
        save_audio(np.array(all_samples), sample_rate, output_path, output_format)
        log(f"✅ Saved to {output_path}")
        
        return f"✅ Generated {len(chunks)} chunks", output_path, get_log()
    except Exception as e:
        log(f"❌ Error: {e}")
        import traceback
        if debug_mode:
            log(traceback.format_exc())
        return f"❌ Error: {e}", None, get_log()

def preview_voice(voice):
    """Generate a short voice preview"""
    try:
        preview_text = "Hello, this is a preview of my voice."
        samples, sample_rate = generate_audio(preview_text, voice, 1.0, "en-us")
        
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
            output_path = f.name
        
        save_audio(samples, sample_rate, output_path)
        return output_path
    except Exception as e:
        return None

def get_log():
    """Get current processing log"""
    return '\n'.join(state.processing_log)

def update_model_paths(model_path, voices_path):
    """Update model file paths"""
    success, msg = load_model(model_path, voices_path)
    if success:
        return f"✅ {msg}", gr.update(choices=get_voices()), gr.update(choices=get_languages())
    else:
        return f"❌ {msg}", gr.update(), gr.update()

def save_config(voice, speed, lang, output_format, chunk_size):
    """Save configuration to file"""
    config = {
        "voice": voice,
        "speed": speed,
        "language": lang,
        "output_format": output_format,
        "chunk_size": chunk_size,
        "model_path": state.model_path,
        "voices_path": state.voices_path
    }
    
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        return f"✅ Configuration saved to {CONFIG_FILE}"
    except Exception as e:
        return f"❌ Error saving config: {e}"

def load_config():
    """Load configuration from file"""
    try:
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
        return (
            f"✅ Configuration loaded",
            config.get("voice", "af_sarah"),
            config.get("speed", 1.0),
            config.get("language", "en-us"),
            config.get("output_format", "wav"),
            config.get("chunk_size", 1000)
        )
    except FileNotFoundError:
        return "❌ No saved configuration found", None, None, None, None, None
    except Exception as e:
        return f"❌ Error loading config: {e}", None, None, None, None, None

# ============== BUILD GUI ==============
def create_gui():
    """Create the complete GUI with all features"""
    
    # Initialize model
    load_model()
    voices = get_voices()
    languages = get_languages()
    
    css = """
    .header { text-align: center; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 10px; margin-bottom: 20px; }
    .log-box { font-family: monospace; font-size: 12px; }
    """
    
    with gr.Blocks(title="Kokoro TTS Complete", css=css, theme=gr.themes.Soft()) as app:
        gr.HTML("""<div class="header"><h1>🎙️ Kokoro TTS</h1><p>Complete Professional Text-to-Speech</p></div>""")
        
        with gr.Tabs():
            # ===== TAB 1: SIMPLE MODE =====
            with gr.TabItem("🎯 Simple"):
                with gr.Row():
                    with gr.Column():
                        s_text = gr.Textbox(label="Text", lines=6, placeholder="Enter text...")
                        with gr.Row():
                            s_voice = gr.Dropdown(choices=voices, value=voices[0] if voices else None, label="Voice")
                            s_lang = gr.Dropdown(choices=languages, value="en-us", label="Language")
                        s_speed = gr.Slider(0.5, 2.0, 1.0, 0.1, label="Speed")
                        s_format = gr.Radio(["wav", "mp3"], value="wav", label="Format")
                        s_btn = gr.Button("🎤 Generate", variant="primary", size="lg")
                    with gr.Column():
                        s_status = gr.Textbox(label="Status", interactive=False)
                        s_audio = gr.Audio(label="Audio", type="filepath")
                        s_preview_btn = gr.Button("🔊 Preview Voice", size="sm")
                
                s_btn.click(simple_generate, [s_text, s_voice, s_speed, s_lang, s_format], [s_status, s_audio])
                s_preview_btn.click(preview_voice, [s_voice], [s_audio])
            
            # ===== TAB 2: VOICE BLENDING =====
            with gr.TabItem("🎨 Blending"):
                with gr.Row():
                    with gr.Column():
                        b_text = gr.Textbox(label="Text", lines=5, placeholder="Enter text...")
                        gr.Markdown("**Voice 1**")
                        with gr.Row():
                            b_v1 = gr.Dropdown(choices=voices, value=voices[0] if voices else None, label="Voice")
                            b_w1 = gr.Slider(0, 100, 50, 5, label="Weight %")
                        gr.Markdown("**Voice 2**")
                        with gr.Row():
                            b_v2 = gr.Dropdown(choices=voices, value=voices[1] if len(voices)>1 else None, label="Voice")
                            b_w2 = gr.Slider(0, 100, 50, 5, label="Weight %")
                        with gr.Row():
                            b_speed = gr.Slider(0.5, 2.0, 1.0, 0.1, label="Speed")
                            b_lang = gr.Dropdown(choices=languages, value="en-us", label="Language")
                        b_format = gr.Radio(["wav", "mp3"], value="wav", label="Format")
                        b_btn = gr.Button("🎨 Blend & Generate", variant="primary", size="lg")
                    with gr.Column():
                        b_status = gr.Textbox(label="Status", interactive=False)
                        b_audio = gr.Audio(label="Audio", type="filepath")
                
                b_btn.click(blend_generate, [b_text, b_v1, b_w1, b_v2, b_w2, b_speed, b_lang, b_format], [b_status, b_audio])
            
            # ===== TAB 3: FILE PROCESSING =====
            with gr.TabItem("📁 Files"):
                with gr.Row():
                    with gr.Column():
                        f_file = gr.File(label="Upload (TXT/EPUB/PDF)", file_types=[".txt", ".epub", ".pdf"])
                        with gr.Row():
                            f_voice = gr.Dropdown(choices=voices, value=voices[0] if voices else None, label="Voice")
                            f_lang = gr.Dropdown(choices=languages, value="en-us", label="Language")
                        with gr.Row():
                            f_speed = gr.Slider(0.5, 2.0, 1.0, 0.1, label="Speed")
                            f_chunk = gr.Slider(100, 5000, 1000, 100, label="Chunk Size")
                        f_format = gr.Radio(["wav", "mp3"], value="wav", label="Format")
                        f_split = gr.Checkbox(label="Split by chapters", value=False)
                        f_btn = gr.Button("📁 Process File", variant="primary", size="lg")
                    with gr.Column():
                        f_status = gr.Textbox(label="Status", interactive=False)
                        f_audio = gr.Audio(label="Audio", type="filepath")
                        f_log = gr.Textbox(label="Processing Log", lines=8, interactive=False, elem_classes=["log-box"])
                
                f_btn.click(file_generate, [f_file, f_voice, f_speed, f_lang, f_format, f_chunk, f_split], [f_status, f_audio, f_log])
            
            # ===== TAB 4: ADVANCED =====
            with gr.TabItem("⚙️ Advanced"):
                gr.Markdown("### Advanced Options & Fine-Tuning")
                
                with gr.Row():
                    with gr.Column():
                        a_text = gr.Textbox(label="Text", lines=8, placeholder="Enter text...")
                        
                        with gr.Accordion("Voice Settings", open=True):
                            with gr.Row():
                                a_voice = gr.Dropdown(choices=voices, value=voices[0] if voices else None, label="Voice")
                                a_lang = gr.Dropdown(choices=languages, value="en-us", label="Language")
                            a_speed = gr.Slider(0.5, 2.0, 1.0, 0.05, label="Speed (fine control)")
                        
                        with gr.Accordion("Processing Options", open=True):
                            a_chunk = gr.Slider(100, 5000, 1000, 50, label="Chunk Size (chars)")
                            a_retry = gr.Checkbox(label="Auto-retry with smaller chunks on failure", value=True)
                            a_debug = gr.Checkbox(label="Debug mode (verbose logging)", value=False)
                            a_stream = gr.Checkbox(label="Stream audio (play while generating)", value=False)
                        
                        with gr.Accordion("Output Options", open=True):
                            a_format = gr.Radio(["wav", "mp3"], value="wav", label="Format")
                        
                        with gr.Row():
                            a_btn = gr.Button("🚀 Generate", variant="primary", size="lg")
                            a_stop = gr.Button("⏹️ Stop Streaming", size="lg")
                    
                    with gr.Column():
                        a_status = gr.Textbox(label="Status", interactive=False)
                        a_audio = gr.Audio(label="Audio", type="filepath")
                        a_log = gr.Textbox(label="Debug Log", lines=12, interactive=False, elem_classes=["log-box"])
                
                a_btn.click(advanced_generate, 
                           [a_text, a_voice, a_speed, a_lang, a_format, a_chunk, a_retry, a_debug, a_stream],
                           [a_status, a_audio, a_log])
                a_stop.click(stop_streaming, [], [a_status])
            
            # ===== TAB 5: SETTINGS =====
            with gr.TabItem("🔧 Settings"):
                gr.Markdown("### Model Configuration")
                
                with gr.Row():
                    with gr.Column():
                        gr.Markdown("**Select Model Files:**")
                        cfg_model_file = gr.File(label="Upload Model (.onnx)", file_types=[".onnx"], type="filepath")
                        cfg_model = gr.Textbox(label="Or enter Model Path", value=DEFAULT_MODEL_PATH)
                        
                        cfg_voices_file = gr.File(label="Upload Voices (.bin)", file_types=[".bin"], type="filepath")
                        cfg_voices = gr.Textbox(label="Or enter Voices Path", value=DEFAULT_VOICES_PATH)
                        
                        cfg_reload = gr.Button("🔄 Reload Model", variant="primary")
                        cfg_model_status = gr.Textbox(label="Model Status", interactive=False)
                        
                        # Update textbox when file is uploaded
                        cfg_model_file.change(lambda f: f if f else DEFAULT_MODEL_PATH, [cfg_model_file], [cfg_model])
                        cfg_voices_file.change(lambda f: f if f else DEFAULT_VOICES_PATH, [cfg_voices_file], [cfg_voices])
                    
                    with gr.Column():
                        gr.Markdown("### Save/Load Configuration")
                        with gr.Row():
                            cfg_save = gr.Button("💾 Save Config")
                            cfg_load = gr.Button("📂 Load Config")
                        cfg_status = gr.Textbox(label="Config Status", interactive=False)
                        
                        gr.Markdown("### Current Settings")
                        cfg_voice = gr.Dropdown(choices=voices, value=voices[0] if voices else None, label="Default Voice")
                        cfg_speed = gr.Slider(0.5, 2.0, 1.0, 0.1, label="Default Speed")
                        cfg_lang = gr.Dropdown(choices=languages, value="en-us", label="Default Language")
                        cfg_format = gr.Radio(["wav", "mp3"], value="wav", label="Default Format")
                        cfg_chunk = gr.Slider(100, 5000, 1000, 100, label="Default Chunk Size")
                
                cfg_reload.click(update_model_paths, [cfg_model, cfg_voices], 
                               [cfg_model_status, a_voice, a_lang])
                cfg_save.click(save_config, [cfg_voice, cfg_speed, cfg_lang, cfg_format, cfg_chunk], [cfg_status])
                cfg_load.click(load_config, [], [cfg_status, cfg_voice, cfg_speed, cfg_lang, cfg_format, cfg_chunk])
            
            # ===== TAB 6: HELP =====
            with gr.TabItem("ℹ️ Help"):
                gr.Markdown("""
# Kokoro TTS Complete Guide

## 🎯 Simple Mode
Quick text-to-speech conversion with basic options.

## 🎨 Voice Blending
Mix two voices with custom weights. Example: 70% female + 30% male.

## 📁 File Processing
Upload and process:
- **TXT** - Plain text files
- **EPUB** - E-books with chapter detection
- **PDF** - Documents with TOC extraction

## ⚙️ Advanced Options
- **Chunk Size** - Characters per processing chunk (default: 1000)
- **Auto-retry** - Automatically retry failed chunks with smaller size
- **Debug Mode** - Show detailed processing information
- **Streaming** - Play audio while generating (no file saved)

## 🔧 Settings
- **Model Paths** - Use custom model files
- **Save/Load Config** - Persist your preferences

## Voice Naming Convention
| Prefix | Meaning |
|--------|---------|
| af_ | American Female |
| am_ | American Male |
| bf_ | British Female |
| bm_ | British Male |
| ff_ | French Female |
| if_/im_ | Italian |
| jf_/jm_ | Japanese |
| zf_/zm_ | Chinese |

## Tips
- Speed 0.9-1.1 sounds most natural
- WAV = best quality, MP3 = smaller size
- Use chunk size 500-1000 for best results
- Enable debug mode to troubleshoot issues
                """)
        
        gr.HTML("""<div style="text-align:center;color:#666;margin-top:20px;">Kokoro TTS GUI v2.0</div>""")
    
    return app

# ============== MAIN ==============
def main():
    print("=" * 50)
    print("🎙️ Kokoro TTS - Complete Professional GUI")
    print("=" * 50)
    
    if not os.path.exists(DEFAULT_MODEL_PATH):
        print(f"❌ Model not found: {DEFAULT_MODEL_PATH}")
        sys.exit(1)
    
    if not os.path.exists(DEFAULT_VOICES_PATH):
        print(f"❌ Voices not found: {DEFAULT_VOICES_PATH}")
        sys.exit(1)
    
    print("✅ Model files found")
    
    success, msg = load_model()
    print(f"{'✅' if success else '❌'} {msg}")
    
    if not success:
        sys.exit(1)
    
    print("\n🚀 Starting GUI at http://localhost:7860\n")
    
    app = create_gui()
    app.launch(server_name="0.0.0.0", server_port=7860, inbrowser=True, show_error=True)

if __name__ == "__main__":
    main()
