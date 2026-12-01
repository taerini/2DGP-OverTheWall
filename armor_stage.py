"""시간시나 갑옷 거인전. 다섯 층을 오르내리며 갑옷이 열린 순간을 노린다."""

import json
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
from giant import DEAD_FADE, Giant
from projectile import Rock, ThunderSpear


mode = 'armor'
solo_boss = spawn_paused = True
ATTACK_TRAVEL = {'charge': 0.48, 'slam': 0.30}
DOWN_TIME = 0.9
# 예고, 이동, 타격 뒤에 쓰는 그림과 각 구간의 시작·끝 장
ATTACK_POSES = {
    'charge': (('charge', 0.0, 0.22), ('charge', 0.22, 0.98), ('land', 0.18, 0.95)),
    'sweep': (('punch', 0.0, 0.38), None, ('punch', 0.45, 0.98)),
    'stomp': (('land', 0.95, 0.02), None, ('land', 0.13, 0.98)),
    'slam': (('land', 0.96, 0.38), ('run', 0.20, 0.78), ('land', 0.05, 0.99)),
    'follow': (('punch', 0.88, 0.12), None, ('punch', 0.47, 0.99)),
    'counter': (('punch', 0.0, 0.40), None, ('broken', 0.1, 0.85)),
}
boss = None
arena = ARMOR_ARENA
supply_bounds = ARMOR_ARENA
city_start = WALL_X + 10.0
spear_card_due = False
defeat_shot_started = False
spear_cd = 0.0
demo_wire_cd = 0.0
demo_strikes = set()


def init():
    import spear_guide
    spear_guide.stop()
    play_mode.wall.away = play_mode.fortress.hidden = True
    play_mode.skip_intro()
    p = play_mode.player
    # 바로 시작해도 이야기대로 왔을 때와 같은 자리(시간시나 안쪽, 짐승 거인 뒤)에서 싸운다. 맵은 우리 벽부터 이어져 있다
    from boss_stage import BEAST_AT
    entry = SHIGANSHINA_START + BEAST_AT + ARMOR_ENTRY_FORWARD
    offset = min(entry - ARMOR_PLAYER_X, map_data.world_right() - ARMOR_ARENA[1])
    p.x, p.auto_x = ARMOR_PLAYER_X + offset, None
    start_fight(tuple(x + offset for x in ARMOR_ARENA), ARMOR_BOSS_X + offset, SHIGANSHINA_START)
    play_mode.background.enter_armor_town(SHIGANSHINA_START, now=True)
    camera.set_view(ARMOR_CAMERA_ZOOM, at=0.5, now=True)
    camera.reset(camera_focus(p))


def enter_from_beast(entry, city_left):
    from gas_pickup import place_supplies
    p = play_mode.player
    offset = min(entry - ARMOR_PLAYER_X, map_data.world_right() - ARMOR_ARENA[1])
    bounds = tuple(x + offset for x in ARMOR_ARENA)
    for layer in (LAYER_GIANT, LAYER_PROJECTILE):
        for obj in game_world.objects(layer):
            game_world.remove_object(obj)
    if p.hook_giant is not None:
        p.state_machine.handle_event(('FALL', None))
        p.hook_giant = None
    play_mode.stage = __import__(__name__)
    start_fight(bounds, min(bounds[1] - 105, max(ARMOR_BOSS_X + offset, p.x + 340)), city_left)
    place_supplies(p, True, bounds=supply_bounds)
    if play_mode.background.town_transition is None:   # 짐승 격파 뒤 걸어오며 이미 시가지 배경으로 바뀌었다
        play_mode.background.enter_armor_town(city_left)
    camera.set_view(ARMOR_CAMERA_ZOOM, at=0.5)


def start_fight(bounds, boss_x, city_left):
    global boss, arena, supply_bounds, city_start, defeat_shot_started, spear_cd, demo_wire_cd
    p = play_mode.player
    left, right = p.move_bounds
    right = max(right, boss_x + ARMOR_CITY_AFTER_BOSS)
    p.move_bounds = (left, right)
    camera.right_edge = max(camera.right_edge, right + 310)
    city_start, arena, supply_bounds = city_left, (city_left, right), bounds
    map_data.extend_city(city_start, camera.right_edge)
    p.titan_wait = False
    boss = ArmorGiant(boss_x)
    game_world.add_object(boss, LAYER_GIANT)
    defeat_shot_started = False
    spear_cd = demo_wire_cd = 0.0
    demo_strikes.clear()
    global spear_card_due
    if not p.has_spear:
        if play_mode.demo.ON:
            from upgrade import SPEAR_CARD, apply
            apply(SPEAR_CARD)
        else:
            spear_card_due = True       # 바로 시작했을 때: 첫 화면이 뜨면 뇌창 획득 화면과 사용법을 보여 준다
    play_mode.hud.show_banner('갑옷 거인', '몸짓을 보고 와이어로 층과 거리를 바꿔라')


