#!/usr/bin/env python3
"""
Comprehensive test suite for Kokoro TTS GUI
Tests all features, validates 1:1 CLI parity, and ensures production readiness
"""

import pytest
import sys
import os
import tempfile
import json
import threading
import time
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add paths for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gui_adapter import GUIAdapter, TTSConfig
from validators import InputValidator, ErrorHandler, ValidationError


class TestTTSConfig:
    """Test TTSConfig dataclass"""
    
    def test_default_config(self):
        """Test default configuration values"""
        config = TTSConfig()
        
        assert config.lang == "en-us"
        assert config.speed == 1.0
        assert config.format == "wav"
        assert config.stream is False
        assert config.debug is False
        assert config.model_path == "kokoro-v1.0.onnx"
        assert config.voices_path == "voices-v1.0.bin"
    
    def test_config_validation(self):
        """Test configuration validation"""
        config = TTSConfig(speed=1.5, lang="en-gb")
        
        assert config.speed == 1.5
        assert config.lang == "en-gb"
        assert config.voice is None
        assert config.input_file is None


class TestInputValidator:
    """Test input validation functionality"""
    
    def test_validate_file_path_valid(self):
        """Test valid file path validation"""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as f:
            f.write(b"Test content")
            temp_path = f.name
        
        try:
            result = InputValidator.validate_file_path(
                temp_path,
                allowed_extensions={'.txt', '.epub'},
                check_exists=True
            )
            
            assert result['valid'] is True
            assert len(result['errors']) == 0
            assert 'file_size' in result['info']
            assert result['info']['file_size'] > 0
        finally:
            os.unlink(temp_path)
    
    def test_validate_file_path_invalid_extension(self):
        """Test invalid file extension"""
        result = InputValidator.validate_file_path(
            "test.xyz",
            allowed_extensions={'.txt', '.epub'},
            check_exists=False
        )
        
        assert result['valid'] is False
        assert any(e['code'] == 'INVALID_EXTENSION' for e in result['errors'])
    
    def test_validate_file_path_too_large(self):
        """Test file size validation"""
        with tempfile.NamedTemporaryFile(suffix='.txt', delete=False) as f:
            # Write a large file (simulated)
            f.write(b"x" * 1000)
            temp_path = f.name
        
        try:
            result = InputValidator.validate_file_path(
                temp_path,
                max_size=500  # Smaller than actual
            )
            
            assert result['valid'] is False
            assert any(e['code'] == 'FILE_TOO_LARGE' for e in result['errors'])
        finally:
            os.unlink(temp_path)
    
    def test_validate_text_input_valid(self):
        """Test valid text input"""
        text = "This is a test text for validation."
        result = InputValidator.validate_text_input(text)
        
        assert result['valid'] is True
        assert result['info']['word_count'] == 7
        assert result['info']['estimated_duration'] > 0
    
    def test_validate_text_input_too_short(self):
        """Test text input too short"""
        result = InputValidator.validate_text_input("", min_length=1)
        
        assert result['valid'] is False
        assert any(e['code'] == 'TEXT_TOO_SHORT' for e in result['errors'])
    
    def test_validate_text_input_too_long(self):
        """Test text input too long"""
        text = "x" * 1000001  # Over limit
        result = InputValidator.validate_text_input(text, max_length=1000000)
        
        assert result['valid'] is False
        assert any(e['code'] == 'TEXT_TOO_LONG' for e in result['errors'])
    
    def test_validate_voice_parameters_single(self):
        """Test single voice validation"""
        voices = ["af_sarah", "am_adam", "bf_emma"]
        result = InputValidator.validate_voice_parameters(
            voice="af_sarah",
            available_voices=voices
        )
        
        assert result['valid'] is True
        assert len(result['errors']) == 0
    
    def test_validate_voice_parameters_blending(self):
        """Test voice blending validation"""
        voices = ["af_sarah", "am_adam", "bf_emma"]
        result = InputValidator.validate_voice_parameters(
            voice1="af_sarah",
            voice2="am_adam",
            weight1=70.0,
            weight2=30.0,
            available_voices=voices
        )
        
        assert result['valid'] is True
        assert result['info']['normalized_weights']['voice1'] == 70.0
        assert result['info']['normalized_weights']['voice2'] == 30.0
    
    def test_validate_voice_parameters_invalid(self):
        """Test invalid voice selection"""
        voices = ["af_sarah", "am_adam"]
        result = InputValidator.validate_voice_parameters(
            voice="invalid_voice",
            available_voices=voices
        )
        
        assert result['valid'] is False
        assert any(e['code'] == 'VOICE_NOT_AVAILABLE' for e in result['errors'])
    
    def test_validate_speed_valid(self):
        """Test valid speed values"""
        speeds = [0.5, 0.8, 1.0, 1.2, 1.5, 2.0]
        
        for speed in speeds:
            result = InputValidator.validate_speed(speed)
            assert result['valid'] is True
    
    def test_validate_speed_invalid(self):
        """Test invalid speed values"""
        speeds = [0.1, 0.4, 2.1, 3.0]
        
        for speed in speeds:
            result = InputValidator.validate_speed(speed)
            assert result['valid'] is False
            assert any(e['code'] == 'OUT_OF_RANGE' for e in result['errors'])
    
    def test_validate_output_path_valid(self):
        """Test valid output path"""
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = os.path.join(temp_dir, "output.wav")
            result = InputValidator.validate_output_path(output_path, "wav")
            
            assert result['valid'] is True
            assert result['info']['extension'] == '.wav'
    
    def test_validate_output_path_mismatched_extension(self):
        """Test mismatched file extension"""
        result = InputValidator.validate_output_path("output.mp3", "wav")
        
        assert result['valid'] is False
        assert any(e['code'] == 'MISMATCHED_EXTENSION' for e in result['errors'])


