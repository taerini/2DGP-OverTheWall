import math
import random

import camera
import effect
import game_world
import map_data
import play_mode
import render
import sound
from config import *


_rock_meta = None


def rock_meta():
    """바위 시트 정보 (tools/make_rocks.py)"""
    global _rock_meta
    if _rock_meta is None:
        import json
        with open('resource/rock_meta.json') as f:
            _rock_meta = json.load(f)
    return _rock_meta


class ThunderSpear:
    """클릭한 지점까지 곧게 날아가서 한 번 폭발한다."""

    def __init__(self, x, y, tx, ty, on_impact):
        self.x, self.y = x, y
        self.tx, self.ty = tx, ty
        self.on_impact = on_impact
        distance = max(1.0, math.hypot(tx - x, ty - y))
        self.ux, self.uy = (tx - x) / distance, (ty - y) / distance
        self.marker = render.image('ring_dash.png')
        self.image = render.image('thunder_spear.png', pixel=True)

    def update(self, dt):
        step = ARMOR_SPEAR_SPEED * dt
        if math.hypot(self.tx - self.x, self.ty - self.y) > step:
            self.x += self.ux * step
            self.y += self.uy * step
            return
        game_world.remove_object(self)
        effect.thunder_spear_blast(self.tx, self.ty)
        sound.sfx_at('thunder_spear_blast', self.tx)
        if camera.visible(self.tx, self.tx, margin=100):
            camera.shake(*THUNDER_SPEAR_BLAST_SHAKE)
            play_mode.flash_t = max(play_mode.flash_t, 0.12)
            play_mode.hitstop = max(play_mode.hitstop, 0.10)
        self.on_impact(self.tx, self.ty)

    def draw(self):
        mx, my = camera.to_screen(self.tx, self.ty)
        render.tint(self.marker, (255, 195, 115), 0.8)
        self.marker.draw(mx, my, ARMOR_SPEAR_RADIUS * 2, ARMOR_SPEAR_RADIUS * 2)
        render.untint(self.marker)
        x, y = camera.to_screen(self.x, self.y)
        render.line(x - self.ux * 72, y - self.uy * 72, x, y, (255, 173, 95), 155)
        render.line(x - self.ux * 28, y - self.uy * 28, x, y, (255, 235, 190))
        angle = math.atan2(self.uy, self.ux)
        self.image.composite_draw(angle, '', x, y, THUNDER_SPEAR_DRAW_W,
                                  THUNDER_SPEAR_DRAW_W * self.image.h / self.image.w)


class RockBreak:
    """땅(발판)에 떨어진 바위가 부서지는 모습. 바위마다 따로 그린 8장을 한 번 돌리고 사라진다"""
    FPS = 14.0

    def __init__(self, x, y, kind, size):
        m = rock_meta()
        self.img = render.image('rock_break.png', pixel=True)
        self.x, self.y, self.kind = x, y, kind
        self.scale = size / m['break_rock_w'][kind]     # 날아온 바위 크기에 맞춘다
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.t * RockBreak.FPS >= rock_meta()['frames'] + 2:   # 마지막 장(잔해)을 잠깐 두고 사라진다
            game_world.remove_object(self)

    def draw(self):
        m = rock_meta()
        c = m['break']
        f = min(m['frames'] - 1, int(self.t * RockBreak.FPS))
        w = c * self.scale
        sx, sy = camera.to_screen(self.x, self.y)
        self.img.clip_draw(f * c, (m['count'] - 1 - self.kind) * c, c, c,
                           sx, sy - m['break_base'] * self.scale + w / 2, w, w)


def rock_target(player):
    mates = [ally for ally in play_mode.allies() if camera.visible(ally.x, ally.x, margin=0)]
    if mates and random.random() < BEAST_ROCK_ALLY_CHANCE:
        return random.choice(mates)
    return player


def rock_landing_lane(x, preferred=None):
    lanes = [i for i in range(FLOORS) if map_data.segment_at(i, x)]
    return random.choice(lanes) if preferred is None else min(lanes, key=lambda i: abs(i - preferred))