def update(dt):
    global defeat_shot_started, spear_card_due
    import spear_guide
    spear_guide.update(dt)
    if spear_card_due and not camera.shots:
        import spear_card_mode
        spear_card_due = False
        spear_card_mode.offer(spear_guide.start)
    if boss.alive():
        update_spear(dt)
        return
    p = play_mode.player
    if p.dead or play_mode.end_t is not None:
        return
    if not defeat_shot_started:
        defeat_shot_started = True
        for projectile in game_world.objects(LAYER_PROJECTILE):
            game_world.remove_object(projectile)
        play_mode.hud.show_banner('갑옷 거인 격파', '')
        camera.play([dict(x=boss.x, zoom=0.78, y=boss.y - 130,
                          move=ARMOR_DEFEAT_PAN, hold=DOWN_TIME + ARMOR_DEFEAT_HOLD)])
    elif boss.state_t >= DOWN_TIME + ARMOR_DEFEAT_HOLD:
        from boss_stage import enter_colossal
        enter_colossal(boss.x, city_start)


def update_spear(dt):
    global spear_cd
    spear_cd = max(0.0, spear_cd - dt)


def retry():
    from boss_stage import prepare_next
    return prepare_next('armor')


def camera_focus(p):
    """고정된 배율에서 주인공과 갑옷 거인 사이로 카메라를 이동한다."""
    if not boss.alive():
        return p.x
    lead = SCREEN_W / (2 * camera.target_zoom) - 240
    return p.x + max(-lead, min(lead, (boss.x - p.x) / 2))


def toggle_spear():
    p = play_mode.player
    if not p.has_spear or p.titan_phase or p.state_machine.cur_state is p.TORNADO:
        return
    p.spear_equipped = not p.spear_equipped
    if p.spear_equipped:
        p.slash_t = 0.0
        p.leaping = False
        p.preview = None
    spear_switch_fx(p)


def spear_switch_fx(p):
    """뇌창을 꺼낼 때: 철컥 소리와 함께 손에서 금빛 번개가 튀고 원이 퍼진다. 넣을 때: 칼날이 번쩍인다."""
    x, y = p.center()
    if p.spear_equipped:
        sound.sfx('thunder_spear_equip')
        effect.add(effect.Ring(x, y, 170, (255, 214, 120), 0.45))
        effect.add(effect.Spark(x, y, (255, 226, 150)))
        effect.add(effect.Aura(x, y, 90, 0.16))          # 몸 둘레로 굵은 번개
        for _ in range(7):
            effect.add(effect.SparkArc(x, y, 110, 0.25))
        effect.add(effect.FloatText(x, y + 95, '뇌창 장착', (255, 214, 120), 24))
        play_mode.flash_t = max(play_mode.flash_t, 0.10)
        camera.shake(0.18, 8)
    else:
        sound.sfx('blade_draw')
        effect.add(effect.Ring(x, y, 130, (220, 232, 245), 0.4))
        effect.add(effect.Spark(x, y, (235, 242, 250)))
        effect.add(effect.Spark(x + 20, y + 20, (255, 255, 255)))       # 칼날이 번쩍
        effect.add(effect.FloatText(x, y + 95, '칼 장착', (220, 232, 245), 24))


def aim_point(p):
    sx, sy = p.mouse
    return camera.to_world(sx - camera.shake_dx, sy - camera.shake_dy)


def spear_origin(p, target_x):
    side = 1 if target_x > p.x else -1
    return p.x + side * 10, p.y + HERO_HEIGHT * 0.58


def fire_spear(x, y, on_impact=None):
    global spear_cd
    p = play_mode.player
    if not p.spear_equipped or spear_cd > 0 or p.titan_phase or p.held or p.dead or play_mode.end_t is not None:
        return
    if p.spear_ammo <= 0:
        play_mode.hud.show_message('뇌창 탄약이 없다')
        return
    spear_cd = ARMOR_ARENA_SPEAR_CD
    game_world.add_object(ThunderSpear(*spear_origin(p, x), x, y, on_impact or boss.spear_hit), LAYER_PROJECTILE)
    p.spear_ammo -= 1
    sound.sfx('thunder_spear_launch')


def draw_world():
    draw_spear_aim()


def draw_spear_aim():
    p = play_mode.player
    if p.spear_equipped and not (p.dead or p.held or p.titan_phase or camera.shots or play_mode.end_t is not None):
        tx, ty = aim_point(p)
        sx, sy = camera.to_screen(tx, ty)
        ox, oy = camera.to_screen(*spear_origin(p, tx))
        color = (255, 207, 131) if spear_cd <= 0 and p.spear_ammo else (163, 153, 147)
        distance = math.hypot(sx - ox, sy - oy)
        if distance > 0:
            ux, uy = (sx - ox) / distance, (sy - oy) / distance
            for n in range(0, int(distance), 18):
                end = min(distance, n + 9)
                render.line(ox + ux * n, oy + uy * n, ox + ux * end, oy + uy * end, color, 220)
        render.line(sx - 10, sy, sx + 10, sy, color)
        render.line(sx, sy - 10, sx, sy + 10, color)
        text_x = max(10, min(sx + 15, camera.view_w() - 118))
        text_y = min(sy + 14, SCREEN_H - 14)
        render.text(f'{tx:.0f}, {ty:.0f}', text_x, text_y, 13, color)


def draw_hud():
    import spear_guide
    spear_guide.draw()
    if play_mode.player.dead:
        render.text('갑옷 거인전 다시 시작', SCREEN_W / 2, SCREEN_H * 0.53, 24, (245, 225, 195), 'center')
        return
    draw_spear_hud()


