"""Build the canonical common model."""
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from otmc.model import build

if __name__ == '__main__':
    build()
