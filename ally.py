"""동료 (리바이·미카사): 주인공과 같은 몸(달리기·와이어·공중·착지·베기)을 AI 가 조작한다.

몸은 player.Player 를 그대로 물려받는다. 주인공은 마우스와 키로 조작하지만,
동료는 머리(think)가 세상 좌표 목표(goal_x)를 정하고 와이어를 걸고(wire_to) 베기(slash)를 누른다.
- 와이어마다 가스를 쓰고, 땅에서 스스로 보충한다. 합류할 때 먼 곳에서만 와이어를 쓴다.
- 화면 흔들림은 없고 효과음은 베는 소리만 낸다.
- 체력이 다하면 잠시 빠졌다가 주인공 곁으로 다시 떨어져 내려온다.
- 주인공 곁의 일반 거인을 우선 공격한다. 보스전에서는 한 번씩 베고 물러서서 지원한다.
그림은 tools/make_mates.py 가 주인공 시트와 같은 줄 구성으로 만든다 (resource/levi, resource/mikasa).
"""
import contextlib
import math
import random

import camera
import effect
import map_data
import play_mode
import render
import sound
from config import *
from giant import GRAB_FRONT
from player import Player, sheet, ATTACK, HIT_DMG, RUN_MAX, START_HP, AIR_NECK_V

DOWN_TIME = 20.0         # 쓰러지면 이만큼 빠졌다가 주인공 곁으로 돌아온다
WIRE_CD = 0.9            # 와이어를 다시 걸기까지 (너무 자주 걸면 정신없다)
VIEW_PAD = 80.0          # 동료는 화면 안에서만 움직인다: 화면 가장자리에서 이만큼 안쪽까지
GAS_SPARE = 30.0         # 가스가 이보다 적으면 돌아다닐 때는 와이어를 쓰지 않는다 (싸울 때·피할 때만)
LOUD = ('slash', 'slash_crit')                     # 동료가 내는 효과음은 베는 소리뿐


@contextlib.contextmanager
def quiet():
    """동료가 움직이는 동안: 화면 흔들림은 막고, 효과음은 베는 소리만 낸다"""
    shake, sfx = camera.shake, sound.sfx
    camera.shake = lambda *a, **k: None
    sound.sfx = lambda name, *a, **k: sfx(name, *a, **k) if name in LOUD else None
    try:
        yield
    finally:
        camera.shake, sound.sfx = shake, sfx