def draw_spear_hud():
    p = play_mode.player
    if not p.has_spear:
        text = '뇌창 카드로 장비 획득'
    elif spear_cd > 0:
        text = f'뇌창 {p.spear_ammo}발 · 재장전 {spear_cd:.1f}초'
    elif p.spear_equipped:
        text = f'뇌창 {p.spear_ammo}발 · 우클릭 발사 · 좌클릭 와이어 · E 넣기'
    else:
        text = f'뇌창 {p.spear_ammo}발 · E 장착'
    render.text(text, SCREEN_W - 24, 26, 16, (255, 219, 154), 'right')


def demo_step():
    """자동 시연도 실제 와이어, 베기, 뇌창 입력으로 공략한다."""
    global demo_wire_cd
    p = play_mode.player
    dt = play_mode.game_framework.frame_time
    demo_wire_cd = max(0.0, demo_wire_cd - dt)
    p.hp = max(p.hp, p.max_hp * 0.38)
    p.move_dir = 0
    if not boss.alive():
        return
    nx, ny = boss.nape()
    dx = nx - p.x
    direction = 1 if dx >= 0 else -1
    exposed = boss.open_t > 0 or not boss.armor
    if boss.attack and boss.age >= boss.warn + boss.travel:
        demo_strikes.add(boss.attack)
    # 초반에는 회피를 보여 주고, 서로 다른 타격을 본 뒤에 뇌창과 베기를 이어 간다.
    engage = len(demo_strikes) >= 3 or play_mode.play_time >= 18.0
    if engage and exposed and abs(dx) <= boss.reach_x() + SLASH_REACH and abs(ny - p.center()[1]) < LANE_GAP * 0.65:
        p.slash()
    if (engage and spear_cd <= 0 and boss.attack_count > 0
            and not (boss.attack in ATTACK_TRAVEL and boss.warn - boss.age < 0.55)):
        toggle_spear()
        target = boss.nape() if exposed else boss.armor_points()[0]
        p.mouse = camera.to_screen(*target)
        fire_spear(*target)
        toggle_spear()
    p.move_dir = direction if abs(dx) > 115 else 0
    if demo_wire_cd > 0 or not p.has_gas() or p.state_machine.cur_state is p.WIRE:
        return
    desired_floor = min(TOP_FLOOR, boss.neck_floor())
    danger = boss.zones if boss.attack else ()
    def threatened(x, y):
        return any(left - 25 <= x <= right + 25 and low <= y <= high
                   for left, low, right, high in danger)

    goal_x = nx - direction * 100
    dodge = threatened(*p.center()) or threatened(goal_x, LANE_Y[desired_floor] + 55)
    floors = range(FLOORS) if dodge else (desired_floor,)
    candidates = [(ax, ly) for floor in floors for ax, ly, _ in map_data.anchors[floor]
                  if 65 < math.hypot(ax - p.x, ly + 65 - p.y) < 950
                  and (ax, ly) != p.recent_tree() and not threatened(ax, ly + 55)]
    if candidates and (dodge or p.floor() != desired_floor or abs(dx) > 205):
        ax, ly = min(candidates, key=lambda anchor: abs(anchor[0] - goal_x) + abs(anchor[1] - LANE_Y[desired_floor]) * 0.65)
        p.mouse = camera.to_screen(ax, ly + 65)
        p.fire_wire(*p.mouse)
        demo_wire_cd = 0.48