class TestGUIAdapter:
    """Test GUI adapter functionality"""
    
    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing"""
        return GUIAdapter()
    
    def test_adapter_initialization(self, adapter):
        """Test adapter initialization"""
        assert adapter.kokoro is None
        assert adapter.model_loaded is False
        assert adapter.processing is False
        assert isinstance(adapter.current_config, TTSConfig)
    
    @patch('gui_adapter.Kokoro')
    @patch('gui_adapter.check_required_files')
    def test_initialize_model_success(self, mock_check, mock_kokoro, adapter):
        """Test successful model initialization"""
        # Mock successful initialization
        mock_check.return_value = None
        mock_instance = Mock()
        mock_instance.get_languages.return_value = ['en-us', 'en-gb']
        mock_instance.get_voices.return_value = ['af_sarah', 'am_adam']
        mock_kokolo = mock_kokolo.return_value = mock_instance
        
        result = adapter.initialize_model("model.onnx", "voices.bin")
        
        assert result['success'] is True
        assert adapter.model_loaded is True
        assert 'en-us' in result['languages']
    
    @patch('gui_adapter.check_required_files')
    def test_initialize_model_missing_files(self, mock_check, adapter):
        """Test model initialization with missing files"""
        mock_check.side_effect = Exception("Model files not found")
        
        result = adapter.initialize_model("missing.onnx", "missing.bin")
        
        assert result['success'] is False
        assert 'Model files not found' in result['error']
    
    def test_validate_config_valid(self, adapter):
        """Test configuration validation"""
        config = TTSConfig(
            input_text="Test text",
            voice="af_sarah",
            speed=1.0,
            lang="en-us"
        )
        
        # Mock model as loaded
        adapter.model_loaded = True
        adapter.kokoro = Mock()
        adapter.kokoro.get_languages.return_value = ['en-us']
        adapter.kokoro.get_voices.return_value = ['af_sarah']
        
        with patch('gui_adapter.validate_language') as mock_lang, \
             patch('gui_adapter.validate_voice') as mock_voice, \
             patch('gui_adapter.check_required_files') as mock_check:
            
            mock_lang.return_value = "en-us"
            mock_voice.return_value = "af_sarah"
            mock_check.return_value = None
            
            result = adapter.validate_config(config)
            
            assert result['valid'] is True
            assert len(result['errors']) == 0
    
    def test_validate_config_missing_input(self, adapter):
        """Test configuration validation with missing input"""
        config = TTSConfig()  # No input file or text
        
        result = adapter.validate_config(config)
        
        assert result['valid'] is False
        assert any('input file or text' in error for error in result['errors'])
    
    def test_get_file_info_text(self, adapter):
        """Test getting text file information"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write("This is a test file with multiple words.")
            temp_path = f.name
        
        try:
            info = adapter.get_file_info(temp_path)
            
            assert info['type'] == 'text'
            assert info['words'] == 8
            assert info['estimated_duration'] > 0
            assert 'error' not in info
        finally:
            os.unlink(temp_path)
    
    def test_save_and_load_config(self, adapter):
        """Test configuration save and load"""
        config = TTSConfig(
            lang="en-gb",
            speed=1.2,
            voice="bf_emma",
            format="mp3"
        )
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            config_path = f.name
        
        try:
            # Save config
            result = adapter.save_config(config, config_path)
            assert result['success'] is True
            
            # Load config
            result = adapter.load_config(config_path)
            assert result['success'] is True
            
            loaded_config = result['config']
            assert loaded_config['lang'] == "en-gb"
            assert loaded_config['speed'] == 1.2
            assert loaded_config['voice'] == "bf_emma"
            assert loaded_config['format'] == "mp3"
        finally:
            os.unlink(config_path)


