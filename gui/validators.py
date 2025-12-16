#!/usr/bin/env python3
"""
Input validation and error handling for Kokoro TTS GUI
Provides comprehensive validation and user-friendly error messages
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any, Union
import unicodedata


class ValidationError(Exception):
    """Custom exception for validation errors"""
    def __init__(self, message: str, field: str = None, code: str = None):
        super().__init__(message)
        self.field = field
        self.code = code


class InputValidator:
    """Comprehensive input validator for TTS parameters"""
    
    # Valid file extensions
    VALID_INPUT_EXTENSIONS = {'.txt', '.epub', '.pdf'}
    VALID_OUTPUT_EXTENSIONS = {'.wav', '.mp3'}
    
    # Language codes from Kokoro
    SUPPORTED_LANGUAGES = {
        'en-us', 'en-gb', 'fr-fr', 'it', 'ja', 'cmn', 
        # Add more as supported
    }
    
    # Speed limits
    MIN_SPEED = 0.5
    MAX_SPEED = 2.0
    
    # File size limits (in bytes)
    MAX_TEXT_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MAX_EPUB_FILE_SIZE = 100 * 1024 * 1024  # 100MB
    MAX_PDF_FILE_SIZE = 200 * 1024 * 1024   # 200MB
    
    # Text limits
    MAX_TEXT_LENGTH = 1_000_000  # 1 million characters
    MIN_TEXT_LENGTH = 1
    
    @staticmethod
    def validate_file_path(file_path: str, 
                          allowed_extensions: set = None,
                          check_exists: bool = True,
                          max_size: int = None) -> Dict[str, Any]:
        """
        Validate file path and properties
        
        Args:
            file_path: Path to validate
            allowed_extensions: Set of allowed extensions
            check_exists: Whether to check if file exists
            max_size: Maximum file size in bytes
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        if not file_path or not isinstance(file_path, str):
            result['valid'] = False
            result['errors'].append({
                'field': 'file_path',
                'message': 'File path is required and must be a string',
                'code': 'REQUIRED'
            })
            return result
        
        # Normalize path
        try:
            normalized_path = Path(file_path).resolve()
            result['info']['normalized_path'] = str(normalized_path)
        except Exception as e:
            result['valid'] = False
            result['errors'].append({
                'field': 'file_path',
                'message': f'Invalid file path: {str(e)}',
                'code': 'INVALID_PATH'
            })
            return result
        
        # Check if exists
        if check_exists and not normalized_path.exists():
            result['valid'] = False
            result['errors'].append({
                'field': 'file_path',
                'message': 'File does not exist',
                'code': 'NOT_FOUND'
            })
            return result
        
        # Check extension
        if allowed_extensions:
            ext = normalized_path.suffix.lower()
            if ext not in allowed_extensions:
                result['valid'] = False
                result['errors'].append({
                    'field': 'file_path',
                    'message': f'File extension {ext} not allowed. Allowed: {", ".join(allowed_extensions)}',
                    'code': 'INVALID_EXTENSION'
                })
        
        # Check file size
        if check_exists and max_size and normalized_path.exists():
            size = normalized_path.stat().st_size
            result['info']['file_size'] = size
            result['info']['file_size_mb'] = round(size / (1024 * 1024), 2)
            
            if size > max_size:
                result['valid'] = False
                result['errors'].append({
                    'field': 'file_path',
                    'message': f'File too large. Maximum size: {max_size / (1024*1024):.1f}MB',
                    'code': 'FILE_TOO_LARGE'
                })
            elif size > max_size * 0.8:
                result['warnings'].append({
                    'field': 'file_path',
                    'message': f'Large file detected. Processing may take longer.',
                    'code': 'LARGE_FILE'
                })
        
        # Check permissions
        if check_exists and normalized_path.exists():
            if not os.access(normalized_path, os.R_OK):
                result['valid'] = False
                result['errors'].append({
                    'field': 'file_path',
                    'message': 'Cannot read file (permission denied)',
                    'code': 'PERMISSION_DENIED'
                })
        
        return result
    
    @staticmethod
    def validate_text_input(text: str, 
                          min_length: int = MIN_TEXT_LENGTH,
                          max_length: int = MAX_TEXT_LENGTH) -> Dict[str, Any]:
        """
        Validate text input
        
        Args:
            text: Text to validate
            min_length: Minimum character count
            max_length: Maximum character count
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        if not isinstance(text, str):
            result['valid'] = False
            result['errors'].append({
                'field': 'text_input',
                'message': 'Text must be a string',
                'code': 'INVALID_TYPE'
            })
            return result
        
        # Clean and normalize text
        cleaned_text = text.strip()
        result['info']['original_length'] = len(text)
        result['info']['cleaned_length'] = len(cleaned_text)
        
        # Check length
        if len(cleaned_text) < min_length:
            result['valid'] = False
            result['errors'].append({
                'field': 'text_input',
                'message': f'Text too short. Minimum {min_length} characters required',
                'code': 'TEXT_TOO_SHORT'
            })
        
        if len(cleaned_text) > max_length:
            result['valid'] = False
            result['errors'].append({
                'field': 'text_input',
                'message': f'Text too long. Maximum {max_length} characters allowed',
                'code': 'TEXT_TOO_LONG'
            })
        
        # Check for valid characters
        try:
            # Ensure text can be encoded
            cleaned_text.encode('utf-8')
        except UnicodeEncodeError as e:
            result['valid'] = False
            result['errors'].append({
                'field': 'text_input',
                'message': f'Text contains invalid characters: {str(e)}',
                'code': 'INVALID_CHARACTERS'
            })
        
        # Check for potentially problematic content
        if re.search(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', cleaned_text):
            result['warnings'].append({
                'field': 'text_input',
                'message': 'Text contains control characters that may affect speech quality',
                'code': 'CONTROL_CHARACTERS'
            })
        
        # Estimate processing time
        word_count = len(cleaned_text.split())
        result['info']['word_count'] = word_count
        result['info']['estimated_duration'] = word_count / 150  # Average reading speed
        
        if word_count > 10000:
            result['warnings'].append({
                'field': 'text_input',
                'message': f'Large text detected ({word_count} words). Consider splitting into smaller chunks.',
                'code': 'LONG_TEXT'
            })
        
        return result
    
    @staticmethod
    def validate_voice_parameters(voice: str = None,
                                 voice1: str = None,
                                 voice2: str = None,
                                 weight1: float = 50.0,
                                 weight2: float = 50.0,
                                 available_voices: List[str] = None) -> Dict[str, Any]:
        """
        Validate voice selection and blending parameters
        
        Args:
            voice: Single voice name
            voice1: First voice for blending
            voice2: Second voice for blending
            weight1: Weight for first voice (0-100)
            weight2: Weight for second voice (0-100)
            available_voices: List of available voices
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        # Check if blending or single voice
        is_blending = voice1 and voice2
        
        if is_blending:
            # Validate voice1
            if not voice1 or not isinstance(voice1, str):
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice1',
                    'message': 'First voice is required for voice blending',
                    'code': 'REQUIRED'
                })
            elif available_voices and voice1 not in available_voices:
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice1',
                    'message': f'Voice "{voice1}" not available',
                    'code': 'VOICE_NOT_AVAILABLE'
                })
            
            # Validate voice2
            if not voice2 or not isinstance(voice2, str):
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice2',
                    'message': 'Second voice is required for voice blending',
                    'code': 'REQUIRED'
                })
            elif available_voices and voice2 not in available_voices:
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice2',
                    'message': f'Voice "{voice2}" not available',
                    'code': 'VOICE_NOT_AVAILABLE'
                })
            
            # Check if voices are the same
            if voice1 == voice2:
                result['warnings'].append({
                    'field': 'voice_blending',
                    'message': 'Both voices are the same. Blending will have no effect.',
                    'code': 'SAME_VOICES'
                })
            
            # Validate weights
            if not isinstance(weight1, (int, float)) or not 0 <= weight1 <= 100:
                result['valid'] = False
                result['errors'].append({
                    'field': 'weight1',
                    'message': 'Voice 1 weight must be between 0 and 100',
                    'code': 'INVALID_WEIGHT'
                })
            
            if not isinstance(weight2, (int, float)) or not 0 <= weight2 <= 100:
                result['valid'] = False
                result['errors'].append({
                    'field': 'weight2',
                    'message': 'Voice 2 weight must be between 0 and 100',
                    'code': 'INVALID_WEIGHT'
                })
            
            # Calculate normalized weights
            if result['valid']:
                total = weight1 + weight2
                if total == 0:
                    result['valid'] = False
                    result['errors'].append({
                        'field': 'weights',
                        'message': 'At least one weight must be greater than 0',
                        'code': 'ZERO_WEIGHTS'
                    })
                else:
                    norm_weight1 = (weight1 / total) * 100
                    norm_weight2 = (weight2 / total) * 100
                    result['info']['normalized_weights'] = {
                        'voice1': round(norm_weight1, 2),
                        'voice2': round(norm_weight2, 2)
                    }
                    
                    # Warn about extreme ratios
                    ratio = min(weight1, weight2) / max(weight1, weight2) if max(weight1, weight2) > 0 else 0
                    if ratio < 0.1:
                        result['warnings'].append({
                            'field': 'weights',
                            'message': 'Extreme weight ratio detected. One voice may barely be audible.',
                            'code': 'EXTREME_RATIO'
                        })
        
        else:
            # Single voice validation
            if not voice or not isinstance(voice, str):
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice',
                    'message': 'Voice selection is required',
                    'code': 'REQUIRED'
                })
            elif available_voices and voice not in available_voices:
                result['valid'] = False
                result['errors'].append({
                    'field': 'voice',
                    'message': f'Voice "{voice}" not available',
                    'code': 'VOICE_NOT_AVAILABLE'
                })
        
        return result
    
    @staticmethod
    def validate_speed(speed: Union[int, float]) -> Dict[str, Any]:
        """
        Validate speech speed parameter
        
        Args:
            speed: Speed value to validate
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        if not isinstance(speed, (int, float)):
            result['valid'] = False
            result['errors'].append({
                'field': 'speed',
                'message': 'Speed must be a number',
                'code': 'INVALID_TYPE'
            })
            return result
        
        if speed < InputValidator.MIN_SPEED or speed > InputValidator.MAX_SPEED:
            result['valid'] = False
            result['errors'].append({
                'field': 'speed',
                'message': f'Speed must be between {InputValidator.MIN_SPEED} and {InputValidator.MAX_SPEED}',
                'code': 'OUT_OF_RANGE'
            })
        
        result['info']['speed_category'] = (
            'Very Slow' if speed < 0.7 else
            'Slow' if speed < 0.9 else
            'Normal' if speed < 1.1 else
            'Fast' if speed < 1.5 else
            'Very Fast'
        )
        
        # Warnings for extreme speeds
        if speed < 0.6:
            result['warnings'].append({
                'field': 'speed',
                'message': 'Very slow speed may result in unnatural speech',
                'code': 'VERY_SLOW'
            })
        elif speed > 1.7:
            result['warnings'].append({
                'field': 'speed',
                'message': 'Very fast speed may reduce clarity',
                'code': 'VERY_FAST'
            })
        
        return result
    
    @staticmethod
    def validate_output_path(output_path: str, 
                           format_type: str = 'wav') -> Dict[str, Any]:
        """
        Validate output file path
        
        Args:
            output_path: Output file path
            format_type: Audio format (wav or mp3)
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        if not output_path:
            # Empty output path is valid (will use default)
            result['info']['using_default'] = True
            return result
        
        if not isinstance(output_path, str):
            result['valid'] = False
            result['errors'].append({
                'field': 'output_path',
                'message': 'Output path must be a string',
                'code': 'INVALID_TYPE'
            })
            return result
        
        # Check path format
        try:
            path = Path(output_path)
            result['info']['directory'] = str(path.parent)
            result['info']['filename'] = path.name
            result['info']['extension'] = path.suffix.lower()
        except Exception as e:
            result['valid'] = False
            result['errors'].append({
                'field': 'output_path',
                'message': f'Invalid output path: {str(e)}',
                'code': 'INVALID_PATH'
            })
            return result
        
        # Check extension matches format
        expected_ext = f'.{format_type.lower()}'
        if path.suffix.lower() != expected_ext:
            result['valid'] = False
            result['errors'].append({
                'field': 'output_path',
                'message': f'File extension must be {expected_ext} for {format_type.upper()} format',
                'code': 'MISMATCHED_EXTENSION'
            })
        
        # Check directory exists and is writable
        try:
            parent_dir = path.parent
            if not parent_dir.exists():
                result['warnings'].append({
                    'field': 'output_path',
                    'message': f'Output directory does not exist and will be created',
                    'code': 'DIR_NOT_EXISTS'
                })
            else:
                # Check write permissions
                if not os.access(parent_dir, os.W_OK):
                    result['valid'] = False
                    result['errors'].append({
                        'field': 'output_path',
                        'message': 'Cannot write to output directory (permission denied)',
                        'code': 'PERMISSION_DENIED'
                    })
                
                # Check if file exists
                if path.exists():
                    result['warnings'].append({
                        'field': 'output_path',
                        'message': 'Output file already exists and will be overwritten',
                        'code': 'FILE_EXISTS'
                    })
        except Exception as e:
            result['warnings'].append({
                'field': 'output_path',
                'message': f'Cannot verify output directory: {str(e)}',
                'code': 'DIR_CHECK_FAILED'
            })
        
        # Check for invalid characters in filename
        invalid_chars = '<>:"/\\|?*'
        if any(char in path.name for char in invalid_chars):
            result['valid'] = False
            result['errors'].append({
                'field': 'output_path',
                'message': f'Filename contains invalid characters: {invalid_chars}',
                'code': 'INVALID_FILENAME'
            })
        
        return result
    
    @staticmethod
    def validate_language(lang: str, available_languages: List[str] = None) -> Dict[str, Any]:
        """
        Validate language code
        
        Args:
            lang: Language code to validate
            available_languages: List of supported language codes
            
        Returns:
            Dict with validation result
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'info': {}
        }
        
        if not lang or not isinstance(lang, str):
            result['valid'] = False
            result['errors'].append({
                'field': 'language',
                'message': 'Language is required and must be a string',
                'code': 'REQUIRED'
            })
            return result
        
        # Check format (basic validation for language codes)
        if not re.match(r'^[a-z]{2}(-[A-Z]{2})?$', lang):
            result['valid'] = False
            result['errors'].append({
                'field': 'language',
                'message': 'Invalid language code format. Expected format: en, en-US, etc.',
                'code': 'INVALID_FORMAT'
            })
        
        # Check if supported
        if available_languages and lang.lower() not in [l.lower() for l in available_languages]:
            result['valid'] = False
            result['errors'].append({
                'field': 'language',
                'message': f'Language "{lang}" not supported. Available: {", ".join(available_languages)}',
                'code': 'NOT_SUPPORTED'
            })
        
        # Get language info
        lang_map = {
            'en-us': 'English (US)',
            'en-gb': 'English (UK)',
            'fr-fr': 'French',
            'it': 'Italian',
            'ja': 'Japanese',
            'cmn': 'Chinese (Mandarin)',
        }
        
        result['info']['language_name'] = lang_map.get(lang.lower(), lang)
        
        return result


class ErrorHandler:
    """Centralized error handling for the GUI"""
    
    @staticmethod
    def format_validation_errors(validation_result: Dict[str, Any]) -> str:
        """
        Format validation errors into user-friendly message
        
        Args:
            validation_result: Result from validator
            
        Returns:
            Formatted error message
        """
        if validation_result['valid']:
            return ""
        
        messages = []
        
        for error in validation_result['errors']:
            field = error.get('field', 'Unknown')
            message = error.get('message', 'Unknown error')
            
            # Format field name for display
            field_display = field.replace('_', ' ').title()
            
            messages.append(f"• {field_display}: {message}")
        
        if validation_result['warnings']:
            messages.append("\nWarnings:")
            for warning in validation_result['warnings']:
                field = warning.get('field', 'Unknown')
                message = warning.get('message', 'Unknown warning')
                field_display = field.replace('_', ' ').title()
                messages.append(f"• {field_display}: {message}")
        
        return "\n".join(messages)
    
    @staticmethod
    def handle_processing_error(error: Exception, context: str = None) -> Dict[str, Any]:
        """
        Handle processing errors with context
        
        Args:
            error: The exception that occurred
            context: Context where error occurred
            
        Returns:
            Dict with error information
        """
        error_info = {
            'type': type(error).__name__,
            'message': str(error),
            'context': context,
            'user_message': '',
            'suggestions': []
        }
        
        # Analyze common errors and provide helpful messages
        error_str = str(error).lower()
        
        if 'index 510 is out of bounds' in error_str:
            error_info['user_message'] = 'Text segment too long for processing'
            error_info['suggestions'] = [
                'Try reducing chunk size in advanced settings',
                'Split your text into smaller paragraphs',
                'Enable auto-split long sentences option'
            ]
        
        elif 'file not found' in error_str:
            error_info['user_message'] = 'Required model file not found'
            error_info['suggestions'] = [
                'Download the required model files',
                'Check model file paths in settings',
                'Ensure files are in the correct directory'
            ]
        
        elif 'permission' in error_str:
            error_info['user_message'] = 'File permission error'
            error_info['suggestions'] = [
                'Check file permissions',
                'Try running as administrator',
                'Choose a different output directory'
            ]
        
        elif 'memory' in error_str or 'out of memory' in error_str:
            error_info['user_message'] = 'Insufficient memory'
            error_info['suggestions'] = [
                'Try processing smaller text chunks',
                'Close other applications',
                'Use streaming mode for large texts'
            ]
        
        elif 'voice' in error_str:
            error_info['user_message'] = 'Voice selection error'
            error_info['suggestions'] = [
                'Check if voice is available',
                'Try a different voice',
                'Reload the model'
            ]
        
        else:
            # Generic error
            error_info['user_message'] = f'An error occurred: {error_str}'
            error_info['suggestions'] = [
                'Check the debug log for details',
                'Try with different settings',
                'Report this issue if it persists'
            ]
        
        return error_info
    
    @staticmethod
    def create_error_report(error_info: Dict[str, Any]) -> str:
        """
        Create a detailed error report for debugging
        
        Args:
            error_info: Error information from handle_processing_error
            
        Returns:
            Formatted error report
        """
        report = [
            f"Error Type: {error_info['type']}",
            f"Message: {error_info['message']}",
            f"Context: {error_info.get('context', 'Unknown')}",
            "",
            "User Message:",
            error_info['user_message'],
            "",
            "Suggestions:",
        ]
        
        for suggestion in error_info['suggestions']:
            report.append(f"• {suggestion}")
        
        return "\n".join(report)