class Mate(Player):
    """주인공의 몸 + AI 머리. 인물마다 아래 값만 다르다."""
    NAME = ''
    SKIN = ''
    HP = 0.6             # 체력: 주인공 처음 체력에 대한 비율
    THINK = 0.2          # 판단 간격 (반응 속도): 짧을수록 빠르다
    FOLLOW_OFFSET = -140.0   # 주인공이 보는 쪽을 기준으로 합류할 자리
    SEEK = 650.0         # 내 둘레 이 거리 안의 거인을 찾는다
    FLY = 0.35           # 다음 지점이 멀 때 달리지 않고 와이어로 날아갈 확률
    REST = 2.0           # 한 번 벤 뒤 다음 공격까지 쉬는 시간
    PROTECT = 0.0        # 주인공 곁 거인을 얼마나 먼저 노리나 (미카사)
    BIG_FIRST = 0.0      # 큰 거인을 얼마나 먼저 노리나 (리바이)
    BIG = 0.2            # 큰 거인(4m 이상)에게 주는 피해 비율
    POWER = 0.5          # 작은 거인에게 주는 피해 비율
    SPIN = False         # 큰 거인 발치에서 회전 베기(회오리 W)를 쓰나
    FINISH_TARGET = False
    COLOR = (255, 255, 255)

    def __init__(self, index):
        super().__init__()
        self.is_hero = False
        self.sheet = sheet(self.SKIN)
        self.max_hp = self.hp = START_HP * self.HP
        self.gas_max = START_GAS
        self.has_tornado = self.SPIN
        hero = play_mode.player
        self.move_bounds = hero.move_bounds
        self.follow_offset = self.FOLLOW_OFFSET * (1 + 0.15 * index)
        self.target = None         # 노리는 거인
        self.x = self.follow_x(hero)
        self.y, self.lane = float(LANE_Y[0]), 0
        self.face = hero.face
        self.goal_x = self.x       # 가려는 x (세상 좌표). 달릴 때·공중에서 이쪽으로 간다
        self.think_t = random.uniform(0, self.THINK)
        self.rest_t = 1.0
        self.dodge_t = 0.0
        self.wire_cd = 0.0
        self.down_t = 0.0

    # ------------------------------------------------ 몸: 주인공 입력 대신
    def goal_dx(self):
        lo, hi = self.view()
        return max(lo, min(hi, self.goal_x)) - self.x

    def run_target(self):
        """가까운 합류 지점 앞에서 감속하고, 뒤처지면 속도를 내서 따라잡는다."""
        dx = self.goal_dx()
        speed = (abs(dx) - MATE_ARRIVE) * 5.0
        if speed < HERO_IDLE_SPEED:
            return 0.0
        top = 600.0 if abs(dx) > MATE_CATCHUP_DISTANCE or not self.in_view(self.x) else RUN_MAX
        return math.copysign(min(top, speed), dx)

    def air_target(self):
        return max(-HERO_AIR_SPEED, min(HERO_AIR_SPEED, self.goal_dx() * 4.0))

    def view(self):
        """평소에는 화면 안에 머물고, 끝까지 쫓는 중에는 맵 경계까지 움직인다."""
        if self.FINISH_TARGET and self.target is not None and self.target.alive() and not self.target.boss:
            return self.move_bounds
        left, right = self.move_bounds
        lo = max(left, camera.x + VIEW_PAD)
        hi = min(right, camera.x + camera.view_w() - VIEW_PAD)
        return (lo, hi) if lo <= hi else self.move_bounds

    def in_view(self, x):
        lo, hi = self.view()
        return lo <= x <= hi

    def follow_x(self, hero):
        lo, hi = self.view()
        offset = hero.face * self.follow_offset
        goal = hero.x + offset
        if not lo <= goal <= hi:
            goal = hero.x - offset
        return max(lo, min(hi, goal))

    def move_x(self, dx):
        super().move_x(dx)
        lo, hi = self.move_bounds
        if (self.x == lo and self.vx < 0) or (self.x == hi and self.vx > 0):
            self.vx = 0.0
            self.curve_k = 0.0

    def wire_ready(self):
        return (self.wire_cd <= 0 and self.state_machine.cur_state not in (self.WIRE, self.TORNADO)
                and self.has_gas())

    def wire_to(self, wx, wy):
        """세상 좌표 (wx, wy) 쪽 나무나 거인에 와이어를 건다."""
        if not self.wire_ready():
            return False
        cx, cy = self.center()
        skip = self.recent_tree()
        lo, hi = self.view()
        wx = max(lo, min(hi, wx))
        target = map_data.find_anchor(cx, cy, wx, wy, skip, WIRE_CLICK_R)
        if target is None or not self.in_view(target[0]) or (target[0] - cx) * (wx - cx) < 0:
            return False
        tree = None if map_data.hooked_giant else map_data.anchor_tree(wx, wy, cx, cy, skip)
        self.attach_wire(target, tree)
        return True

    def attach_wire(self, target, tree):
        self.last_tree = tree
        self.last_tree_t = self.anim_t
        self.wire_cd = WIRE_CD
        self.use_gas(WIRE_COST)
        self.state_machine.handle_event(('WIRE', target))

    def can_attack(self, g):
        return (g is self.target and g.lane is not None and self.keeps_target(g)
                and (not g.boss or self.rest_t <= 0))

    def deal_hit(self, g, part):
        if not self.can_attack(g):
            return 0.0, False
        if g.boss:
            self.rest_t = MATE_BOSS_REST
            if g.kind == 'armor_boss':
                return g.hit(part, ATTACK * self.blade * MATE_BOSS_POWER, support=True, source_x=self.x)
            return g.hit(part, ATTACK * self.blade * MATE_BOSS_POWER, support=True)
        rate = self.POWER if g.k <= 3 else self.BIG
        return g.hit(part, ATTACK * self.blade * rate,
                     support=not self.FINISH_TARGET, fixed_damage_scale=rate)

    def strike(self):
        if super().strike():
            self.rest_t = max(self.rest_t, self.REST)
            if self.FINISH_TARGET and self.target is not None and not self.target.alive():
                self.think_t = 0.0

    # ------------------------------------------------ 체력
    def alive(self):
        return self.down_t <= 0

    def hurt(self, src_x, n=1):
        if not self.alive() or self.invuln > 0:
            return
        dmg = HIT_DMG.get(n, 15.0 * n)
        self.hp = max(0.0, self.hp - dmg)
        self.safe_t = 0.0
        self.invuln = 1.0
        self.hit_t = 0.45
        d = 1 if self.x >= src_x else -1
        self.vx, self.vy = d * 330.0, 380.0      # 주인공처럼 뒤로 튕겨 날아간다
        self.face = -d
        self.hook, self.reeling = None, False
        if self.state_machine.cur_state is not self.AIR:
            self.state_machine.handle_event(('FALL', None))
        effect.add(effect.PixelNumber(self.x, self.y + 50, f'-{int(dmg)}', (255, 150, 130), 17))
        if self.hp <= 0:
            self.go_down()

    def die(self):
        self.go_down()

    def go_down(self):
        """쓰러진다: 김을 뿜고 사라졌다가 DOWN_TIME 뒤 주인공 곁으로 돌아온다"""
        self.down_t = DOWN_TIME
        self.hidden = True
        self.hook, self.reeling = None, False
        if not self.FINISH_TARGET:
            self.target = None
        effect.steam(self.x, self.y + 18, 3, 14, (220, 220, 220), 20)

    def come_back(self):
        hero = play_mode.player
        self.hidden = False
        self.hp = self.max_hp
        self.invuln = 1.5
        self.x = self.goal_x = self.follow_x(hero)
        self.y, self.vx, self.vy = hero.y + 320.0, 0.0, -100.0   # 위에서 떨어져 내려온다
        self.lane = None
        if self.state_machine.cur_state is not self.AIR:
            self.state_machine.handle_event(('FALL', None))

    def heal(self, more=0):
        self.max_hp += more * 10
        self.hp = self.max_hp
        if self.down_t > 0:
            self.down_t = 0.01

    def grab_by(self, g):
        return False                   # 붙잡기는 주인공만 당한다

    # ------------------------------------------------ 머리
    def pick_target(self):
        """가까운 일반 거인을 먼저 고르고, 에렌 곁에 보스만 있으면 지원한다."""
        hero = play_mode.player
        best, best_key = None, (True, float('inf'))
        for g in play_mode.giants():
            if g.boss:
                if not self.is_boss_support_target(g, MATE_BOSS_REACH):
                    continue
            elif not self.is_support_target(g, MATE_SUPPORT_REACH):
                continue
            if abs(g.x - self.x) > self.SEEK or not self.in_view(g.x):
                continue
            score = abs(g.x - self.x) - self.PROTECT * max(0.0, 400 - abs(g.x - hero.x)) - self.BIG_FIRST * g.k
            key = (bool(g.boss), score)
            if key < best_key:
                best, best_key = g, key
        return best

    def is_boss_support_target(self, g, reach):
        return (g.alive() and g.lane is not None and g.entrance_x is None
                and g.support_damage_room() > 0 and abs(g.x - play_mode.player.x) <= reach)

    def is_support_target(self, g, reach=MATE_SUPPORT_LEASH):
        hero = play_mode.player
        return (g.alive() and g.lane is not None and not g.boss and not g.mid
                and (self.FINISH_TARGET or g.hp > MATE_FINISH_HP) and abs(g.x - hero.x) <= reach)

    def keeps_target(self, g):
        if g.boss:
            return self.is_boss_support_target(g, MATE_BOSS_LEASH) and self.in_view(g.x)
        if self.FINISH_TARGET:
            return g.alive() and not g.boss and not g.mid
        return self.is_support_target(g)

    def danger(self):
        """동료의 현재 위치가 실제로 공격 범위에 들어오는지 확인한다."""
        cx, cy = self.center()
        for g in play_mode.giants():
            if not g.alive() or g.lane is None:
                continue
            if g.state == 'grab' and not g.grabbed and g.in_grab_zone(cx, cy, GRAB_FRONT, 20):
                return g
            if g.state == 'lunge' and g.in_lunge_zone(cx, cy):
                return g
            if g.state == 'lunge_warn' and 0 < (cx - g.x) * g.dir < g.lunge_reach() and g.y <= cy < g.lunge_top():
                return g
            if g.state == 'swat' and math.dist((cx, cy), g.nape()) < g.swat_r():
                return g
        return None

    def think(self):
        """THINK 초마다: 피할지, 누구를 노릴지, 어떻게 다가갈지 정한다"""
        t = self.target
        if t is not None and (not self.keeps_target(t) or t not in play_mode.giants()
                              or (not self.FINISH_TARGET and not self.in_view(t.x))):
            self.target = None
        if self.target is None and (self.FINISH_TARGET or self.rest_t <= 0):
            self.target = self.pick_target()

        if self.dodge_t > 0:
            return
        g = self.danger() if not self.slash_t and self.rest_t <= 0 else None
        if g is not None:
            away = 1 if self.x >= g.x else -1          # 공격하는 거인 반대쪽 높은 나무로 피한다
            self.goal_x = self.x + away * 320
            self.wire_to(self.goal_x, self.y + 150)
            self.dodge_t = 0.4
            return
        t = self.target
        if t is None or (self.rest_t > 0 and (t.boss or not self.FINISH_TARGET)):
            self.roam()
            return
        if self.rest_t > 0:
            self.goal_x = t.x + math.copysign(t.reach_x() + SLASH_REACH / 2, self.x - t.x)
            return
        self.engage(t)

    def roam(self):
        """거인이 없으면 정해진 자리에 합류해 같은 쪽을 살핀다."""
        hero = play_mode.player
        self.goal_x = self.follow_x(hero)
        if not self.run_target() and abs(self.vx) < HERO_IDLE_SPEED and self.lane is not None:
            self.face = hero.face
        far = abs(self.goal_dx()) > MATE_CATCHUP_DISTANCE
        high = hero.y - self.y > LANE_GAP * 1.5
        if (far or high) and self.gas >= GAS_SPARE and random.random() < self.FLY:
            self.wire_to(self.goal_x, hero.y + 60)

    def engage(self, g):
        floor = self.floor()
        self.goal_x = g.x
        if g.lane is None:
            return
        if self.SPIN and self.lane is not None and g.k >= 4 and g.part_for(floor) == 'ankle' \
                and abs(g.x - self.x) <= g.reach_x() + SLASH_REACH and self.cool['W'] <= 0:
            self.tornado()                              # 리바이: 큰 거인 발치에서 회전하며 목덜미까지 솟아오른다
            return
        if not self.slash_t and g.part_for(floor) != 'neck' and self.slash_part(g, floor) != 'neck' and self.wire_ready():
            if not self.wire_to_neck(g) and self.FINISH_TARGET and floor < g.lane:
                self.wire_to(g.x, LANE_Y[floor + 1] + ANCHOR_H)

    def wire_to_neck(self, g):
        """목덜미 가까이 지나가는 경로를 만드는 나무를 고른다."""
        cx, cy = self.center()
        nx, ny = g.nape()
        lo, hi = self.view()
        skip = self.recent_tree()
        best = None
        for ax, ly, _ in map_data.anchors[g.neck_floor()]:
            if not lo <= ax <= hi or abs(ax - nx) > MATE_NECK_ANCHOR_REACH or (ax, ly) == skip:
                continue
            ay = max(ly + ANCHOR_LOW, min(ly + ANCHOR_H, ny))
            dx, dy = ax - cx, ay - cy
            length_sq = dx * dx + dy * dy
            if length_sq < 30 ** 2:
                continue
            t = max(0.0, min(1.0, ((nx - cx) * dx + (ny - cy) * dy) / length_sq))
            gap = math.hypot(nx - (cx + t * dx), ny - (cy + t * dy))
            if gap <= AIR_NECK_V:
                score = gap + abs(ax - nx) * 0.1
                if best is None or score < best[0]:
                    best = (score, (ax, ay), (ax, ly))
        if best is not None:
            map_data.hooked_giant = None
            self.attach_wire(best[1], best[2])
            return True
        if g.boss and 60 < math.hypot(nx - cx, ny - cy) <= GIANT_HOOK_RANGE:
            map_data.hooked_giant = g
            self.attach_wire((nx, ny), None)
            return True
        return False

    def act(self):
        """고른 적에게만 베기를 시도한다."""
        if self.rest_t > 0 or self.dodge_t > 0 or self.cool['Q'] > 0 or self.slash_t > 0:
            return
        g = self.target
        if g is None or not self.can_attack(g):
            return
        part = self.slash_part(g, self.floor())
        if part == 'neck' or (part is not None and self.state_machine.cur_state is not self.WIRE):
            self.slash()

    # ------------------------------------------------ 갱신
    def update(self, dt):
        if camera.shots:                          # 연출 장면 동안은 멈춰 있는다
            self.preview = None
            return
        if self.down_t > 0:
            self.down_t -= dt
            if self.down_t <= 0:
                self.come_back()
            return
        self.rest_t = max(0.0, self.rest_t - dt)
        self.dodge_t = max(0.0, self.dodge_t - dt)
        self.wire_cd = max(0.0, self.wire_cd - dt)
        self.think_t -= dt
        if self.think_t <= 0 and not self.dead and self.hit_t <= 0 and self.state_machine.cur_state is not self.TORNADO:
            self.think_t = self.THINK
            with quiet():
                self.think()
        if not self.dead and self.hit_t <= 0:
            self.act()
        if self.state_machine.cur_state is self.GROUND and not self.held:
            self.gas = min(self.gas_max, self.gas + ALLY_GAS_REGEN * dt)
        with quiet():
            super().update(dt)
        self.preview = None                              # 와이어 미리 보기 고리는 주인공만

    def draw(self):
        if self.hidden:
            return
        if not camera.visible(self.x - 60, self.x + 60) and not self.hook:
            return
        super().draw()
        sx, sy = camera.to_screen(self.x, self.y)
        top = sy + HERO_HEIGHT + 8                     # 머리 위: 이름 색 점과 체력
        k = self.hp / self.max_hp
        render.rect(sx - 12, top, sx + 12, top + 3, (10, 10, 14), 160)
        render.rect(sx - 12, top, sx - 12 + 24 * k, top + 3, self.COLOR, 230)
        g = self.gas / self.gas_max                     # 그 아래 가스
        render.rect(sx - 12, top - 3, sx + 12, top - 1, (10, 10, 14), 140)
        render.rect(sx - 12, top - 3, sx - 12 + 24 * g, top - 1, (170, 225, 255), 210)


class Levi(Mate):
    """리바이: 가장 빠르고 정확하다. 큰 거인을 먼저 노리고, 발치에서 회전 베기로 목덜미까지 솟아오른다."""
    NAME = '리바이'
    SKIN = 'levi'
    COLOR = (160, 195, 255)
    HP = 0.8
    THINK = 0.12
    FOLLOW_OFFSET = 190.0   # 앞에서 경계한다
    SEEK = 800.0
    FLY = 0.55
    REST = 1.8
    BIG_FIRST = 60.0
    BIG = 0.35
    SPIN = True


class Mikasa(Mate):
    """미카사: 에렌 근처에서 고른 거인을 쓰러뜨린 뒤 다음 상대로 넘어간다."""
    NAME = '미카사'
    SKIN = 'mikasa'
    COLOR = (240, 110, 110)
    HP = 0.7
    THINK = 0.16
    FOLLOW_OFFSET = -150.0   # 뒤에서 주인공을 엄호한다
    SEEK = 550.0
    FLY = 0.3
    REST = 0.85
    FINISH_TARGET = True
    PROTECT = 1.2
    BIG = 0.25