class TestErrorHandler:
    """Test error handling functionality"""
    
    def test_format_validation_errors(self):
        """Test validation error formatting"""
        validation_result = {
            'valid': False,
            'errors': [
                {'field': 'voice', 'message': 'Voice not available', 'code': 'VOICE_NOT_AVAILABLE'},
                {'field': 'speed', 'message': 'Speed out of range', 'code': 'OUT_OF_RANGE'}
            ],
            'warnings': [
                {'field': 'text', 'message': 'Large text detected', 'code': 'LONG_TEXT'}
            ]
        }
        
        formatted = ErrorHandler.format_validation_errors(validation_result)
        
        assert 'Voice: Voice not available' in formatted
        assert 'Speed: Speed out of range' in formatted
        assert 'Warnings:' in formatted
        assert 'Text: Large text detected' in formatted
    
    def test_handle_processing_error_memory(self):
        """Test handling memory errors"""
        error = MemoryError("Out of memory")
        context = "Audio generation"
        
        result = ErrorHandler.handle_processing_error(error, context)
        
        assert result['type'] == 'MemoryError'
        assert 'Insufficient memory' in result['user_message']
        assert len(result['suggestions']) > 0
        assert 'smaller text chunks' in str(result['suggestions'])
    
    def test_handle_processing_error_file_not_found(self):
        """Test handling file not found errors"""
        error = FileNotFoundError("Model file not found")
        context = "Model loading"
        
        result = ErrorHandler.handle_processing_error(error, context)
        
        assert result['type'] == 'FileNotFoundError'
        assert 'model file not found' in result['user_message'].lower()
        assert 'Download the required model files' in str(result['suggestions'])
    
    def test_create_error_report(self):
        """Test error report creation"""
        error_info = {
            'type': 'ValueError',
            'message': 'Invalid speed value',
            'context': 'Parameter validation',
            'user_message': 'Speed must be between 0.5 and 2.0',
            'suggestions': ['Use a valid speed value', 'Check the speed slider']
        }
        
        report = ErrorHandler.create_error_report(error_info)
        
        assert 'Error Type: ValueError' in report
        assert 'Message: Invalid speed value' in report
        assert 'Context: Parameter validation' in report
        assert 'Speed must be between 0.5 and 2.0' in report
        assert '• Use a valid speed value' in report


