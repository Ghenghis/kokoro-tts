#!/usr/bin/env python3
"""
Kokoro TTS GUI Launcher
Handles proper initialization and working directory setup
"""

import os
import sys
import argparse
from pathlib import Path

def find_model_files():
    """Find model files in common locations"""
    possible_paths = [
        ".",  # Current directory
        "..",  # Parent directory
        "../..",  # Two levels up
        os.path.expanduser("~/kokoro-tts"),  # Home directory
        os.path.dirname(os.path.abspath(__file__)),  # GUI directory
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),  # Project root
    ]
    
    model_file = None
    voices_file = None
    
    for path in possible_paths:
        test_path = Path(path).resolve()
        
        # Check for model files
        if not model_file:
            model_candidates = [
                test_path / "kokoro-v1.0.onnx",
                test_path / "models" / "kokoro-v1.0.onnx",
            ]
            for candidate in model_candidates:
                if candidate.exists():
                    model_file = str(candidate)
                    break
        
        if not voices_file:
            voice_candidates = [
                test_path / "voices-v1.0.bin",
                test_path / "models" / "voices-v1.0.bin",
            ]
            for candidate in voice_candidates:
                if candidate.exists():
                    voices_file = str(candidate)
                    break
        
        if model_file and voices_file:
            break
    
    return model_file, voices_file

def check_dependencies():
    """Check if all required dependencies are installed"""
    missing_deps = []
    
    try:
        import gradio
    except ImportError:
        missing_deps.append("gradio")
    
    try:
        import kokoro_onnx
    except ImportError:
        missing_deps.append("kokoro-onnx")
    
    try:
        import sounddevice
    except ImportError:
        missing_deps.append("sounddevice")
    
    try:
        import soundfile
    except ImportError:
        missing_deps.append("soundfile")
    
    if missing_deps:
        print("❌ Missing dependencies:")
        for dep in missing_deps:
            print(f"   • {dep}")
        print("\nInstall with:")
        print(f"   pip install {' '.join(missing_deps)}")
        print(f"   Or install all GUI dependencies: pip install -e .[gui]")
        return False
    
    return True

def launch_gui(host=None, port=None, share=False, debug=False):
    """Launch the GUI application"""
    # Check dependencies first
    if not check_dependencies():
        sys.exit(1)
    
    # Import after dependency check
    from app import KokoroGUI
    
    # Find model files
    model_file, voices_file = find_model_files()
    
    if not model_file or not voices_file:
        print("⚠️  Warning: Model files not found in common locations")
        print("   You will need to specify the paths in the GUI")
        print("   Expected files:")
        print("   • kokoro-v1.0.onnx")
        print("   • voices-v1.0.bin")
    else:
        print(f"✅ Found model files:")
        print(f"   • Model: {model_file}")
        print(f"   • Voices: {voices_file}")
        
        # Set environment variables for GUI
        os.environ['KOKORO_MODEL_PATH'] = model_file
        os.environ['KOKORO_VOICES_PATH'] = voices_file
    
    # Create and launch GUI
    print("\n🚀 Starting Kokoro TTS GUI...")
    
    gui = KokoroGUI()
    app = gui.build()
    
    # Launch with specified parameters
    app.launch(
        server_name=host or "0.0.0.0",
        server_port=port or 7860,
        share=share,
        show_error=True,
        show_tips=True,
        inbrowser=True,
        debug=debug
    )

def main():
    """Main entry point for GUI launcher"""
    parser = argparse.ArgumentParser(
        description="Launch Kokoro TTS GUI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python launcher.py                    # Launch with default settings
  python launcher.py --host localhost   # Local access only
  python launcher.py --port 8080       # Custom port
  python launcher.py --share           # Create public link
  python launcher.py --debug           # Enable debug mode
        """
    )
    
    parser.add_argument(
        "--host",
        default=None,
        help="Server host (default: 0.0.0.0 for network access)"
    )
    
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Server port (default: 7860)"
    )
    
    parser.add_argument(
        "--share",
        action="store_true",
        help="Create public shareable link"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug mode"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="Kokoro TTS GUI v1.0.0"
    )
    
    args = parser.parse_args()
    
    # Print banner
    print("""
╔══════════════════════════════════════╗
║         🎙️ Kokoro TTS GUI          ║
║   Professional Text-to-Speech       ║
║         Version 1.0.0               ║
╚══════════════════════════════════════╝
    """)
    
    try:
        launch_gui(
            host=args.host,
            port=args.port,
            share=args.share,
            debug=args.debug
        )
    except KeyboardInterrupt:
        print("\n\n👋 GUI stopped by user")
    except Exception as e:
        print(f"\n❌ Error launching GUI: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
