import math
import random

import camera
import game_world
import render
from config import LAYER_EFFECT, SCREEN_H, SCREEN_W, THUNDER_SPEAR_BLAST_RADIUS


class Puff:
    """김·연기·폭발. 커지면서 사라진다."""

    def __init__(self, x, y, color=(235, 235, 235), size=30, life=1.0, vx=0.0, vy=30.0, alpha=0.7, grow=0.9):
        self.img = render.image('puff.png')
        self.grow = grow                # 사라질 때까지 커지는 정도 (클수록 화면 쪽으로 다가오는 것처럼 보인다)
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.color, self.size, self.life, self.alpha = color, size, life, alpha
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        s = self.size * (0.6 + self.grow * k)
        sx, sy = camera.to_screen(self.x, self.y)
        render.tint(self.img, self.color, self.alpha * (1 - k))
        self.img.draw(sx, sy, s, s)
        render.untint(self.img)


class Wind:
    """픽셀 바람 덩어리 (resource/wind_px.png, tools/make_wind_px.py). 날아가며 느려지고, 흩어지는 단계 그림으로 바뀐다."""
    CELL_W, CELL_H, FRAMES, SIZES = 44, 20, 4, 4
    SCALE = 3                       # 배경 그림과 같은 픽셀 크기

    def __init__(self, x, y, vx, size, life=0.6, vy=0.0):
        self.img = render.image('wind_px.png', pixel=True)
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.size = max(0, min(self.SIZES - 1, size))
        self.life = life
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= max(0.0, 1 - 2.2 * dt)     # 공기 저항으로 점점 느려진다
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        f = min(self.FRAMES - 1, int(k * self.FRAMES))
        cw, ch = self.CELL_W, self.CELL_H
        sx, sy = camera.to_screen(self.x, self.y)
        self.img.clip_composite_draw(f * cw, (self.SIZES - 1 - self.size) * ch, cw, ch, 0,
                                     '' if self.vx >= 0 else 'h', round(sx), round(sy),
                                     cw * self.SCALE, ch * self.SCALE)


def wind(x, y, d, n=1, sizes=(0, 1, 1, 2, 2, 3), speed=(420, 700), spread=26):
    """d 쪽으로 부는 바람 덩어리 n 개. 크기는 sizes 에서 고른다 (작은 것이 더 자주 나오게)"""
    for _ in range(n):
        game_world.add_object(Wind(x + random.uniform(-10, 10), y + random.uniform(-spread, spread),
                                   d * random.uniform(*speed), random.choice(sizes),
                                   random.uniform(0.45, 0.75), random.uniform(-20, 25)), LAYER_EFFECT)


def steam(x, y, n=6, spread=30, color=(240, 240, 240), size=34):
    for _ in range(n):
        game_world.add_object(Puff(x + random.uniform(-spread, spread), y + random.uniform(-spread / 2, spread / 2),
                                   color, random.uniform(size * 0.6, size * 1.2), random.uniform(0.9, 1.6),
                                   random.uniform(-15, 15), random.uniform(30, 70)), LAYER_EFFECT)


def burst(x, y, n=10, color=(255, 170, 80), size=40, speed=160):
    for _ in range(n):
        a = random.uniform(0, 6.28)
        v = random.uniform(speed * 0.3, speed)
        game_world.add_object(Puff(x, y, color, random.uniform(size * 0.5, size), random.uniform(0.4, 0.8),
                                   math.cos(a) * v, math.sin(a) * v, 0.9), LAYER_EFFECT)


class ThunderSpearBlast:
    """하얀 섬광, 찢어진 화염, 검은 잔연기가 이어지는 픽셀 폭발."""

    LIFE = 0.88

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.t = 0.0
        self.img = render.image('thunder_spear_blast.png', pixel=True)
        self.cell = self.img.h
        self.frames = self.img.w // self.cell
        self.flip = random.choice(('', 'h'))

    def update(self, dt):
        self.t += dt
        if self.t >= self.LIFE:
            game_world.remove_object(self)

    def draw(self):
        frame = min(self.frames - 1, int(self.t / self.LIFE * self.frames))
        size = THUNDER_SPEAR_BLAST_RADIUS * 2.1
        sx, sy = camera.to_screen(self.x, self.y)
        self.img.clip_composite_draw(frame * self.cell, 0, self.cell, self.cell,
                                     0, self.flip, round(sx), round(sy), size, size)


