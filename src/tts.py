"""edge-tts로 한국어 나레이션(mp3)과 자막 타이밍(captions.json)을 생성한다."""
import asyncio
import json
import subprocess
from pathlib import Path

import edge_tts

import config


def _mp3_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def _chunk(text: str, size: int = 18) -> list[str]:
    """긴 문장을 어절 기준으로 ~size 글자 줄로 쪼갠다."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > size:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [text]


def _build_captions(cues: list[tuple[int, int, str]], size: int = 18) -> list[dict]:
    """경계 cue(문장/단어)를 읽기 좋은 길이로 쪼개 {start,end,text} 리스트로 만든다.
    시간 단위는 초. (ticks는 100ns 단위 → /1e7)"""
    caps = []
    for off, dur, txt in cues:
        lines = _chunk(txt.strip(), size)
        per = dur // max(1, len(lines))
        for j, line in enumerate(lines):
            start = off + j * per
            end = off + dur if j == len(lines) - 1 else off + (j + 1) * per
            caps.append(
                {"start": round(start / 1e7, 3), "end": round(end / 1e7, 3), "text": line}
            )
    return caps


async def _synth(text: str, voice: str, rate: str, mp3_path: Path, caps_path: Path) -> None:
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    cues: list[tuple[int, int, str]] = []
    with open(mp3_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"].endswith("Boundary"):  # Word/Sentence 모두 수용
                cues.append((chunk["offset"], chunk["duration"], chunk["text"]))
    caps_path.write_text(
        json.dumps(_build_captions(cues), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def synthesize(text, mp3_path, caps_path, target_seconds=None, voice=None) -> None:
    """나레이션 생성. target_seconds가 주어지면 낭독 속도를 조정해 그 길이에 맞춘다."""
    voice = voice or config.TTS_VOICE
    mp3_path, caps_path = Path(mp3_path), Path(caps_path)
    asyncio.run(_synth(text, voice, "+0%", mp3_path, caps_path))

    if target_seconds:
        dur = _mp3_duration(mp3_path)
        if dur > 0:
            # rate% 만큼 빠르게/느리게 → 길이는 대략 dur/(1+rate)
            pct = int(round((dur / target_seconds - 1) * 100))
            pct = max(-20, min(40, pct))  # 자연스러움 유지를 위해 ±범위 제한
            if abs(pct) >= 5:
                asyncio.run(_synth(text, voice, f"{pct:+d}%", mp3_path, caps_path))
