"""Run from any directory using the project's virtual environment."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from grid_controller.feeder import convert

if __name__ == '__main__':
    folder = ROOT/'data/feeders/ieee33'
    print(convert(folder/'source/case33bw.m', folder))