class ArmorGiant(Giant):
    def __init__(self, x):
        super().__init__('armed', x, 0, 4)
        self.kind = 'armor_boss'
        self.boss = '갑옷 거인'
        self.size = ARMOR_ARENA_HEIGHT
        self.hp = self.max_hp = ARMOR_ARENA_HP
        self.armor = self.max_armor = ARMOR_ARENA_PLATES
        self.fractures = [0, 0, 0]  # 목, 발목, 골반
        self.blade_armor_hits = [0, 0, 0]
        self.damage_sheets = {}
        self.flash_t = 0.0
        self.open_t = 0.0
        self.open_age = 0.0
        self.cooldown = 0.7
        self.attack = None
        self.rng = random.Random(random.getrandbits(64))
        self.last_attack = None
        self.high_t = 0.0
        self.feint_cd = 1.0
        self.can_feint = False
        self.slam_debris = False
        self.pending_crack = False
        self.attack_count = 0
        self.age = self.warn = self.travel = 0.0
        self.start_x = self.target_x = x
        self.zones = []
        self.connected = False
        self.combo_hit = False
        self.near_miss = self.combo_near_miss = False
        self.follow_pending = False
        self.enraged = False
        self.maneuver = None
        self.last_maneuver = None
        self.maneuver_t = 0.0
        self.hit_guard = None
        self.hit_guard_t = 0.0
        self.reacted_to_nape = False
        self.allow_react = True
        self.walk_phase = 0.0
        self.walking = False
        self.dust_t = 0.0
        with open('resource/boss/armor_meta.json', encoding='utf-8') as file:
            self.art_meta = json.load(file)
        self.art_rows = dict(self.art_meta['rows'])
        self.art = render.image('boss/armor.png', pixel=True)
        try:
            with open('resource/boss/armor_motion_meta.json', encoding='utf-8') as file:
                self.motion_meta = json.load(file)
        except FileNotFoundError:
            self.motion_meta = None
        self.motion_art = render.image('boss/armor_motion.png', pixel=True) if self.motion_meta else None

    def nape(self):
        height = 0.90 - 0.17 * min(1.0, self.open_age / 0.38) if self.open_t > 0 else 0.90
        return self.x - self.dir * self.size * 0.10, self.y + self.motion_lift() + self.size * height

    def plate(self):
        return self.x + self.dir * self.size * 0.09, self.y + self.motion_lift() + self.size * 0.49

    def armor_points(self):
        """목 앞쪽·발목·골반의 갑옷 판정 중심."""
        feet = self.y + self.motion_lift()
        neck_y = self.nape()[1] - self.size * 0.08
        return ((self.x + self.dir * self.size * 0.10, neck_y),
                (self.x, feet + self.size * 0.10), self.plate())

    def get_bb(self):
        half = self.size * 0.18
        feet = self.y + self.motion_lift()
        return self.x - half, feet, self.x + half, feet + self.size

    def motion_lift(self):
        if self.attack != 'slam' or not self.motion_meta:
            return 0.0
        row = self.motion_meta['rows'].get('slam', {})
        elevations = row.get('lift')
        height = row.get('height', self.motion_meta['height'])
        return elevations[self.pixel_motion_frame('slam')] * self.size / height if elevations else 0.0

    def part_for(self, floor):
        neck = self.neck_floor()
        if floor == neck:
            return 'neck'
        if floor < neck:
            _, ankle, hip = self.armor_points()
            if floor == map_data.floor_at(ankle[1]):
                return 'ankle'
            if floor == map_data.floor_at(hip[1]):
                return 'hip'
            return 'body'
        return None

    def update(self, dt):
        if not self.alive():
            super().update(dt)
            return
        p = play_mode.player
        if p.dead or camera.in_shot():
            return
        self.anim_t += dt
        self.flash_t = max(0.0, self.flash_t - dt)
        self.flinch_t = max(0.0, self.flinch_t - dt)
        if not self.attack or self.age < self.warn:
            self.hit_guard_t = max(0.0, self.hit_guard_t - dt)
        self.feint_cd = max(0.0, self.feint_cd - dt)
        delta = dt if p.center()[1] >= LANE_Y[3] else -dt * 1.4
        self.high_t = max(0.0, min(3.0, self.high_t + delta))
        if not self.enraged and self.hp <= self.max_hp * 0.5:
            self.enraged = True
            play_mode.hud.show_banner('갑옷 거인이 몰아친다', '')
            camera.shake(0.35, 9)
        if self.open_t > 0:
            self.open_age += dt
            self.open_t = max(0.0, self.open_t - dt)
            if self.open_t == 0 and self.reacted_to_nape and self.allow_react:
                self.begin_maneuver(p)
            return
        if self.maneuver:
            self.update_maneuver(dt, p)
            return
        if self.attack:
            self.update_attack(dt, p)
            return
        self.cooldown = max(0.0, self.cooldown - dt)
        dx = p.x - self.x
        self.dir = 1 if dx > 0 else -1
        self.walking = False
        if self.cooldown > 0:
            if abs(dx) > 380:
                step = min(abs(dx) - 380, (165 if self.enraged else 135) * dt)
                self.x += self.dir * step
                self.walk_phase = (self.walk_phase + step / 205) % 1.0
                self.walking = step > 0
            return
        self.begin_attack(self.choose_attack(p, abs(dx)), p)

    def choose_attack(self, p, distance):
        upper = p.center()[1] >= LANE_Y[3]
        if distance > 575:
            weights = {'charge': 5, 'slam': 6 if upper else 3}
        elif upper:
            weights = {'sweep': 6 + self.high_t, 'slam': 5, 'charge': 2, 'stomp': 1}
        else:
            weights = {'charge': 4, 'stomp': 5, 'slam': 3, 'sweep': 2}
        attacks = [name for name in weights if name != self.last_attack]
        return self.rng.choices(attacks, [weights[name] for name in attacks], k=1)[0]

    def begin_maneuver(self, p):
        self.dir = 1 if p.x > self.x else -1
        retreat = abs(self.limit_x(self.x - self.dir * ARMOR_ARENA_BACKSTEP[1]) - self.x)
        counter_bias = 0.7 if self.high_t > 1.0 else 0.43
        if self.last_maneuver == 'counter':
            counter_bias -= 0.25
        if retreat < 80 or self.rng.random() < counter_bias:
            self.last_maneuver = 'counter'
            self.begin_attack('counter', p)
            return
        self.maneuver = self.last_maneuver = 'backstep'
        self.maneuver_t = 0.0
        self.start_x = self.x
        self.target_x = self.limit_x(self.x - self.dir * ARMOR_ARENA_BACKSTEP[1])

    def update_maneuver(self, dt, p):
        self.maneuver_t += dt
        k = min(1.0, self.maneuver_t / ARMOR_ARENA_BACKSTEP[0])
        self.x = self.start_x + (self.target_x - self.start_x) * k * (2 - k)
        if k >= 1.0:
            self.maneuver = None
            attacks = [name for name in ('slam', 'charge') if name != self.last_attack]
            self.begin_attack(self.rng.choice(attacks), p)

    def begin_attack(self, name, p):
        warning, _, _ = ARMOR_ARENA_PATTERNS[name]
        self.attack, self.age = name, 0.0
        self.warn = max(0.68, warning * (0.89 if self.enraged else 1.0) * self.rng.uniform(0.86, 1.18))
        self.travel = ATTACK_TRAVEL.get(name, 0.0)
        self.start_x = self.target_x = self.x
        self.connected = False
        self.near_miss = False
        self.can_feint = (name == 'charge' and self.enraged and self.feint_cd <= 0
                          and abs(p.x - self.x) <= 590 and self.rng.random() < 0.55)
        self.slam_debris = name == 'slam' and self.enraged and self.rng.random() < 0.65
        self.dust_t = 0.0
        low, middle, high = 0.0, LANE_Y[3] - 15, LANE_Y[-1] + LANE_GAP
        if name == 'charge':
            self.target_x = self.limit_x(self.x + self.dir * min(700, max(320, abs(p.x - self.x) + 150)))
            a, b = sorted((self.x, self.target_x))
            self.zones = [(a - 85, low, b + 85, LANE_Y[2] + 40)]
        elif name == 'sweep':
            self.zones = [(self.x - 420, middle, self.x + 420, high)]
        elif name == 'stomp':
            self.zones = [(self.x - ARMOR_WAVE_REACH, low, self.x + ARMOR_WAVE_REACH, LANE_Y[1] + 42)]
        elif name == 'slam':
            self.target_x = self.limit_x(self.x + max(-620, min(620, p.x + p.vx * 0.20 - self.x)))
            self.zones = [(self.target_x - 172, low, self.target_x + 172, high)]
        elif name == 'counter':
            tx = max(self.x - 355, min(self.x + 355, p.x + p.vx * 0.10))
            ty = max(LANE_Y[1], min(LANE_Y[-1] + 25, p.center()[1]))
            self.zones = [(tx - 235, ty - 64, tx + 235, ty + 64)]
        else:
            aim_y = p.center()[1] + p.vy * 0.14
            low, high = (middle, high) if aim_y >= middle else (low, middle)
            self.zones = [(self.x - 365, low, self.x + 365, high)]
        if name != 'follow':
            self.attack_count += 1
            self.last_attack = name
            self.combo_hit = False
            self.combo_near_miss = False
            self.follow_pending = self.enraged and name != 'counter' and self.rng.random() < 0.58
        sound.sfx_at('armor_attack_windup', self.x)

    @staticmethod
    def limit_x(x):
        return max(arena[0] + 105, min(arena[1] - 105, x))

    def update_attack(self, dt, p):
        before = self.age
        self.age += dt
        if self.can_feint and before < self.warn * 0.51 <= self.age:
            self.can_feint = False
            if p.vy > 95 or p.center()[1] >= LANE_Y[3]:
                self.feint_cd = 6.4
                effect.add(effect.Puff(self.x, self.y + 30, (192, 156, 135), 76, 0.42, 0, 45))
                self.begin_attack('counter', p)
                return
        if self.age < self.warn:
            return
        name = self.attack
        if self.travel:
            last_x = self.x
            step = min(1.0, (self.age - self.warn) / self.travel)
            self.x = self.start_x + (self.target_x - self.start_x) * step
            if name == 'charge':
                left, right = sorted((self.x, last_x))
                _, low, _, high = self.zones[0]
                self.check_player(p, [(left - 85, low, right + 85, high)])
                self.dust_t -= dt
                if self.dust_t <= 0:
                    effect.add(effect.Puff(self.x - self.dir * 85, self.y + 24, (180, 154, 135), 72, 0.5,
                                           -self.dir * 160, 65))
                    self.dust_t = 0.055
            if step < 1.0:
                return
        strike_time = self.warn + self.travel
        if name == 'stomp' and before <= strike_time + ARMOR_WAVE_REACH / ARMOR_WAVE_SPEED:
            _, low, _, high = self.zones[0]
            start = min(ARMOR_WAVE_REACH, max(0.0, (before - self.warn) * ARMOR_WAVE_SPEED))
            end = min(ARMOR_WAVE_REACH, (self.age - self.warn) * ARMOR_WAVE_SPEED)
            inner = max(0.0, start - ARMOR_WAVE_WIDTH)
            self.check_player(p, [(self.x - end, low, self.x - inner, high),
                                  (self.x + inner, low, self.x + end, high)])
        if before < strike_time:
            if name not in ('charge', 'stomp'):
                self.check_player(p, self.zones)
            self.strike_effect(name)
            if self.slam_debris:
                self.throw_debris(p)
        _, recovery, _ = ARMOR_ARENA_PATTERNS[name]
        if self.age >= strike_time + recovery:
            self.combo_hit |= self.connected
            self.combo_near_miss |= self.near_miss
            self.attack = None
            if self.pending_crack:
                self.open_neck(ARMOR_ARENA_SPEAR_OPEN, '갑옷이 깨졌다!')
            elif self.follow_pending and name != 'follow':
                self.begin_attack('follow', p)
            elif not self.combo_hit and self.combo_near_miss:
                duration = ARMOR_ARENA_OPEN * (0.88 if self.enraged else 1.0)
                self.open_neck(duration, '', can_react=name != 'counter')
            else:
                self.follow_pending = False
                self.cooldown = self.rng.uniform(0.25, 0.58) if self.enraged else self.rng.uniform(0.40, 0.72)

    def throw_debris(self, p):
        top = min(p.floor(), TOP_FLOOR)
        aim = p.x + max(-180, min(180, p.vx * 0.38))
        side = 1 if p.vx > 0 else -1 if p.vx < 0 else self.dir
        for offset, flight in ((0, 0.88), (side * 230, 1.17)):
            x = max(arena[0], min(arena[1], aim + offset))
            lane = next(i for i in range(top, -1, -1) if map_data.segment_at(i, x))
            rock = Rock(x, LANE_Y[TOP_FLOOR] + 260, x, LANE_Y[lane], size=37.0, flight=flight, lane=lane)
            game_world.add_object(rock, LAYER_PROJECTILE)

    def strike_effect(self, name):
        left, low, right, high = self.zones[0]
        x, y = (left + right) / 2, (low + high) / 2
        if name in ('sweep', 'follow', 'counter'):
            effect.add(effect.Streak(x, y, 0.12 * self.dir, right - left, 38, (255, 181, 145), 0.27))
            effect.add(effect.BigArc(x, y, min((right - left) * 0.70, 450), self.dir, 0.18, 0.31, (245, 154, 108)))
        elif name in ('slam', 'stomp'):
            radius = (right - left) / 2 if name == 'slam' else 130
            effect.add(effect.Ring(self.x, self.y + 12, radius, (245, 183, 125), 0.42))
            effect.burst(self.x, self.y + 20, 17, (220, 173, 139), 64, 310)
            if name == 'slam':
                effect.add(effect.Streak(self.x, y, math.pi / 2, (high - low) * 0.80, 48, (255, 181, 139), 0.24))
        else:
            effect.burst(self.x, self.y + 33, 12, (215, 165, 128), 53, 225)
        camera.shake(0.30, 8 if name in ('sweep', 'counter') else 13)
        sound.sfx_at('giant_attack', self.x)

    def check_player(self, p, zones):
        if self.connected:
            return
        x, y = p.center()
        for left, low, right, high in zones:
            dx, dy = max(left - x, x - right, 0), max(low - y, y - high, 0)
            if dx == 0 and dy == 0:
                self.connected = True
                _, _, damage = ARMOR_ARENA_PATTERNS[self.attack]
                p.hurt(self.x, damage)
                return
            if dx <= ARMOR_NEAR_MISS[0] and dy <= ARMOR_NEAR_MISS[1]:
                self.near_miss = True

    def open_neck(self, duration, message, can_react=True):
        if self.open_t <= 0:
            self.reacted_to_nape = False
            self.open_age = 0.0
        self.allow_react = can_react
        self.attack = None
        self.maneuver = None
        self.follow_pending = False
        self.pending_crack = False
        self.open_t = max(self.open_t, duration)
        self.cooldown = 0.30 if self.enraged else 0.46
        if message:
            play_mode.hud.show_message(message)

    def hit(self, part, dmg, *, support=False, source_x=None):
        if not self.alive():
            return 0.0, False
        armor_parts = {'neck': 0, 'ankle': 1, 'hip': 2}
        if part in armor_parts:
            i = armor_parts[part]
            level = self.fractures[i]
            if level < self.max_armor:
                dmg *= ARMOR_BLADE_DAMAGE_SCALE[level]
            else:
                dmg = ARMOR_ARENA_SPEAR_HIT[2 if part == 'neck' else 1]
            if not support:
                if part == 'neck' and self.open_t > 0:
                    self.open_t = max(0.05, self.open_t - 0.85)
                    self.reacted_to_nape = True
                self.record_blade_hit(i)
        elif part == 'body':
            dmg *= 0.12
        if support:
            dmg = self.limit_support_damage(dmg)
            if dmg <= 0:
                return 0.0, False
        dealt, killed = self.damage(dmg)
        if dealt > 0 and not killed and part != 'ankle':
            if part == 'neck':
                x = play_mode.player.x if source_x is None else source_x
                guard = 'guard_front' if (x - self.x) * self.dir >= 0 else 'guard_nape'
            else:
                guard = 'guard_body'
            self.react_guard(guard)
        return dealt, killed

    def react_guard(self, guard):
        self.hit_guard = guard
        self.hit_guard_t = ARMOR_HIT_GUARD_TIME

    def record_blade_hit(self, part):
        if self.fractures[part] >= self.max_armor:
            return
        self.blade_armor_hits[part] += 1
        if self.blade_armor_hits[part] >= ARMOR_BLADE_HITS_TO_BREAK:
            self.blade_armor_hits[part] = 0
            self.crack_armor(part)

    def crack_armor(self, part, *, from_spear=False):
        if self.fractures[part] >= self.max_armor:
            return
        self.fractures[part] += 1
        self.armor = self.max_armor - self.fractures[0]
        self.damage_sheets.clear()
        plate_x, plate_y = self.armor_points()[part]
        away = 1 if play_mode.player.x < self.x else -1
        effect.add(effect.ArmorShards(plate_x, plate_y, -away))
        if not from_spear:
            effect.add(effect.Puff(plate_x, plate_y, (255, 252, 239), 255, 0.12, vy=0, alpha=1.0))
        self.flinch(away, big=True)
        play_mode.flash_t = max(play_mode.flash_t, 0.11)
        camera.shake(0.48, 24)
        play_mode.hitstop = max(play_mode.hitstop, 0.14)
        if self.attack and self.age >= self.warn:
            self.pending_crack = True
        else:
            self.open_neck(ARMOR_ARENA_SPEAR_OPEN, '갑옷이 깨졌다!')

    def damage(self, amount):
        dealt = min(self.hp, amount)
        self.hp -= dealt
        self.crit = False
        self.flash_t = 0.12
        if self.hp <= 0:
            self.die()
            return dealt, True
        return dealt, False

    def spear_hit(self, x, y):
        if not self.alive() or play_mode.player.dead:
            return
        left, low, right, high = self.get_bb()
        dx, dy = max(left - x, x - right, 0), max(low - y, y - high, 0)
        if math.hypot(dx, dy) > ARMOR_SPEAR_RADIUS:
            return
        chip, plate_damage, nape_damage = ARMOR_ARENA_SPEAR_HIT
        impact = (x, y)
        points = self.armor_points()
        targets = [(math.dist(impact, point), i) for i, point in enumerate(points)]
        targets.append((math.dist(impact, self.nape()), -1))
        distance, part = min(targets)
        weak_hit = distance <= ARMOR_SPEAR_RADIUS
        nape_hit = weak_hit and part == -1 and (not self.armor or self.open_t > 0)
        if nape_hit:
            away = 1 if play_mode.player.x < self.x else -1
            self.flinch(away, big=True)
            if self.open_t > 0:
                self.reacted_to_nape = True
        dmg = chip
        if weak_hit:
            self.crack_armor(max(0, part), from_spear=True)
            dmg = nape_damage if nape_hit else plate_damage
        dealt, killed = self.damage(dmg)
        if not killed:
            if not weak_hit or part == 2:
                self.react_guard('guard_body')
            elif part <= 0:
                self.react_guard('guard_nape' if part == -1 else 'guard_front')
        effect.damage_number(x, y + 48, dealt, weak_hit, 34)

    def body_pose(self):
        """발을 기준점으로 삼아 그림의 기울기와 높이를 움직임에 맞춘다."""
        row, progress = ('walk', self.walk_phase) if self.walking else ('idle', self.anim_t * 0.85 % 1)
        lift, angle, scale_y = 0.0, 0.0, 1.0
        if not self.alive():
            row, progress = 'down', min(0.99, self.state_t / DOWN_TIME)
        elif self.open_t > 0:
            row, progress = 'broken', 0.65
            scale_y = 0.86
        elif self.maneuver == 'backstep':
            k = min(1.0, self.maneuver_t / ARMOR_ARENA_BACKSTEP[0])
            row, progress = 'walk', 0.98 - 0.95 * k
            lift, angle = 38 * math.sin(math.pi * k), self.dir * 0.13
        elif self.attack:
            name = self.attack
            poses = ATTACK_POSES[name]
            strike = self.warn + self.travel
            if self.age < self.warn:
                phase, k = 0, self.age / self.warn
            elif self.age < strike:
                phase, k = 1, (self.age - self.warn) / self.travel
            else:
                phase, k = 2, min(1.0, (self.age - strike) / ARMOR_ARENA_PATTERNS[name][1])
            row, start, end = poses[phase]
            progress = start + (end - start) * k
            if name == 'charge':
                angle = -self.dir * (0.24 if phase == 1 else 0.14 * (k if phase == 0 else 1 - k))
                scale_y = 0.88 if phase == 1 else 0.95
            elif name == 'slam':
                if phase == 1:
                    lift, angle = 145 * math.sin(math.pi * k), -self.dir * 0.16
                else:
                    scale_y = 1 - 0.26 * (k if phase == 0 else 1 - k)
            elif name == 'stomp':
                scale_y = 1 + 0.08 * k if phase == 0 else 1 - 0.28 * (1 - k)
            else:
                angle = self.dir * (0.16 * k if phase == 0 else -0.31 * (1 - k))
        return row, progress, lift, angle, scale_y

    def pixel_motion_frame(self, row):
        """공격 판정이 들어오는 순간에 PixelLab의 타격 프레임을 보여 준다."""
        clip = self.motion_meta['rows'][row]
        last = clip['frames'] - 1
        if row == 'stride':
            return 1 + int(last * self.walk_phase)
        if row == 'stagger':
            return min(last, round(last * self.open_age / 1.5))
        if row == self.hit_guard and self.hit_guard_t > 0:
            progress = 1.0 - self.hit_guard_t / ARMOR_HIT_GUARD_TIME
            return min(last, int(progress * clip['frames']))
        if row == self.maneuver:
            return min(last, round(last * self.maneuver_t / ARMOR_ARENA_BACKSTEP[0]))
        hit = clip['hit']
        strike_time = self.warn + self.travel
        start = clip.get('travel_start')
        if start is not None and self.age <= strike_time:
            if self.age < self.warn:
                return int(start * self.age / self.warn)
            return start + round((hit - start) * (self.age - self.warn) / self.travel)
        if self.age <= strike_time:
            return round(hit * self.age / strike_time)
        elapsed = min(1.0, (self.age - strike_time) / ARMOR_ARENA_PATTERNS[row][1])
        return hit + round((last - hit) * elapsed)

    def draw_body(self):
        if not camera.visible(self.x - self.size, self.x + self.size):
            return
        motion = None
        if self.alive():
            motion = 'stagger' if self.open_t > 0 else self.attack or self.maneuver
            if self.hit_guard_t > 0 and (not self.attack or self.age < self.warn) and not self.maneuver:
                motion = self.hit_guard
            if not motion and self.walking:
                motion = 'stride'
        if self.motion_art and motion in self.motion_meta['rows']:
            art, meta, row = self.motion_art, self.motion_meta, motion
            sheet_name = 'armor_motion'
            rows = meta['rows']
            clip = rows[row]
            fr = self.pixel_motion_frame(row)
            lift, angle, scale_y = 0.0, 0.0, 1.0
        else:
            art, meta = self.art, self.art_meta
            sheet_name = 'armor'
            rows = self.art_rows
            clip = None
            row, progress, lift, angle, scale_y = self.body_pose()
            n = self.art_rows[row]
            fr = min(n - 1, int(n * progress))
        if any(self.fractures):
            if sheet_name not in self.damage_sheets:
                code = ''.join(map(str, self.fractures))
                self.damage_sheets[sheet_name] = render.image(f'boss/armor_damage/{sheet_name}_{code}.png',
                                                             pixel=True, cache=False)
            art = self.damage_sheets[sheet_name]
        cell = meta['cell']
        height = clip.get('height', meta['height']) if clip else meta['height']
        scale = self.size / height
        foot = clip.get('foot', meta['foot']) if clip else meta['foot']
        sy_offset = (foot - cell / 2) * scale * scale_y
        if clip and 'start' in clip:
            texture_row, texture_col = divmod(clip['start'] + fr, meta['columns'])
            source_x = texture_col * cell
            source_y = (meta['sheet_rows'] - 1 - texture_row) * cell
        else:
            source_x = fr * cell
            source_y = (len(rows) - 1 - list(rows).index(row)) * cell
        sx, sy = camera.to_screen(self.x, self.y)
        if self.flinch_t > 0:
            sx += self.flinch_px * min(1.0, self.flinch_t * 4)
        alpha = 1.0 if self.alive() else max(0.0, min(1.0, (DEAD_FADE[1] - self.state_t) / 0.8))
        color = (255, 233, 174) if self.flash_t > 0 else (255, 226, 208) if self.enraged else (255, 255, 255)
        render.tint(art, color, alpha)
        art.clip_composite_draw(source_x, source_y, cell, cell,
                                     angle, 'h' if self.dir > 0 else '',
                                     sx - math.sin(angle) * sy_offset, sy + lift + math.cos(angle) * sy_offset,
                                     cell * scale, cell * scale * scale_y)
        render.untint(art)

    def draw(self):
        if not self.alive():
            return
        if self.attack and self.age <= self.warn + self.travel:
            fill = min(1.0, self.age / self.warn)
            clarity = max(0.0, min(1.0, 1 - (self.warn - self.age) / ARMOR_WARNING_LAST))
            for left, low, right, high in self.zones:
                x1, y1 = camera.to_screen(left, low)
                x2, y2 = camera.to_screen(right, high)
                render.rect(x1, y1, x2, y2, DANGER, 10 + 57 * clarity)
                render.rect(x1, y2 - 3, x1 + (x2 - x1) * fill, y2, DANGER, 85 + 135 * clarity)
                if self.attack == 'slam':
                    for x in (x1, x2):
                        render.rect(x - 3, y1, x + 3, y2, DANGER, 65 + 110 * clarity)
                elif self.attack == 'charge':
                    tip_y = y1 + 32
                    for i in range(1, 6):
                        x = x1 + (x2 - x1) * i / 6
                        render.line(x - self.dir * 15, tip_y - 11, x, tip_y, DANGER, 75 + 150 * clarity)
                        render.line(x - self.dir * 15, tip_y + 11, x, tip_y, DANGER, 75 + 150 * clarity)
                else:
                    mid = (y1 + y2) / 2
                    render.line(x1, mid, x2, mid, DANGER, 46 + 90 * clarity)
        if self.attack == 'stomp':
            distance = (self.age - self.warn) * ARMOR_WAVE_SPEED
            if 0 < distance < ARMOR_WAVE_REACH:
                _, low, _, high = self.zones[0]
                back = max(0.0, distance - ARMOR_WAVE_WIDTH)
                for sign in (-1, 1):
                    front_x, y0 = camera.to_screen(self.x + sign * distance, low)
                    rear_x, y1 = camera.to_screen(self.x + sign * back, high)
                    left, right = sorted((front_x, rear_x))
                    render.rect(left, y0, right, y1, (241, 148, 95), 85)
                    render.line(front_x, y0, front_x, y1, (255, 209, 157), 205)
