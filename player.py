import json
import math
import random

import camera
import effect
import map_data
import play_mode
import render
import sound
import titan as titan_mod
from config import *
from giant import floor_of
from ride import Rider
from state_machine import StateMachine, wire_fire, arrive, fall, land, tornado

# 인물 그림 시트: 주인공(resource/hero/, tools/make_hero.py)과 동료(resource/<이름>/, tools/make_mates.py).
# 애니메이션풍 PixelLab 캐릭터. 줄 이름은 모두 같고 줄마다 장수가 다르다 (부드럽게 대부분 16장)
class Sheet:
    def __init__(self, name):
        with open(f'resource/{name}/{name}_meta.json') as f:
            meta = json.load(f)
        self.name = name
        self.cell, self.base = meta['cell'][0], meta['base']
        # 화면에 그리는 칸 크기: 서 있는 키가 HERO_HEIGHT 가 되게 (128px 그림이 정확히 절반쯤이어야 또렷하다)
        self.draw = self.cell * HERO_HEIGHT / meta['height'] * meta.get('scale', 1.0)
        if meta.get('half'):         # 동료: 키를 맞추지 않고 정확히 절반으로 그린다 (픽셀이 고르게 줄어 또렷하다)
            self.draw = self.cell / 2
        self.rows = [n for n, _ in meta['rows']]
        self.frames = {n: k for n, k in meta['rows']}   # air 는 앞 절반 상승, 뒤 절반 하강
        self.image = render.image(f'{name}/{name}.png')


_sheets = {}


def sheet(name):
    """같은 시트를 여러 번 불러오지 않도록 모아 둔다 (그림은 창을 연 뒤에 불러온다)"""
    if name not in _sheets:
        _sheets[name] = Sheet(name)
    return _sheets[name]


LAUNCH_CROUCH = 7       # launch 줄에서 웅크리는 장 수
LEAP_WIND = 6           # hit_slash 줄: 도약하며 칼을 뻗는 장 수 (그다음 장이 휘두르는 장)
LEAP_AIR = (2, 10)      # hit_slash 줄: 발이 떠 있는 장 (이 사이 포물선으로 띄운다, 10번에 착지)
AIR_RISE_V = 650.0      # 이 속도 이상으로 오르면 공중 줄 첫 장, 0 에 가까우면 상승 마지막 장
AIR_FALL_V = 750.0      # 이 속도 이상으로 떨어지면 하강 마지막 장


def smooth(k):
    """0~1 을 처음과 끝이 부드럽게 잇는다"""
    return k * k * (3 - 2 * k)


def loop(n, t, fps8):
    """반복 동작의 프레임 (줄 장수 n): 8장 기준 초당 fps8 장 빠르기를 줄 길이에 맞춘다 (16장이면 두 배로 넘겨 한 바퀴 시간이 같다)"""
    return int(t * fps8 * n / 8) % n

WALK_SPEED = 130.0
RUN_MAX = 440.0
JOG_BELOW = 260.0            # 이보다 느리면 jog 줄(가벼운 달리기)로 그린다 (시트에 있을 때만)
START_HP = 100.0             # 처음 체력 (생명은 하나뿐). 게이지로 보이고 버티는 동안 천천히 다시 찬다
HIT_DMG = {1: 15.0, 2: 25.0, 3: 35.0}   # 거인 공격 세기별로 깎이는 체력: 작은 거인 7번, 큰 거인·보스 4번, 와이어 3번이면 쓰러진다
REGEN = 1.5                  # 초당 다시 차는 체력
REGEN_DELAY = 3.0            # 마지막으로 맞은 뒤 이만큼 지나야 차기 시작한다
REEL_SPEED = 780.0
ATTACK = 40.0                # 처음 공격력 (칼날 강화로 오른다). 목덜미 100%, 몸통 15%
Q_COOLDOWN = 0.35
TORNADO_CD = Q_COOLDOWN   # 회오리도 Q 처럼 제한 없이 쓴다
TORNADO_RISE = 0.4
FORT_DAMAGE = 6.0            # 혼자 요새를 베면 오래 걸린다
PART_ORDER = {'neck': 0, 'ankle': 1, 'hip': 2, 'body': 2}
AIR_NECK_V = 75.0           # 공중에서 목덜미와 이만큼 높이 차이 안이면 목을 벤다
DEATH_KNOCK = (360.0, 460.0)  # 쓰러질 때 뒤로 튕겨 나가는 속도 (가로, 위)
DEATH_ANIM = 0.9            # 쓰러지는 모션(death 줄 8장) 시간. 끝나면 마지막 장(누운 자세) 그대로


