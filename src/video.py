"""ffmpeg로 9:16 세로 숏츠를 합성한다.

전체 배경 이미지(assets/background.jpg) 위에 → (있으면) 기사 사진을 가운데 카드로 올리고
→ 상단 제목 + 하단 자막을 얹는다. 나레이션이 짧으면 배경을 유지한 채 30초까지 채운다.
제목/자막은 가독성을 위해 반투명 검정 plate 위에 drawtext로 굽는다.
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

import config


def _duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(json.loads(out.stdout)["format"]["duration"])


def _wrap(text: str, width: int = 16, max_lines: int = 4) -> list[str]:
    """제목을 width 글자 기준으로 줄바꿈한 줄 리스트 반환 (가능한 자르지 않음)."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip() + "…"
    return lines


def build_video(
    job_dir,
    title: str,
    image: str | None = None,
    audio: str = "audio.mp3",
    captions: str = "captions.json",
    out: str = "short.mp4",
) -> str:
    job_dir = Path(job_dir)
    audio_dur = _duration(job_dir / audio)
    target = round(audio_dur + 0.3, 2)  # 영상 길이 = 나레이션 길이 (+여운 0.3초)

    shutil.copyfile(config.FONT_TITLE, job_dir / "font.ttf")

    # 제목: 큰 굵은 글씨, 첫 줄 강조색 + 나머지 흰색 (최대 2줄)
    title_lines = _wrap(title, width=10, max_lines=2)
    (job_dir / "title0.txt").write_text(title_lines[0], encoding="utf-8")
    rest_lines = title_lines[1:]
    if rest_lines:
        (job_dir / "title1.txt").write_text("\n".join(rest_lines), encoding="utf-8")
    caps = json.loads((job_dir / captions).read_text(encoding="utf-8"))

    has_article = bool(image and Path(image).exists())
    bg_exists = Path(config.BACKGROUND).exists()

    # ---- 입력 구성 ----
    inputs: list[str] = []
    if bg_exists:
        shutil.copyfile(config.BACKGROUND, job_dir / "bg_in")
        inputs += ["-loop", "1", "-framerate", "30", "-t", str(target), "-i", "bg_in"]
        bg_chain = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1[bg0]"
        )
    else:
        inputs += ["-f", "lavfi", "-i", f"color=c={config.BG_COLOR}:s=1080x1920:d={target}"]
        bg_chain = "[0:v]setsar=1[bg0]"

    inputs += ["-i", audio]            # 입력 1 = 오디오
    if has_article:
        shutil.copyfile(image, job_dir / "art_in")
        inputs += ["-i", "art_in"]     # 입력 2 = 기사 사진

    # ---- 레이아웃 ----
    title_top = 140
    title_fs = 96
    line_h = int(title_fs * 1.28)
    title_block_h = len(title_lines) * line_h
    parts = [bg_chain]

    base = "[bg0]"
    if has_article:
        img_top = title_top + title_block_h + 80
        sub_top = 1920 - 360
        box_h = max(360, sub_top - img_top - 60)
        parts.append(f"[2:v]scale=1000:{box_h}:force_original_aspect_ratio=decrease[img]")
        parts.append(f"[bg0][img]overlay=(W-w)/2:{img_top}+({box_h}-h)/2[bg1]")
        base = "[bg1]"

    # 제목 — 굵고 큰 흰색, 강한 외곽선(그림자/박스 없음)
    style = (f"fontfile=font.ttf:fontsize={title_fs}:line_spacing=14:text_align=C:"
             f"fontcolor=white:borderw=8:bordercolor=black:x=(w-text_w)/2")
    draw = [f"{base}drawtext=textfile=title0.txt:{style}:y={title_top}"]
    if rest_lines:
        draw.append(f"drawtext=textfile=title1.txt:{style}:y={title_top + line_h}")
    # 자막 — 박스 없이 흰색 + 강한 외곽선만 (배경색 박스 제거)
    for i, c in enumerate(caps):
        cap_file = f"cap_{i}.txt"
        (job_dir / cap_file).write_text(c["text"], encoding="utf-8")
        draw.append(
            f"drawtext=textfile={cap_file}:fontfile=font.ttf:fontcolor=white:"
            f"fontsize=46:borderw=6:bordercolor=black:"
            f"x=(w-text_w)/2:y=h-360:enable='between(t,{c['start']},{c['end']})'"
        )
    parts.append(",".join(draw) + "[v]")
    parts.append("[1:a]apad[a]")       # 오디오를 target 길이까지 무음으로 채움

    cmd = [
        "ffmpeg", "-y", *inputs,
        "-filter_complex", ";".join(parts),
        "-map", "[v]", "-map", "[a]",
        "-t", str(target),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        out,
    ]
    subprocess.run(cmd, cwd=str(job_dir), check=True)
    return str(job_dir / out)
