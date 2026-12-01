"""보스 거인 시트 합치기: 갑옷 거인, 짐승 거인 (+ 초대형은 그림 한 장씩 복사).

PixelLab 에서 옆모습 한 장(create_image_pro, 여성형 그림을 그림체 참고로)을 그리고
그 뼈대를 움직여(animate_with_skeleton_v3) 만든 동작들을 resource/<거인>_src/<동작>/frame_NNN.png 에 받아 두었다.
여기서는 줄마다 쓸 프레임을 골라 한 장으로 붙인다. 칸은 256, 모두 왼쪽(west)을 본다.
줄마다 첫 장의 발(그림 맨 아래)을 FOOT 높이에 맞춘다. 쓰러지는 장은 각 장을 바닥에 맞춘다.

실행: python tools/make_bosses.py
  →  resource/boss/armor.png, armor_meta.json, beast.png, beast_meta.json,
     colossal.png (온몸), colossal_upper.png (가까이서 싸울 때 상반신)
(필요: pillow)
"""
import json
import os
import shutil
from itertools import product

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'resource')
OUT = os.path.join(RES, 'boss')
CELL = 256
FOOT = 254
R = range

# (줄 이름, 프레임 폴더 (resource 기준), 쓸 프레임 번호)
BOSSES = {
    # 갑옷 거인: 키 크고 다리 긴 몸(머리 작게), 칙칙한 회갈색 돌빛으로 굳은 근육, 허벅지 바깥의 붉은 줄, 짧은 흰 머리
    # 옆모습 원본: resource/giant_armor2_src/pro4_west.png
    'armor': [   # 자연스러운 원본 동작(주인공·거인 에렌·여성형)의 뼈대 움직임을 갑옷 몸 길이에 옮겨 그렸다
        ('idle',   'giant_armor4_src/idle',   list(R(0, 8))),   # 숨쉬며 서 있기 (주인공 서 있기)
        ('walk',   'giant_armor4_src/walk',   list(R(0, 8))),   # 주먹을 들고 걷기 (거인 에렌 걷기)
        ('run',    'giant_armor4_src/run',    list(R(0, 8))),   # (거인 에렌 달리기)
        ('punch',  'giant_armor4_src/punch',  list(R(0, 8))),   # (거인 에렌 주먹)
        ('charge', 'giant_armor4_src/charge', list(R(0, 8))),   # 윗몸을 낮춘 어깨 돌진 (달리기를 앞으로 숙임)
        ('guard',  'giant_armor4_src/guard',  list(R(0, 5))),   # (여성형 막기)
        ('hit',    'giant_armor4_src/hit',    list(R(0, 8))),   # 맞고 뒤로 휘청 (주인공 맞기)
        ('broken', 'giant_armor4_src/broken', list(R(0, 8))),   # 꺾인 팔이 축 늘어지고 다른 손으로 어깨를 움켜쥔다
        ('down',   'boss/armor_motion_src/defeat_fall.png', list(R(0, 8))),  # 무릎이 꺾이고 뒤로 무너져 눕는다
        ('land',   'giant_armor4_src/land',   list(R(0, 8))),   # 쿵 착지해 깊이 앉았다 일어선다 (주인공 착지)
    ],
    # 짐승 거인: 작은 수염 난 사람 얼굴, 거대한 통몸과 처진 배, 아주 긴 팔, 짙은 갈색 털
    'beast': [   # 칸 아래쪽에 70% 크기로 그려 팔을 머리 위로 들어도 잘리지 않는다. 4번째 값: 그 줄을 오른쪽으로 민 픽셀 (게임에서 되돌린다)
        ('idle',    'giant_beast4_src/idle',    list(R(0, 8))),            # 숨쉬며 서 있기 (주인공 서 있기에서 옮김)
        ('walk',    'giant_beast4_src/walk',    list(R(0, 8))),            # 느린 걸음 (여성형 걷기에서 옮김)
        ('throw',   'giant_beast4_src/throw4',  list(R(0, 8))),            # 야구 투수: 한 손에 돌 → 두 손으로 쥐고 부숨 → 다리 들며 쥔 돌을 머리 위로 → 내딛으며 팔을 앞뒤로 벌림 → L자로 젖힘 → 머리 위로 넘겨 던짐 → 끝까지 (뼈대를 직접 짜서 확인받고 그렸다. 돌은 빈손으로 그리고 게임이 HOLD 위치에 그린다)
        ('kneel',   'giant_beast4_src/kneel',   list(R(0, 5))),            # 다리가 베여 털썩 무릎을 꿇는다
        ('down',    'giant_beast4_src/down',    [0, 1, 2, 3, 4, 6, 7], 15),   # 앞으로 고꾸라진다 (5번은 발이 칸 밖이라 뺀다)
    ],
    # 초대형 거인: 공격은 증기 뿜기뿐. 증기를 뿜을수록 근육이 빠져 점점 마른다 (처음 몸과 날씬한 몸을 처음·끝 장으로 주고 PixelLab 이 사이를 이었다)
    'colossal': [
        ('thin',     'giant_colossal_src/thinning3', list(R(0, 21))),  # 0 = 처음 몸, 20 = 근육이 빠진 날씬한 몸 (뼈는 안 보인다). 남은 체력(증기)에 맞춰 장을 고른다
        ('collapse', 'giant_colossal_src/collapse4', list(R(0, 13))),   # 날씬해진 몸이 무릎을 꿇고 앞으로 고꾸라진다
    ],
}
# 돌을 쥔 손의 위치 (줄, 장마다 원본 칸 픽셀 x, y. None 이면 이미 던져서 손에 없다). 시트에서는 줄 첫 장의 발 맞춤만큼 y 를 옮긴다
HOLD = {('beast', 'throw'): [[93, 173], [91, 127], [134, 45], [241, 158], [209, 65], [111, 29], None, None]}

