"""PixelLab 말 탄 주인공 시트 합치기.

resource/hero/src/ride/ 에 받아 둔 그림을 한 줄로 붙인다 (칸 256×256, 캔버스 그대로라 발 위치가 맞아 있다).
- 0번 칸: 말이 서 있는 그림 (side.png)
- 1번 칸부터: 말이 달리는 그림 (gallop/frame_003~008). 앞쪽 1~2번은 서 있다가 출발하는 장이라 뺀다

실행: python tools/make_ride.py
  →  resource/hero/ride.png, resource/hero/ride_hooded.png, resource/hero/ride_meta.json
(필요: pillow)
"""
import json
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resource', 'hero')
SRC = os.path.join(OUT, 'src', 'ride')
CELL = 256
GALLOP = list(range(3, 9))       # 달리기 반복에 쓰는 장 (8번 다음이 3번과 이어진다)
HOOD_POSITIONS = [(140, 54), (145, 55), (145, 52), (145, 51),
                  (145, 54), (144, 54), (142, 56)]


def hooded(frame, x, y):
    """원래 그림의 머리 높이에 맞춰 초록 후드와 어두운 안감을 앞으로 늘린다."""
    result = frame.copy()
    draw = ImageDraw.Draw(result)

    def fold(points, color):
        draw.polygon([(x + dx, y + dy) for dx, dy in points], fill=color)

    fold([(-12, 2), (-6, 1), (1, 4), (5, 8), (6, 13), (4, 20),
          (1, 26), (-3, 31), (-10, 26), (-15, 18), (-16, 8)], '#111612')
    fold([(-15, 6), (-7, 2), (-2, 3), (3, 7), (4, 11), (1, 15),
          (-3, 17), (-5, 24), (-3, 28), (-7, 26), (-12, 23), (-15, 17)], '#3b5037')
    fold([(-13, 10), (-11, 14), (-11, 19), (-7, 24), (-5, 28),
          (-10, 25), (-14, 21), (-16, 14)], '#24372b')
    fold([(3, 12), (4, 12), (3, 18), (0, 24), (-3, 27),
          (-4, 24), (-3, 19), (0, 15)], '#202821')
    return result


def main():
    frames = [Image.open(os.path.join(SRC, 'side.png')).convert('RGBA')]
    frames += [Image.open(os.path.join(SRC, 'gallop', f'frame_{i:03d}.png')).convert('RGBA') for i in GALLOP]
    sheet = Image.new('RGBA', (CELL * len(frames), CELL))
    companion = Image.new('RGBA', sheet.size)
    bottom = 0
    for i, f in enumerate(frames):
        sheet.paste(f, (i * CELL, 0))
        companion.paste(hooded(f, *HOOD_POSITIONS[i]), (i * CELL, 0))
        bottom = max(bottom, f.getbbox()[3])
    sheet.save(os.path.join(OUT, 'ride.png'))
    companion.save(os.path.join(OUT, 'ride_hooded.png'))
    meta = {'cell': CELL, 'base': CELL - bottom, 'stand': 0, 'gallop': len(GALLOP)}
    with open(os.path.join(OUT, 'ride_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print('ride.png', sheet.size, meta)


if __name__ == '__main__':
    main()
