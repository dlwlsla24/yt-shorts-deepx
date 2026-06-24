# yt-shorts-deepx

딥엑스(DEEPX) 관련 뉴스를 받아 **유튜브 숏츠(9:16 세로 영상)를 자동 생성·업로드**하는 파이프라인.
전부 무료 도구로 구성했습니다.

```
collect (구글뉴스 RSS) → script (대본) → tts (edge-tts) → image (기사 사진) → video (ffmpeg) → upload (YouTube API)
```

영상 구성: **전체 배경 이미지**(`assets/background.jpg`) 위에 상단 **제목**(길면 자동 줄바꿈),
가운데 **기사 대표 이미지**(없으면 배경만), 하단 **자막**, 그리고 나레이션 음성.
길이는 기본 **30초**(나레이션이 짧으면 배경을 유지하며 채움, `.env`의 `VIDEO_SECONDS`로 조절).

### 배경 이미지 바꾸기
`assets/background.jpg`를 원하는 이미지로 덮어쓰면 됩니다 (9:16 세로 권장).
파일이 없으면 `BG_COLOR` 단색 배경으로 대체됩니다.

## 산출물

`output/<날짜시각-제목>/` 안에:
- `short.mp4` — 완성된 숏츠 (1080×1920)
- `audio.mp3` — 나레이션
- `captions.json` — 자막 타이밍
- `meta.json` — 제목/대본/해시태그/출처

## 사전 준비

- Python 3.10+
- ffmpeg (`ffmpeg`, `ffprobe`가 PATH에 있어야 함)
- 한글 폰트 (기본값: 윈도우 `맑은 고딕 Bold` = `C:/Windows/Fonts/malgunbd.ttf`)

## 설치

```powershell
pip install -r requirements.txt
copy .env.example .env   # 이후 .env 안의 값 채우기
```

`.env`에서 최소 `ANTHROPIC_API_KEY`만 넣으면 영상 생성까지 됩니다.
키 발급: https://console.anthropic.com

## 실행 (영상 생성만)

```powershell
python main.py
```

- 구글뉴스에서 딥엑스 최신 기사 1건을 골라 숏츠 1개를 만듭니다.
- 이미 처리한 기사는 `output/seen.json`에 기록되어 다음엔 건너뜁니다.

## 자동 업로드 켜기 (선택)

1. [Google Cloud Console](https://console.cloud.google.com)에서 프로젝트 생성
2. **YouTube Data API v3** 사용 설정
3. OAuth 동의 화면 구성 후 **데스크톱 앱** 유형 OAuth 클라이언트 생성
4. 받은 JSON을 프로젝트 루트에 `client_secret.json`으로 저장
5. `.env`에서 `UPLOAD=true` (공개 범위는 `YT_PRIVACY=private|unlisted|public`)
6. `python main.py` 최초 실행 시 브라우저 인증 1회 → 이후 `token.json`으로 자동

> 기본값은 `private`(비공개)입니다. AI 생성 영상 양산은 YouTube 정책 리스크가 있으니,
> 처음에는 비공개로 만들어 직접 확인 후 공개하는 걸 권장합니다.

## 매일 자동 실행

윈도우 작업 스케줄러로 `python C:\Workspace\yt-shorts-deepx\main.py`를 등록하면
매일 자동으로 새 숏츠를 만들 수 있습니다.

## 커스터마이즈 (`.env`)

| 항목 | 설명 |
|------|------|
| `CLAUDE_MODEL` | 대본 모델. 저렴=haiku / 품질=sonnet |
| `NEWS_QUERY` | 뉴스 검색어 |
| `TTS_VOICE` | 음성 (SunHi/InJoon/HyunsuMultilingual 등) |
| `BG_COLOR` | 배경색 |

## 구조

```
config.py          설정 로드 (.env)
main.py            파이프라인 오케스트레이션
src/collect.py     구글뉴스 RSS 수집
src/script.py      대본 생성 (free 규칙기반 / claude)
src/tts.py         edge-tts 음성 + 자막 타이밍
src/images.py      기사 원문 URL 복원 + 대표 이미지 다운로드
src/video.py       ffmpeg 영상 합성 (배경 + 제목 줄바꿈 + 이미지 + 자막, 30초)
src/upload.py      YouTube 업로드
assets/background.jpg  전체 배경 이미지 (직접 교체)
```
