# Kokoro TTS GUI - Professional Interface

A modern, professional GUI for Kokoro TTS with 1:1 CLI feature parity, providing both simple guided workflows and advanced control over all TTS parameters.

## Features

### 🎯 Simple Mode
- Step-by-step wizard for quick text-to-speech conversion
- Voice preview with audio samples
- Intuitive controls for basic settings
- Perfect for beginners and quick tasks

### ⚙️ Advanced Mode
- Full control over all CLI parameters
- Voice blending with precise weight control
- Batch processing capabilities
- Configuration management (save/load)
- Real-time processing logs
- Access to every CLI option

### 🎨 Professional Design
- Modern, responsive interface
- Dark/light theme support
- Real-time progress indicators
- Comprehensive error handling with helpful suggestions
- Keyboard shortcuts for power users

### 🔧 Technical Features
- 1:1 CLI feature mapping
- Comprehensive input validation
- Automatic error recovery
- Multi-format support (TXT, EPUB, PDF)
- Multiple output formats (WAV, MP3)
- Streaming audio playback
- Chapter splitting for long texts
- Debug mode for troubleshooting

## Installation

### Method 1: Install with GUI Support (Recommended)
```bash
pip install kokoro-tts[gui]
```

### Method 2: Install from Source
```bash
# Clone the repository
git clone https://github.com/nazdridoy/kokoro-tts.git
cd kokoro-tts

# Install with GUI dependencies
pip install -e .[gui]
```

### Method 3: Manual GUI Installation
```bash
# Install base package first
pip install kokoro-tts

# Then install GUI dependencies
pip install gradio>=5.1.0 numpy>=1.24.0 pandas>=2.0.0 plotly>=5.17.0
```

## Quick Start

### 1. Download Model Files
Before using the GUI, download the required model files:
```bash
# Download to your working directory
wget https://github.com/nazdridoy/kokoro-tts/releases/download/v1.0.0/kokoro-v1.0.onnx
wget https://github.com/nazdridoy/kokoro-tts/releases/download/v1.0.0/voices-v1.0.bin
```

### 2. Launch the GUI

#### Option A: Direct GUI Launcher
```bash
kokoro-tts-gui
```

#### Option B: Through CLI
```bash
kokoro-tts --gui
```

#### Option C: Python Module
```bash
python -m gui.launcher
```

### 3. Using the GUI

#### Simple Mode (Recommended for Beginners)
1. **Select Input**: Choose text input or upload a file
2. **Choose Voice**: Browse and preview available voices
3. **Adjust Settings**: Set speed and output format
4. **Generate**: Click generate and download your audio

#### Advanced Mode (Full Control)
1. **Basic Settings**: Configure input/output, language, and voice
2. **Voice Blending**: Mix two voices with custom weights
3. **Processing Options**: Control chunking, streaming, and output
4. **Model Configuration**: Specify custom model paths
5. **Batch Operations**: Merge chunks and manage configurations

## Voice Features

### Available Voices
- **English (US)**: af_alloy, af_aoede, af_bella, af_heart, af_jessica, af_kore, af_nicole, af_nova, af_river, af_sarah, af_sky
- **English (US Male)**: am_adam, am_echo, am_eric, am_fenrir, am_liam, am_michael, am_onyx, am_puck
- **English (UK)**: bf_alice, bf_emma, bf_isabella, bf_lily, bm_daniel, bm_fable, bm_george, bm_lewis
- **French**: ff_siwis
- **Italian**: if_sara, im_nicola
- **Japanese**: jf_alpha, jf_gongitsune, jf_nezumi, jf_tebukuro, jm_kumo
- **Chinese**: zf_xiaobei, zf_xiaoni, zf_xiaoxiao, zf_xiaoyi, zm_yunjian, zm_yunxi, zm_yunxia, zm_yunyang

### Voice Blending
Create unique voice styles by blending two voices:
- Select primary and secondary voices
- Adjust blend ratio (0-100% for each)
- Preview the blended voice
- Weights automatically normalize to 100%

## Input Formats

### Text Files (.txt)
- Direct text input
- UTF-8 encoding support
- Automatic text cleaning
- Word count and duration estimation

### EPUB Books (.epub)
- Automatic chapter extraction
- Preserves chapter structure
- Table of contents parsing
- Metadata extraction

### PDF Documents (.pdf)
- Table of contents extraction
- Fallback to markdown conversion
- Chapter detection
- Text cleaning and formatting

