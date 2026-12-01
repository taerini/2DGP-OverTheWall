"""PixelLab 짐승 거인 바위 시트 합치기.

resource/rock_src/ 에 받아 둔 그림을 묶는다.
- rock_0~4.png: 바위 5종 (색은 같고 모양만 조금씩 다르다). 64×64
- break_0~4/frame_001~008.png: 바위마다 땅에 떨어져 부서지는 8장. 128×128, 바위가 칸 아래 가운데에 놓여 있다
- 낙하 경고 아이콘은 픽셀 격자로 그린다. --warning으로 이 그림만 다시 만든다

실행: python tools/make_rocks.py
  →  resource/rock.png (한 줄에 바위 5종), resource/rock_break.png (줄마다 바위 하나의 부서지기 8장),
     resource/rock_meta.json, resource/rock_warning.png
(필요: pillow)
"""
import json
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'resource', 'rock_src')
OUT = os.path.join(ROOT, 'resource')
N = 5
ROCK = 64
BREAK = 128
FRAMES = range(1, 9)       # 0번은 부서지기 전 바위 그대로라 뺀다


def main():
    rocks = Image.new('RGBA', (ROCK * N, ROCK))
    widths = []
    for k in range(N):
        im = Image.open(os.path.join(SRC, f'rock_{k}.png')).convert('RGBA')
        rocks.paste(im, (k * ROCK, 0))
        widths.append(im.getbbox()[2] - im.getbbox()[0])
    rocks.save(os.path.join(OUT, 'rock.png'))

    sheet = Image.new('RGBA', (BREAK * len(FRAMES), BREAK * N))
    bottom = 0
    for k in range(N):                       # 위에서부터 0번 바위 줄
        for j, f in enumerate(FRAMES):
            im = Image.open(os.path.join(SRC, f'break_{k}', f'frame_{f:03d}.png')).convert('RGBA')
            sheet.paste(im, (j * BREAK, k * BREAK))
        first = Image.open(os.path.join(SRC, f'break_{k}', 'frame_000.png')).convert('RGBA')
        bottom = max(bottom, first.getbbox()[3])
    sheet.save(os.path.join(OUT, 'rock_break.png'))

    meta = {'count': N, 'rock': ROCK, 'rock_w': widths, 'break': BREAK, 'frames': len(FRAMES),
            'break_base': BREAK - bottom,                        # 칸 바닥에서 바위 밑면까지
            'break_rock_w': [Image.open(os.path.join(SRC, f'break_{k}', 'frame_000.png')).getbbox()[2]
                             - Image.open(os.path.join(SRC, f'break_{k}', 'frame_000.png')).getbbox()[0] for k in range(N)]}
    with open(os.path.join(OUT, 'rock_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print(meta)


def make_warning():
    pixels = (
        '..#######..',
        '.#########.',
        '###########',
        '###########',
        '.#########.',
        '.#########.',
        '..#######..',
        '..#######..',
        '...#####...',
        '...#####...',
        '....###....',
        '...........',
        '...........',
        '...#####...',
        '..#######..',
        '...#####...',
    )
    image = Image.new('RGBA', (len(pixels[0]), len(pixels)))
    for y, row in enumerate(pixels):
        for x, pixel in enumerate(row):
            if pixel == '#':
                image.putpixel((x, y), (255, 68, 53, 255))
    image.save(os.path.join(OUT, 'rock_warning.png'))


if __name__ == '__main__':
    if '--warning' not in sys.argv:
        main()
    make_warning()