# 초대형 상반신 그림 (숨쉬기·증기·움찔은 게임에서 그린다)
COLOSSAL = {
    'colossal_upper.png': 'giant_colossal_src/upper.png',       # 상반신 (목덜미를 노릴 때, 다시 그려야 함: 등 혹)
}

# PixelLab 원본 스트립의 줄과 타격 프레임 (0부터)
ARMOR_MOTIONS = {
    'charge': (6, 10), 'sweep': (7, 11), 'stomp': (6, 10), 'slam': (7, 12),
    'follow': (6, 6), 'counter': (6, 10), 'backstep': (None, None),
    'stagger': (None, None), 'stride': (None, None),
}
ARMOR_MOTION_COLUMNS = 14
# 뒤로 넘어지는 마지막 장의 목, 발목, 골반. 넘어지면 목이 발보다 오른쪽에 놓인다.
ARMOR_DEFEAT_PLATES = {
    5: ((155, 91), (75, 238), (149, 171)),
    6: ((194, 178), (43, 234), (138, 232)),
    7: ((231, 223), (35, 237), (137, 240)),
}


PLATE_BREAK = [(-7, -16), (3, -13), (10, -17), (15, -8), (11, -2), (15, 5),
               (8, 9), (4, 18), (-2, 14), (-9, 16), (-10, 7), (-16, 1), (-11, -5)]


