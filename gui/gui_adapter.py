#!/usr/bin/env python3
"""
GUI Adapter for Kokoro TTS
Provides 1:1 mapping between CLI and GUI interfaces
"""

import os
import sys
import json
import threading
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from pathlib import Path

# Add parent directory to path to import kokoro_tts
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kokoro_tts import (
    convert_text_to_audio,
    extract_chapters_from_epub,
    PdfParser,
    validate_language,
    validate_voice,
    list_available_voices,
    check_required_files,
    merge_chunks_to_chapters
)
from kokoro_onnx import Kokoro


@dataclass
class TTSConfig:
    """Configuration class mirroring all CLI options"""
    # Input/Output
    input_file: Optional[str] = None
    output_file: Optional[str] = None
    input_text: Optional[str] = None
    
    # Voice Settings
    voice: Optional[str] = None
    lang: str = "en-us"
    speed: float = 1.0
    
    # Processing Options
    stream: bool = False
    split_output: Optional[str] = None
    format: str = "wav"
    debug: bool = False
    
    # Model Paths
    model_path: str = "kokoro-v1.0.onnx"
    voices_path: str = "voices-v1.0.bin"
    
    # Advanced Options
    chunk_size: int = 1000
    min_chapter_length: int = 50
    auto_split_long_sentences: bool = True
    
    # Voice Blending
    voice1: Optional[str] = None
    voice2: Optional[str] = None
    voice1_weight: float = 50.0
    voice2_weight: float = 50.0


