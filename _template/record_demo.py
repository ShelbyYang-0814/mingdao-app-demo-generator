#!/usr/bin/env python3
"""record_demo.py — 入口文件。启动时自动校验 config 格式，通过后运行录制。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import config
from validate_config import validate
from engine import run

if __name__ == "__main__":
    validate(config)
    run(config)
