"""v9.0 — 페이지별 og:image(1200×630 PNG) 동적 생성기.

`/og/{type}/{slug}.png` 라우트가 페이지마다 다른 제목·부제로 카드 그림을 만든다.
- 색·타이포는 사이트 디자인 토큰(종이 #faf9f6 · 먹 #111111 · 도장 #c8372d)과 같다.
- Pillow(requirements.txt)와 번들 한글 글꼴(NanumGothic)만 쓴다. 외부 요청 0건.
- 같은 (kicker, title, subtitle) 조합은 lru_cache로 한 번만 그린다.
- Pillow/글꼴이 없거나 그리기에 실패하면 None을 돌려주고, 라우트는 기본 /og.png로 폴백한다.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

PAPER = (250, 249, 246)
PAPER2 = (255, 253, 248)
INK = (17, 17, 17)
MUTED = (92, 89, 81)
STAMP = (200, 55, 45)
RULE = (201, 197, 184)

WIDTH, HEIGHT = 1200, 630
FONT_DIR = Path(__file__).resolve().parent / "static" / "fonts"
BOLD_FONT = FONT_DIR / "NanumGothic-Bold.ttf"
REGULAR_FONT = FONT_DIR / "NanumGothic-Regular.ttf"


def _font(path: Path, size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        return ImageFont.load_default()


def _wrap(draw, text: str, font, max_width: int, max_lines: int = 3) -> list[str]:
    lines: list[str] = []
    cur = ""
    for ch in str(text):
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        trial = cur + ch
        if draw.textlength(trial, font=font) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines:
        # 마지막 줄이 넘치면 말줄임
        rest = "".join(lines[-1:])
        if draw.textlength(rest, font=font) > max_width:
            while rest and draw.textlength(rest + "…", font=font) > max_width:
                rest = rest[:-1]
            lines[-1] = rest + "…"
    return lines or [""]


@lru_cache(maxsize=256)
def render_og_png(kicker: str, title: str, subtitle: str, badge: str = "0248 · CallSlip") -> bytes | None:
    """1200×630 PNG 바이트. 실패하면 None."""
    try:
        import io

        from PIL import Image, ImageDraw

        img = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
        d = ImageDraw.Draw(img)

        # 상단 잉크 바
        d.rectangle([0, 0, WIDTH, 84], fill=INK)
        f_bar = _font(BOLD_FONT, 30)
        f_kick = _font(REGULAR_FONT, 22)
        d.text((48, 24), "CALLSLIP", font=f_bar, fill=PAPER)
        d.text((236, 29), kicker, font=f_kick, fill=(207, 202, 189))
        try:
            bw = d.textlength(badge, font=f_kick)
            d.text((WIDTH - 48 - bw, 29), badge, font=f_kick, fill=(255, 217, 212))
        except Exception:
            pass

        # 제목 (최대 3줄)
        f_title = _font(BOLD_FONT, 64)
        max_w = WIDTH - 96
        lines = _wrap(d, title, f_title, max_w, max_lines=3)
        y = 140
        for ln in lines:
            d.text((48, y), ln, font=f_title, fill=INK)
            y += 82

        # 도장 박스 — 데이터 성격 한 줄
        f_sub = _font(REGULAR_FONT, 30)
        sub_lines = _wrap(d, subtitle, f_sub, max_w, max_lines=2)
        sy = max(y + 16, 440)
        for ln in sub_lines:
            d.text((48, sy), ln, font=f_sub, fill=MUTED)
            sy += 40

        # 하단 규칙선 + 출처
        d.line([(48, HEIGHT - 84), (WIDTH - 48, HEIGHT - 84)], fill=INK, width=3)
        f_foot = _font(BOLD_FONT, 24)
        d.text((48, HEIGHT - 60), "출처: GenRank.com · data.go.kr 전기공사업 등록 명부", font=f_foot, fill=INK)
        try:
            fw = d.textlength("전화 전 10초 확인증", font=f_foot)
            d.text((WIDTH - 48 - fw, HEIGHT - 60), "전화 전 10초 확인증", font=f_foot, fill=STAMP)
        except Exception:
            pass

        # 왼쪽 빨간 도장 띠
        d.rectangle([0, 84, 12, HEIGHT], fill=STAMP)
        # 종이 바깥 테두리
        d.rectangle([0, 0, WIDTH - 1, HEIGHT - 1], outline=INK, width=4)

        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return None


__all__ = ["render_og_png", "WIDTH", "HEIGHT"]
