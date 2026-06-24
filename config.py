import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")

# 대본 생성 방식: "claude" | "free" | "auto"
#   auto = 유효한 API 키가 있으면 claude, 없으면 free(무료 규칙기반)
SCRIPT_MODE = os.getenv("SCRIPT_MODE", "auto")

NEWS_QUERY = os.getenv("NEWS_QUERY", "딥엑스 OR DEEPX")
TTS_VOICE = os.getenv("TTS_VOICE", "ko-KR-SunHiNeural")

BG_COLOR = os.getenv("BG_COLOR", "0x0B1F3A")
FONT_TITLE = os.getenv("FONT_TITLE", "C:/Windows/Fonts/malgunbd.ttf")

# 전체 배경 이미지 (없으면 BG_COLOR 단색 사용)
BACKGROUND = os.getenv("BACKGROUND", str(ROOT / "assets" / "background.jpg"))

# 영상 목표 길이(초). 나레이션이 짧으면 배경을 유지하며 이 길이까지 채운다.
VIDEO_SECONDS = int(os.getenv("VIDEO_SECONDS", "30"))

UPLOAD = os.getenv("UPLOAD", "false").lower() == "true"
YT_PRIVACY = os.getenv("YT_PRIVACY", "private")
