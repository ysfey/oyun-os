"""Draws the picture of the settings entry in the menu. Usage: ayarlar-resmi.py FONT OUT.webp"""
import math
import sys

from PIL import Image, ImageDraw, ImageFont

S = 4
im = Image.new("RGBA", (640 * S, 800 * S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
cx, cy = 320 * S, 300 * S
light, dark = (225, 228, 245, 255), (70, 90, 220, 255)
points = []
for tooth in range(8):
    for angle, radius in ((-15, 185), (-10, 240), (10, 240), (15, 185)):
        a = math.radians(tooth * 45 + angle)
        points.append((cx + math.cos(a) * radius * S, cy + math.sin(a) * radius * S))
d.polygon(points, fill=light)
d.ellipse([cx - 192 * S, cy - 192 * S, cx + 192 * S, cy + 192 * S], fill=light)
d.ellipse([cx - 95 * S, cy - 95 * S, cx + 95 * S, cy + 95 * S], fill=dark)
font = ImageFont.truetype(sys.argv[1], 105 * S)
d.text((cx, 690 * S), "AYARLAR", font=font, fill=(255, 255, 255, 255), anchor="mm")
im.resize((640, 800), Image.LANCZOS).save(sys.argv[2], quality=90)