class Ground:
    def __init__(self, p):
        self.p = p

    def enter(self, e):
        p = self.p
        p.vy = 0.0
        if e[0] == 'LAND' and p.land_speed < -HERO_LAND_SPEED:
            # 세게 착지: 빠를수록 깊고 오래 웅크리고, 먼지와 흔들림도 커진다
            k = min(1.0, (-p.land_speed - HERO_LAND_SPEED) / (HERO_FALL_MAX - HERO_LAND_SPEED))
            if e[1]:
                short, long = WIRE_LANDING_RECOVERY
                p.land_t = p.land_total = short + (long - short) * k
                p.vx *= 0.7
            else:
                p.land_t = p.land_total = 0.22 + 0.16 * k
                p.vx *= 0.35
            for d in (-1, 1):
                for i in range(2 + int(2 * k)):
                    effect.add(effect.Puff(p.x + d * (6 + i * 7), p.y + 3, (205, 198, 184), 14 + 7 * i, 0.4,
                                           d * (70 + 45 * i), 14, 0.55))
            camera.shake(0.08 + 0.12 * k, 2 + 4 * k)
            sound.sfx('land')

    def exit(self, e):
        self.p.curve_k = self.p.land_t = self.p.recover_t = self.p.impact_t = 0.0
        self.p.leaping = False

    def curve(self, dt, target):
        """급커브: 들어가며 감속 → 한가운데서 가장 느림 → 빠져나오며 다시 가속.
        실제 속력 × 진행 방향의 가로 성분이 화면의 가로 속도다. 도는 중에 원래 쪽을 고르면 되돌아 나온다"""
        p = self.p
        was = p.curve_k
        back = target * p.curve_from > 0
        k = was + (-dt if back else dt) / p.curve_time
        if int(k * 16) != int(was * 16):            # 발이 땅을 긁으며 바깥쪽으로 흙먼지가 튄다
            load = math.sin(math.pi * min(1.0, max(0.0, k)))
            effect.add(effect.Puff(p.x + p.curve_from * 8, p.y + 3, (205, 198, 184), 10 + 9 * load, 0.3,
                                   p.curve_from * 55 * load, 16, 0.3 + 0.25 * load))
        if was < 0.5 <= k:
            sound.sfx('dash')
        if k >= 1.0 or k <= 0.0:
            out = k >= 1.0
            p.vx = -p.curve_v * HERO_CURVE_EXIT if out else p.curve_v
            p.face = 1 if p.vx > 0 else -1
            p.curve_k = 0.0
            p.run_phase = 0.3                       # 커브 그림 마지막이 달리기 3번째 장과 이어진다
            p.recover_t = HERO_CURVE_RECOVER if out else 0.0
        else:
            p.curve_k = k
            if k < 0.5:
                speed = 1 + (HERO_CURVE_MIN - 1) * smooth(k * 2)
            else:
                speed = HERO_CURVE_MIN + (HERO_CURVE_EXIT - HERO_CURVE_MIN) * smooth(k * 2 - 1)
            p.vx = p.curve_v * speed * math.cos(math.pi * smooth(k))
            p.face = p.curve_from if k < 0.5 else -p.curve_from
        p.move_x(p.vx * dt)

    def do(self, dt):
        # 달리기는 가스를 쓰지 않는다.
        p = self.p
        if p.auto_x is not None:     # 시작 장면: 성문에서 걸어 나온다
            dx = p.auto_x - p.x
            p.vx = math.copysign(min(RUN_MAX * 0.8, abs(dx) * 4), dx) if abs(dx) > 4 else 0.0   # 성벽 속에서 달려 나온다
            if abs(p.vx) > 20:
                p.face = 1 if p.vx > 0 else -1
            p.x += p.vx * dt                  # 성문(벽 안쪽)에서 나오므로 벽 경계에 막히지 않게 직접 옮긴다
            return
        if p.riding:                 # 결말: 조작 없이 말이 앞으로만 달리다 ride_to 에서 딱 멈춘다
            dx = p.ride_to - p.x
            stop_d = p.vx * p.vx / (2 * RIDE_STOP)          # 지금 속도에서 멈추는 데 드는 거리
            want = (p.speed_cap or RUN_MAX) if dx > stop_d else 0.0
            if p.vx < want:
                p.vx = min(want, p.vx + RIDE_ACCEL * dt)
            else:
                p.vx = max(want, p.vx - RIDE_STOP * dt)
            p.face = 1
            p.move_x(p.vx * dt)
            return
        if p.dead:                   # 쓰러졌으면 조작 없이 미끄러지다 멈춘다
            p.vx = math.copysign(max(0.0, abs(p.vx) - 1400 * dt), p.vx)
            p.move_x(p.vx * dt)
            if not map_data.segment_at(p.lane, p.x):
                p.state_machine.handle_event(('FALL', None))
            return
        if p.leaping:
            if p.slash_t > 0 and p.slash_row == 'hit_slash' and p.hit_slash_pos() < LEAP_AIR[1]:
                p.move_x(p.vx * dt)             # 공중: 도약한 속도 그대로
                if not map_data.segment_at(p.lane, p.x):
                    p.leaping = False
                    p.state_machine.handle_event(('FALL', None))
                return
            p.leaping = False                   # 착지: 앞발로 받으며 잠깐 느려졌다가 다시 달린다
            p.impact_t = HERO_IMPACT_TIME
            effect.add(effect.Puff(p.x, p.y + 3, (205, 198, 184), 18, 0.35, -p.face * 80, 12, 0.5))
            sound.sfx('land')
        target = p.run_target()
        if not target:
            p.curve_k = 0.0                       # 방향키를 놓으면 급회전 도중에도 감속한다
        if p.land_t > 0:             # 착지 충격을 받는 동안은 거의 못 나아간다
            p.land_t = max(0.0, p.land_t - dt)
            target *= 0.2
        elif p.impact_t > 0:         # 베어서 칼이 걸렸다: 발에 무게가 실려 확 느려진다
            p.impact_t = max(0.0, p.impact_t - dt)
            target *= HERO_IMPACT_SLOW
            if p.impact_t <= 0:
                p.recover_t = HERO_CURVE_RECOVER   # 다시 속도를 붙인다
        elif p.curve_k <= 0 and abs(p.vx) >= HERO_CURVE_SPEED and target * p.vx < 0:
            p.curve_k, p.curve_v, p.curve_from = 1e-6, p.vx, 1 if p.vx > 0 else -1
            p.curve_time = HERO_CURVE_TIME_NEAR if p.near_giant() else HERO_CURVE_TIME   # 싸우는 중엔 짧게 돈다
            sound.sfx('skid')
        if p.curve_k > 0:
            self.curve(dt, target)
            if not map_data.segment_at(p.lane, p.x):
                p.state_machine.handle_event(('FALL', None))
            return
        accel = 1700.0 if abs(target) > abs(p.vx) else 2600.0
        if p.recover_t > 0:          # 커브를 빠져나온 직후: 다시 속도를 붙이는 데 시간이 걸린다
            p.recover_t = max(0.0, p.recover_t - dt)
            if target * p.vx > 0 and abs(target) > abs(p.vx):
                accel = HERO_CURVE_ACCEL
        if p.vx < target:
            p.vx = min(target, p.vx + accel * dt)
        else:
            p.vx = max(target, p.vx - accel * dt)
        if abs(p.vx) > 20:
            p.face = 1 if p.vx > 0 else -1
        p.move_x(p.vx * dt)
        if not map_data.segment_at(p.lane, p.x):
            p.state_machine.handle_event(('FALL', None))


