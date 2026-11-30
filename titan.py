"""주인공 거인화 스킬 (강화 카드 '거인화 (E)' 로 얻는다).

E 를 누르면: 주인공이 손을 깨문다 (BITE_TIME) → 눈에서 노란 빛, 몸 둘레에 작은 번개, 화면이 금빛으로 물든다 (CHARGE_TIME)
→ 하늘에서 굵은 번개 기둥이 내리꽂히고 증기가 폭발하듯 뿜어지며, 그 속에서 거인이 서서히 드러난다 (REVEAL_TIME)
→ 포효 (ROAR_TIME) → TITAN_TIME 동안 거인으로 싸운다 → 김을 뿜으며 풀리고 주인공이 목덜미 높이에서 떨어져 나온다.
다시 쓰려면 풀린 뒤 TITAN_CD 를 기다린다.

거인 조작: 마우스 쪽으로 1층 땅을 걷는다 (멀면 달린다). Q 주먹, W 발차기.
거인인 동안 주인공은 다치지 않는다.
"""
import json
import math
import random

import camera
import effect
import play_mode
import render
import ripple
from config import *

BITE_TIME = 0.9          # 손을 깨무는 시간 (주인공 그림 8장)
CHARGE_TIME = 0.8        # 깨문 뒤 눈에서 빛이 나고 번개가 튀며 기를 모으는 시간
REVEAL_TIME = 0.7        # 번개·증기 속에서 거인이 드러나는 시간
ROAR_TIME = 2.0          # 드러난 거인이 포효하는 시간 (드러나는 시간 포함, 이동·공격 못 함)
GOLD = (255, 214, 120)   # 거인화 빛 색
DUSK = (24, 30, 12)      # 번개 칠 때 배경을 누르는 어두운 누런 초록 (번개가 돋보이게)
TINT = [0.0, 0.0]        # 화면을 어둡게 누르는 진하기: [지금 0~255, 초당 옅어지는 양]
BOLTS = []               # 어두운 화면 위에 그리는 번개 (effect.Lightning)
STEAM = []               # 어두운 화면 위에 그리는 폭발 증기 (effect.Puff). 어둡게 눌리지 않고 밝게 보인다
TITAN_TIME = 20.0        # 거인으로 있는 시간
TITAN_CD = 30.0          # 풀린 뒤 다시 쓰기까지
NAPE_H = BOSS_NAPE_H['smart']   # 키는 여성형 거인과 같다 (목덜미 높이로 맞춘다)
WALK_SPEED = 170.0
RUN_SPEED = 340.0
RUN_FAR = 420.0          # 마우스가 이만큼 멀면 달린다
STOP_NEAR = 40.0         # 마우스가 이만큼 가까우면 멈춰 선다
# 공격: (전체 시간, 맞는 시점 0~1, 앞쪽 거리(키 배율), 닿는 층 아래~위 (0 = 1층), 일반 거인 피해 배율, 보스 피해 비율)
# 발차기는 1~3층에 선 거인, 주먹은 그 위 4층부터
ATTACKS = {
    'punch': (0.62, 0.55, 0.62, (3, FLOORS - 1), 2.0, 0.07),
    'kick':  (0.70, 0.55, 0.58, (0, 2), 2.0, 0.06),
}


class Sheet:
    def __init__(self, name):
        with open(f'resource/{name}_meta.json') as f:
            self.meta = json.load(f)
        self.img = render.image(name + '.png', pixel=True)

        self.cell = self.meta['cell']
        self.rows = [r for r, _ in self.meta['rows']]
        self.frames = dict(self.meta['rows'])
        self.h = self.meta['height']
        walk = self.meta['nape']['walk']
        self.walk_nape = sum(dy for _, dy in walk) / len(walk) / self.h