def thunder_spear_blast(x, y):
    add(ThunderSpearBlast(x, y))
    for direction in (0.45, 1.68, 2.75):
        add(Spray(x, y, direction, n=9, colors=((49, 31, 30), (133, 50, 32), (255, 150, 47))))


class ArmorShards:
    """부서진 갑옷 조각들이 타격점에서 튀어 오르고 떨어진다."""

    SHAPES = (
        ('.LL..', 'LLMM.', 'LMMMD', '.MDD.', '..D..'),
        ('..L..', '.LLM.', 'LMMDD', '.DD..'),
        ('.LLL.', 'LMMMD', '.MDDD', '..DD.'),
    )
    COLORS = {'L': (243, 218, 171), 'M': (168, 137, 102), 'D': (83, 58, 47)}
    LIFE = 0.73

    def __init__(self, x, y, side):
        self.t = 0.0
        self.pieces = []
        for i in range(14):
            vx = side * random.uniform(240, 660) if i < 9 else -side * random.uniform(130, 410)
            self.pieces.append([x + random.uniform(-13, 13), y + random.uniform(-12, 12),
                                vx, random.uniform(120, 460), random.randint(3, 5), self.SHAPES[i % 3]])

    def update(self, dt):
        self.t += dt
        if self.t >= self.LIFE:
            game_world.remove_object(self)
            return
        for piece in self.pieces:
            piece[0] += piece[2] * dt
            piece[1] += piece[3] * dt
            piece[3] -= 940 * dt

    def draw(self):
        a = 255 * min(1.0, (self.LIFE - self.t) / 0.29)
        for i, (x, y, _, _, size, shape) in enumerate(self.pieces):
            sx, sy = camera.to_screen(x, y)
            face = tuple(row[::-1] for row in shape) if (i + int(self.t * 17)) % 2 else shape
            render.pixel_map(face, sx - size * 2, sy - size * 2, size, self.COLORS, a)


class CannonFlash:
    """성 대포가 발사된 방향으로 짧게 뻗는 포구 화염."""

    def __init__(self, x, y, angle, life):
        self.img = render.image('wall_cannon_flash.png', pixel=True)
        self.x, self.y = x + math.cos(angle) * 18, y + math.sin(angle) * 18
        self.angle, self.life, self.remaining = angle, life, life

    def update(self, dt):
        self.remaining -= dt
        if self.remaining <= 0:
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        self.img.opacify(self.remaining / self.life)
        self.img.composite_draw(self.angle, '', sx, sy)
        self.img.opacify(1.0)


class Spark:
    def __init__(self, x, y, color=(255, 255, 255)):
        self.img = render.image('dot.png')
        self.parts = []
        for _ in range(8):
            a = random.uniform(0, 6.28)
            v = random.uniform(80, 240)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v])
        self.color = color
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] -= 500 * dt
        if self.t > 0.4:
            game_world.remove_object(self)

    def draw(self):
        render.tint(self.img, self.color, 1 - self.t / 0.4)
        for x, y, _, _ in self.parts:
            sx, sy = camera.to_screen(x, y)
            self.img.draw(sx, sy, 6, 6)
        render.untint(self.img)


class Slash:
    """베기 궤적. 주인공을 따라다닌다."""

    def __init__(self, owner, kind, face, size, dy=0.0, life=0.22):
        self.img = render.image({'Q': 'arc_q.png', 'W': 'arc_w.png', 'E': 'arc_e.png'}[kind])
        self.owner, self.kind, self.face, self.size, self.dy = owner, kind, face, size, dy
        self.life = life
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        sx, sy = camera.to_screen(self.owner.x, self.owner.y + self.dy)
        self.img.opacify(1 - k * k)
        if self.kind == 'E':
            self.img.composite_draw(-k * 6.0, '', sx, sy, self.size, self.size)
        else:
            self.img.composite_draw(0, '' if self.face > 0 else 'h', sx + self.face * self.size * 0.15, sy,
                                    self.size, self.size)
        self.img.opacify(1.0)