class Rock:
    """돌 던지는 거인의 돌. 정해진 시간에 목표 지점에 닿도록 포물선으로 난다. 바위 5종 중 하나가 돌며 날아가 떨어진 곳에서 부서진다"""
    FLIGHT = 1.0
    SPLASH = 46.0

    def __init__(self, x, y, tx, ty, ground_only=False, size=20.0, glide=None, flight=None, lane=None,
                 *, hit_allies=False):
        self.blink = 0.0                 # 떨어질 자리 표시가 깜빡이는 진행 (갈수록 빨라진다)
        self.lane = lane                 # 노린 층: 주면 다른 발판은 지나쳐 이 층(빨간 표시 자리)에서만 부서진다
        self.flight = flight or Rock.FLIGHT   # 목표에 닿는 시간 (멀리서 날아오는 바위는 조금 길게)
        # glide=(날아가는 시간, 꼭대기 높이): 등장 연출의 바위. 가로로 일정하게, 세로로 중력을 받는 포물선으로 멀리 난다
        self.glide = glide
        self.lead = False                # 등장 연출에서 카메라가 따라가는 바위
        self.x0, self.y0 = x, y
        self.size = size                 # 그림 지름 (등장 연출의 바위는 짐승 손에 맞게 크게)
        self.img = render.image('rock.png', pixel=True)
        self.kind = random.randrange(rock_meta()['count'])
        self.spin = random.choice((-1, 1)) * random.uniform(3.0, 6.0)   # 날아가며 도는 빠르기 (라디안/초)
        self.floor_y = LANE_Y[0]         # 떨어진 자리 높이 (부서지는 그림을 이 높이에 둔다)
        self.ground_only = ground_only   # 발판에 막히지 않고 땅까지 날아간다 (등장 연출: 바위가 날아가는 모습을 끝까지 보여 준다)
        self.x, self.y = x, y
        self.vx = (tx - x) / self.flight
        self.vy = (ty - y) / self.flight + 0.5 * GRAVITY * self.flight
        self.t = 0.0
        self.tx, self.ty = tx, ty
        self.mark = render.image('dot.png')
        self.warning = None if glide else render.image('rock_warning.png', pixel=True)
        self.checked_allies = set() if hit_allies else None
        if glide:
            T, top = glide
            top = max(top, y + 1, ty + 1)
            a, b = math.sqrt(2 * (top - y)), math.sqrt(2 * (top - ty))
            self.g = ((a + b) / T) ** 2               # 꼭대기가 top 이고 T 초 뒤 목표에 닿는 중력
            self.vx = (tx - x) / T
            self.vy = a * math.sqrt(self.g)

    def update(self, dt):
        self.t += dt
        k = min(1.0, self.t / (self.glide[0] if self.glide else self.flight))
        self.blink += dt * (MARK_BLINK[0] + (MARK_BLINK[1] - MARK_BLINK[0]) * k * k)   # 떨어질 때가 가까울수록 빨리 깜빡인다
        if self.glide:
            t = min(self.t, self.glide[0])
            self.x = self.x0 + self.vx * t
            self.y = self.y0 + self.vy * t - 0.5 * self.g * t * t
            if self.t >= self.glide[0]:
                self.floor_y = self.ty
                self.crash()
            return
        y_prev = self.y
        self.vy -= GRAVITY * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        p = play_mode.player
        px, py = p.center()
        if math.hypot(px - self.x, py - self.y) < 22:
            p.hurt(self.x, 2)
            self.try_hit_ally(Rock.SPLASH)
            self.crash()
            return
        if self.try_hit_ally(22):
            self.crash()
            return
        if self.lane is not None:
            landed = self.vy < 0 and self.y <= LANE_Y[self.lane]
            if landed:
                self.floor_y = LANE_Y[self.lane]
        elif self.ground_only:
            landed = self.vy < 0 and self.y <= LANE_Y[0]
        else:
            lane = map_data.landing_lane(self.x, y_prev, self.y) if self.vy < 0 else None
            landed = lane is not None
            if landed:
                self.floor_y = LANE_Y[lane]
        if landed or self.t > 3:
            # 떨어진 자리 근처도 맞는다
            if math.hypot(px - self.x, py - self.y) < Rock.SPLASH:
                p.hurt(self.x, 2)
            self.try_hit_ally(Rock.SPLASH)
            self.crash()

    def try_hit_ally(self, radius):
        if self.checked_allies is None:
            return False
        hit = False
        for ally in play_mode.allies():
            ax, ay = ally.center()
            if ally in self.checked_allies or math.hypot(ax - self.x, ay - self.y) >= radius:
                continue
            self.checked_allies.add(ally)
            if random.random() < BEAST_ROCK_ALLY_CHANCE:
                ally.hurt(self.x, 2)
                hit = True
        return hit

    def crash(self):
        game_world.add_object(RockBreak(self.x, self.floor_y if self.y <= self.floor_y + self.size else self.y - self.size / 2,
                                        self.kind, self.size), LAYER_EFFECT)
        game_world.remove_object(self)

    def draw(self):
        # 떨어질 자리: 깜빡이다가 갈수록 빨라지고, 바위가 떨어진다
        mx, my = camera.to_screen(self.tx, self.ty)
        on = 0.5 + 0.5 * math.cos(2 * math.pi * self.blink)
        render.tint(self.mark, DANGER, 0.15 + 0.7 * on)
        self.mark.draw(mx, my, Rock.SPLASH * 2, Rock.SPLASH * 2)
        render.untint(self.mark)
        if self.warning is not None:
            height = ROCK_WARNING_HEIGHT
            width = height * self.warning.w / self.warning.h
            self.warning.opacify(0.62 + 0.38 * on)
            self.warning.draw(mx, my + ROCK_WARNING_OFFSET + height / 2, width, height)
            self.warning.opacify(1.0)
        sx, sy = camera.to_screen(self.x, self.y)
        m = rock_meta()
        c = m['rock']
        w = c * self.size / m['rock_w'][self.kind]     # 바위 폭이 size 가 되게
        self.img.clip_composite_draw(self.kind * c, 0, c, c, self.t * self.spin, '', sx, sy, w, w)