class Titan:
    """거인이 된 주인공. 1층 땅 위를 걷고 Q·W 로 친다"""
    sheet = None

    def __init__(self, x, face):
        if Titan.sheet is None:
            Titan.sheet = Sheet('hero_titan')
        self.x, self.y = x, float(LANE_Y[0])
        self.face = face
        self.size = NAPE_H / self.sheet.walk_nape
        self.scale = self.size / self.sheet.h
        self.state, self.state_t = 'roar', ROAR_TIME
        self.age = 0.0                   # 나타난 뒤 지난 시간 (드러나기·포효 연출)
        self.roared = False
        self.steam_t = 0.0
        self.left = TITAN_TIME
        self.step = 0.0
        self.running = False
        self.struck = False

    # ---------------------------------------------- 조작
    def attack(self, kind):
        if self.state != 'move':
            return
        self.state, self.state_t, self.struck = kind, ATTACKS[kind][0], False

    def update(self, dt, target_x):
        self.left -= dt
        self.state_t -= dt
        self.age += dt
        if self.state == 'roar':
            self.steam_t -= dt
            if self.steam_t <= 0:                       # 포효하는 동안 몸 여기저기서 김이 풍성하게 뿜어진다
                self.steam_t = 0.03
                for _ in range(2):
                    effect.steam(self.x + random.uniform(-self.size * 0.2, self.size * 0.2),
                                 self.y + self.size * random.uniform(0.1, 1.0), 1, 30, (240, 234, 224),
                                 random.uniform(130, 240))
            if not self.roared and self.age >= REVEAL_TIME:
                self.roared = True                      # 다 드러나서 포효: 화면이 울리고 충격파가 퍼진다
                camera.shake(ROAR_TIME - REVEAL_TIME, 16.0)
                hx, hy = self.x, self.y + self.size * 0.92
                for i in range(3):
                    ripple.add(hx, hy, 1600 + i * 150, 1.4, 18.0 - i * 4, 100.0, i * 0.3)
            if self.state_t <= 0:
                self.state = 'move'
            return
        if self.state in ATTACKS:
            total, at = ATTACKS[self.state][:2]
            if not self.struck and total - self.state_t >= total * at:
                self.struck = True
                self.hit(self.state)
            if self.state_t <= 0:
                self.state = 'move'
            return
        dx = target_x - self.x
        if abs(dx) < STOP_NEAR:
            self.running = False
            return
        self.face = 1 if dx > 0 else -1
        self.running = abs(dx) > RUN_FAR
        speed = RUN_SPEED if self.running else WALK_SPEED
        d = min(abs(dx), speed * dt)
        before = self.step
        self.x = max(WALL_X + 120.0, min(FORTRESS_X - 60.0, self.x + self.face * d))
        self.step += d
        stride = self.size * 0.22
        if int(self.step / stride) != int(before / stride):          # 발을 디딜 때마다 땅이 울린다
            camera.shake(0.18, 9.0 if self.running else 6.0)

    def hit(self, kind):
        """주먹·발차기가 닿는 자리의 거인을 친다. 일반 거인은 거의 한 방, 보스는 조금씩"""
        _, _, front, (lo, hi), mult, boss_rate = ATTACKS[kind]
        reach = self.size * front
        camera.shake(0.3, 14.0)
        landed = False
        for g in play_mode.giants():
            if not g.alive():
                continue
            rel = (g.x - self.x) * self.face
            if not (-g.size * 0.1 < rel < reach + g.size * 0.15):
                continue
            floor = max(0, min(FLOORS - 1, round((g.y - LANE_BASE) / LANE_GAP)))   # 거인이 선 층
            if g.kind != 'armor_boss' and not lo <= floor <= hi:
                continue
            dmg = g.max_hp * boss_rate if g.boss else g.max_hp * mult
            before = g.hp
            dealt, killed = g.hit('raw', dmg)
            dealt = min(dealt, before)                      # 보이는 숫자는 실제로 깎인 체력만큼
            g.flinch(self.face, True)
            hx, hy = g.x - self.face * g.size * 0.1, g.y + g.size * 0.5
            effect.add(effect.Spark(hx, hy, (255, 240, 220)))
            effect.steam(hx, hy, 4, 40, (225, 215, 205), 60)
            effect.damage_number(hx, hy + 50, dealt, False, 30)
            landed = True
        if landed:
            play_mode.hitstop = max(play_mode.hitstop, 0.1)
            camera.shake(0.4, 18.0)

    # ---------------------------------------------- 그리기
    def frame(self):
        if self.state == 'roar':
            n = self.sheet.frames['roar']
            return 'roar', min(n - 1, int((ROAR_TIME - self.state_t) / ROAR_TIME * n))
        if self.state in ATTACKS:
            total = ATTACKS[self.state][0]
            n = self.sheet.frames[self.state]
            return self.state, min(n - 1, int((total - self.state_t) / total * n))
        row = 'run' if self.running else 'walk'
        n = self.sheet.frames[row]
        return row, int(self.step / (self.size * (0.055 if self.running else 0.04))) % n

    def nape(self):
        return self.x - self.face * self.size * 0.05, self.y + NAPE_H

    def draw(self):
        sh = self.sheet
        row, fr = self.frame()
        r = sh.rows.index(row)
        sx, sy = camera.to_screen(self.x, self.y)
        w = sh.cell * self.scale
        sh.img.opacify(min(1.0, self.age / REVEAL_TIME))     # 증기 속에서 서서히 드러난다
        sh.img.clip_composite_draw(fr * sh.cell, (len(sh.rows) - 1 - r) * sh.cell, sh.cell, sh.cell, 0,
                                   'h' if self.face > 0 else '', sx, sy + (sh.cell / 2 - sh.meta['base']) * self.scale, w, w)
        sh.img.opacify(1.0)