def armor_damage_patch(frame, part, level, center=None):
    """자세마다 목·발목·골반의 위치를 찾아 그 부위의 깨진 갑옷을 그린다."""
    bounds = frame.getbbox()
    patch = Image.new('RGBA', frame.size)
    if not bounds:
        return patch
    left, top, right, bottom = bounds
    height = bottom - top
    px = frame.load()
    laid_down = right - left > height * 1.30
    scale = max(0.74, min(1.10, height / 221))
    if center is not None:
        center_x, center_y = center
    elif laid_down:
        center_x = left + (right - left) * (0.19, 0.87, 0.49)[part]
        center_y = top + height * (0.32, 0.65, 0.54)[part]
        scale = max(0.70, min(1.10, (right - left) / 200))
    elif part == 0:
        neck = []
        for y in range(top + max(11, round(height * 0.08)), top + max(27, round(height * 0.185))):
            for x in range(left, right):
                r, g, b, a = px[x, y]
                if a > 120 and r > 63 and r > g * 1.40 and r - b > 24:
                    neck.append((x, y))
        if neck:
            center_x = sum(x for x, _ in neck) / len(neck) + 7 * scale
            center_y = sum(y for _, y in neck) / len(neck) + 5 * scale
        else:
            center_x, center_y = (left + right) / 2 - 6, top + height * 0.16
    else:
        center_y = round(bottom - 15 * scale) if part == 1 else round(top + height * 0.48)
        widths = []
        for y in range(max(top, center_y - 3), min(bottom, center_y + 4)):
            runs = []
            start = None
            for x in range(left, right + 1):
                if x < right and px[x, y][3] > 180:
                    if start is None:
                        start = x
                elif start is not None:
                    runs.append((start, x))
                    start = None
            if runs:
                a, b = max(runs, key=lambda span: span[1] - span[0])
                widths.append((a + b) / 2)
        center_x = sorted(widths)[len(widths) // 2] if widths else (left + right) / 2
    size_x, size_y = ((0.8, 0.65), (0.51, 0.67), (0.83, 0.80))[part]
    if level == 2:
        size_x *= 1.62
        size_y *= 1.63
    area = Image.new('L', frame.size)
    draw = ImageDraw.Draw(area)
    shape = [(dx * scale * size_x, dy * scale * size_y) for dx, dy in PLATE_BREAK]
    points = [(center_x + dy, center_y - dx) if laid_down else (center_x + dx, center_y + dy)
              for dx, dy in shape]
    draw.polygon(points, fill=255)

    rim = area.filter(ImageFilter.MaxFilter(3)).load()
    cut = area.load()
    inner = area.filter(ImageFilter.MinFilter(3)).load()
    result = patch.load()
    for y in range(top, bottom):
        for x in range(left, right):
            r, g, b, a = px[x, y]
            if a != 255 or not rim[x, y] or r < 57 or r - g > 38 or g < b:
                continue
            if cut[x, y]:
                shade = (r + g) // 2
                fiber = (x + y // 3) % 7
                if inner[x, y]:
                    result[x, y] = (min(176, 37 + shade * 3 // 5 + fiber * 4),
                                    11 + shade // 5 + fiber, 14 + shade // 6, a)
                else:
                    result[x, y] = (72 + shade // 4, 25 + shade // 8, 24 + shade // 9, a)
            else:
                result[x, y] = (min(255, r + 27), min(255, g + 18), min(255, b + 11), a)
    return patch


def build_armor_damage(name, sheet):
    """목·발목·골반의 세 단계 조합을 원본과 같은 칸 배치로 저장한다."""
    folder = os.path.join(OUT, 'armor_damage')
    os.makedirs(folder, exist_ok=True)
    down_row = next(i for i, row in enumerate(BOSSES['armor']) if row[0] == 'down') if name == 'armor' else -1
    down_y = down_row * CELL
    patches = {}
    for part, level in product(range(3), (1, 2)):
        layer = Image.new('RGBA', sheet.size)
        for y in range(0, sheet.height, CELL):
            for x in range(0, sheet.width, CELL):
                frame = sheet.crop((x, y, x + CELL, y + CELL))
                centers = ARMOR_DEFEAT_PLATES.get(x // CELL) if y == down_y else None
                center = centers[part] if centers else None
                layer.alpha_composite(armor_damage_patch(frame, part, level, center), (x, y))
        patches[part, level] = layer
    for combination in product(range(3), repeat=3):
        damaged = sheet.copy()
        for part, level in enumerate(combination):
            if level:
                damaged.alpha_composite(patches[part, level])
        code = ''.join(map(str, combination))
        damaged.save(os.path.join(folder, f'{name}_{code}.png'), compress_level=5)


def armor_frames(path):
    with Image.open(path) as source:
        strip = source.convert('RGBA')
    count, remainder = divmod(strip.width, CELL)
    if strip.height != CELL or remainder or count < 2:
        raise ValueError(f'잘못된 갑옷 동작 스트립: {path}')
    return [strip.crop((i * CELL, 0, (i + 1) * CELL, CELL)) for i in range(count)]


def torso_x(frame):
    left, top, right, bottom = frame.getbbox()
    alpha = frame.getchannel('A')
    crop = alpha.crop((0, top + (bottom - top) * 55 // 100, CELL, top + (bottom - top) * 73 // 100))
    body = crop.getbbox()
    if body:
        left, _, right, _ = body
    return (left + right) // 2


def armor_hit_guards(folder):
    """PixelLab에서 만든 몸통·앞목·뒷목 방어 프레임을 묶는다."""
    source = 'giant_armor4_src/guard'
    idle, lift, body = (frame(source, i) for i in (0, 1, 2))
    front = armor_frames(os.path.join(folder, 'guard_front.png'))
    rear = armor_frames(os.path.join(folder, 'cover.png'))
    rise = rear[:5]
    return {
        'guard_body': [idle, lift, body, body, body, lift, idle],
        'guard_front': front,
        'guard_nape': rise + [rise[-1]] * 2 + rise[-3::-1],
    }


def build_armor_motion():
    """PixelLab 원본 스트립을 갑옷 거인전 전용 시트로 묶는다."""
    folder = os.path.join(OUT, 'armor_motion_src')
    motions = {}
    rows = {}
    next_cell = 0
    guards = armor_hit_guards(folder)
    for name, (old_hit, new_hit) in (ARMOR_MOTIONS | dict.fromkeys(guards, (None, None))).items():
        if name in guards:
            frames = guards[name]
        else:
            path = os.path.join(folder, name + '.png')
            if name in ('stagger', 'stride') and not os.path.exists(path):
                continue
            frames = armor_frames(path)
        expanded = len(frames) >= 16
        hit = new_hit if expanded else old_hit
        if name == 'charge' and expanded:
            brake = os.path.join(folder, 'charge_brake.png')
            if os.path.exists(brake):
                frames.extend(armor_frames(brake)[1:])
        if name == 'slam' and not expanded:
            frames.pop(7)                  # 충격파는 게임이 그리므로 붉은 잔상이 들어간 장을 뺀다
            recovery = os.path.join(folder, 'slam_recovery.png')
            if os.path.exists(recovery):
                frames.extend(armor_frames(recovery)[1:])
        if hit is not None and hit >= len(frames):
            raise ValueError(f'잘못된 갑옷 동작 타격 위치: {name}')
        motions[name] = frames
        _, top, _, foot = frames[0].getbbox()
        rows[name] = {'frames': len(frames), 'hit': hit, 'start': next_cell, 'height': foot - top, 'foot': foot}
        next_cell += len(frames)
        if name in ('charge', 'slam'):
            rows[name]['travel_start'] = (6 if name == 'charge' else 2) if expanded else (5 if name == 'charge' else 3)
        if name == 'slam':
            rows[name]['lift'] = [max(0, foot - image.getbbox()[3]) for image in frames]
    columns = ARMOR_MOTION_COLUMNS
    sheet_rows = (next_cell + columns - 1) // columns
    sheet = Image.new('RGBA', (CELL * columns, CELL * sheet_rows))
    for name, frames in motions.items():
        origin = torso_x(frames[0])
        for j, image in enumerate(frames):
            left, _, right, _ = image.getbbox()
            drift = torso_x(image) - origin
            dx = max(-left, min(CELL - right, -drift + max(-7, min(7, drift))))
            row, col = divmod(rows[name]['start'] + j, columns)
            sheet.alpha_composite(image.crop((left, 0, right, CELL)), (col * CELL + left + dx, row * CELL))
    sheet.save(os.path.join(OUT, 'armor_motion.png'), optimize=True)
    build_armor_damage('armor_motion', sheet)
    first = next(iter(rows.values()))
    meta = {'cell': CELL, 'foot': first['foot'], 'height': first['height'], 'columns': columns, 'sheet_rows': sheet_rows, 'rows': rows}
    with open(os.path.join(OUT, 'armor_motion_meta.json'), 'w', encoding='utf-8') as file:
        json.dump(meta, file, indent=2)
    print('saved boss/armor_motion.png', sheet.size)


def frame(folder, i):
    return Image.open(os.path.join(RES, folder, 'frame_%03d.png' % i)).convert('RGBA')


def build(name):
    rows = BOSSES[name]
    n_max = max(len(r[2]) for r in rows)
    sheet = Image.new('RGBA', (CELL * n_max, CELL * len(rows)), (0, 0, 0, 0))
    holds = {}
    for r, (row, source, frames, *_) in enumerate(rows):
        if source.endswith('.png'):
            strip = armor_frames(os.path.join(RES, source))
            images = [strip[i] for i in frames]
        else:
            images = [frame(source, i) for i in frames]
        dy = FOOT - images[0].getbbox()[3]                         # 줄 첫 장의 발을 FOOT 에 맞춘다
        if (name, row) in HOLD:
            holds[row] = [None if h is None else [h[0], h[1] + dy] for h in (HOLD[(name, row)][i] for i in frames)]
        for c, im in enumerate(images):
            box = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
            frame_dy = FOOT - im.getbbox()[3] if row == 'down' else dy
            box.paste(im, (0, frame_dy), im)
            sheet.alpha_composite(box, (c * CELL, r * CELL))
    idle = frame(rows[0][1], rows[0][2][0]).getbbox()
    meta = dict(cell=CELL, foot=FOOT, height=idle[3] - idle[1], rows=[[r[0], len(r[2])] for r in rows],
                ox={r[0]: r[3] for r in rows if len(r) > 3},   # 그 줄의 그림이 오른쪽으로 밀린 픽셀
                hold=holds)                                      # 돌을 쥔 손 위치 (칸 안 픽셀, 아래 채움)
    os.makedirs(OUT, exist_ok=True)
    sheet.save(os.path.join(OUT, name + '.png'))
    if name == 'armor':
        build_armor_damage(name, sheet)
    with open(os.path.join(OUT, name + '_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    print(f'saved boss/{name}.png', sheet.size, meta['height'])


if __name__ == '__main__':
    for n in BOSSES:
        build(n)
    os.makedirs(OUT, exist_ok=True)
    for out, src in COLOSSAL.items():
        shutil.copy(os.path.join(RES, src), os.path.join(OUT, out))
        print('saved boss/' + out)
