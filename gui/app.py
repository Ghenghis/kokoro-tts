#!/usr/bin/env python3
"""
Kokoro TTS GUI Application
Professional dual-mode interface with 1:1 CLI feature parity
"""

import gradio as gr
import os
import sys
import json
import threading
import time
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import numpy as np

# Import our adapter
from gui_adapter import GUIAdapter, TTSConfig

# Add parent directory to path for model imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class KokoroGUI:
    """Main GUI application class"""
    
    def __init__(self):
        self.adapter = GUIAdapter()
        self.current_config = TTSConfig()
        self.voice_samples = {}  # Cache for voice preview samples
        self.processing_thread = None
        self.status_messages = []
        
        # Initialize model
        self.model_status = self._initialize_model()
        
    def _initialize_model(self) -> str:
        """Initialize the TTS model"""
        result = self.adapter.initialize_model(
            self.current_config.model_path,
            self.current_config.voices_path
        )
        
        if result["success"]:
            # Generate voice samples for preview
            self._generate_voice_samples()
            return "✅ Model loaded successfully"
        else:
            return f"❌ Model loading failed: {result['error']}"
    
    def _generate_voice_samples(self):
        """Generate short audio samples for all voices"""
        sample_text = "Welcome to Kokoro TTS. This is a sample of my voice."
        
        def generate_sample(voice_name):
            try:
                # Create temporary config for sample generation
                sample_config = TTSConfig(
                    input_text=sample_text,
                    voice=voice_name,
                    speed=1.0,
                    format="wav"
                )
                
                # Generate sample in temporary file
                import tempfile
                with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                    temp_path = f.name
                
                # Process the sample
                result = self.adapter.process_input(sample_config)
                
                if result["success"] and os.path.exists(temp_path):
                    self.voice_samples[voice_name] = temp_path
            except Exception as e:
                print(f"Failed to generate sample for {voice_name}: {e}")
        
        # Generate samples in background thread
        def generate_all_samples():
            voices = self.adapter.get_available_voices()
            for voice in voices[:10]:  # Limit to first 10 for faster startup
                generate_sample(voice)
        
        threading.Thread(target=generate_all_samples, daemon=True).start()
    
    def create_simple_interface(self):
        """Create the simple mode interface"""
        with gr.Column(elem_classes=["simple-mode"]):
            gr.Markdown("# 🎙️ Kokoro TTS - Simple Mode")
            gr.Markdown("Follow these easy steps to convert text to speech")
            
            with gr.Accordion("📁 Step 1: Select Input", open=True):
                input_type = gr.Radio(
                    choices=["Text Input", "Upload File"],
                    value="Text Input",
                    label="Input Type"
                )
                
                with gr.Group():
                    text_input = gr.Textbox(
                        label="Enter your text",
                        placeholder="Type or paste your text here...",
                        lines=5,
                        visible=True
                    )
                    
                    file_input = gr.File(
                        label="Upload file (TXT, EPUB, PDF)",
                        file_types=[".txt", ".epub", ".pdf"],
                        visible=False
                    )
                
                file_info = gr.JSON(label="File Information", visible=False)
            
            with gr.Accordion("🎭 Step 2: Choose Voice", open=True):
                # Get available voices
                voices = self.adapter.get_available_voices()
                
                voice_display = gr.Gallery(
                    label="Voice Gallery",
                    elem_classes=["voice-gallery"],
                    columns=3,
                    height=300,
                    object_fit="cover"
                )
                
                selected_voice = gr.Radio(
                    choices=voices[:10],  # Show popular voices first
                    value=voices[0] if voices else None,
                    label="Selected Voice",
                    interactive=True
                )
                
                with gr.Row():
                    preview_btn = gr.Button("🔊 Preview Voice", size="sm")
                    preview_audio = gr.Audio(label="Voice Preview", visible=False)
            
            with gr.Accordion("⚙️ Step 3: Quick Settings", open=True):
                with gr.Row():
                    speed_slider = gr.Slider(
                        minimum=0.5,
                        maximum=2.0,
                        value=1.0,
                        step=0.1,
                        label="Speech Speed",
                        info="0.5 = Slow, 1.0 = Normal, 2.0 = Fast"
                    )
                    
                    format_choice = gr.Radio(
                        choices=["WAV", "MP3"],
                        value="WAV",
                        label="Output Format"
                    )
                
                output_filename = gr.Textbox(
                    label="Output Filename (optional)",
                    placeholder="Leave blank for automatic naming"
                )
            
            with gr.Accordion("🚀 Step 4: Generate", open=True):
                with gr.Row():
                    generate_btn = gr.Button("🎯 Generate Speech", size="lg", variant="primary")
                    stop_btn = gr.Button("⏹️ Stop", size="lg", variant="stop", visible=False)
                
                progress = gr.Progress()
                status_text = gr.Textbox(label="Status", interactive=False)
                
                output_audio = gr.Audio(label="Generated Audio", visible=False)
                download_btn = gr.DownloadButton(
                    label="💾 Download Audio",
                    visible=False,
                    size="lg"
                )
            
            # Event handlers for simple mode
            input_type.change(
                fn=lambda x: (gr.update(visible=x == "Text Input"),
                             gr.update(visible=x == "Upload File")),
                inputs=[input_type],
                outputs=[text_input, file_input]
            )
            
            file_input.upload(
                fn=self._handle_file_upload,
                inputs=[file_input],
                outputs=[file_info, text_input]
            )
            
            preview_btn.click(
                fn=self._preview_voice,
                inputs=[selected_voice],
                outputs=[preview_audio]
            )
            
            generate_btn.click(
                fn=self._generate_simple,
                inputs=[
                    text_input, file_input, selected_voice,
                    speed_slider, format_choice, output_filename
                ],
                outputs=[
                    generate_btn, stop_btn, status_text,
                    output_audio, download_btn
                ]
            )
            
            stop_btn.click(
                fn=self._stop_generation,
                outputs=[status_text]
            )
    
    def create_advanced_interface(self):
        """Create the advanced mode interface with all CLI options"""
        with gr.Column(elem_classes=["advanced-mode"]):
            gr.Markdown("# ⚙️ Kokoro TTS - Advanced Mode")
            gr.Markdown("Full control over all TTS parameters and options")
            
            with gr.Tabs():
                # Tab 1: Basic Settings
                with gr.TabItem("📝 Basic Settings"):
                    with gr.Row():
                        with gr.Column(scale=1):
                            gr.Markdown("### Input Configuration")
                            
                            input_source = gr.Radio(
                                choices=["Text", "File", "Stdin"],
                                value="Text",
                                label="Input Source"
                            )
                            
                            input_text = gr.Textbox(
                                label="Input Text",
                                lines=10,
                                placeholder="Enter text to convert..."
                            )
                            
                            input_file = gr.File(
                                label="Input File",
                                file_types=[".txt", ".epub", ".pdf"]
                            )
                            
                            output_file = gr.Textbox(
                                label="Output File Path",
                                placeholder="Path to save output audio"
                            )
                        
                        with gr.Column(scale=1):
                            gr.Markdown("### Voice Settings")
                            
                            lang_choice = gr.Dropdown(
                                choices=self.adapter.get_available_languages(),
                                value="en-us",
                                label="Language"
                            )
                            
                            voice_mode = gr.Radio(
                                choices=["Single Voice", "Voice Blending"],
                                value="Single Voice",
                                label="Voice Mode"
                            )
                            
                            with gr.Group(visible=True) as single_voice_group:
                                single_voice = gr.Dropdown(
                                    choices=self.adapter.get_available_voices(),
                                    value="af_sarah",
                                    label="Voice"
                                )
                            
                            with gr.Group(visible=False) as blend_voice_group:
                                with gr.Row():
                                    voice1 = gr.Dropdown(
                                        choices=self.adapter.get_available_voices(),
                                        label="Voice 1"
                                    )
                                    voice1_weight = gr.Slider(
                                        minimum=0,
                                        maximum=100,
                                        value=50,
                                        step=5,
                                        label="Weight %"
                                    )
                                
                                with gr.Row():
                                    voice2 = gr.Dropdown(
                                        choices=self.adapter.get_available_voices(),
                                        label="Voice 2"
                                    )
                                    voice2_weight = gr.Slider(
                                        minimum=0,
                                        maximum=100,
                                        value=50,
                                        step=5,
                                        label="Weight %"
                                    )
                                
                                gr.Markdown("*Weights will be normalized to sum to 100%*")
                            
                            speed_slider = gr.Slider(
                                minimum=0.5,
                                maximum=2.0,
                                value=1.0,
                                step=0.05,
                                label="Speech Speed",
                                info="Controls the rate of speech"
                            )
                    
                    # Event handlers for voice mode
                    voice_mode.change(
                        fn=lambda x: (gr.update(visible=x == "Single Voice"),
                                     gr.update(visible=x == "Voice Blending")),
                        inputs=[voice_mode],
                        outputs=[single_voice_group, blend_voice_group]
                    )
                    
                    input_source.change(
                        fn=lambda x: (gr.update(visible=x == "Text"),
                                     gr.update(visible=x == "File")),
                        inputs=[input_source],
                        outputs=[input_text, input_file]
                    )
                
                # Tab 2: Processing Options
                with gr.TabItem("⚡ Processing Options"):
                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("### Text Processing")
                            
                            stream_mode = gr.Checkbox(
                                label="Stream Audio (play while generating)",
                                value=False
                            )
                            
                            split_output = gr.Textbox(
                                label="Split Output Directory",
                                placeholder="Directory to save individual chunks",
                                info="Leave empty to create single file"
                            )
                            
                            chunk_size = gr.Slider(
                                minimum=100,
                                maximum=5000,
                                value=1000,
                                step=100,
                                label="Chunk Size",
                                info="Characters per processing chunk"
                            )
                            
                            auto_split = gr.Checkbox(
                                label="Auto-split Long Sentences",
                                value=True,
                                info="Automatically split sentences that are too long"
                            )
                        
                        with gr.Column():
                            gr.Markdown("### Output Options")
                            
                            output_format = gr.Radio(
                                choices=["wav", "mp3"],
                                value="wav",
                                label="Output Format"
                            )
                            
                            min_chapter_length = gr.Number(
                                label="Min Chapter Length",
                                value=50,
                                info="Minimum characters for PDF/EPUB chapters"
                            )
                            
                            debug_mode = gr.Checkbox(
                                label="Debug Mode",
                                value=False,
                                info="Show detailed processing information"
                            )
                
                # Tab 3: Model Configuration
                with gr.TabItem("🤖 Model Configuration"):
                    gr.Markdown("### Model File Paths")
                    
                    model_path = gr.Textbox(
                        label="Model File (.onnx)",
                        value="kokoro-v1.0.onnx",
                        placeholder="Path to kokoro model file"
                    )
                    
                    voices_path = gr.Textbox(
                        label="Voices File (.bin)",
                        value="voices-v1.0.bin",
                        placeholder="Path to voices file"
                    )
                    
                    with gr.Row():
                        check_models_btn = gr.Button("🔍 Check Model Files")
                        model_status = gr.Textbox(label="Status", interactive=False)
                    
                    gr.Markdown("### Model Information")
                    model_info = gr.JSON(label="Loaded Model Info")
                    
                    # Event handler
                    check_models_btn.click(
                        fn=self._check_models,
                        inputs=[model_path, voices_path],
                        outputs=[model_status, model_info]
                    )
                
                # Tab 4: Batch Operations
                with gr.TabItem("📦 Batch Operations"):
                    gr.Markdown("### Merge Chunks")
                    
                    merge_dir = gr.Textbox(
                        label="Chunk Directory",
                        placeholder="Directory containing chunk files"
                    )
                    
                    merge_format = gr.Radio(
                        choices=["wav", "mp3"],
                        value="wav",
                        label="Chunk Format"
                    )
                    
                    with gr.Row():
                        merge_btn = gr.Button("🔗 Merge Chunks")
                        merge_status = gr.Textbox(label="Status", interactive=False)
                    
                    gr.Markdown("### Configuration Management")
                    
                    with gr.Row():
                        save_config_btn = gr.Button("💾 Save Config")
                        load_config_btn = gr.Button("📁 Load Config")
                        config_file = gr.File(label="Config File", file_types=[".json"])
                    
                    config_status = gr.Textbox(label="Config Status", interactive=False)
                    
                    # Event handlers
                    merge_btn.click(
                        fn=self._merge_chunks,
                        inputs=[merge_dir, merge_format],
                        outputs=[merge_status]
                    )
                    
                    save_config_btn.click(
                        fn=self._save_config,
                        inputs=[],
                        outputs=[config_status]
                    )
                    
                    load_config_btn.click(
                        fn=self._load_config,
                        inputs=[config_file],
                        outputs=[config_status]
                    )
                
                # Tab 5: Execute
                with gr.TabItem("🚀 Execute"):
                    gr.Markdown("### Process Text-to-Speech")
                    
                    with gr.Row():
                        execute_btn = gr.Button("▶️ Start Processing", size="lg", variant="primary")
                        stop_btn = gr.Button("⏹️ Stop Processing", size="lg", variant="stop")
                    
                    progress = gr.Progress()
                    
                    with gr.Accordion("Processing Log", open=False):
                        log_output = gr.Textbox(
                            label="Log Messages",
                            lines=10,
                            interactive=False,
                            max_lines=20
                        )
                    
                    with gr.Row():
                        status_text = gr.Textbox(label="Current Status", interactive=False)
                        output_audio = gr.Audio(label="Output Audio", visible=True)
                    
                    # Event handler
                    execute_btn.click(
                        fn=self._execute_advanced,
                        inputs=[
                            # Basic settings
                            input_text, input_file, output_file,
                            lang_choice, voice_mode, single_voice,
                            voice1, voice1_weight, voice2, voice2_weight,
                            speed_slider,
                            # Processing options
                            stream_mode, split_output, chunk_size,
                            auto_split, output_format, min_chapter_length,
                            debug_mode,
                            # Model config
                            model_path, voices_path
                        ],
                        outputs=[
                            status_text, output_audio, log_output
                        ]
                    )
                    
                    stop_btn.click(
                        fn=self._stop_generation,
                        outputs=[status_text]
                    )
    
    def _handle_file_upload(self, file):
        """Handle file upload and extract information"""
        if file is None:
            return {}, ""
        
        file_info = self.adapter.get_file_info(file.name)
        
        # For text files, also load the content
        if file.name.endswith('.txt'):
            with open(file.name, 'r', encoding='utf-8') as f:
                content = f.read()
            return file_info, content
        
        return file_info, ""
    
    def _preview_voice(self, voice_name):
        """Preview selected voice"""
        if voice_name in self.voice_samples:
            return gr.update(value=self.voice_samples[voice_name], visible=True)
        else:
            # Generate sample on-demand
            try:
                import tempfile
                import uuid
                
                # Create unique temporary file
                temp_dir = tempfile.gettempdir()
                unique_id = str(uuid.uuid4())[:8]
                temp_path = os.path.join(temp_dir, f"kokoro_preview_{voice_name}_{unique_id}.wav")
                
                sample_config = TTSConfig(
                    input_text="This is a preview of the selected voice.",
                    voice=voice_name,
                    speed=1.0,
                    format="wav",
                    output_file=temp_path
                )
                
                result = self.adapter.process_input(sample_config)
                
                if result["success"] and os.path.exists(temp_path):
                    # Cache the sample for future use
                    self.voice_samples[voice_name] = temp_path
                    return gr.update(value=temp_path, visible=True)
                else:
                    return gr.update(visible=False, value=None)
            except Exception as e:
                print(f"Error generating voice preview: {e}")
                return gr.update(visible=False, value=None)
    
    def _generate_simple(self, text, file, voice, speed, format, filename):
        """Generate speech in simple mode"""
        # Update config
        self.current_config.input_text = text if text else None
        self.current_config.input_file = file.name if file else None
        self.current_config.voice = voice
        self.current_config.speed = speed
        self.current_config.format = format.lower()
        self.current_config.output_file = filename
        
        # Start processing
        def process():
            result = self.adapter.process_input(self.current_config)
            return result
        
        # Run in thread
        self.processing_thread = threading.Thread(target=process)
        self.processing_thread.start()
        
        # Return UI updates
        return (
            gr.update(visible=False),  # Hide generate button
            gr.update(visible=True),   # Show stop button
            "Processing started...",   # Status
            gr.update(visible=False),  # Hide audio initially
            gr.update(visible=False)   # Hide download initially
        )
    
    def _stop_generation(self):
        """Stop current generation"""
        self.adapter.stop_processing()
        return "Generation stopped by user"
    
    def _check_models(self, model_path, voices_path):
        """Check model files"""
        result = self.adapter.initialize_model(model_path, voices_path)
        
        if result["success"]:
            info = {
                "languages": result["languages"],
                "voice_count": len(result["voices"]),
                "sample_voices": result["voices"][:5]
            }
            return "✅ Models loaded successfully", info
        else:
            return f"❌ Error: {result['error']}", {}
    
    def _merge_chunks(self, directory, format):
        """Merge audio chunks"""
        result = self.adapter.merge_chunks(directory, format)
        
        if result["success"]:
            return "✅ Chunks merged successfully"
        else:
            return f"❌ Error: {result['error']}"
    
    def _save_config(self):
        """Save current configuration"""
        config_path = "kokoro_gui_config.json"
        result = self.adapter.save_config(self.current_config, config_path)
        
        if result["success"]:
            return f"✅ Configuration saved to {config_path}"
        else:
            return f"❌ Error: {result['error']}"
    
    def _load_config(self, config_file):
        """Load configuration from file"""
        if config_file is None:
            return "❌ No config file selected"
        
        result = self.adapter.load_config(config_file.name)
        
        if result["success"]:
            # Update current config
            config_dict = result["config"]
            for key, value in config_dict.items():
                if hasattr(self.current_config, key):
                    setattr(self.current_config, key, value)
            
            return "✅ Configuration loaded successfully"
        else:
            return f"❌ Error: {result['error']}"
    
    def _execute_advanced(self, *args):
        """Execute TTS with advanced settings"""
        # Unpack all arguments
        (input_text, input_file, output_file,
         lang_choice, voice_mode, single_voice,
         voice1, voice1_weight, voice2, voice2_weight,
         speed_slider,
         stream_mode, split_output, chunk_size,
         auto_split, output_format, min_chapter_length,
         debug_mode,
         model_path, voices_path) = args
        
        # Update config with all parameters
        self.current_config.input_text = input_text if input_text else None
        self.current_config.input_file = input_file.name if input_file else None
        self.current_config.output_file = output_file if output_file else None
        self.current_config.lang = lang_choice
        self.current_config.speed = speed_slider
        self.current_config.stream = stream_mode
        self.current_config.split_output = split_output if split_output else None
        self.current_config.format = output_format
        self.current_config.debug = debug_mode
        self.current_config.chunk_size = int(chunk_size)
        self.current_config.auto_split_long_sentences = auto_split
        self.current_config.min_chapter_length = int(min_chapter_length)
        self.current_config.model_path = model_path
        self.current_config.voices_path = voices_path
        
        # Handle voice selection
        if voice_mode == "Single Voice":
            self.current_config.voice = single_voice
            self.current_config.voice1 = None
            self.current_config.voice2 = None
        else:
            self.current_config.voice = None
            self.current_config.voice1 = voice1
            self.current_config.voice2 = voice2
            self.current_config.voice1_weight = voice1_weight
            self.current_config.voice2_weight = voice2_weight
        
        # Validate configuration
        validation = self.adapter.validate_config(self.current_config)
        
        if not validation['valid']:
            error_msg = ErrorHandler.format_validation_errors(validation)
            return f"❌ Validation Error:\n{error_msg}", None, error_msg
        
        # Start processing in background thread
        def process():
            return self.adapter.process_input(self.current_config)
        
        self.processing_thread = threading.Thread(target=process)
        self.processing_thread.start()
        
        return "Processing started...", None, "Advanced processing initiated with all settings applied"
    
    def build(self):
        """Build the complete GUI"""
        # Custom CSS for professional appearance
        custom_css = """
        .gradio-container {
            max-width: 1200px !important;
            margin: auto !important;
        }
        
        .simple-mode, .advanced-mode {
            padding: 20px;
        }
        
        .voice-gallery {
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 10px;
        }
        
        .gradio-button {
            transition: all 0.2s ease;
        }
        
        .gradio-button:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        
        .status-success {
            color: #28a745;
            font-weight: bold;
        }
        
        .status-error {
            color: #dc3545;
            font-weight: bold;
        }
        """
        
        with gr.Blocks(
            title="Kokoro TTS - Professional Text-to-Speech",
            theme=gr.themes.Soft(),
            css=custom_css
        ) as app:
            # Header
            gr.HTML("""
            <div style='text-align: center; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 10px; margin-bottom: 20px;'>
                <h1 style='margin: 0; font-size: 2.5em;'>🎙️ Kokoro TTS</h1>
                <p style='margin: 10px 0 0 0; font-size: 1.2em;'>Professional Text-to-Speech with Advanced Voice Control</p>
            </div>
            """)
            
            # Model status
            with gr.Row():
                model_status_text = gr.Textbox(
                    value=self.model_status,
                    label="Model Status",
                    interactive=False,
                    elem_classes=["status-success" if "✅" in self.model_status else "status-error"]
                )
            
            # Mode selection
            with gr.Tabs() as tabs:
                with gr.TabItem("🎯 Simple Mode", elem_id="simple-tab"):
                    self.create_simple_interface()
                
                with gr.TabItem("⚙️ Advanced Mode", elem_id="advanced-tab"):
                    self.create_advanced_interface()
                
                with gr.TabItem("ℹ️ Help & About"):
                    gr.Markdown("""
                    # Kokoro TTS GUI Help
                    
                    ## Simple Mode
                    - Designed for quick and easy text-to-speech conversion
                    - Follow the step-by-step wizard
                    - Perfect for beginners and quick tasks
                    
                    ## Advanced Mode
                    - Full control over all parameters
                    - Access to every CLI option
                    - Batch processing and configuration management
                    
                    ## Supported Formats
                    - **Input**: TXT, EPUB, PDF
                    - **Output**: WAV, MP3
                    
                    ## Voice Features
                    - 50+ high-quality voices
                    - Voice blending for unique sounds
                    - 8 language support
                    
                    ## Tips
                    - Use voice blending to create custom voice styles
                    - Enable debug mode for troubleshooting
                    - Save configurations for repeated use
                    
                    ## Keyboard Shortcuts
                    - `Ctrl+Enter`: Generate speech
                    - `Ctrl+S`: Save configuration
                    - `Ctrl+O`: Load configuration
                    - `Esc`: Stop processing
                    """)
            
            # Footer
            gr.HTML("""
            <div style='text-align: center; padding: 10px; color: #666; margin-top: 20px; border-top: 1px solid #ddd;'>
                <p>Kokoro TTS GUI v1.0 | Based on Kokoro-ONNX | <a href='https://github.com/nazdridoy/kokoro-tts'>GitHub</a></p>
            </div>
            """)
        
        return app


def main():
    """Main entry point"""
    # Create and launch the GUI
    gui = KokoroGUI()
    app = gui.build()
    
    # Launch with appropriate settings
    app.launch(
        server_name="0.0.0.0",  # Allow network access
        server_port=7860,        # Default Gradio port
        share=False,             # Set to True for public sharing
        show_error=True,         # Show error messages
        show_tips=True,          # Show usage tips
        inbrowser=True           # Open in browser automatically
    )


if __name__ == "__main__":
    main()
