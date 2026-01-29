"""
Local Video Clipper - Main Entry Point
YouTube Video to Short Clips Converter

100% Free, Open-Source, Local-Only, CPU-Only
No GPU, No Cloud, No API Keys Required
"""
import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import config untuk setup directories
import config

# Import main window
from app.ui import main


if __name__ == "__main__":
    print("=" * 60)
    print("Local Video Clipper")
    print("YouTube to Short Clips Converter")
    print("=" * 60)
    print()
    print("✓ 100% Free & Open-Source")
    print("✓ Runs Completely Offline")
    print("✓ CPU-Only (No GPU Required)")
    print("✓ No API Keys or Cloud Services")
    print()
    print("Loading application...")
    print("=" * 60)
    print()
    
    # Check directories
    print(f"Downloads: {config.DOWNLOADS_DIR}")
    print(f"Outputs: {config.OUTPUTS_DIR}")
    print(f"Models: {config.MODELS_DIR}")
    print()
    
    # Launch GUI with error handling
    try:
        main()
    except Exception as e:
        import traceback
        print()
        print("=" * 60)
        print("APPLICATION ERROR")
        print("=" * 60)
        print(f"Error: {e}")
        print()
        print("Full traceback:")
        traceback.print_exc()
        print()
        print("=" * 60)
        input("Press Enter to exit...")
        sys.exit(1)
