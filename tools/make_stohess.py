"""2판(스토헤스 구) 배경 정리: PixelLab 원본(resource/bg_px_src/*_raw.png)을 격투 화면 형식으로.

- 먼 도시(stohess_far): 둘레 여백을 자르고, 멀리 있는 느낌이 나게 하늘빛 안개 쪽으로 밝힌 뒤,
  좌우를 뒤집어 이어 붙여 끊김 없이 반복되게 3배로 키운다 (픽셀 그대로).
- 가까운 거리(stohess_mid): 여백을 자르고 뒤집어 이어 붙여 3배로.
- 돌길(street): 위쪽 어두운 띠를 잘라 내고 2배로 (가로로 반복해 깐다).
- 집(house / house_broken): 여백을 자르고 2배로. 세게 밀려난 거인이 부딪히면 무너진 그림으로 바뀐다.

실행: python tools/make_stohess.py  →  resource/fight/stohess_far.png 등
(필요: pillow)
"""
import os

from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'resource', 'bg_px_src')
OUT = os.path.join(ROOT, 'resource', 'fight')
HAZE = (178, 198, 214)          # 먼 도시를 물들이는 하늘빛 안개
HAZE_K = 0.45


def load(name):
    im = Image.open(os.path.join(SRC, name + '_raw.png')).convert('RGBA')
    return im.crop(im.getbbox())


def big(im, k):
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def seamless(im):
    """오른쪽에 좌우를 뒤집은 그림을 이어 붙여, 반복해 깔아도 이음새가 없게"""
    out = Image.new('RGBA', (im.width * 2, im.height), (0, 0, 0, 0))
    out.alpha_composite(im, (0, 0))
    out.alpha_composite(ImageOps.mirror(im), (im.width, 0))
    return out


def hazed(im):
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (int(r + (HAZE[0] - r) * HAZE_K), int(g + (HAZE[1] - g) * HAZE_K),
                            int(b + (HAZE[2] - b) * HAZE_K), a)
    return im


def street():
    im = Image.open(os.path.join(SRC, 'street_raw.png')).convert('RGBA')
    top = 0
    for y in range(im.height):                  # 위쪽 어두운 띠(빈 하늘 자리)를 건너뛴다
        row = [im.getpixel((x, y)) for x in range(0, im.width, 4)]
        if sum(sum(c[:3]) for c in row) / len(row) > 200:
            top = y
            break
    return big(im.crop((0, top, im.width, im.height)), 2)


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name + '.png'))
    print(name, im.size)


def main():
    save(big(seamless(hazed(load('stohess_far'))), 3), 'stohess_far')
    save(big(seamless(load('stohess_mid')), 3), 'stohess_mid')
    save(street(), 'street')
    save(big(load('house'), 2), 'house')
    save(big(load('house_broken'), 2), 'house_broken')


if __name__ == '__main__':
    main()