class GUIAdapter:
    """Adapter class providing GUI-friendly interface to Kokoro TTS"""
    
    def __init__(self):
        self.kokoro = None
        self.model_loaded = False
        self.processing = False
        self.stop_flag = threading.Event()
        self.progress_callback = None
        
    def initialize_model(self, model_path: str, voices_path: str) -> Dict[str, Any]:
        """Initialize the Kokoro model"""
        try:
            check_required_files(model_path, voices_path)
            self.kokoro = Kokoro(model_path, voices_path)
            self.model_loaded = True
            return {
                "success": True,
                "message": "Model loaded successfully",
                "languages": sorted(self.kokoro.get_languages()),
                "voices": sorted(self.kokoro.get_voices())
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_available_languages(self) -> List[str]:
        """Get list of available languages"""
        if not self.model_loaded:
            return []
        return sorted(self.kokoro.get_languages())
    
    def get_available_voices(self) -> List[str]:
        """Get list of available voices"""
        if not self.model_loaded:
            return []
        return sorted(self.kokoro.get_voices())
    
    def validate_config(self, config: TTSConfig) -> Dict[str, Any]:
        """Validate configuration before processing"""
        errors = []
        warnings = []
        
        # Check model files
        try:
            check_required_files(config.model_path, config.voices_path)
        except Exception as e:
            errors.append(str(e))
        
        # Validate language
        if self.model_loaded:
            try:
                validate_language(config.lang, self.kokoro)
            except ValueError as e:
                errors.append(str(e))
        
        # Validate voice/voice blend
        if self.model_loaded:
            try:
                if config.voice1 and config.voice2:
                    # Create voice blend string
                    voice_str = f"{config.voice1}:{config.voice1_weight},{config.voice2}:{config.voice2_weight}"
                    validate_voice(voice_str, self.kokoro)
                elif config.voice:
                    validate_voice(config.voice, self.kokoro)
            except ValueError as e:
                errors.append(str(e))
        
        # Validate input
        if not config.input_file and not config.input_text:
            errors.append("Either input file or text must be provided")
        
        if config.input_file and not os.path.exists(config.input_file):
            errors.append(f"Input file not found: {config.input_file}")
        
        # Validate speed
        if not 0.5 <= config.speed <= 2.0:
            errors.append("Speed must be between 0.5 and 2.0")
        
        # Validate format
        if config.format not in ["wav", "mp3"]:
            errors.append("Format must be 'wav' or 'mp3'")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def process_input(self, config: TTSConfig) -> Dict[str, Any]:
        """Process input with given configuration"""
        if self.processing:
            return {"success": False, "error": "Already processing"}
        
        validation = self.validate_config(config)
        if not validation["valid"]:
            return {"success": False, "error": "\n".join(validation["errors"])}
        
        self.processing = True
        self.stop_flag.clear()
        
        try:
            # Prepare voice string
            if config.voice1 and config.voice2:
                voice_str = f"{config.voice1}:{config.voice1_weight},{config.voice2}:{config.voice2_weight}"
            else:
                voice_str = config.voice
            
            # Handle text input
            if config.input_text:
                # Save text to temporary file
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
                    f.write(config.input_text)
                    temp_file = f.name
                
                # Process with temporary file
                result = self._process_file(temp_file, config, voice_str)
                
                # Clean up
                os.unlink(temp_file)
                return result
            else:
                return self._process_file(config.input_file, config, voice_str)
                
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            self.processing = False
    
    def _process_file(self, input_file: str, config: TTSConfig, voice_str: str) -> Dict[str, Any]:
        """Process a single file"""
        try:
            # Override stdin indicators for GUI
            stdin_indicators = []
            
            # Call the main conversion function
            convert_text_to_audio(
                input_file=input_file,
                output_file=config.output_file,
                voice=voice_str,
                speed=config.speed,
                lang=config.lang,
                stream=config.stream,
                split_output=config.split_output,
                format=config.format,
                debug=config.debug,
                stdin_indicators=stdin_indicators,
                model_path=config.model_path,
                voices_path=config.voices_path
            )
            
            return {"success": True, "message": "Processing completed successfully"}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def stop_processing(self):
        """Stop current processing"""
        self.stop_flag.set()
        # Set global flags for CLI compatibility
        import kokoro_tts
        kokoro_tts.stop_spinner = True
        kokoro_tts.stop_audio = True
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get information about input file"""
        if not os.path.exists(file_path):
            return {"error": "File not found"}
        
        info = {
            "file_path": file_path,
            "file_size": os.path.getsize(file_path),
            "file_type": Path(file_path).suffix.lower()
        }
        
        try:
            if file_path.endswith('.epub'):
                chapters = extract_chapters_from_epub(file_path, debug=False)
                info.update({
                    "type": "epub",
                    "chapters": len(chapters),
                    "chapter_list": [{"title": c["title"], "words": len(c["content"].split())} for c in chapters[:10]]
                })
            elif file_path.endswith('.pdf'):
                parser = PdfParser(file_path, debug=False)
                chapters = parser.get_chapters()
                info.update({
                    "type": "pdf",
                    "chapters": len(chapters),
                    "chapter_list": [{"title": c["title"], "words": len(c["content"].split())} for c in chapters[:10]]
                })
            elif file_path.endswith('.txt'):
                with open(file_path, 'r', encoding='utf-8') as f:
                    text = f.read()
                words = len(text.split())
                info.update({
                    "type": "text",
                    "words": words,
                    "estimated_duration": words / 150
                })
        except Exception as e:
            info["error"] = str(e)
        
        return info
    
    def merge_chunks(self, split_output_dir: str, format: str = "wav") -> Dict[str, Any]:
        """Merge audio chunks into chapter files"""
        try:
            merge_chunks_to_chapters(split_output_dir, format)
            return {"success": True, "message": "Chunks merged successfully"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def save_config(self, config: TTSConfig, file_path: str) -> Dict[str, Any]:
        """Save configuration to file"""
        try:
            config_dict = {
                "lang": config.lang,
                "speed": config.speed,
                "voice": config.voice,
                "voice1": config.voice1,
                "voice2": config.voice2,
                "voice1_weight": config.voice1_weight,
                "voice2_weight": config.voice2_weight,
                "format": config.format,
                "debug": config.debug,
                "chunk_size": config.chunk_size,
                "min_chapter_length": config.min_chapter_length,
                "auto_split_long_sentences": config.auto_split_long_sentences,
                "model_path": config.model_path,
                "voices_path": config.voices_path
            }
            
            with open(file_path, 'w') as f:
                json.dump(config_dict, f, indent=2)
            
            return {"success": True, "message": "Configuration saved"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def load_config(self, file_path: str) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            with open(file_path, 'r') as f:
                config_dict = json.load(f)
            
            return {"success": True, "config": config_dict}
        except Exception as e:
            return {"success": False, "error": str(e)}