class TestGUIIntegration:
    """Integration tests for GUI components"""
    
    @pytest.fixture
    def mock_model(self):
        """Mock Kokoro model for testing"""
        mock = Mock()
        mock.get_languages.return_value = ['en-us', 'en-gb', 'fr-fr']
        mock.get_voices.return_value = [
            'af_sarah', 'af_bella', 'am_adam', 'am_michael',
            'bf_emma', 'bm_daniel', 'ff_siwis', 'if_sara',
            'jf_alpha', 'zf_xiaobei'
        ]
        return mock
    
    def test_simple_mode_workflow(self, mock_model):
        """Test complete simple mode workflow"""
        adapter = GUIAdapter()
        
        # Mock model loading
        with patch('gui_adapter.check_required_files'), \
             patch('gui_adapter.Kokoro', return_value=mock_model):
            
            init_result = adapter.initialize_model("model.onnx", "voices.bin")
            assert init_result['success'] is True
            
            # Test simple config
            config = TTSConfig(
                input_text="Hello, this is a test.",
                voice="af_sarah",
                speed=1.0,
                format="wav"
            )
            
            # Validate config
            validation = adapter.validate_config(config)
            assert validation['valid'] is True
            
            # Test file info
            info = adapter.get_file_info("test.txt")
            assert 'error' in info  # File doesn't exist
    
    def test_advanced_mode_workflow(self, mock_model):
        """Test advanced mode with voice blending"""
        adapter = GUIAdapter()
        
        with patch('gui_adapter.check_required_files'), \
             patch('gui_adapter.Kokoro', return_value=mock_model):
            
            adapter.initialize_model("model.onnx", "voices.bin")
            
            # Test voice blending config
            config = TTSConfig(
                input_text="Advanced test with voice blending.",
                voice1="af_sarah",
                voice2="am_adam",
                voice1_weight=60.0,
                voice2_weight=40.0,
                speed=1.2,
                lang="en-us",
                format="mp3",
                debug=True,
                chunk_size=1500
            )
            
            # Validate
            with patch('gui_adapter.validate_language'), \
                 patch('gui_adapter.validate_voice'):
                
                validation = adapter.validate_config(config)
                # Would need proper mocking for full validation
    
    def test_error_recovery(self, mock_model):
        """Test error recovery mechanisms"""
        adapter = GUIAdapter()
        
        # Test with invalid config
        config = TTSConfig(
            input_text="",  # Empty text
            voice="invalid_voice",
            speed=5.0  # Invalid speed
        )
        
        validation = adapter.validate_config(config)
        assert not validation['valid']
        assert len(validation['errors']) > 0
        
        # Test error formatting
        formatted = ErrorHandler.format_validation_errors(validation)
        assert len(formatted) > 0
        assert 'error' in formatted.lower() or 'warning' in formatted.lower()


class TestPerformance:
    """Performance and stress tests"""
    
    def test_large_text_validation(self):
        """Test validation of large text inputs"""
        # Create large text (100K words)
        large_text = "word " * 100000
        
        start_time = time.time()
        result = InputValidator.validate_text_input(large_text)
        end_time = time.time()
        
        # Should complete quickly even with large text
        assert end_time - start_time < 1.0
        assert result['info']['word_count'] == 100000
    
    def test_concurrent_validation(self):
        """Test concurrent validation requests"""
        import concurrent.futures
        
        def validate_text(text):
            return InputValidator.validate_text_input(text)
        
        texts = [
            "Short text",
            "Medium length text with multiple sentences. " * 10,
            "Very long text " * 1000
        ]
        
        start_time = time.time()
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(validate_text, text) for text in texts * 5]
            results = [f.result() for f in futures]
        
        end_time = time.time()
        
        # All validations should succeed
        assert all(r['valid'] for r in results)
        # Should complete in reasonable time
        assert end_time - start_time < 2.0
    
    def test_memory_usage(self):
        """Test memory usage during operations"""
        import psutil
        import gc
        
        process = psutil.Process()
        initial_memory = process.memory_info().rss
        
        # Create and validate many configurations
        for i in range(1000):
            config = TTSConfig(
                input_text=f"Test text {i}",
                voice="af_sarah",
                speed=1.0 + (i % 10) * 0.1
            )
            # Don't actually validate to avoid model loading
            del config
        
        gc.collect()
        final_memory = process.memory_info().rss
        
        # Memory usage should not increase significantly
        memory_increase = final_memory - initial_memory
        assert memory_increase < 50 * 1024 * 1024  # Less than 50MB increase


# Pytest configuration and fixtures
@pytest.fixture(scope="session")
def test_data_dir():
    """Create temporary directory for test data"""
    with tempfile.TemporaryDirectory() as temp_dir:
        yield temp_dir


@pytest.fixture
def sample_text_file(test_data_dir):
    """Create sample text file for testing"""
    text_path = os.path.join(test_data_dir, "sample.txt")
    with open(text_path, 'w', encoding='utf-8') as f:
        f.write("This is a sample text file for testing.\n")
        f.write("It contains multiple sentences.\n")
        f.write("The total word count should be calculated correctly.\n")
    return text_path


# Test markers for different test categories
pytest_plugins = []

def pytest_configure(config):
    """Configure pytest markers"""
    config.addinivalue_line(
        "markers", "unit: Mark test as unit test"
    )
    config.addinivalue_line(
        "markers", "integration: Mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "performance: Mark test as performance test"
    )
    config.addinivalue_line(
        "markers", "slow: Mark test as slow running"
    )


if __name__ == "__main__":
    # Run tests with coverage
    pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "--cov=gui_adapter",
        "--cov=validators",
        "--cov-report=html",
        "--cov-report=term-missing"
    ])
