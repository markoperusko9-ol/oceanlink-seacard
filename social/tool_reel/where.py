"""Where the tool-reel builder reads and writes. Every path can be moved with an environment variable."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
SOCIAL = os.path.dirname(HERE)
ROOT = os.environ.get('TOOL_REEL_DIR', '/home/claude/demo')        # one folder v_<video> per reel
RAW = os.environ.get('FOOTAGE', '/home/claude/work/foot')          # Marko's raw clips (Drive "Raw Ship Footage")
SHOTS = os.environ.get('SHOTS', os.path.join(ROOT, 'shots'))       # steady, lag-free shots made by shots.py
VOICE = os.environ.get('KOKORO_DIR', '/home/claude/work/tts')      # kokoro-v1.0.onnx and voices-v1.0.bin
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