# ------------------------------------------------ 주인공 쪽에서 부르는 것
BITE = [None, None]      # 손 깨무는 그림, 그 하얀 실루엣판            # 손 깨무는 그림 띠 (resource/hero_bite.png, 172 칸 8장)
BITE_CELL, BITE_N = 172, 8


def draw_bite(p, t, look=None):
    """손을 깨무는 주인공 (오른쪽을 보는 그림. 왼쪽을 보면 뒤집는다).
    look: None 보통 / 'black' 검은 실루엣 / 'white' 하얀 실루엣 (번개 맞은 듯 번쩍)"""
    if BITE[0] is None:
        BITE[0] = render.image('hero_bite.png', pixel=True)
        BITE[1] = render.image('hero_bite_white.png', pixel=True)
    fr = min(BITE_N - 1, int(t / BITE_TIME * BITE_N))
    sh = p.sheet                         # 손 깨무는 그림은 주인공 시트와 같은 칸 크기로 그린다
    size = sh.draw
    sx, sy = camera.to_screen(p.x, p.y)
    h = (sh.cell / 2 - sh.base) * size / sh.cell
    img = BITE[1] if look == 'white' else BITE[0]
    if look == 'black':
        render.tint(img, (0, 0, 0), 1.0)
    img.clip_composite_draw(fr * BITE_CELL, 0, BITE_CELL, BITE_CELL, 0, '' if p.face > 0 else 'h',
                            sx, sy + h, size, size)
    if look == 'black':
        render.untint(img)


GLOW = [None]


def charge(p, t, dt):
    """깨문 뒤 기를 모은다: 몸 둘레에 작은 번개가 튀고, 화면이 점점 금빛으로 물들며 흔들린다"""
    TINT[0], TINT[1] = max(TINT[0], 110 * t / CHARGE_TIME), 0.0
    camera.shake(0.1, 3 + 8 * t / CHARGE_TIME)
    k = t / CHARGE_TIME
    for _ in range(2):                                   # 번개 맞은 듯 몸 둘레를 넓게 감싸는 뭉툭한 번개
        effect.add(effect.Aura(p.x, p.y + 30, 40 + 90 * k))


