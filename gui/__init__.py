"""
Kokoro TTS GUI Package
Professional dual-mode interface with 1:1 CLI feature parity
"""

__version__ = "1.0.0"
__author__ = "Kokoro TTS Team"
__description__ = "Professional GUI for Kokoro Text-to-Speech"

from .gui_adapter import GUIAdapter, TTSConfig
from .validators import InputValidator, ErrorHandler
from .app import KokoroGUI

__all__ = [
    'GUIAdapter',
    'TTSConfig', 
    'InputValidator',
    'ErrorHandler',
    'KokoroGUI'
]