## Output Options

### Audio Formats
- **WAV**: Uncompressed, high quality
- **MP3**: Compressed, smaller file size

### Output Modes
- **Single File**: All text in one audio file
- **Split Output**: Separate files per chapter
- **Streaming**: Play audio while generating

### Advanced Options
- Custom output paths
- Automatic file naming
- Chunk merging
- Format conversion

## Configuration

### Saving/Loading Settings
- Save current configuration to JSON
- Load saved configurations
- Share configurations between sessions
- Default settings management

### Model Configuration
- Custom model paths
- Multiple model support
- Automatic model detection
- Version compatibility checking

## Keyboard Shortcuts

| Shortcut | Function |
|----------|----------|
| `Ctrl + Enter` | Generate speech |
| `Ctrl + S` | Save configuration |
| `Ctrl + O` | Load configuration |
| `Esc` | Stop processing |
| `Ctrl + ,` | Settings |
| `F1` | Help |

## Troubleshooting

### Common Issues

#### Model Files Not Found
```
❌ Model files not found in common locations
```
**Solution**: 
1. Download model files to your working directory
2. Or specify custom paths in Advanced Mode > Model Configuration

#### Permission Errors
```
❌ Cannot write to output directory
```
**Solution**:
1. Choose a different output directory
2. Run as administrator (if necessary)
3. Check folder permissions

#### Memory Errors
```
❌ Insufficient memory
```
**Solution**:
1. Reduce chunk size in Advanced Settings
2. Enable streaming mode
3. Process smaller text segments

#### Voice Not Available
```
❌ Voice "xxx" not available
```
**Solution**:
1. Check voice spelling
2. Ensure model files are up to date
3. Try a different voice

### Debug Mode
Enable debug mode in Advanced Settings to see:
- Detailed processing information
- Chapter extraction details
- Error stack traces
- Performance metrics

## Performance Tips

### For Large Documents
1. Use split output to create smaller files
2. Enable auto-split long sentences
3. Adjust chunk size based on your system
4. Consider streaming for immediate playback

### For Quality
1. Use WAV format for highest quality
2. Experiment with voice blending
3. Adjust speed for natural speech (0.9-1.1)
4. Use appropriate language for text

### For Speed
1. Use MP3 format for faster processing
2. Reduce chunk size for quicker updates
3. Disable debug mode in production
4. Use SSD for model files

## API Reference

### GUIAdapter Class
```python
from gui import GUIAdapter, TTSConfig

# Create adapter
adapter = GUIAdapter()

# Initialize model
result = adapter.initialize_model("model.onnx", "voices.bin")

# Configure
config = TTSConfig(
    input_text="Hello, world!",
    voice="af_sarah",
    speed=1.0,
    format="wav"
)

# Process
result = adapter.process_input(config)
```

### Validation
```python
from gui.validators import InputValidator

# Validate file
result = InputValidator.validate_file_path(
    "input.txt",
    allowed_extensions={'.txt'},
    check_exists=True
)

# Validate voice
result = InputValidator.validate_voice_parameters(
    voice="af_sarah",
    available_voices=voices
)
```

## Development

### Running Tests
```bash
# Install test dependencies
pip install pytest pytest-cov pytest-asyncio

# Run all tests
pytest gui/test_gui.py -v

# Run with coverage
pytest gui/test_gui.py --cov=gui --cov-report=html
```

### Building for Distribution
```bash
# Build wheel with GUI
python -m build --wheel

# Install from wheel
pip install kokoro_tts-2.3.0-py3-none-any.whl[gui]
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new features
5. Ensure all tests pass
6. Submit a pull request

### Code Style
- Follow PEP 8
- Add docstrings to new functions
- Include type hints
- Add comprehensive tests

## License

MIT License - see LICENSE file for details.

## Support

- **Issues**: [GitHub Issues](https://github.com/nazdridoy/kokoro-tts/issues)
- **Discussions**: [GitHub Discussions](https://github.com/nazdridoy/kokoro-tts/discussions)
- **Documentation**: [Wiki](https://github.com/nazdridoy/kokoro-tts/wiki)

## Changelog

### v1.0.0 (2024-12-16)
- Initial GUI release
- Simple and Advanced modes
- Voice blending support
- Multi-format input/output
- Comprehensive validation
- Production-ready test suite
- Configuration management
- Keyboard shortcuts
- Dark/light theme support