class Wire:
    def __init__(self, p):
        self.p = p

    def enter(self, e):
        p = self.p
        p.hook = e[1]
        p.hook_giant = map_data.hooked_giant      # 거인 몸에 걸었으면 거인이 움직이는 대로 따라간다
        if p.hook_giant is not None:
            p.hook_off = (p.hook[0] - p.hook_giant.x, p.hook[1] - p.hook_giant.y)
        from_ground = p.lane is not None
        p.reeling = True
        p.reel_speed = max(620.0 if from_ground else 360.0, math.hypot(p.vx, p.vy))
        p.launch_t = HERO_WIRE_SPRING if from_ground else 0.0
        p.face = 1 if p.hook[0] >= p.x else -1
        if from_ground:
            effect.add(effect.Puff(p.x, p.y + 3, (205, 198, 184), 24, 0.32, 0, 18, 0.55))
            sound.sfx('dash')

    def exit(self, e):
        self.p.hook = None
        self.p.reeling = False

    def do(self, dt):
        p = self.p
        g = p.hook_giant
        if g is not None and g.alive():
            p.hook = (g.x + p.hook_off[0], g.y + p.hook_off[1])
        hx, hy = p.hook
        lane = int((hy - LANE_Y[0]) // LANE_GAP)
        landing = None
        if p.is_hero and g is None and 0 <= lane <= map_data.top_floor():
            span = map_data.segment_at(lane, hx)
            if span is not None:
                landing = (LANE_Y[lane], *span)
                hy = min(hy, LANE_Y[lane] + 16 + WIRE_LANDING_HEIGHT)
        cx, cy = p.x, p.y + 16
        dist = math.hypot(hx - cx, hy - cy)
        p.lane = None
        p.launch_t = max(0.0, p.launch_t - dt)
        top = REEL_SPEED * p.reel_mult
        p.reel_speed = min(top, p.reel_speed + 4200 * dt)
        step = p.reel_speed * dt
        if p.slash_t > 0:
            k = 1 - p.slash_t / p.slash_total
            if HERO_WIRE_SLASH_HIT < k < HERO_WIRE_SLASH_HIT + 0.2:
                step *= HERO_WIRE_SLASH_DASH  # 내리치는 순간 앞으로 튀어 나간다
                if not p.slash_struck:
                    p.slash_struck = True
                    camera.shake(0.12, 5)
        ux, uy = (hx - cx) / max(dist, 1e-3), (hy - cy) / max(dist, 1e-3)
        p.vx, p.vy = ux * p.reel_speed, uy * p.reel_speed
        if step >= dist - 14:
            # 도착: 살짝 튕겨 나가며 떨어진다
            p.x, p.y = hx - ux * 10, hy - 16 - uy * 10
            p.vx = ux * p.reel_speed * 0.5
            p.vy = 250 + max(0.0, uy * p.reel_speed * 0.3)
            if landing is not None:
                p.vy = min(p.vy, WIRE_LANDING_LIFT)
            # 튕겨 올라도 바로 위층까지는 넘지 않게: 고른 층에 내려앉는다
            if lane < map_data.top_floor():
                room = max(0.0, LANE_Y[lane + 1] - 12 - p.y)
                p.vy = min(p.vy, math.sqrt(2 * GRAVITY * room))
            p.state_machine.handle_event(('ARRIVE', landing))
            return
        p.move_x(ux * step)
        p.y += uy * step


class Air:
    def __init__(self, p):
        self.p = p
        self.wire_landing = None

    def enter(self, e):
        self.p.lane = None
        self.wire_landing = e[1] if e[0] == 'ARRIVE' else None

    def exit(self, e):
        self.wire_landing = None

    def brake_for_platform(self, dt):
        """발판 위에 내려앉기까지 남은 시간에 맞춰, 끝을 넘어가는 가로 속도만 줄인다."""
        p = self.p
        floor_y, left, right = self.wire_landing
        rise = max(0.0, p.vy) / GRAVITY
        height = max(0.0, p.y - floor_y + p.vy * rise / 2)
        down_v = min(0.0, p.vy)
        fall_g = GRAVITY * HERO_FALL_GRAVITY
        fall_time = (down_v + math.sqrt(down_v ** 2 + 2 * fall_g * height)) / fall_g
        remaining = max(dt, rise + fall_time)
        pad = min(WIRE_LANDING_PAD, (right - left) / 2)
        brake_left = max(0.0, p.x - (left + pad)) / remaining
        brake_right = max(0.0, right - pad - p.x) / remaining
        p.vx = max(-brake_left, min(brake_right, p.vx))

    def do(self, dt):
        p = self.p
        if p.hit_t > 0 or p.dead:
            self.wire_landing = None
        if p.hit_t <= 0 and not p.dead:
            target = p.air_target()
            if target is not None:
                step = HERO_AIR_ACCEL * dt
                p.vx += max(-step, min(step, target - p.vx))
        p.vy = max(-HERO_FALL_MAX, p.vy - GRAVITY * (HERO_FALL_GRAVITY if p.vy < 0 else 1.0) * dt)
        if self.wire_landing is not None:
            self.brake_for_platform(dt)
        p.move_x(p.vx * dt)
        y_prev = p.y
        p.y += p.vy * dt
        if p.vy <= 0:
            lane = map_data.landing_lane(p.x, y_prev, p.y)
            if lane is not None:
                p.y = LANE_Y[lane]
                p.lane = lane
                p.land_speed = p.vy
                p.state_machine.handle_event(('LAND', self.wire_landing is not None))


class Tornado:
    """회오리 베기: 회오리처럼 돌며 거인의 목 높이까지 수직으로 솟아올라 목덜미를 벤다."""

    def __init__(self, p):
        self.p = p

    def enter(self, e):
        p = self.p
        self.giant = e[1]
        self.t = 0.0
        self.y0 = p.y
        self.x0 = p.x
        p.lane = None
        p.vx = p.vy = 0.0
        p.anim_t = 0.0
        effect.add(effect.Slash(p, 'E', p.face, 70, 18, TORNADO_RISE + 0.1))

    def exit(self, e):
        pass

    def do(self, dt):
        p = self.p
        g = self.giant
        self.t += dt
        k = min(1.0, self.t / TORNADO_RISE)
        ease = 1 - (1 - k) ** 2
        nx, ny = g.nape()
        p.x = self.x0 + (nx + g.dir * 6 - self.x0) * ease
        p.y = self.y0 + (ny - 18 - self.y0) * ease
        if int(self.t / 0.05) != int((self.t - dt) / 0.05):
            effect.add(effect.Puff(p.x, p.y + 10, (220, 235, 255), 22, 0.4, 0, -20, 0.5))
        if k >= 1.0:
            if g.alive():
                dealt, killed = p.deal_hit(g, 'neck')
                if dealt > 0:
                    play_mode.neck_juice(g, dealt, killed, p.face, big=p.is_hero)
            effect.add(effect.Slash(p, 'Q', p.face, 110, 22))
            p.vy = 220.0
            p.state_machine.handle_event(('ARRIVE', None))


class Player:
    def __init__(self):
        self.sheet = sheet('hero')
        self.riding = False           # 결말: 말을 타고 달린다 (resource/hero/ride.png, tools/make_ride.py)
        self.ride_img = None
        self.ride_to = 0.0            # 결말: 말이 멈추는 자리
        self.ride_t = 0.0             # 말 달리기 그림 진행 시간
        self.ride_clock = 0.0
        self.riders = []
        self.is_hero = True           # 동료(ally.Mate)는 False: 벨 때 연출을 작게, 피해는 나눠 갖는다
        self.ring = render.image('ring_dash.png')
        self.x, self.y = WALL_X + 70.0, float(LANE_Y[0])
        self.vx = self.vy = 0.0
        self.face = 1
        self.lane = 0
        self.mouse = (SCREEN_W * 0.42, 300)
        self.move_dir = 0             # A/D 이동 입력 (-1 왼쪽, 0 중립, 1 오른쪽)
        self.move_bounds = (WALL_X + 10.0, FORTRESS_X - 8.0)
        self.hook, self.reeling, self.reel_speed = None, False, 0.0
        self.hook_giant, self.hook_off = None, (0.0, 0.0)   # 와이어를 건 거인과 거인 발치에서 건 자리까지
        self.preview = None
        self.land_speed = 0.0
        self.anim_t = 0.0
        self.run_phase = 0.0          # 달리기 그림 진행: 달린 거리로 넘어간다
        self.turn_t = 0.0             # 방향 전환 그림이 남은 시간
        self.slash_t = 0.0            # 칼을 휘두르는 남은 시간
        self.slash_total = HERO_SLASH_TIME   # 이번 베기의 전체 시간
        self.slash_struck = False     # 와이어 베기: 내리치는 순간을 지났나
        self.slash_hit = None         # 이번 베기에 맞을 (거인, 부위). 칼이 닿는 순간 피해가 들어간다
        self.slash_at = HERO_SLASH_HIT   # 칼이 닿는 시점 (0~1)
        self.slash_row = 'slash'      # 이번 베기 그림 줄: 헛스윙 slash, 맞출 때 hit_slash, 와이어 wire_slash
        self.slash_fort = False       # 이번 베기가 요새에 닿는가
        self.slash_done = True        # 이번 베기의 피해를 이미 넣었나
        self.impact_t = 0.0           # 도약 베기 뒤 착지해 버티는 남은 시간
        self.leaping = False          # 도약 베기로 공중에 떠 있는 중
        self.curve_k, self.curve_v, self.curve_from = 0.0, 0.0, 1   # 커브: 진행 0~1 (0 이면 안 도는 중), 처음 속도, 달리던 방향
        self.recover_t = 0.0          # 커브 뒤 다시 가속하는 남은 시간
        self.land_t, self.land_total = 0.0, 1.0                  # 세게 착지: 남은 시간, 전체 시간
        self.launch_t = 0.0
        self.hidden = False           # 시작 장면: 성문이 열리기 전에는 보이지 않는다
        self.auto_x = None            # 시작 장면: 이 x 를 향해 걷는다
        self.curve_time = HERO_CURVE_TIME   # 이번 커브에 걸리는 시간
        self.last_tree, self.last_tree_t = None, -99.0   # 마지막으로 와이어를 건 나무 (나무 x, 길 y)와 그때
        self.held = None              # 나를 손에 쥔 거인 (붙잡힌 동안)
        self.held_t = 0.0             # 붙잡힌 뒤 남은 시간 (0 이 되면 꽉 쥐여 피해)
        self.mash = 0                 # 붙잡힌 동안 스페이스바를 누른 횟수
        self.mash_t = 0.0             # 마지막으로 누른 뒤 흔들림 (그림)

        # 강화로 바뀌는 값
        self.max_hp = START_HP
        self.hp = START_HP
        self.dead = False             # 생명은 하나뿐: 체력이 다하면 그대로 끝
        self.death_t = 0.0            # 쓰러진 뒤 지난 시간
        self.safe_t = 0.0             # 마지막으로 맞은 뒤 지난 시간 (체력이 다시 차는 조건)
        self.gas = START_GAS
        self.blade = 1.0
        self.gas_cost = 1.0
        self.reel_mult = 1.0
        self.has_tornado = False
        self.has_spear = self.spear_equipped = False
        self.spear_ammo = 0
        self.tornado_cd = TORNADO_CD

        self.cool = {'Q': 0.0, 'W': 0.0, 'E': 0.0}
        self.has_titan = False        # 거인화 스킬 (강화 카드)
        self.titan_duration = titan_mod.TITAN_TIME
        self.titan_locked = False     # 1판: 거인화를 쓸 수 없다 (stage1)
        self.speed_cap = None         # 달리기 최고 속도 제한 (결말: 천천히 간다). None 이면 RUN_MAX
        self.titan_phase = None       # 거인화 단계: None / 'bite' 손을 깨무는 중 / 'titan' 거인
        self.titan_t = 0.0            # 이번 단계에서 지난 시간
        self.titan = None             # 거인이 된 동안의 거인 (titan.Titan)
        self.titan_wait = False       # 땅(1층)이 아닌 곳에서 E 를 눌렀다: 땅에 내려서면 거인화한다
        self.invuln, self.hit_t = 0.0, 0.0

        self.GROUND = Ground(self)
        self.WIRE = Wire(self)
        self.AIR = Air(self)
        self.TORNADO = Tornado(self)
        self.state_machine = StateMachine(
            self.GROUND,
            {
                self.GROUND: {wire_fire: self.WIRE, fall: self.AIR, tornado: self.TORNADO},
                self.WIRE: {wire_fire: self.WIRE, arrive: self.AIR, fall: self.AIR, tornado: self.TORNADO},
                self.AIR: {wire_fire: self.WIRE, land: self.GROUND, tornado: self.TORNADO},
                self.TORNADO: {wire_fire: self.WIRE, arrive: self.AIR, fall: self.AIR},
            }
        )

    # ------------------------------------------------ 공용
    def center(self):
        return self.x, self.y + 18

    def on_ground_floor(self):
        """맨 아래 땅(1층)에 서 있나"""
        return self.state_machine.cur_state is self.GROUND and self.floor() == 0

    def floor(self):
        """지금 몇 층 높이에 있는가 (0부터)"""
        return floor_of(self.y + 10)

    def get_bb(self):
        return self.x - 7, self.y, self.x + 7, self.y + 36

    def move_x(self, dx):
        left, right = self.move_bounds
        self.x = max(left, min(right, self.x + dx))

    def run_target(self):
        run_max = RUN_MAX if self.speed_cap is None else min(RUN_MAX, self.speed_cap)
        return self.move_dir * run_max

    def air_target(self):
        if self.move_dir:
            return self.move_dir * max(HERO_AIR_SPEED, self.vx * self.move_dir)

    def use_gas(self, amount):
        self.gas = max(0.0, self.gas - amount * self.gas_cost)

    def has_gas(self):
        """와이어를 한 번 걸 가스가 남았나"""
        return self.gas >= WIRE_COST * self.gas_cost

    def gas_empty(self):
        """가스가 모자라 와이어를 못 걸었다: 머리 위에 알린다 (너무 자주 뜨지 않게)"""
        if self.anim_t - getattr(self, 'gas_warn_t', -9.0) > 0.8:
            self.gas_warn_t = self.anim_t
            effect.add(effect.FloatText(self.x, self.y + 60, '가스 부족 · 보급통을 찾아라', (170, 225, 255), 15))

    # ------------------------------------------------ 입력
    def near_giant(self):
        """빠르게 방향을 바꿀 만큼 가까운 곳에 살아 있는 거인이 있나"""
        for g in play_mode.giants():
            if g.alive() and abs(g.x - self.x) < (g.reach_x() + SLASH_REACH) * HERO_CURVE_NEAR:
                return True
        return False

    def recent_tree(self):
        """WIRE_REPICK 초 안에 와이어를 건 나무 (그 나무는 건너뛰고 다음으로 가까운 나무에 건다)"""
        if self.last_tree is not None and self.anim_t - self.last_tree_t < WIRE_REPICK:
            return self.last_tree
        return None

    def fire_wire(self, sx, sy):
        if self.titan_phase:                   # 거인화 중에는 와이어를 쓰지 않는다
            return
        # 클릭하면 바로 와이어를 건다 (회오리 베기 중이어도). 가스가 모자라면 걸지 못한다
        if not self.has_gas():
            self.gas_empty()
            return
        cx, cy = self.center()
        wx, wy = camera.to_world(sx - camera.shake_dx, sy - camera.shake_dy)
        skip = self.recent_tree()
        target = map_data.find_anchor(cx, cy, wx, wy, skip, WIRE_CLICK_R)   # 클릭한 곳 가까이에 있는 것에만 건다
        if target is None:
            return
        self.last_tree = None if map_data.hooked_giant else map_data.anchor_tree(wx, wy, cx, cy, skip)
        self.last_tree_t = self.anim_t
        self.use_gas(WIRE_COST)
        sound.sfx('wire')
        self.state_machine.handle_event(('WIRE', target))

    def update_wire_preview(self):
        self.preview = None
        if self.dead or self.held or self.riding or self.titan_phase or self.spear_equipped or camera.shots or not self.has_gas():
            return
        sx, sy = self.mouse
        wx, wy = camera.to_world(sx - camera.shake_dx, sy - camera.shake_dy)
        cx, cy = self.center()
        self.preview = map_data.find_anchor(cx, cy, wx, wy, self.recent_tree(), WIRE_CLICK_R)

    def slash_part(self, g, floor):
        if abs(g.x - self.x) > g.reach_x() + SLASH_REACH:
            return None
        part = g.part_for(floor)
        # 공중에서는 목덜미 높이를 지나갈 때도 목을 벨 수 있다.
        if self.lane is None and part != 'neck' and g.lane is not None:
            if abs(g.nape()[1] - (self.y + 18)) < AIR_NECK_V:
                return 'neck'
        return 'body' if part == 'ankle' and g.kind != 'armor_boss' and not g.ankle_stagger_hits() else part

    def slash(self):
        """우클릭 또는 Q: 높이와 거인 종류에 따라 목덜미, 몸통, 발목을 벤다."""
        if self.spear_equipped:
            return
        if self.titan_phase:              # 거인화 중: Q 는 주먹
            if self.titan:
                self.titan.attack('punch')
            return
        if self.cool['Q'] > 0 or self.state_machine.cur_state is self.TORNADO:
            return
        self.cool['Q'] = Q_COOLDOWN
        floor = self.floor()
        best, best_key = None, None
        for g in play_mode.giants():
            if not self.can_attack(g):
                continue
            part = self.slash_part(g, floor)
            if part is None:
                continue
            key = (PART_ORDER[part], abs(g.x - self.x))
            if best_key is None or key < best_key:
                best, best_key = (g, part), key
        on_wire = self.state_machine.cur_state is self.WIRE and self.reeling
        busy = self.curve_k > 0 or self.land_t > 0 or self.turn_t > 0
        if on_wire:
            self.slash_row, self.slash_total, self.slash_at = 'wire_slash', HERO_WIRE_SLASH_TIME, HERO_WIRE_SLASH_HIT
        elif best and self.state_machine.cur_state is self.GROUND and not busy:
            # 땅에서 맞출 거인이 있으면 달리던 그대로가 아니라 살짝 뛰어올라 몸을 실어 벤다
            self.slash_row, self.slash_total, self.slash_at = 'hit_slash', HERO_HIT_SLASH_TIME, HERO_HIT_SLASH_HIT
            g = best[0]
            self.face = 1 if (g.nape()[0] if best[1] == 'neck' else g.x) >= self.x else -1
            self.cool['Q'] = max(Q_COOLDOWN, HERO_HIT_SLASH_TIME * 0.8)   # 착지하기 전엔 다시 베지 않는다
            keep = abs(self.vx) if self.vx * self.face > 0 else 0.0
            self.vx = self.face * max(keep, HERO_LEAP_SPEED)            # 앞으로 도약
            self.leaping = True
            effect.add(effect.Puff(self.x - self.face * 6, self.y + 3, (205, 198, 184), 14, 0.3, -self.face * 70, 10, 0.45))
        else:
            self.slash_row, self.slash_total, self.slash_at = 'slash', HERO_SLASH_TIME, HERO_SLASH_HIT
        self.slash_t = self.slash_total
        self.slash_struck = False
        self.slash_hit = best
        self.slash_fort = self.is_hero and self.x >= FORTRESS_X - 110
        self.slash_done = False
        sound.sfx('slash')
        if busy:                          # 칼 휘두르는 그림을 못 쓰는 동작 중에는 궤적만
            effect.add(effect.Slash(self, 'Q', self.face, 110, 22))

    def strike(self):
        """칼이 닿는 순간: 피해를 넣고, 맞췄으면 멈칫·움찔·파고들기로 타격감을 준다"""
        self.slash_done = True
        if self.slash_fort:
            play_mode.fortress.damage(FORT_DAMAGE * self.blade, self.x + 20, self.y + 18)
        if self.slash_hit is None or self.dead:
            return
        g, part = self.slash_hit
        if not g.alive():
            return
        dealt, killed = self.deal_hit(g, part)
        if dealt <= 0:
            return
        hx = g.nape()[0] if part == 'neck' else g.x
        d = 1 if hx >= self.x else -1
        g.flinch(d, part == 'neck')
        if part == 'neck':
            if self.state_machine.cur_state is not self.GROUND:   # 땅에서는 벨 때 이미 돌아섰다 (돌아서는 그림이 끼지 않게)
                self.face = d
            play_mode.neck_juice(g, dealt, killed, d, big=self.is_hero)
        else:
            play_mode.body_juice(g, self.y + 18, d, killed, big=self.is_hero)
        return True

    def can_attack(self, g):
        return g.alive()

    def deal_hit(self, g, part):
        if g.kind == 'armor_boss':
            return g.hit(part, ATTACK * self.blade, source_x=self.x)
        return g.hit(part, ATTACK * self.blade)

    def tornado(self):
        """W: 발목이나 무릎 꿇은 거인의 목이 닿는 층에서 회오리로 목덜미를 벤다."""
        if self.spear_equipped:
            return
        if self.titan_phase:              # 거인화 중: W 는 발차기
            if self.titan:
                self.titan.attack('kick')
            return
        if not self.has_tornado or self.cool['W'] > 0 or self.state_machine.cur_state is self.TORNADO:
            return
        if self.lane is None:            # 공중·와이어 중에는 못 쓴다
            return
        floor = self.floor()
        best, best_key = None, None
        for g in play_mode.giants():
            if not self.can_attack(g):
                continue
            part = g.part_for(floor)
            kneeling_neck = g.kneel_t > 0 and part == 'neck'
            d = abs(g.x - self.x)
            if d > g.reach_x() + SLASH_REACH or (part != 'ankle' and not kneeling_neck):
                continue
            key = (not kneeling_neck, d)
            if best_key is None or key < best_key:
                best, best_key = g, key
        if best is None:
            return
        self.cool['W'] = self.tornado_cd
        self.state_machine.handle_event(('TORNADO', best))

    def push_away(self, src_x, speed):
        """포효 같은 충격파에 밀려난다 (피해는 없다). 와이어도 풀린다"""
        if self.dead or self.held or self.titan_phase:
            return
        d = 1 if self.x >= src_x else -1
        self.hook, self.reeling = None, False
        self.AIR.wire_landing = None
        self.vx, self.vy = d * speed, 300.0
        camera.shake(0.2)
        self.state_machine.handle_event(('FALL', None))

    def hurt(self, src_x, n=1, *, damage_scale=1.0):
        if self.invuln > 0 or self.held:
            return
        dmg = HIT_DMG.get(n, 15.0 * n) * damage_scale
        self.hp = max(0.0, self.hp - dmg)
        self.safe_t = 0.0
        self.invuln = 1.0
        self.hit_t = 0.45
        camera.shake(0.25)
        sound.sfx('player_hurt')
        d = 1 if self.x >= src_x else -1
        self.vx, self.vy = d * 330.0, 380.0
        if self.hp <= 0:              # 마지막 한 방: 더 세게 뒤로 튕겨 나간다
            self.vx, self.vy = d * DEATH_KNOCK[0], DEATH_KNOCK[1]
        self.face = -d                # 때린 쪽을 본 채 뒤로 넘어간다
        self.state_machine.handle_event(('FALL', None))
        effect.add(effect.PixelNumber(self.x, self.y + 50, f'-{int(dmg)}', (255, 110, 90), 21 + 4 * (n - 1)))
        if self.hp <= 0:
            self.die()

    # ------------------------------------------------ 붙잡기 (금발 거인)
    # ------------------------------------------------ 거인화 (E)
    def try_titan(self):
        """E: 손을 깨물어 거인이 된다 (카드로 얻은 뒤, 다시 쓰기까지 기다려야 한다)"""
        if self.titan_locked and not self.titan_phase:   # 1판: 리바이 반의 명령으로 거인화하지 않는다
            if self.anim_t - getattr(self, 'lock_warn_t', -9.0) > 1.2:
                self.lock_warn_t = self.anim_t
                effect.add(effect.FloatText(self.x, self.y + 62, '리바이: 참아라. 우리를 믿어라.', (200, 220, 255), 15))
            return
        if not self.has_titan or self.cool['E'] > 0 or self.titan_phase or self.dead or self.held:
            return
        if not self.on_ground_floor():                       # 거인화는 땅(1층)에서만: 내려서면 바로 한다
            if not self.titan_wait:
                effect.add(effect.FloatText(self.x, self.y + 60, '땅에 내려서면 거인화', (255, 225, 140), 15))
            self.titan_wait = True
            return
        self.titan_wait = False
        self.titan_phase, self.titan_t = 'bite', 0.0
        self.hook, self.reeling = None, False
        self.slash_t, self.leaping, self.curve_k = 0.0, False, 0.0
        self.vx = self.vy = 0.0
        self.invuln = 99.0

    def update_titan(self, dt):
        self.titan_t += dt
        if self.titan_phase == 'bite':
            if self.titan_t >= titan_mod.BITE_TIME:            # 깨물었다: 눈에서 빛이 나고 기를 모은다
                self.titan_phase, self.titan_t = 'charge', 0.0
            return
        if self.titan_phase == 'charge':
            titan_mod.charge(self, self.titan_t, dt)
            if self.titan_t >= titan_mod.CHARGE_TIME:          # 번개 기둥이 내리꽂히며 거인이 된다
                gy = float(LANE_Y[0])
                titan_mod.transform_fx(self.x, gy)
                self.titan = titan_mod.Titan(self.x, self.face)
                self.titan.left = self.titan_duration
                self.titan_phase, self.titan_t = 'titan', 0.0
            return
        t = self.titan
        target_x = t.x
        if self.move_dir:
            target_x = self.move_bounds[1] if self.move_dir > 0 else self.move_bounds[0]
        t.update(dt, target_x)
        self.x, self.y = t.x, t.y                              # 카메라와 거인들은 거인 자리를 본다
        self.face = t.face
        self.invuln = 99.0
        if t.left <= 0:                                        # 풀린다: 김을 뿜고 목덜미 높이에서 떨어져 나온다
            titan_mod.release_fx(t)
            nx, ny = t.nape()
            self.titan, self.titan_phase = None, None
            self.x, self.y = nx, ny
            self.move_x(0)
            self.vx, self.vy = -t.face * 120.0, 200.0
            self.invuln = 1.5
            self.cool['E'] = titan_mod.TITAN_CD
            self.state_machine.handle_event(('FALL', None))

    def grab_by(self, g):
        """거인 손에 붙잡힌다. 붙잡을 수 없으면 False (무적, 쓰러짐, 이미 붙잡힘)"""
        if self.invuln > 0 or self.dead or self.held or self.titan_phase:
            return False
        self.held, self.held_t, self.mash, self.mash_t = g, HOLD_TIME, 0, 0.0
        self.esc_k = 0.0
        self.hook, self.reeling = None, False
        self.slash_t, self.slash_done, self.leaping = 0.0, True, False
        self.curve_k, self.land_t, self.impact_t = 0.0, 0.0, 0.0
        self.vx = self.vy = 0.0
        camera.shake(0.2)
        sound.sfx('player_hurt')
        return True

    def press_escape(self):
        """붙잡힌 동안 스페이스바: 손을 비틀어 빠져나오려 한다"""
        if not self.held:
            return
        self.mash += 1
        self.mash_t = 0.12
        self.held.jolt()                          # 버둥거리면 거인 손도 들썩인다
        camera.shake(0.04)
        if self.mash >= HOLD_PRESSES:
            self.release(True)

    def update_held(self, dt):
        g = self.held
        if not g.alive() or g.kneel_t > 0 or g.state != 'hold':
            self.release(True)                   # 거인이 쓰러지거나 주저앉으면 손이 풀린다
            return
        self.held_t -= dt
        self.mash_t = max(0.0, self.mash_t - dt)
        hx, hy = g.hand_point()
        self.x, self.y = hx, hy - HOLD_HERO_DY   # 몸이 주먹 뒤에 오게: 머리는 위로, 다리는 아래로 삐져나온다
        self.vx = self.vy = 0.0
        self.face = -g.dir                       # 거인 얼굴을 본다
        if self.held_t <= 0:
            self.release(False)

    def release(self, escaped):
        """손에서 풀려난다. escaped 면 스스로 빠져나와 앞으로 튀어 나가고,
        아니면 꽉 쥐여 피해를 입고 내던져진다"""
        g, self.held = self.held, None
        g.end_hold()
        d = g.dir                                # 거인 앞쪽으로 떨어져 나간다
        self.invuln = HOLD_INVULN
        if escaped:
            self.vx, self.vy = d * 300.0, 420.0
            effect.add(effect.FloatText(self.x, self.y + 50, '탈출!', (200, 235, 255), 18))
        else:
            dmg = self.max_hp * HOLD_DMG
            self.hp = max(0.0, self.hp - dmg)
            self.safe_t = 0.0
            self.hit_t = 0.45
            camera.shake(0.35)
            sound.sfx('player_hurt')
            self.vx, self.vy = d * 380.0, 260.0
            self.face = -d
            effect.add(effect.PixelNumber(self.x, self.y + 50, f'-{int(dmg)}', (255, 110, 90), 25))
        self.state_machine.handle_event(('FALL', None))
        if self.hp <= 0:
            self.die()

    def die(self):
        """생명은 하나뿐이다. 다시 살아나지 않고 쓰러진 채 게임이 끝난다."""
        self.hp = 0
        self.dead = True
        self.death_t = 0.0
        self.hook, self.reeling = None, False
        self.invuln = 99.0            # 쓰러진 뒤에는 더 맞지 않는다
        play_mode.on_player_down()

    # ------------------------------------------------ 갱신
    def update(self, dt):
        if camera.shots:                          # 연출 장면(카메라 애니메이션) 동안은 멈춰 있는다
            return
        self.anim_t += dt
        if self.dead:
            self.death_t += dt
        for k in self.cool:
            self.cool[k] = max(0.0, self.cool[k] - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.hit_t = max(0.0, self.hit_t - dt)
        if self.titan_phase:                      # 거인화: 손을 깨물거나 거인으로 싸우는 중
            self.update_titan(dt)
            return
        if self.held:                             # 거인 손에 붙잡힌 동안은 움직이지 못한다
            self.titan_wait = False
            self.update_held(dt)
            return
        if self.titan_wait and self.on_ground_floor():       # 미뤄 둔 거인화: 땅에 내려서면 바로
            self.try_titan()
            if self.titan_phase:
                return
        if self.slash_t > 0:
            self.slash_t = max(0.0, self.slash_t - dt)
            if not self.slash_done and 1 - self.slash_t / self.slash_total >= self.slash_at:
                self.strike()
            if self.slash_t <= 0:
                self.run_phase = 0.3          # 베기 그림의 끝이 달리기 3번째 장과 이어진다
        # 맞지 않고 버티는 동안 체력이 천천히 다시 찬다
        self.safe_t += dt
        if not self.dead and self.safe_t >= REGEN_DELAY:
            self.hp = min(self.max_hp, self.hp + REGEN * dt)
        was_face = self.face
        self.state_machine.update(dt)
        if self.riding:
            self.update_ride(dt)
        if abs(self.vx) >= HERO_IDLE_SPEED:
            self.run_phase = (self.run_phase + max(abs(self.vx), HERO_JOG) * dt / HERO_STRIDE) % 1.0
        self.update_turn(dt, was_face)

    # ------------------------------------------------ 그리기
    def update_turn(self, dt, was_face):
        """땅에서 보는 방향이 바뀌면 앞모습을 거쳐 돈다. 도는 중에 다시 바꾸면 지금 모습에서 되돌아간다"""
        self.turn_t = max(0.0, self.turn_t - dt)
        if self.face != was_face:
            on_ground = self.state_machine.cur_state is self.GROUND
            self.turn_t = HERO_TURN_TIME - self.turn_t if on_ground and not self.dead and self.curve_k <= 0 else 0.0

    def draw_escape(self, sx, sy):
        """붙잡혔을 때: 주인공 둘레에 연한 원이 깔리고, 스페이스바를 누를 때마다 주인공 자리에서
        바깥으로 밝은 원이 넓어지며 채워진다. 다 채우면 빠져나온다. HUD 에서 맨 위에 그린다"""
        cx, cy = sx, sy + 22                            # 거인 주먹 가운데
        R = 78                                          # 원 반지름
        k = min(1.0, self.mash / HOLD_PRESSES)
        self.esc_k = getattr(self, 'esc_k', 0.0)
        self.esc_k += (k - self.esc_k) * 0.35            # 채워지는 원이 부드럽게 넓어진다
        t = max(0.0, self.held_t / HOLD_TIME)
        beat = 0.5 + 0.5 * math.sin(self.anim_t * (8 + 14 * (1 - t)))     # 시간이 없을수록 빨리 두근거린다

        def disc(rad, col, a):
            """픽셀 느낌의 꽉 찬 원 (2px 줄로 쌓는다)"""
            for dy in range(-int(rad), int(rad) + 1, 2):
                w = int(math.sqrt(max(0.0, rad * rad - dy * dy)))
                render.rect(cx - w, cy + dy, cx + w, cy + dy + 2, col, a)

        d = max(0.0, min(1.0, (0.6 - t) / 0.6))         # 위험: 남은 시간이 60% 아래로 내려가면 0 → 1
        if d > 0.5:                                     # 거의 다 됐다: 원이 떨린다
            cx += random.uniform(-2, 2) * d
            cy += random.uniform(-2, 2) * d
        base = (int(240 + (235 - 240) * d), int(244 + (70 - 244) * d), int(248 + (60 - 248) * d))
        disc(R, base, 40 + 25 * beat + 45 * d * beat)   # 연한 원: 시간이 없을수록 붉게, 세게 두근거린다
        if self.esc_k > 0.02:
            rr = R * self.esc_k
            disc(rr, (250, 252, 255), 80 if self.mash_t > 0 else 60)      # 안쪽에서 바깥으로 차는 원
        blink = 0.7 + 0.3 * math.sin(self.anim_t * 18)
        render.text('SPACE', cx, cy - R - 14, 13, (240, 240, 235), 'center', alpha=blink)

    def swing_frame(self):
        """칼 휘두르기 진행 칸. 앞쪽을 빠르게 넘겨 키를 누르자마자 칼이 나간다"""
        F = self.sheet.frames
        n = F['slash']
        return min(n - 1, int((1 - self.slash_t / self.slash_total) ** 0.7 * n))

    def wire_slash_frame(self):
        """와이어 베기 칸: 젖히는 앞부분(9장)은 빠르게, 내리치고 돌아오는 뒷부분은 천천히"""
        F = self.sheet.frames
        n = F['wire_slash']
        k = 1 - self.slash_t / self.slash_total
        if k < HERO_WIRE_SLASH_HIT:
            return int(k / HERO_WIRE_SLASH_HIT * 9)
        return min(n - 1, 9 + int((k - HERO_WIRE_SLASH_HIT) / (1 - HERO_WIRE_SLASH_HIT) * (n - 9)))

    def hit_slash_pos(self):
        """도약 베기 진행 (장 단위 실수): 도약하며 칼을 뻗는 앞부분은 빠르게, 휘두르는 장부터는 천천히"""
        F = self.sheet.frames
        n = F['hit_slash']
        k = 1 - self.slash_t / self.slash_total
        if k < HERO_HIT_SLASH_HIT:
            return k / HERO_HIT_SLASH_HIT * LEAP_WIND
        return LEAP_WIND + (k - HERO_HIT_SLASH_HIT) / (1 - HERO_HIT_SLASH_HIT) * (n - LEAP_WIND)

    def hit_slash_frame(self):
        F = self.sheet.frames
        return min(F['hit_slash'] - 1, int(self.hit_slash_pos()))

    def pick_frame(self):
        F = self.sheet.frames
        st = self.state_machine.cur_state
        if self.dead:                     # 뒤로 넘어가는 모션 뒤 누운 자세 그대로
            return 'death', min(F['death'] - 1, int(self.death_t / DEATH_ANIM * F['death'])), 0.0
        if self.held:                     # 손에 쥐여 버둥거린다 (누를 때마다 몸을 비튼다)
            return 'hit', (1 if self.mash_t > 0 else 0) + int(self.anim_t * 8) % 2, 0.0
        if st is self.TORNADO:
            return 'spinE', loop(F['spinE'], self.anim_t, 30), 0.0
        if self.hit_t > 0:
            return 'hit', min(F['hit'] - 1, int((0.45 - self.hit_t) / 0.45 * F['hit'])), 0.0
        if self.curve_k > 0 and st is self.GROUND:
            return 'curve', min(F['curve'] - 1, int(smooth(self.curve_k) * F['curve'])), 0.0
        if self.land_t > 0 and st is self.GROUND:
            k = 1 - self.land_t / self.land_total
            return 'land', min(F['land'] - 1, int(k * F['land'])), 0.0
        if st is self.WIRE and self.launch_t > 0:   # 스프링처럼 튀어 오른다
            n = F['launch'] - LAUNCH_CROUCH
            return 'launch', LAUNCH_CROUCH + min(n - 1, int((1 - self.launch_t / HERO_WIRE_SPRING) * n)), 0.0
        if self.turn_t > 0 and st is self.GROUND:
            n = F['curve']               # 느릴 때도 서지 않고, 다리를 굴리며 도는 그림을 쓴다
            return 'curve', min(n - 1, int((1 - self.turn_t / HERO_TURN_TIME) * n)), 0.0
        if st is self.WIRE and self.reeling:
            vx, vy = self.vx * self.face, self.vy
            rad = max(-0.9, min(0.9, math.atan2(vy, max(1.0, vx)) - 0.05))
            if self.slash_t > 0:              # 와이어로 날아가며 벤다
                return 'wire_slash', self.wire_slash_frame(), rad
            return 'wire', loop(F['wire'], self.anim_t, 20), rad
        if self.slash_t > 0 and self.slash_row == 'hit_slash':
            return 'hit_slash', self.hit_slash_frame(), 0.0
        if self.slash_t > 0:
            return 'slash', self.swing_frame(), 0.0
        if st is self.AIR or st is self.WIRE:
            # 프레임을 속도로 고른다: 막 뛰어오를 땐 앞 절반의 처음(웅크리기 시작) → 꼭대기에서 끝(다 웅크림),
            # 떨어지기 시작하면 뒤 절반의 처음 → 빨리 떨어질수록 끝(다리를 펴고 팔을 벌림)
            if self.vy < -HERO_LAND_SPEED:    # 빠르게 떨어지는 중
                return 'fall', loop(F['fall'], self.anim_t, 10), 0.0
            half = F['air'] // 2
            if self.vy > 0:
                k = 1 - min(1.0, self.vy / AIR_RISE_V)
                return 'air', min(half - 1, int(k * half)), 0.0
            k = min(1.0, -self.vy / AIR_FALL_V)
            return 'air', half + min(half - 1, int(k * half)), 0.0
        if 'idle' in F and abs(self.vx) < HERO_IDLE_SPEED:
            return 'idle', loop(F['idle'], self.anim_t, 6), 0.0
        if 'jog' in F and abs(self.vx) < JOG_BELOW:   # 느릴 때 쓰는 가벼운 달리기 (동료 시트에만 있다)
            return 'jog', int(self.run_phase * F['jog']) % F['jog'], 0.0
        return 'run', int(self.run_phase * F['run']) % F['run'], 0.0

    def draw(self):
        if self.hidden:
            return
        if self.held:                     # 거인 주먹 속에 있다: 거인 그림(hold 줄)에 함께 그려져 있다
            return
        if self.titan_phase == 'bite':
            titan_mod.draw_bite(self, self.titan_t)
            return
        if self.titan_phase == 'charge':
            titan_mod.draw_charge(self, self.titan_t)
            return
        if self.titan_phase:              # 거인은 거인 몸과 함께 길 뒤에 그린다 (play_mode.render_scene)
            return
        # 와이어 줄 (연출 장면에서는 그리지 않는다)
        if self.hook and not camera.shots:
            hx, hy = self.hook
            wy = self.y + HERO_HEIGHT * 0.3            # 와이어가 나오는 허리 높이
            sx1, sy1 = camera.to_screen(self.x, wy)
            sx2, sy2 = camera.to_screen(hx, hy)
            nx, ny = -(sy2 - sy1), sx2 - sx1
            n = math.hypot(nx, ny) or 1
            nx, ny = nx / n * 1.5, ny / n * 1.5
            render.line(sx1 + nx, sy1 + ny, sx2 + nx, sy2 + ny, (230, 236, 245), 230)
            render.line(sx1 - nx, sy1 - ny, sx2 - nx, sy2 - ny, (200, 210, 225), 200)
        # 와이어가 닿을 나무 미리 보기
        if self.preview and not (self.hook and self.hook == self.preview):
            px, py = camera.to_screen(*self.preview)
            render.tint(self.ring, (255, 255, 255), 0.75)
            self.ring.composite_draw(self.anim_t * 1.5, '', px, py, 30, 30)
            render.untint(self.ring)

        self.draw_sprite()

        # 생명·가스는 왼쪽 위 HUD 에만 보인다 (머리 위 막대는 없앴다)

    def draw_sprite(self):
        """주인공 그림만 그린다. 거인 손에 잡혔을 때는 거인이 제 몸보다 먼저 불러 주먹 뒤에 그린다"""
        if self.riding:
            self.draw_ride()
            return
        row, frame, rad = self.pick_frame()
        sx, sy = camera.to_screen(self.x, self.y)
        alpha = 0.35 if self.invuln > 0 and not self.dead and int(self.invuln * 12) % 2 else 1.0
        sh = self.sheet
        if self.spear_equipped and not (self.dead or self.held):
            armed = sheet('hero_spear')
            if row in armed.frames:
                sh = armed
        sh.image.opacify(alpha)
        flip = '' if self.face > 0 else 'h'
        size, angle = sh.draw, rad * self.face
        if row == 'curve':                # 오른쪽으로 달리다 왼쪽으로 도는 그림: 반대면 통째로 뒤집는다
            came_from = self.curve_from if self.curve_k > 0 else -self.face
            flip = '' if came_from > 0 else 'h'
            arc = math.sin(math.pi * smooth(self.curve_k))
            size = sh.draw * (1 + HERO_CURVE_DEPTH * arc)    # 원을 돌며 화면 쪽으로 다가오고
            sy -= HERO_CURVE_DROP * arc                   # 조금 아래로 내려왔다가 돌아간다
            angle = came_from * HERO_CURVE_LEAN * arc     # 몸은 커브 안쪽으로 기운다
        if row == 'hit_slash':            # 도약 베기: 발이 뜬 장 동안 낮은 포물선
            a = (self.hit_slash_pos() - LEAP_AIR[0]) / (LEAP_AIR[1] - LEAP_AIR[0])
            if 0 < a < 1:
                sy += HERO_LEAP_LIFT * math.sin(math.pi * a)
        h = (sh.cell / 2 - sh.base) * size / sh.cell           # 발에서 그림 가운데까지: 기울어도 발은 제자리
        px, py = sx - math.sin(angle) * h, sy + math.cos(angle) * h
        if row == 'wire_slash':           # 날아가는 몸은 몸 가운데를 축으로 돈다
            px, py = sx, sy + h
        sh.image.clip_composite_draw(frame * sh.cell, (len(sh.rows) - 1 - sh.rows.index(row)) * sh.cell, sh.cell, sh.cell,
                                       angle, flip, px, py, size, size)
        sh.image.opacify(1.0)

    def update_ride(self, dt):
        if self.ride_clock == 0.0 and abs(self.vx) < RIDE_STAND_BELOW:
            return
        if not self.riders:
            self.riders = [Rider(i, *pose) for i, pose in enumerate(RIDE_COMPANIONS)]
        self.ride_clock += dt
        self.ride_t += dt * min(1.0, abs(self.vx) / self.speed_cap)
        for rider in self.riders:
            rider.update(dt, self)

    def draw_ride(self):
        """결말: 말 탄 그림. 256px 그림을 정확히 절반으로 그려 또렷하게. 느리면 말이 서 있는 장"""
        if self.ride_img is None:
            with open('resource/hero/ride_meta.json') as f:
                self.ride_meta = json.load(f)
            self.ride_img = render.image('hero/ride.png')
            self.ride_companion = render.image('hero/ride_hooded.png')
        m = self.ride_meta
        cell, size = m['cell'], m['cell'] / 2
        offset_y = (cell / 2 - m['base']) * size / cell
        flip = '' if self.face > 0 else 'h'
        moving = abs(self.vx) >= RIDE_STAND_BELOW
        stride = self.ride_t * RIDE_FPS
        frame = 1 + int(stride) % m['gallop'] if moving else m['stand']
        sx, sy = camera.to_screen(self.x, self.y)
        horses = sorted((rider for rider in self.riders if rider.started and camera.visible(rider.x, rider.x)),
                        key=lambda rider: rider.scale)
        shadow = render.image('puff.png')
        render.tint(shadow, (55, 48, 38), 0.31)
        for rider in horses:
            x, _ = camera.to_screen(rider.x, self.y)
            shadow.draw(x, sy + 1, 101 * rider.scale, 11 * rider.scale)
        shadow.draw(sx, sy + 1, 101, 11)
        render.untint(shadow)
        for rider in horses:
            x, _ = camera.to_screen(rider.x, self.y)
            self.ride_companion.clip_composite_draw(
                rider.frame(m) * cell, 0, cell, cell, 0, flip,
                x, sy + offset_y * rider.scale, size * rider.scale, size * rider.scale)
        self.ride_img.clip_composite_draw(frame * cell, 0, cell, cell, 0, flip,
                                          sx, sy + offset_y, size, size)