def draw_charge(p, t):
    """손을 깨문 주인공 (마지막 장) 과 눈에서 번쩍이는 노란 빛"""
    flick = int(t / 0.06) % 3                          # 번개 맞은 듯 보통 → 검은 → 하얀 실루엣으로 번쩍인다
    draw_bite(p, BITE_TIME, (None, 'black', 'white')[flick])
    if GLOW[0] is None:
        GLOW[0] = render.image('puff.png')
    k = t / CHARGE_TIME
    ex, ey = camera.to_screen(p.x + p.face * HERO_HEIGHT * 0.06, p.y + HERO_HEIGHT * 0.86)
    pulse = 0.75 + 0.25 * math.sin(t * 40)
    for r, a in ((70 + 90 * k, 0.35), (34 + 30 * k, 0.7), (14, 1.0)):
        render.tint(GLOW[0], (255, 236, 130), a * pulse)
        GLOW[0].draw(ex, ey, r * 1.6, r)                  # 옆으로 길게 번지는 눈빛
    render.untint(GLOW[0])


def transform_fx(x, y):
    """번개 기둥이 내리꽂히고 증기가 폭발하듯 뿜어진다. 화면이 금빛으로 번쩍이며 오래 흔들린다"""
    BOLTS.append(effect.RisingBolt(x, y, 1.9))       # 주인공 둘레가 노란 빛 덩어리가 되고 하늘로 번개 가지가 뻗는다
    TINT[0], TINT[1] = 175.0, 70.0           # 배경을 어둡게 눌러 번개가 돋보이게 하고 천천히 밝아진다
    play_mode.flash_t = 0.12
    camera.shake(1.4, 24.0)
    for i in range(3):
        ripple.add(x, y + 220, 1500 + i * 150, 1.3, 20.0 - i * 5, 100.0, i * 0.25)
    for _ in range(70):                                 # 발밑에서 사방 위쪽으로 터져 나가는 증기 (불규칙한 구름 모양)
        a = random.uniform(-0.25, math.pi + 0.25)
        sp = random.uniform(60, 420) * random.uniform(0.5, 1.0)
        r0 = random.uniform(0, 90)
        inner = sp < 200                                # 가운데 증기는 번개 빛을 받아 금빛, 바깥은 하얗다
        col = random.choice(((255, 214, 120), (255, 226, 150), (250, 200, 100))) if inner else             random.choice(((245, 238, 225), (230, 222, 205), (238, 230, 210)))
        STEAM.append(effect.Puff(x + math.cos(a) * r0, y + 120 + abs(math.sin(a)) * r0, col,
                               random.uniform(200, 460), random.uniform(2.2, 3.6),
                               math.cos(a) * sp, math.sin(a) * sp, 0.85))


def update_overlay(dt):
    TINT[0] = max(0.0, TINT[0] - TINT[1] * dt)
    BOLTS[:] = [b for b in BOLTS if b.update(dt)]
    for p in STEAM:
        p.update(dt)
    STEAM[:] = [p for p in STEAM if p.t < p.life]


def draw_overlay():
    """거인화 때 배경을 어두운 누런 초록으로 누르고, 그 위에 번개를 밝게 그린다"""
    if TINT[0] > 0:
        render.rect(0, 0, SCREEN_W, SCREEN_H, DUSK, TINT[0])
        render.rect(0, 0, SCREEN_W, SCREEN_H, (170, 180, 40), TINT[0] * 0.3)   # 누런 초록빛 하늘
    if not STEAM and not BOLTS:
        return
    camera.world_scale()                 # 증기와 번개는 세상에 있는 것: 카메라 배율로 그린다
    for p in STEAM:
        p.draw()
    for b in BOLTS:
        b.draw()
    camera.screen_scale()


def release_fx(t):
    """거인화가 풀린다: 거인 몸에서 김이 크게 뿜어져 나온다"""
    for i in range(18):
        effect.steam(t.x + random.uniform(-t.size * 0.12, t.size * 0.12), t.y + t.size * random.uniform(0.1, 0.9),
                     2, 50, (238, 232, 222), random.uniform(90, 170))
    camera.shake(0.4, 10.0)
