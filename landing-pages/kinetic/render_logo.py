"""Render the Pulse logo as a PNG using Pillow."""
from PIL import Image, ImageDraw, ImageFont
import math, os

W, H = 800, 200
BG = (10, 10, 15)
ACCENT = (255, 61, 0)
ELECTRIC = (0, 229, 255)
WHITE = (240, 240, 245)

img = Image.new("RGBA", (W, H), BG)
draw = ImageDraw.Draw(img)

# Scale factor from viewBox (400x100) to canvas (800x200)
sx, sy = 2.0, 2.0
cx, cy = 100, 100  # center of the circles (50*2, 50*2)

# Draw outer ring
r_outer = int(38 * sx)
for angle in range(360):
    rad = math.radians(angle)
    x = cx + r_outer * math.cos(rad)
    y = cy + r_outer * math.sin(rad)
    col = (*ACCENT, 76)  # 0.3 opacity
    draw.point((int(x), int(y)), fill=col)

# Draw inner ring  
r_inner = int(28 * sx)
for angle in range(360):
    rad = math.radians(angle)
    x = cx + r_inner * math.cos(rad)
    y = cy + r_inner * math.sin(rad)
    col = (*ELECTRIC, 51)  # 0.2 opacity
    draw.point((int(x), int(y)), fill=col)

# Pulse wave points (scaled)
points_raw = [(10,50),(30,50),(38,50),(44,20),(50,80),(56,35),(62,65),(68,50),(90,50)]
points = [(int(x*sx), int(y*sy)) for x, y in points_raw]

# Draw pulse wave with gradient
for i in range(len(points)-1):
    x1, y1 = points[i]
    x2, y2 = points[i+1]
    t = i / (len(points)-2)
    r = int(ACCENT[0] * (1-t) + ELECTRIC[0] * t)
    g = int(ACCENT[1] * (1-t) + ELECTRIC[1] * t)
    b = int(ACCENT[2] * (1-t) + ELECTRIC[2] * t)
    draw.line([(x1,y1),(x2,y2)], fill=(r,g,b,255), width=6)

# Text "PULSE"
# Try to load a bold font, fall back to default
text = "PULSE"
try:
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 80)
except:
    font = ImageFont.load_default()

text_x = int(110 * sx)
text_y = int(50 * sy) - 40  # center vertically
draw.text((text_x, text_y), text, fill=WHITE, font=font)

out = os.path.join(os.path.dirname(__file__), "pulse_logo.png")
img.save(out, "PNG")
print(f"Saved: {out}")