class Seed:
    """수박 거인이 뱉는 수박씨. 입 높이(노린 층)를 따라 가로로 곧게 빠르게 난다."""
    SPEED = 980.0
    RANGE = 1300.0
    HIT_R = 20.0

    def __init__(self, x, y, d):
        self.img = render.image('dot.png')
        self.x, self.y = x, y
        self.vx = d * Seed.SPEED
        self.vy = random.uniform(-25, 25)          # 살짝씩 흩어진다
        self.left = Seed.RANGE
        self.spin = random.uniform(0, 6.28)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.spin += 18 * dt
        self.left -= Seed.SPEED * dt
        p = play_mode.player
        px, py = p.center()
        if not p.dead and abs(px - self.x) < Seed.HIT_R and abs(py - self.y) < Seed.HIT_R + 8:
            p.hurt(self.x, 1)
            self.pop()
            return
        for a in play_mode.allies():
            ax, ay = a.center()
            if abs(ax - self.x) < Seed.HIT_R and abs(ay - self.y) < Seed.HIT_R + 8:
                a.hurt(self.x)
                self.pop()
                return
        if self.left <= 0:
            game_world.remove_object(self)

    def pop(self):
        effect.burst(self.x, self.y, 4, (60, 40, 32), 12, 90)
        game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        d = 1 if self.vx > 0 else -1
        # 지나온 쪽으로 옅은 꼬리
        for k in (1, 2, 3):
            render.rect(sx - d * (8 + k * 10) - 4, sy - 2, sx - d * (8 + k * 10) + 4, sy + 2, (255, 240, 225), 150 - 40 * k)
        # 픽셀 수박씨: 돌면서 세운 모양 / 눕힌 모양이 번갈아 나온다 (눕힌 모양은 뾰족한 쪽이 날아가는 쪽)
        rows = SEED if int(self.spin / 1.2) % 2 == 0 else (SEED_SIDE if d < 0 else [r[::-1] for r in SEED_SIDE])
        u = 3
        render.pixel_map(rows, sx - len(rows[0]) * u / 2, sy - len(rows) * u / 2, u, SEED_COLORS)


# 수박씨: 한쪽이 뾰족한 검은 씨, 가운데에 동그란 반사 빛
SEED = ['...K...',
        '..KKK..',
        '.KKKKK.',
        '.KKKKK.',
        'KKKWWKK',
        'KKKWWKK',
        'KKKKKKK',
        '.KKKKK.',
        '..KKK..']
SEED_SIDE = [''.join(r[i] for r in SEED) for i in range(len(SEED[0]))]   # 눕힌 모양 (뾰족한 쪽이 왼쪽)
SEED_COLORS = {'K': (20, 16, 14), 'W': (236, 236, 240)}


FORT_BALL = 10.0        # 대포알이 요새에 주는 피해


class CannonBall:
    SPEED = 900.0

    def __init__(self, x, y, tx, ty, *, from_wall=False):
        self.img = render.image('wall_cannon_ball.png', pixel=True) if from_wall else render.image('dot.png')
        self.x, self.y = x, y
        d = math.hypot(tx - x, ty - y) or 1
        self.vx, self.vy = (tx - x) / d * CannonBall.SPEED, (ty - y) / d * CannonBall.SPEED
        self.left = d
        self.from_wall = from_wall

    def update(self, dt):
        step = CannonBall.SPEED * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.left -= step
        if self.left <= 0:
            effect.burst(self.x, self.y, 8, (255, 170, 90), 26, 140)
            for g in play_mode.giants():
                if g.alive():
                    l, b, r, t = g.get_bb()
                    px, py = max(l, min(r, self.x)), max(b, min(t, self.y))
                    if math.hypot(px - self.x, py - self.y) < 50:
                        if self.from_wall:
                            g.hit_wall_cannon()
                        else:
                            g.hit('raw', 55 * play_mode.player.blade)
            if self.x >= FORTRESS_X - 30:
                play_mode.fortress.damage(FORT_BALL * play_mode.player.blade, self.x, self.y)
            game_world.remove_object(self)

    def draw(self):
        sx, sy = camera.to_screen(self.x, self.y)
        if self.from_wall:
            self.img.draw(sx, sy)
            return
        render.tint(self.img, (255, 200, 140))
        self.img.draw(sx, sy, 14, 14)
        render.untint(self.img)
