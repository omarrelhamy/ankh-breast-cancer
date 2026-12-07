import sys
from pathlib import Path
SRC = Path(__file__).resolve().parents[2] / 'src'
sys.path.insert(0, str(SRC / 'vision'))
sys.path.insert(0, str(SRC))
