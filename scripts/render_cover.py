import json
import math
import os
import sys
import urllib.request
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720


def load_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_card(title: str, nerfs: int, buffs: int) -> bytes:
    img = Image.new("RGB", (W, H), (11, 15, 25))
    draw = ImageDraw.Draw(img, "RGBA")

    # Перспективная сетка
    horizon = 430
    for y in range(horizon, H, 28):
        t = (y - horizon) / (H - horizon)
        alpha = int(18 + 55 * t)
        draw.line([(0, y), (W, y)], fill=(56, 189, 248, alpha), width=1)
    for i in range(-12, 13):
        x_top = W // 2 + i * 36
        x_bot = W // 2 + i * 165
        draw.line([(x_top, horizon), (x_bot, H)], fill=(56, 189, 248, 34), width=1)

    # Математические волны (красная под нерфы, зелёная под бафы, золотая основная)
    waves = [
        (360, 58, 0.0062, 0.4, (239, 68, 68, 135), 4),
        (385, 48, 0.0078, 1.9, (34, 197, 94, 135), 4),
        (340, 72, 0.0049, 1.1, (250, 204, 21, 210), 6),
    ]
    for base_y, amp, freq, phase, color, width in waves:
        pts = [
            (x, base_y + math.sin(x * freq + phase) * amp * math.cos(x * 0.0017))
            for x in range(0, W + 8, 8)
        ]
        draw.line(pts, fill=color, width=width)

    # Тёмная рамка и акцентная полоса сверху
    draw.rectangle([0, 0, W, 8], fill=(250, 204, 21, 255))
    draw.rounded_rectangle(
        [48, 48, W - 48, H - 48],
        radius=28,
        outline=(255, 255, 255, 36),
        width=2,
    )

    f_brand = load_font(28, bold=True)
    f_main = load_font(68, bold=True)
    f_sub = load_font(34, bold=False)
    f_pill = load_font(30, bold=True)

    draw.text((92, 96), "CROWNLOG.RU", font=f_brand, fill=(250, 204, 21, 255))
    draw.text((92, 165), "НОВОСТИ", font=f_main, fill=(248, 250, 252, 255))
    draw.text((92, 245), "CLASH ROYALE", font=f_main, fill=(250, 204, 21, 255))

    short_title = title if len(title) <= 46 else title[:45] + "…"
    draw.text((92, 345), short_title, font=f_sub, fill=(203, 213, 225, 255))

    # Плашки со счётчиками нерфов и бафов
    if nerfs or buffs:
        x = 92
        if nerfs:
            draw.rounded_rectangle([x, 540, x + 240, 610], radius=16, fill=(127, 29, 29, 220))
            draw.text((x + 28, 557), f"НЕРФОВ: {nerfs}", font=f_pill, fill=(254, 202, 202, 255))
            x += 264
        if buffs:
            draw.rounded_rectangle([x, 540, x + 230, 610], radius=16, fill=(20, 83, 45, 220))
            draw.text((x + 28, 557), f"БАФОВ: {buffs}", font=f_pill, fill=(187, 247, 208, 255))

    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def send_photo(token: str, chat_id: str, png: bytes, caption: str):
    boundary = "----CrownlogBoundary7MA4YWxkTrZu0gW"
    reply_markup = json.dumps(
        {
            "inline_keyboard": [
                [{"text": "📊 Проверить деку в Crownlog", "url": "https://crownlog.ru"}]
            ]
        },
        ensure_ascii=False,
    )
    fields = [
        ("chat_id", chat_id),
        ("caption", caption),
        ("parse_mode", "HTML"),
        ("reply_markup", reply_markup),
    ]
    parts = []
    for name, val in fields:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{val}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="photo"; filename="cover.png"\r\n'
        f"Content-Type: image/png\r\n\r\n".encode("utf-8")
        + png
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        f"https://telegram.org{token}/sendPhoto",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        print(resp.read().decode("utf-8"))


if __name__ == "__main__":
    payload = json.loads(os.environ["POST_PAYLOAD"])
    png = render_card(
        payload.get("title", ""),
        int(payload.get("nerfs", 0)),
        int(payload.get("buffs", 0)),
    )
    send_photo(
        os.environ["BOT_TOKEN"],
        os.environ["CHANNEL_ID"],
        png,
        payload["caption"],
    )
