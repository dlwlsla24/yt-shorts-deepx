"""딥엑스 숏츠 자동 생성 파이프라인.

  collect → script → tts → video → (upload)

사용:
  python main.py            # 새 기사 1건으로 숏츠 1개 생성
"""
import json
import re
from datetime import datetime

import config
from src import collect, images, script, tts, video

SEEN = config.OUTPUT_DIR / "seen.json"


def _load_seen() -> set[str]:
    if SEEN.exists():
        return set(json.loads(SEEN.read_text(encoding="utf-8")))
    return set()


def _save_seen(seen: set[str]) -> None:
    SEEN.write_text(
        json.dumps(sorted(seen), ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _slug(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "-", text)[:40].strip("-") or "short"


def run() -> None:
    mode = script.resolve_mode()
    if mode == "claude" and not config.ANTHROPIC_API_KEY:
        raise SystemExit("SCRIPT_MODE=claude 인데 ANTHROPIC_API_KEY가 없습니다.")
    print(f"대본 모드: {mode}")

    seen = _load_seen()
    items = collect.fetch(config.NEWS_QUERY, limit=10)
    item = next((i for i in items if i["link"] and i["link"] not in seen), None)
    if not item:
        print("새로운 딥엑스 기사가 없습니다.")
        return

    print(f"[1/4] 기사 선택: {item['title']}")

    # 원문 URL을 한 번 복원해 본문/이미지에 함께 사용
    real_url = images.resolve_url(item["link"])
    body = images.extract_text(real_url) if real_url else ""
    if body:
        print(f"      본문 추출: {body[:40]}…")

    sc = script.generate_script(item["title"], item["summary"], body)
    print(f"[2/4] 대본 생성: {sc['title']}")
    print(f"      나레이션: {sc['narration']}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    job = config.OUTPUT_DIR / f"{stamp}-{_slug(sc['title'])}"
    job.mkdir(parents=True, exist_ok=True)

    tts.synthesize(sc["narration"], job / "audio.mp3", job / "captions.json")
    print("[3/4] 음성/자막 생성 완료")

    img_path = job / "image.jpg"
    if real_url and images.download_image(real_url, img_path):
        print(f"      기사 이미지 사용: {img_path.name}")
    else:
        img_path = None
        print("      기사 이미지 없음 → 배경 이미지만 표시")

    mp4 = video.build_video(job, title=sc["title"], image=str(img_path) if img_path else None)
    (job / "meta.json").write_text(
        json.dumps({**sc, "source": item["link"]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[4/4] 영상 생성 완료: {mp4}")

    if config.UPLOAD:
        from src import upload

        desc = (
            sc["narration"]
            + "\n\n"
            + " ".join(sc["hashtags"])
            + f"\n\n출처: {item['link']}"
        )
        vid = upload.upload_video(
            mp4, sc["title"], desc, [h.lstrip("#") for h in sc["hashtags"]]
        )
        print(f"업로드 완료: https://youtu.be/{vid}")

    seen.add(item["link"])
    _save_seen(seen)


if __name__ == "__main__":
    run()