class FloatText:
    def __init__(self, x, y, s, color=(255, 255, 255), size=16):
        self.x, self.y, self.s, self.color, self.size = x, y, s, color, size
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        self.y += 30 * dt
        if self.t > 0.9:
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        render.text(self.s, sx, sy, self.size, self.color, 'center', alpha=1 - self.t / 0.9)


class Ring:
    """퍼지는 원 (폭발 범위 표시)"""

    def __init__(self, x, y, radius, color=(255, 200, 150), life=0.5):
        self.img = render.image('ring.png')
        self.x, self.y, self.radius, self.color, self.life = x, y, radius, color, life
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        r = self.radius * (0.3 + 0.7 * k) * 2.1
        sx, sy = camera.to_screen(self.x, self.y)
        render.tint(self.img, self.color, 1 - k)
        self.img.draw(sx, sy, r, r)
        render.untint(self.img)


class Lightning:
    """거인화 번개: 하늘에서 땅(x, y)까지 가늘고 들쭉날쭉한 줄기. 가운데는 하얗게, 둘레는 금빛으로 부드럽게 번진다.
    깜빡이며 모양이 조금씩 바뀐다. 어둡게 누른 화면 위에 그려야 돋보인다 (titan.draw_overlay)"""

    def __init__(self, x, y, life=1.4, strands=1, thick=1.0, delay=0.0, branches=5):
        self.x, self.y = x, y
        self.life, self.strands, self.thick, self.branches = life, strands, thick, branches
        self.t = -delay                    # delay 뒤에 내리꽂힌다
        self.redraw_t = 0.0
        self.glow = render.image('puff.png')
        self.make()

    def make(self):
        top = self.y + camera.view_h() + 120
        self.paths = []
        for s in range(self.strands):
            pts, y, x = [], top, self.x + random.uniform(-8, 8)
            while y > self.y:
                pts.append((x, y))
                y -= random.uniform(14, 30)
                x = self.x + (x - self.x) * 0.55 + random.uniform(-16, 16) * (1 + 0.6 * s)
            pts.append((self.x + random.uniform(-4, 4), self.y))
            self.paths.append((pts, 1.0 if s == 0 else 0.55))
            for _ in range(self.branches if s == 0 else self.branches // 2):   # 곁가지
                k = random.randrange(2, len(pts) - 3)
                bx, by = pts[k]
                br, d = [(bx, by)], random.choice((-1, 1))
                for _ in range(random.randint(2, 5)):
                    bx += d * random.uniform(8, 26)
                    by -= random.uniform(10, 28)
                    br.append((bx, by))
                self.paths.append((br, 0.4))

    def update(self, dt):
        self.t += dt
        self.redraw_t -= dt
        if self.redraw_t <= 0:            # 깜빡이며 모양이 조금씩 바뀐다
            self.redraw_t = 0.07
            self.make()
        return self.t < self.life

    def draw(self):
        if self.t < 0:
            return
        k = self.t / self.life
        a = (1 - k) ** 0.6 * (0.75 + 0.25 * random.random())
        sx, sy = camera.to_screen(self.x, self.y)
        th = self.thick
        main = [camera.to_screen(px, py) for px, py in self.paths[0][0]]
        # 줄기를 따라 부드러운 금빛 번짐
        for i, (px, py) in enumerate(main[::2]):
            render.tint(self.glow, (255, 220, 120), a * 0.28)
            self.glow.draw(px, py, 150 * th, 150 * th)
        for r, aa in ((480, 0.3), (260, 0.5), (130, 0.85)):     # 땅에 닿은 자리의 빛
            render.tint(self.glow, (255, 236, 170), a * aa)
            self.glow.draw(sx, sy + r * 0.12, r * th, r * 0.6 * th)
        render.untint(self.glow)
        # 굵은 줄기: 하얀 심(3px) 바깥으로 노란빛·주황빛 테두리 (줄기 너비 약 11px). 곁가지는 가늘게
        main_band = [(o, (255, 255, 248), 1.0) for o in (-1, 0, 1)] +                     [(o, (255, 238, 170), 0.85) for o in (-3, -2, 2, 3)] +                     [(o, (255, 196, 90), 0.4) for o in (-5, -4, 4, 5)]
        side_band = [(o, (255, 250, 225), 1.0) for o in (0, 1)] + [(o, (255, 210, 110), 0.5) for o in (-1, 2)]
        for pts, w in self.paths:
            sp = [camera.to_screen(px, py) for px, py in pts]
            band = main_band if w >= 1 else side_band
            for (x1, y1), (x2, y2) in zip(sp, sp[1:]):
                for o, col, aa in band:
                    render.line(x1 + o, y1, x2 + o, y2, col, 255 * a * aa * (1 if w >= 1 else 0.8))


def thick_bolt(points, width, col, core, a):
    """굵고 뭉툭한 번개 한 줄기: 바깥 노란빛 → 안쪽 흰 심 (width 는 바깥 두께 px)"""
    sp = [camera.to_screen(px, py) for px, py in points]
    for (x1, y1), (x2, y2) in zip(sp, sp[1:]):
        for o in range(-width, width + 1):
            inner = abs(o) <= max(1, width // 3)
            render.line(x1 + o, y1, x2 + o, y2, core if inner else col, a * (1.0 if inner else 0.7))


def jag(x, y, ang, length, step=(12, 24), wobble=0.5):
    pts, d = [(x, y)], 0.0
    while d < length:
        st = random.uniform(*step)
        d += st
        a = ang + random.uniform(-wobble, wobble)
        x += math.cos(a) * st
        y += math.sin(a) * st
        pts.append((x, y))
    return pts


class RisingBolt:
    """거인화 번개: 주인공 자리에서 하늘 끝까지 솟구치는 번개 줄기 (수직과 사선을 섞는다)와,
    번개 맞은 사람처럼 주인공 둘레를 넓게 감싸는 굵고 뭉툭한 번개 덩어리.
    깜빡일 때마다 모양이 바뀐다. 어둡게 누른 화면 위에 그린다 (titan.draw_overlay)"""

    def __init__(self, x, y, life=1.8, delay=0.0):
        self.x, self.y = x, y
        self.cy = y + 150
        self.life = life
        self.t = -delay
        self.redraw_t = 0.0
        self.glow = render.image('puff.png')
        self.make()

    def make(self):
        top = self.y + camera.view_h() + 200
        self.rise = []                                         # 하늘 끝까지 솟는 줄기들
        for ang in (90, 90 + random.uniform(10, 22), 90 - random.uniform(10, 22), 90 + random.uniform(25, 38),
                    90 - random.uniform(25, 38)):
            a = math.radians(ang)
            length = (top - self.cy) / max(0.35, math.sin(a))
            pts = jag(self.x + random.uniform(-20, 20), self.cy, a, length, (16, 30), 0.45)
            self.rise.append((pts, 1.0 if ang == 90 else 0.7))
            for _ in range(3):                                 # 곁가지
                k = random.randrange(2, len(pts) - 2)
                bx, by = pts[k]
                self.rise.append((jag(bx, by, a + random.choice((-1, 1)) * random.uniform(0.4, 0.9),
                                      random.uniform(60, 180), (10, 20), 0.6), 0.4))
        self.aura = []                                         # 주인공 둘레의 뭉툭한 번개 덩어리
        for _ in range(7):
            a = random.uniform(0, 2 * math.pi)
            r = random.uniform(40, 150)
            x, y = self.x + math.cos(a) * r * 0.6, self.cy - 60 + math.sin(a) * r
            self.aura.append(jag(x, y, a + random.uniform(-1.2, 1.2), random.uniform(60, 150), (10, 22), 0.9))

    def update(self, dt):
        self.t += dt
        self.redraw_t -= dt
        if self.redraw_t <= 0:            # 깜빡이며 모양이 바뀐다
            self.redraw_t = 0.06
            self.make()
        return self.t < self.life

    def draw(self):
        if self.t < 0:
            return
        k = self.t / self.life
        a = (1 - k) ** 0.6 * (0.8 + 0.2 * random.random())
        cx, cy = camera.to_screen(self.x, self.cy - 50)
        for r, col, aa in ((560, (230, 190, 50), 0.4), (340, (255, 205, 70), 0.6),
                           (200, (255, 226, 120), 0.85), (100, (255, 248, 210), 1.0)):
            render.tint(self.glow, col, a * aa)
            self.glow.draw(cx, cy, r, r * 1.1)
        render.untint(self.glow)
        for pts, w in self.rise:
            thick_bolt(pts, 3 if w >= 1 else (2 if w > 0.5 else 1), (255, 214, 100), (255, 255, 240), 255 * a * min(1.0, 0.4 + w))
        for pts in self.aura:
            thick_bolt(pts, 5, (255, 205, 80), (255, 252, 225), 255 * a)


class Aura:
    """기 모으기: 번개 맞은 사람처럼 주인공 둘레를 넓게 감싸는 굵고 뭉툭한 번개 (한 장면만 잠깐)"""

    def __init__(self, x, y, size, life=0.09):
        self.life, self.t = life, 0.0
        self.paths = []
        for _ in range(4):
            a = random.uniform(0, 2 * math.pi)
            r = random.uniform(10, size)
            self.paths.append(jag(x + math.cos(a) * r * 0.7, y + math.sin(a) * r, a + random.uniform(-1.2, 1.2),
                                  random.uniform(size * 0.5, size * 1.1), (6, 14), 1.0))

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        a = 255 * (1 - self.t / self.life)
        for pts in self.paths:
            thick_bolt(pts, 3, (255, 205, 80), (255, 252, 225), a)


class SparkArc:
    """몸 둘레에 튀는 작은 번개 (거인화 기 모으기)"""

    def __init__(self, x, y, r, life=0.14):
        self.life, self.t = life, 0.0
        a = random.uniform(0, 2 * math.pi)
        pts, d = [(x, y)], 0.0
        while d < r:
            d += random.uniform(6, 12)
            a += random.uniform(-0.7, 0.7)
            pts.append((x + math.cos(a) * d, y + math.sin(a) * d))
        self.pts = pts

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        a = 255 * (1 - self.t / self.life)
        sp = [camera.to_screen(px, py) for px, py in self.pts]
        for (x1, y1), (x2, y2) in zip(sp, sp[1:]):
            render.line(x1, y1, x2, y2, (255, 250, 220), a)
            render.line(x1 + 1, y1, x2 + 1, y2, (255, 210, 110), a * 0.6)


class PixelRing:
    """픽셀 점으로 된 원이 넓게 퍼지며 흐려진다 (포효 충격파). 배경과 같은 픽셀 크기로 끊어 그린다"""

    def __init__(self, x, y, r_max, life=1.2, delay=0.0, color=(235, 235, 232), u=4):
        self.x, self.y, self.r_max, self.life, self.delay = x, y, r_max, life, delay
        self.color, self.u = color, u
        self.t = -delay

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        if self.t <= 0:
            return
        k = self.t / self.life
        r = self.r_max * (1 - (1 - k) ** 3)              # 처음엔 빠르게, 끝에서 느리게 퍼진다
        a = 230 * (1 - k) ** 1.5
        cx, cy = camera.to_screen(self.x, self.y)
        u = self.u
        n = max(24, int(2 * math.pi * r / (u * 2.6)))
        for i in range(n):
            ang = 2 * math.pi * i / n
            px, py = cx + math.cos(ang) * r, cy + math.sin(ang) * r
            if -u < px < camera.view_w() + u and camera.bottom() - u < py < SCREEN_H + u:
                px, py = int(px // u) * u, int(py // u) * u    # 픽셀 격자에 맞춘다
                render.rect(px, py, px + u, py + u, self.color, a)


class Streak:
    """일섬: 목덜미를 가로지르는 긴 빛줄기. 순식간에 뻗고 가늘어지며 사라진다."""

    def __init__(self, x, y, angle, length, width, color=(150, 215, 255), life=0.22):
        self.img = render.image('streak.png')
        self.x, self.y, self.angle = x, y, angle
        self.length, self.width, self.color, self.life = length, width, color, life
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        grow = min(1.0, k / 0.25)
        thin = 1 - max(0.0, (k - 0.25) / 0.75)
        sx, sy = camera.to_screen(self.x, self.y)
        length = self.length * (0.4 + 0.6 * grow)
        render.tint(self.img, self.color, thin)
        self.img.composite_draw(self.angle, '', sx, sy, length * 1.1, self.width * 2.2 * thin + 2)
        render.tint(self.img, (255, 255, 255), thin)
        self.img.composite_draw(self.angle, '', sx, sy, length, self.width * thin + 1)
        render.untint(self.img)


class BigArc:
    """목덜미를 벨 때의 큰 베기 궤적"""

    def __init__(self, x, y, size, face, angle=0.0, life=0.26, glow=(140, 210, 255)):
        self.img = render.image('arc_q.png')
        self.x, self.y, self.size, self.face, self.angle, self.life = x, y, size, face, angle, life
        self.glow = glow                # 바깥 번짐 색 (거인 돌려차기는 붉게)
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.t >= self.life:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.life
        s = self.size * (0.75 + 0.45 * (1 - (1 - k) ** 3))
        sx, sy = camera.to_screen(self.x, self.y)
        flip = '' if self.face > 0 else 'h'
        render.tint(self.img, self.glow, (1 - k) * 0.9)
        self.img.composite_draw(self.angle * self.face, flip, sx, sy, s * 1.25, s * 1.25)
        render.tint(self.img, (255, 255, 255), 1 - k * k)
        self.img.composite_draw(self.angle * self.face, flip, sx, sy, s, s)
        render.untint(self.img)


class Spray:
    """베인 자리에서 튀는 핏빛 불꽃. dir 방향으로 쏠려 뿜어진다."""

    def __init__(self, x, y, direction, n=22, colors=((255, 90, 70), (255, 230, 220), (200, 40, 40))):
        self.img = render.image('dot.png')
        self.parts = []
        for _ in range(n):
            a = direction + random.uniform(-0.9, 0.9)
            v = random.uniform(150, 520)
            self.parts.append([x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(4, 10), random.choice(colors)])
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        for p in self.parts:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 1 - 3 * dt
            p[3] -= 900 * dt
        if self.t > 0.6:
            game_world.remove_object(self)

    def draw(self):
        a = 1 - self.t / 0.6
        for x, y, _, _, s, col in self.parts:
            sx, sy = camera.to_screen(x, y)
            render.tint(self.img, col, a)
            self.img.draw(sx, sy, s, s)
        render.untint(self.img)


class PixelNumber:
    """픽셀 글자 숫자. 처음 잠깐 한 칸 크게 나왔다가 제 크기로 돌아오고, 떠오르며 흐려진다.
    size 는 글씨 크기 정도. 픽셀 한 칸 크기 u = size / 12 로 정수로 끊는다."""
    LIFE = 0.9

    def __init__(self, x, y, s, color=(255, 236, 205), size=28, pop=True):
        self.x, self.y, self.s, self.color, self.size, self.pop = x, y, s, color, size, pop
        self.t = 0.0
        self.vx = random.uniform(-20, 20)

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += 40 * dt * max(0.0, 1 - self.t / 0.5)
        if self.t > self.LIFE:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / self.LIFE
        u = max(2, round(self.size / 12))
        if self.pop and self.t < 0.08:
            u += 1
        sx, sy = camera.to_screen(self.x, self.y)
        render.pixel_number(self.s, sx, sy, u, self.color, 255 * (1 - max(0.0, k - 0.6) / 0.4))


DAMAGE_SHOW = 137    # 피해 숫자를 보여 줄 때만 곱한다 (실제 체력 계산과는 상관없음)


def damage_number(x, y, dmg, crit, size):
    """튀어나오는 피해 숫자. 치명타는 더 크고 주황빛이다."""
    n = str(int(dmg * DAMAGE_SHOW))
    if crit:
        add(PixelNumber(x, y, n, (255, 180, 60), int(size * 1.4)))
    else:
        add(PixelNumber(x, y, n, (255, 236, 205), size))


def add(o):
    game_world.add_object(o, LAYER_EFFECT)
