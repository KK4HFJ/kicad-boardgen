"""Where KiCad, Freerouting and Java live (override with environment variables)."""
import os
KICAD = os.environ.get('KICAD_DIR', os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'KiCad', '10.0'))
KICAD_CLI = os.path.join(KICAD, 'bin', 'kicad-cli.exe')
KICAD_PY = os.path.join(KICAD, 'bin', 'python.exe')
SYMBOLS = os.path.join(KICAD, 'share', 'kicad', 'symbols')
FOOTPRINTS = os.path.join(KICAD, 'share', 'kicad', 'footprints')
FREEROUTING = os.environ.get('FREEROUTING_JAR', os.path.join(os.path.expanduser('~'), '.kicad-mcp', 'freerouting.jar'))
JAVA = os.environ.get('JAVA', 'java')
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
