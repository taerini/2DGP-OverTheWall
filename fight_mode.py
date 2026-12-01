"""기존 거인 격투 모드. 시간시나 본편의 갑옷 거인전은 armor_stage에서 진행한다.

시간시나 격투 버전은 prepare('armor2') 뒤 change_mode(fight_mode)로 시험할 수 있다.
- 갑옷: Q·W 는 10% 만 들어간다. 어깨 돌진을 막거나(A) 피하면 휘청이고, 그때 S 잡기로 팔을 꺾는다. 꺾기 2번이면 이긴다.
- 시간시나: 마우스로 조준하고 R을 누르면 그 지점에 뇌창을 쏜다. 폭발에 갑옷 거인이 맞으면 휘청인다.
- 조작: 마우스 쪽으로 걷기, Q 주먹, W 발차기, A 누르고 있기 막기, S 잡기(굳혀 막기를 깨고 내던진다).
- 미카사 게이지: 내 공격이 맞거나 막기에 성공하면 찬다. 다 차 있으면 마무리에서 미카사가 손가락을 벤다.
- 여성형 격투 구형 모드: 1단계 잽·돌려차기, 2단계 굳혀 막기, 3단계 연속 발차기.
- 세게 밀려나 건물에 부딪히면 건물이 무너지며 추가 피해.
그림: tools/make_fight.py (거인 시트), tools/make_stohess.py (배경·건물).
"""
import json
import math
import os
import random
from ctypes import byref, c_int

from pico2d import *

import camera
import demo
import effect
import game_framework
import game_world
import pause_mode
import render
import sound
import titan as titan_mod
from config import *
from projectile import ThunderSpear

ARENA_W = 3200.0         # 싸움터 너비. 오른쪽 끝에 월 시나 벽
GROUND = 110.0           # 땅 윗면 높이 (세상 좌표)
FIGHTER_H = 520.0        # 거인 키 (세상 px)
HOUSES = [620.0, 1420.0, 2260.0]   # 부서지는 집 자리 (가운데 x)
HOUSE_W = 300.0          # 집 너비 (부딪히는 범위)
HOUSE_PUSH = 120.0       # 이보다 세게 밀려나야 집이 무너진다
HOUSE_DMG = 6.0
MIN_GAP = 0.22           # 두 거인이 이보다 가까이 붙지 않는다 (키 배율)
WALK = 190.0
MIKASA_HIT, MIKASA_BLOCK = 9.0, 5.0   # 미카사 게이지가 차는 양
MASH_NEED, MASH_TIME = 12, 5.0        # 마무리: S 연타로 끌어내리기
CLIMB_SPEED = 70.0
# 공격: (전체 시간, 맞는 구간(0~1), 닿는 거리(키 배율), 피해, 밀어내기)
ATK = {
    'punch': (0.50, (0.40, 0.62), 0.42, 7.0, 80.0),
    'kick':  (0.72, (0.45, 0.66), 0.52, 11.0, 150.0),
    'grab':  (0.80, (0.25, 0.45), 0.38, 12.0, 60.0),
    'jab':   (0.42, (0.35, 0.55), 0.42, 6.0, 70.0),
    'fkick': (0.80, (0.45, 0.65), 0.56, 13.0, 190.0),
    'charge': (1.45, (0.52, 0.85), 0.60, 12.0, 230.0),   # 앞 0.7초는 웅크려 준비 (막을 틈), 그 뒤 내달린다
}
ROW = {'fkick': 'kick'}  # 공격 이름과 그림 줄이 다른 것
PHASE_HP = (0.6, 0.3)    # 여성형: 체력이 이 비율 아래로 내려가면 다음 단계
FEMALE_HP = 130.0
ARMOR_HP = 100.0
ARMOR_CHIP_LIMIT = 8.0    # 팔을 꺾기 전까지 조금씩 깎을 수 있는 체력
ARMOR_CHARGE_SPEED = 560.0   # 어깨 돌진 속도
ARMOR_DMG = 0.6              # 갑옷이 주는 피해 배율 (돌진을 막는 연습을 할 여유)
ARMOR_STAGGER = 2.4          # 돌진이 빗나가거나 막히면 휘청이는 시간 (이때 S 잡기로 꺾는다)
ARMOR_BLOCK_GAP = 0.34       # 돌진을 막으면 갑옷이 이 거리(키 비율)에서 멈춰 휘청인다 (S 잡기가 바로 닿는다)
BOSSES = {   # 싸우는 상대: (그림 폴더, 이름, 시작 배너, 이긴 뒤 이야기, 다음 판)
    'female': ('fight', '여성형 거인', ('스토헤스 구', '여성형 거인'), 's2_end', 'armor'),
    'armor':  ('boss', '갑옷 거인', ('월 로제', '갑옷 거인'), 's3_end', 'beast'),
    'armor2': ('boss', '갑옷 거인', ('시간시나 구', '갑옷 거인'), 's4_mid2', 'colossal'),   # 짐승 뒤, 초대형 앞
}
boss = 'armor2'
breaks = 0               # 갑옷: 팔을 꺾은 횟수


def armored():
    """갑옷 거인과 싸우는 중인가"""
    return boss in ('armor', 'armor2')


def prepare(name):
    """다음에 싸울 상대"""
    global boss
    boss = name

state = 'intro'          # intro / transform / fight / flee / mikasa / mash / fall / crystal / lost
t = 0.0
titan = None
female = None
hero_img = None
houses = []              # [x, 무너졌나]
mikasa = 0.0
mash, mash_t, mash_fails = 0, 0.0, 0
hitstop = 0.0
flash_t = 0.0
banner = ['', '', 0.0]
hint = ['', 0.0]
mouse_x = 0.0
win_mx = None     # 마우스의 창 픽셀 x. 카메라가 움직여도 매 프레임 세상 자리로 다시 바꾼다
guard_key = False
spear_cooldown = 0.0
imgs = {}


class Sheet:
    def __init__(self, name, folder='fight'):
        with open(f'resource/{folder}/{name}_meta.json') as f:
            meta = json.load(f)
        self.cell, self.foot = meta['cell'], meta['foot']
        self.rows = [r for r, _ in meta['rows']]
        self.frames = dict(meta['rows'])
        self.scale = FIGHTER_H / meta['height']
        self.image = render.image(f'{folder}/{name}.png', pixel=True)


class Fighter:
    """싸우는 거인 하나. 그림은 왼쪽을 보고 있어 오른쪽(face=1)을 볼 때 뒤집는다"""

    def __init__(self, name, x, face, hp, folder='fight'):
        self.sheet = Sheet(name, folder)
        self.name = name
        self.x, self.lift = x, 0.0           # lift: 벽을 오르는 높이
        self.face = face
        self.hp = self.max_hp = hp
        self.state, self.t, self.dur = 'idle', 0.0, 0.0
        self.anim_t = 0.0
        self.vx = 0.0
        self.hit_done = False
        self.armor_strike = 0
        self.last_armor_special = None
        self.armor_special_streak = 0
        self.flash = 0.0
        self.invuln = 0.0
        self.last_attack = -9.0              # 마지막으로 공격을 시작한 때 (여성형이 보고 굳혀 막는다)

    def set(self, s, dur=0.0):
        self.state, self.t, self.dur, self.hit_done = s, 0.0, dur, False
        self.armor_strike = 0

    def busy(self):
        return self.state not in ('idle', 'walk')

    def attack(self, name):
        if self.busy() and self.state != 'guard':
            return
        self.set(name, ATK[name][0])
        self.last_attack = self.anim_t

    def update(self, dt):
        self.anim_t += dt
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        self.invuln = max(0.0, self.invuln - dt)
        if self.vx:
            self.x += self.vx * dt
            self.vx *= max(0.0, 1 - dt * 7)
            if abs(self.vx) < 8:
                self.vx = 0.0
        hi = ARENA_W - 30.0 if self.state in ('run', 'climb', 'down', 'lie') else ARENA_W - 90.0   # 달아나 벽에 붙을 때만 벽까지
        self.x = max(80.0, min(hi, self.x))
        if self.dur and self.t >= self.dur and self.state not in ('guard', 'climb', 'lie'):
            self.set('idle')

    def progress(self):
        return min(0.999, self.t / self.dur) if self.dur else 0.0

    def frame(self):
        F = self.sheet.frames
        s = self.state
        row = ROW.get(s, s)
        if s in ARMOR_SPECIALS:
            k = self.progress()
            if s == 'armor_combo':
                # 주먹 그림을 두 번 재생해 두 타격을 구분한다
                split = 0.57
                row, k = 'punch', k / split if k < split else (k - split) / (1 - split)
            elif k < 0.5:
                row, k = 'guard', k * 2
            else:
                row, k = ('land' if s == 'armor_stomp' else 'punch'), (k - 0.5) * 2
            return row, min(F[row] - 1, int(k * F[row]))
        if s in ('idle', 'tired', 'climb'):
            return row, int(self.anim_t * 8) % F[row]
        if s == 'walk':
            return 'walk', int(self.anim_t * 10) % F['walk']
        if s == 'run':
            return 'run', int(self.anim_t * 12) % F['run']
        if s == 'guard':
            return 'guard', min(F['guard'] - 1, 1 + int(self.t * 12))
        if s == 'lie':                        # 쓰러진 채 누워 있다
            return 'down', min(F['down'] - 1, 3)
        if s == 'roar' and 'roar' not in F:   # 포효 줄이 없는 거인 (갑옷): 쿵 착지 자세로
            return 'land', min(F['land'] - 1, int(self.progress() * F['land']))
        if s == 'tired' and 'tired' not in F:
            return 'idle', int(self.anim_t * 8) % F['idle']
        if s in F:
            return s, min(F[s] - 1, int(self.progress() * F[s]))
        if row in F:
            return row, min(F[row] - 1, int(self.progress() * F[row]))
        return 'idle', 0

    def draw(self):
        row, fr = self.frame()
        sh = self.sheet
        sx, sy = camera.to_screen(self.x, GROUND + self.lift)
        size = sh.cell * sh.scale
        h = (sh.cell / 2 - (sh.cell - sh.foot)) * sh.scale
        flip = 'h' if self.face > 0 else ''
        if self.flash > 0:
            render.tint(sh.image, (255, 255, 255), 1.0)
        sh.image.clip_composite_draw(fr * sh.cell, (len(sh.rows) - 1 - sh.rows.index(row)) * sh.cell, sh.cell, sh.cell,
                                     0, flip, sx, sy + h, size, size)
        if self.flash > 0:
            render.untint(sh.image)


# ------------------------------------------------ 모드
def init():
    global state, t, titan, female, hero_img, mikasa, mash, mash_t, mash_fails, hitstop, flash_t, mouse_x, breaks, win_mx
    global spear_cooldown, think_t
    game_world.clear()
    breaks = 0
    spear_cooldown = 0.0
    think_t = 0.0
    titan_mod.TINT[0] = 0.0
    state, t = 'intro', 0.0
    titan = None
    female = Fighter('armor' if armored() else boss, 1900.0, -1, ARMOR_HP if armored() else FEMALE_HP, BOSSES[boss][0])   # 상대 (변수 이름은 female 그대로)
    female.set('roar', 1.6)
    hero_img = render.image('hero/hero.png')
    houses.clear()
    houses.extend([x, False] for x in HOUSES)
    mikasa = 0.0
    mash, mash_t, mash_fails = 0, 0.0, 0
    hitstop = flash_t = 0.0
    mouse_x = 1200.0
    win_mx = None
    for key, path in (('sky', 'sky_px_1.png'), ('far', 'fight/stohess_far.png'), ('mid', 'fight/stohess_mid.png'),
                      ('street', 'fight/street.png'), ('house', 'fight/house.png'), ('broken', 'fight/house_broken.png'),
                      ('wall', 'wall_px.png')):
        imgs[key] = render.image(path, pixel=True) if os.path.exists('resource/' + path) else None
    camera.set_view(0.62, 0.5, now=True)
    camera.x = 1100.0 - camera.view_w() / 2
    show_banner(*BOSSES[boss][2])
    if os.path.exists('resource/bgm/battle.mp3'):
        sound.play_bgm('battle')


def finish():
    game_world.clear()
    camera.set_view(1.0, now=True)
    camera.y = 0.0


def pause():
    pass


def resume():
    global guard_key
    guard_key = bool(SDL_GetKeyboardFocus() and SDL_GetKeyboardState(None)[SDL_SCANCODE_A])


def show_banner(title, sub=''):
    banner[0], banner[1], banner[2] = title, sub, 3.0


def show_hint(s, dur=2.5):
    hint[0], hint[1] = s, dur


def handle_events():
    global mouse_x, guard_key, mash, win_mx
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            pause_mode.open_menu(render_scene)
            return
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            win_mx = event.x
        elif event.type == SDL_KEYDOWN:
            key = event.key
            if state == 'intro' and key == SDLK_e and t > 1.2:
                start_transform()
            elif state == 'fight' and titan.state != 'tired':
                if key == SDLK_r and boss == 'armor2':
                    mx, my = c_int(), c_int()
                    SDL_GetMouseState(byref(mx), byref(my))
                    sx, sy = camera.from_window(mx.value, SCREEN_H - 1 - my.value)
                    fire_spear(*camera.to_world(sx - camera.shake_dx, sy - camera.shake_dy))
                elif key == SDLK_q:
                    titan.attack('punch')
                elif key == SDLK_w:
                    titan.attack('kick')
                elif key == SDLK_s:
                    titan.attack('grab')
                elif key == SDLK_a:
                    guard_key = True
            elif state == 'mash' and key == SDLK_s:
                mash += 1
                camera.shake(0.05, 3)
            elif state == 'lost' and key in (SDLK_SPACE, SDLK_RETURN) and t > 1.5:
                game_framework.change_mode(game_framework_self())
        elif event.type == SDL_KEYUP and event.key == SDLK_a:
            guard_key = False


def game_framework_self():
    import fight_mode
    return fight_mode


def start_transform():
    """E: 손을 깨물고 번개 속에서 거인이 된다 (1판에서 참았던 거인화)"""
    global state, t
    state, t = 'transform', 0.0
    titan_mod.transform_fx(1100.0, GROUND)
    camera.shake(0.5, 10)


# ------------------------------------------------ 갱신
def update():
    global t, hitstop, flash_t, mouse_x, spear_cooldown
    dt = game_framework.frame_time
    titan_mod.update_overlay(dt)
    banner[2] = max(0.0, banner[2] - dt)
    hint[1] = max(0.0, hint[1] - dt)
    flash_t = max(0.0, flash_t - dt)
    if hitstop > 0:
        hitstop -= dt
        update_camera(dt)
        return
    t += dt
    spear_cooldown = max(0.0, spear_cooldown - dt)
    if win_mx is not None:                     # 커서가 가리키는 세상 자리 (카메라가 따라가도 어긋나지 않게)
        mouse_x = camera.to_world(*camera.from_window(win_mx, 0))[0]
    if demo.ON:
        demo.fight(__import__('fight_mode'))   # 자동 시연: 컴퓨터가 대신 싸운다
    game_world.update(dt)
    female.update(dt)
    if titan:
        titan.update(dt)
    {'intro': update_intro, 'transform': update_transform, 'fight': update_fight, 'flee': update_flee,
     'mikasa': update_mikasa, 'mash': update_mash, 'fall': update_fall, 'crystal': update_crystal,
     'lost': update_lost}[state](dt)
    update_camera(dt)


def update_intro(dt):
    if female.state == 'idle':
        female.set('idle')
    if t > 1.2 and hint[1] <= 0:
        show_hint('E: 거인화', 99.0)


def update_transform(dt):
    global state, titan
    if titan is None and t >= 0.9:            # 번개 기둥 속에서 거인이 드러난다
        titan = Fighter('titan', 1100.0, 1, 100.0)
        titan.set('roar', 1.4)
        show_hint('', 0)
        camera.shake(1.0, 12)
    if t >= 2.4:
        state = 'fight'
        if armored():
            if boss == 'armor2':
                show_banner('갑옷의 팔을 꺾어라', '마우스로 조준하고 R 뇌창 · 갑옷이 휘청이면 S 잡기')
            else:
                show_banner('갑옷의 팔을 꺾어라', '돌진을 A 로 막거나 피하면 휘청인다 → 그때 S 잡기')
        else:
            show_banner('여성형을 쓰러뜨려라', '마우스 이동 · Q 주먹 · W 발차기 · A 막기 · S 잡기')


def phase():
    k = female.hp / female.max_hp
    return 1 if k > PHASE_HP[0] else 2 if k > PHASE_HP[1] else 3


def update_fight(dt):
    global state, t
    face_each_other()
    player_control(dt)
    (armor_ai if armored() else female_ai)(dt)
    for a, b in ((titan, female), (female, titan)):
        check_hit(a, b)
    keep_apart()
    if female.hp <= 0:
        armor_win() if armored() else start_flee()
    elif titan.hp <= 0:
        state, t = 'lost', 0.0
        titan.set('down', 1.0)
        show_banner('쓰러졌다', '스페이스: 다시 도전 · ESC: 타이틀')


def face_each_other():
    if titan.state in ('idle', 'walk', 'guard', 'tired'):
        titan.face = 1 if female.x > titan.x else -1
    if female.state in ('idle', 'walk'):
        female.face = 1 if titan.x > female.x else -1


def player_control(dt):
    s = titan.state
    if guard_key and (s in ('idle', 'walk') or s in ('punch', 'kick') and female.state == 'charge'):
        titan.set('guard')                      # 갑옷이 돌진해 오면 주먹·발차기를 끊고 바로 막는다
    elif not guard_key and s == 'guard':
        titan.set('idle')
    if titan.state not in ('idle', 'walk', 'tired'):
        return
    speed = WALK * (0.45 if titan.state == 'tired' else 1.0)
    dx = mouse_x - titan.x
    if abs(dx) > 24:
        step = math.copysign(min(abs(dx), speed * dt), dx)
        titan.x += step
        if titan.state == 'idle':
            titan.state = 'walk'
    elif titan.state == 'walk':
        titan.state = 'idle'


think_t = 0.0
combo = 0


def female_ai(dt):
    """여성형: 거리를 재며 잽·돌려차기. 2단계부터 굳혀 막기, 3단계는 빨라지고 연속 발차기"""
    global think_t, combo
    p = phase()
    if getattr(female, 'phase', 1) != p:      # 단계가 바뀌었다: 포효
        female.phase = p
        female.set('roar', 1.4)
        camera.shake(1.0, 12)
        sound.sfx('female_titan_roar')
        show_banner('굳혀 막는다' if p == 2 else '분노한 여성형',
                    '굳힌 몸은 S 잡기로만 깰 수 있다' if p == 2 else '빨라진다! 발차기를 조심하라')
        return
    if female.state == 'harden' and female.t >= female.dur:
        female.set('idle')
    if combo > 0 and not female.busy():       # 연속 발차기 이어 가기
        combo -= 1
        female.attack('fkick')
        return
    if female.busy():
        return
    d = abs(titan.x - female.x)
    reach = FIGHTER_H * ATK['fkick'][2]
    speed = 150.0 if p < 3 else 230.0
    # 2단계부터: 주인공이 방금 공격을 시작했으면 굳혀 막는다
    if p >= 2 and titan.state in ATK and titan.t < 0.15 and titan.state != 'grab' and random.random() < 0.45:
        female.set('harden', 1.3)
        return
    think_t -= dt
    if d > reach * 0.95:
        female.state = 'walk'
        female.x += female.face * speed * dt
        return
    if d < FIGHTER_H * 0.26:
        female.state = 'walk'
        female.x -= female.face * speed * 0.6 * dt
        return
    female.state = 'idle'
    if think_t > 0:
        return
    think_t = random.uniform(0.35, 0.8) if p < 3 else random.uniform(0.2, 0.5)
    r = random.random()
    if d < FIGHTER_H * ATK['jab'][2] and r < 0.45:
        female.attack('jab')
    elif r < 0.8:
        female.attack('fkick')
        if p == 3 and random.random() < 0.5:
            combo = 2                           # 3단계: 연속 돌려차기
    elif p >= 2 and r < 0.92:
        female.set('harden', 1.0)


def check_hit(a, b):
    """a 의 공격이 맞는 순간이면 b 에게 피해를 준다"""
    global mikasa, hitstop, flash_t
    if a is female and a.state in ARMOR_SPECIALS:
        check_armor_special(a, b)
        return
    if a.state not in ATK or a.hit_done:
        return
    if armored() and armor_hit(a, b):
        return
    dur, (h0, h1), reach, dmg, push = ATK[a.state]
    k = a.progress()
    if not (h0 <= k <= h1):
        return
    dx = b.x - a.x
    if abs(dx) > FIGHTER_H * reach or dx * a.face < 0 or b.state in ('down', 'lie') or b.invuln > 0:
        return
    a.hit_done = True
    hx, hy = b.x - a.face * FIGHTER_H * 0.08, GROUND + FIGHTER_H * (0.55 if a.state != 'kick' else 0.45)
    player = a is titan
    if a.state == 'grab':                       # 잡기: 막기·굳히기를 깨고 내던진다
        b.hp = max(0.0, b.hp - dmg)
        b.set('down', 1.7)
        b.invuln = 1.9
        b.vx = a.face * 260.0
        effect.burst(hx, hy, 14, (255, 236, 205), 80, 300)
        camera.shake(0.45, 12)
        hitstop = 0.1
        if b.state == 'down' and player:
            mikasa = min(100.0, mikasa + MIKASA_HIT)
            show_hint('잡아 던졌다!', 1.5)
        return
    if b.state == 'harden':                     # 굳힌 몸: 튕겨 나온다
        effect.add(effect.Spark(hx, hy, (200, 230, 255)))
        a.set('hit', 0.3)
        a.vx = -a.face * 120.0
        camera.shake(0.12, 5)
        if player:
            show_hint('굳혀 막았다! S 잡기로 깨라', 2.0)
        return
    if b.state == 'guard' and b.face * dx < 0:  # 막기
        effect.add(effect.Spark(hx, hy, (255, 240, 200)))
        b.vx = a.face * push * 0.4
        camera.shake(0.1, 4)
        if not player:
            mikasa = min(100.0, mikasa + MIKASA_BLOCK)
        b.hp = max(0.0, b.hp - dmg * 0.12)
        return
    mult = 1.5 if b.state == 'tired' else 1.0
    if armored() and a is female:
        mult *= ARMOR_DMG
    b.hp = max(0.0, b.hp - dmg * mult)
    b.flash = 0.1
    b.set('hit', 0.34)
    b.vx = a.face * push
    effect.add(effect.Spark(hx, hy, (255, 120, 100)))
    effect.burst(hx, hy, 8, (255, 220, 200), 60, 220)
    effect.add(effect.PixelNumber(hx, hy + 60, str(int(dmg * mult * 10)), (255, 236, 205), 26))
    camera.shake(0.16 if a.state in ('punch', 'jab') else 0.28, 6 if a.state in ('punch', 'jab') else 10)
    hitstop = 0.05 if a.state in ('punch', 'jab') else 0.09
    if a is female and boss == 'female':
        sound.sfx('female_titan_kick' if a.state == 'kick' else 'female_titan_slam')
    else:
        sound.sfx('giant_attack')
    if player:
        mikasa = min(100.0, mikasa + MIKASA_HIT)
    if push >= HOUSE_PUSH:
        smash_house(b)


def smash_house(b):
    """세게 밀려난 거인이 집에 부딪히면 집이 무너지고 추가 피해"""
    for h in houses:
        if not h[1] and abs(b.x + b.vx * 0.25 - h[0]) < HOUSE_W / 2:
            h[1] = True
            b.hp = max(0.0, b.hp - HOUSE_DMG)
            for i in range(14):
                effect.steam(h[0] + random.uniform(-120, 120), GROUND + random.uniform(10, 320), 2, 40,
                             (190, 180, 165), random.uniform(60, 140))
            camera.shake(0.6, 14)
            show_hint('집이 무너졌다!', 1.5)
            return


def keep_apart():
    gap = FIGHTER_H * MIN_GAP
    if abs(titan.x - female.x) < gap:
        mid = (titan.x + female.x) / 2
        d = 1 if titan.x < female.x else -1
        titan.x, female.x = mid - d * gap / 2, mid + d * gap / 2


# ------------------------------------------------ 마무리
def start_flee():
    """체력이 다한 여성형이 월 시나 벽으로 달아나 기어오른다"""
    global state, t
    state, t = 'flee', 0.0
    female.set('run')
    female.face = 1
    titan.set('idle')
    show_banner('여성형이 벽으로 달아난다', '')
    camera.set_view(0.5, 0.5)


def update_flee(dt):
    global state, t, mash
    if female.state == 'run':
        female.x += 330.0 * dt
        if female.x >= ARENA_W - 70:
            female.x = ARENA_W - 70           # 벽 앞면에 붙는다 (옆모습으로 기어오른다)
            female.set('climb')
            female.face = 1
    elif female.state == 'climb':
        female.lift += CLIMB_SPEED * dt
        if female.lift > 90 and state == 'flee':
            if mikasa >= 100:
                state, t = 'mikasa', 0.0
                show_banner('미카사', '')
            else:
                state, t = 'mash', 0.0
                mash = 0
                show_hint('S 연타: 끌어내려라!', 99)


def update_mikasa(dt):
    """미카사가 와이어로 날아와 벽을 붙잡은 손가락을 벤다"""
    global hitstop, flash_t
    female.lift += CLIMB_SPEED * 0.3 * dt
    if t >= 1.1 and female.state == 'climb':
        flash_t = 0.15
        hitstop = 0.25
        camera.shake(0.5, 12)
        sound.sfx('slash_crit')
        start_fall()


def update_mash(dt):
    global mash, mash_t, mash_fails, t, state
    female.lift += CLIMB_SPEED * 0.6 * dt
    titan.x = min(titan.x + 260 * dt, female.x - FIGHTER_H * 0.25)
    titan.state = 'walk' if titan.x < female.x - FIGHTER_H * 0.26 else 'idle'
    if mash >= MASH_NEED:
        show_hint('', 0)
        start_fall()
    elif t >= MASH_TIME:                        # 놓쳤다: 미카사가 대신 날아온다 (두 번째부터)
        mash_fails += 1
        mash, t = 0, 0.0
        if mash_fails >= 2:
            state = 'mikasa'
            show_hint('', 0)
            show_banner('미카사', '')
        else:
            show_hint('다시! S 연타', 99)


def start_fall():
    global state, t
    state, t = 'fall', 0.0
    female.set('down', 1.7)
    female.face = -1


def update_fall(dt):
    global state, t
    female.lift = max(0.0, female.lift - 900 * dt)
    if female.lift <= 0 and female.state == 'down' and female.t > 0.9:
        female.set('lie')
        camera.shake(0.8, 16)
        for i in range(16):
            effect.steam(female.x + random.uniform(-200, 200), GROUND + 20, 2, 60, (200, 190, 175), 120)
        state, t = 'crystal', 0.0
        show_banner('여성형 거인 격파', '')


def update_crystal(dt):
    if armored() and female.state == 'broken' and female.t >= female.dur:
        female.set('lie')
    if t >= 4.0:
        import story_mode
        story_mode.prepare(BOSSES[boss][3], next_stage(BOSSES[boss][4]))
        game_framework.change_mode(story_mode)


def next_stage(name):
    """이야기 장면 뒤에 이어질 판"""
    import importlib
    if name in BOSSES:
        prepare(name)
        return importlib.import_module('fight_mode')
    import boss_stage
    return boss_stage.Next(name)


# ------------------------------------------------ 갑옷 거인
def fire_spear(tx, ty):
    global spear_cooldown
    if boss != 'armor2' or state != 'fight' or spear_cooldown > 0 or titan.hp <= 0:
        return
    spear_cooldown = ARMOR_SPEAR_COOLDOWN
    game_world.add_object(ThunderSpear(titan.x, GROUND + titan.lift + FIGHTER_H * 0.72, tx, ty, explode_spear), LAYER_PROJECTILE)
    sound.sfx('thunder_spear_launch')


def explode_spear(x, y):
    global hitstop
    if state != 'fight':
        return
    feet = GROUND + female.lift
    dx = max(0.0, abs(x - female.x) - FIGHTER_H * 0.17)
    dy = max(feet - y, y - (feet + FIGHTER_H), 0.0)
    if female.invuln > 0 or math.hypot(dx, dy) > ARMOR_SPEAR_RADIUS:
        return
    floor = ARMOR_HP * (1 - breaks / 2) - ARMOR_CHIP_LIMIT
    female.hp -= min(ARMOR_SPEAR_DAMAGE, max(0.0, female.hp - floor))
    female.vx = 0.0
    female.flash = 0.12
    stagger(female)
    hitstop = 0.09


def armor_ai(dt):
    """멀리서는 돌진하고, 가까이서는 거리와 직전 공격에 따라 다른 패턴을 고른다."""
    global think_t
    a = female
    if a.state == 'charge':                    # 돌진: 앞으로 내달린다
        k = a.progress()
        if 0.45 < k < 0.88:
            a.x += a.face * ARMOR_CHARGE_SPEED * dt
        if a.t >= a.dur - 0.03 and not a.hit_done:   # 빗나갔다 (피했다): 휘청
            stagger(a)
        return
    if a.busy():
        return
    d = abs(titan.x - a.x)
    think_t -= dt
    if getattr(a, 'retreat_t', 0) > 0:          # 물러서서 돌진할 거리를 만든다
        a.retreat_t -= dt
        a.state = 'walk'
        a.x -= a.face * 170.0 * dt
        if a.retreat_t <= 0:
            a.attack('charge')
            a.armor_special_streak = 0
            show_hint('돌진! A 로 막거나 피하라', 1.2)
        return
    if d > FIGHTER_H * 0.9 and think_t <= 0:
        think_t = random.uniform(0.6, 1.2)
        a.attack('charge')
        a.armor_special_streak = 0
        show_hint('돌진! A 로 막거나 피하라', 1.2)
        return
    if boss == 'armor2' and think_t <= 0:
        if a.armor_special_streak >= 2:
            a.retreat_t = 0.9                     # 근접 공격 두 번 뒤에는 돌진할 거리를 만든다
            return
        options = [name for name, data in ARMOR_SPECIALS.items()
                   if name != a.last_armor_special and d <= FIGHTER_H * data[2]]
        if options:
            attack = random.choice(options)
            duration, _, _, _, _, warning = ARMOR_SPECIALS[attack]
            a.set(attack, duration)
            a.vx = 0.0
            a.last_armor_special = attack
            a.armor_special_streak += 1
            think_t = random.uniform(0.4, 0.8)
            show_hint(warning, duration)
            return
    if d > FIGHTER_H * ATK['punch'][2] * 0.95:
        a.state = 'walk'
        a.x += a.face * 140.0 * dt
        return
    a.state = 'idle'
    if think_t > 0:
        return
    think_t = random.uniform(0.9, 1.5)
    if random.random() < 0.4:
        a.attack('punch')
    else:                                        # 거리를 벌렸다가 돌진
        a.retreat_t = 0.9


def stagger(a):
    a.set('hit', ARMOR_STAGGER)
    a.staggered = True
    show_hint('휘청인다! 지금 S 잡기!', ARMOR_STAGGER)


def armor_special_bounds(a):
    """위험 구역과 실제 타격에 같은 범위를 사용한다."""
    reach = FIGHTER_H * ARMOR_SPECIALS[a.state][2]
    if a.state == 'armor_stomp':
        return a.x - reach, a.x + reach
    return tuple(sorted((a.x, a.x + a.face * reach)))


def check_armor_special(a, b):
    global hitstop
    _, windows, _, damage, push, _ = ARMOR_SPECIALS[a.state]
    i = a.armor_strike
    if i >= len(windows):
        return
    start, end = windows[i]
    progress = a.progress()
    if progress > end:
        a.armor_strike += 1
        if a.state == 'armor_grab':
            stagger(a)
        return
    left, right = armor_special_bounds(a)
    if progress < start or not left <= b.x <= right or b.invuln > 0 or b.state in ('down', 'lie'):
        return
    a.armor_strike += 1
    direction = 1 if b.x >= a.x else -1
    blocked = a.state == 'armor_combo' and b.state == 'guard' and b.face == -direction
    if blocked:
        b.hp = max(0.0, b.hp - damage * 0.12)
        effect.add(effect.Spark(b.x, GROUND + FIGHTER_H * 0.55, (255, 240, 200)))
        camera.shake(0.12, 4)
        return
    b.hp = max(0.0, b.hp - damage)
    b.flash = 0.12
    b.set('hit', 0.3)
    b.vx = direction * push
    y = GROUND + (15 if a.state == 'armor_stomp' else FIGHTER_H * 0.52)
    effect.burst(b.x, y, 12, (240, 201, 174), 55, 220)
    camera.shake(0.22, 9)
    hitstop = 0.08
    sound.sfx('armored_titan_impact')


def armor_hit(a, b):
    """갑옷 판의 맞기 규칙. 처리했으면 True"""
    global hitstop, breaks
    if b is female:                              # 주인공 → 갑옷
        if a.state == 'grab':
            dur, (h0, h1), reach, dmg, push = ATK['grab']
            if not (h0 <= a.progress() <= h1) or abs(b.x - a.x) > FIGHTER_H * reach:
                return True
            a.hit_done = True
            if getattr(b, 'staggered', False) and b.state == 'hit':
                breaks += 1                      # 팔을 꺾는다
                b.staggered = False
                b.hp = ARMOR_HP * (1 - breaks / 2)
                b.set('broken', 1.6)
                b.invuln = 1.6
                camera.shake(0.8, 14)
                hitstop = 0.35
                camera.target_zoom = 1.3
                show_banner('꺾었다!' if breaks < 2 else '목덜미가 드러났다!', f'{breaks} / 2')
                sound.sfx('giant_attack')
            else:
                show_hint('갑옷이 버틴다. 휘청일 때 잡아라', 1.4)
                a.set('hit', 0.3)
            return True
        if a.state in ('punch', 'kick'):         # 단단한 갑옷: 10% 만 들어간다
            dur, (h0, h1), reach, dmg, push = ATK[a.state]
            if not (h0 <= a.progress() <= h1) or abs(b.x - a.x) > FIGHTER_H * reach or (b.x - a.x) * a.face < 0:
                return True
            a.hit_done = True
            b.hp = max(ARMOR_HP * (1 - breaks / 2) - ARMOR_CHIP_LIMIT, b.hp - dmg * 0.1)
            b.flash = 0.08
            effect.add(effect.Spark(b.x - a.face * FIGHTER_H * 0.08, GROUND + FIGHTER_H * 0.55, (230, 225, 210)))
            camera.shake(0.1, 4)
            return True
        return False
    if a.state == 'charge' and b.state == 'guard':   # 돌진을 막았다: 갑옷이 휘청
        dur, (h0, h1), reach, dmg, push = ATK['charge']
        if h0 <= a.progress() <= h1 and abs(b.x - a.x) < FIGHTER_H * reach:
            a.hit_done = True
            b.vx = a.face * 140
            b.hp = max(0.0, b.hp - 2)
            effect.add(effect.Spark(b.x, GROUND + FIGHTER_H * 0.55, (255, 240, 200)))
            camera.shake(0.4, 10)
            a.x = b.x + (1 if a.x > b.x else -1) * FIGHTER_H * ARMOR_BLOCK_GAP   # 막힌 자리에서 멈춘다
            stagger(a)
        return True
    return False


def armor_win():
    global state, t
    state, t = 'crystal', 0.0
    female.set('broken', 1.6)
    show_banner('갑옷 거인 격파', '')


def update_lost(dt):
    if titan.state == 'down' and titan.t > 0.6:
        titan.set('lie')


# ------------------------------------------------ 카메라
def update_camera(dt):
    if titan is None:
        cx, z = 1500.0, 0.62
    elif state in ('flee', 'mikasa', 'mash', 'fall', 'crystal'):
        cx, z = ARENA_W - 520, 0.5
    else:
        d = abs(titan.x - female.x)
        cx = (titan.x + female.x) / 2
        z = max(0.6, min(0.86, 0.86 - (d - 300) / 2400))   # 붙으면 당기고 떨어지면 뺀다
    camera.target_zoom = z
    camera.update(cx, dt)                       # 가운데를 따라가고 배율을 맞춘다 (follow_at 0.5)
    camera.x = max(-100.0, min(ARENA_W + 220 - camera.view_w(), camera.x))


# ------------------------------------------------ 그리기
def draw():
    clear_canvas()
    render_scene()
    update_canvas()


def render_scene():
    camera.screen_scale()
    draw_back()
    camera.world_scale()
    draw_houses()
    draw_wall()
    draw_ground()
    draw_armor_warning()
    if titan is None:
        draw_hero()
    female.draw()
    if titan:
        titan.draw()
    if state == 'mikasa':
        draw_mikasa()
    if state in ('crystal',) and boss == 'female':
        draw_crystal()
    game_world.render()
    camera.screen_scale()
    titan_mod.draw_overlay()
    if flash_t > 0:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (255, 250, 240), 200 * flash_t / 0.15)
    draw_hud()


def draw_armor_warning():
    if state != 'fight' or female.state not in ARMOR_SPECIALS:
        return
    _, windows, _, _, _, _ = ARMOR_SPECIALS[female.state]
    i = female.armor_strike
    if i >= len(windows):
        return
    start, _ = windows[i]
    previous_end = windows[i - 1][1] if i else 0.0
    fill = max(0.0, min(1.0, (female.progress() - previous_end) / (start - previous_end)))
    left, right = armor_special_bounds(female)
    x1, y = camera.to_screen(left, GROUND)
    x2, _ = camera.to_screen(right, GROUND)
    render.rect(x1, y - 8, x2, y + 22, DANGER, 65 + 70 * fill)
    render.rect(x1, y - 8, x1 + (x2 - x1) * fill, y - 3, DANGER, 235)


def draw_back():
    sky = imgs.get('sky')
    if sky:
        sky.draw_to_origin(0, 0, SCREEN_W, SCREEN_H)
    else:
        render.rect(0, 0, SCREEN_W, SCREEN_H, (168, 196, 220), 255)
    for key, par, depth, y in (('far', 0.18, 0.3, 40), ('mid', 0.45, 0.6, 30)):
        img = imgs.get(key)
        if img is None:
            continue
        s = camera.layer_zoom(depth)
        camera.world_scale(s)
        b = SCREEN_H * (1 - 1 / s)
        off = -(camera.x * par) % img.w
        sx = off - img.w
        while sx < SCREEN_W / s:
            img.draw_to_origin(sx, y + b)
            sx += img.w
    camera.screen_scale()


def draw_houses():
    for x, broken in houses:
        img = imgs.get('broken' if broken else 'house')
        if img is None or not camera.visible(x - 250, x + 250):
            continue
        sx, sy = camera.to_screen(x, GROUND - 6)
        img.draw(sx, sy + img.h / 2)


def draw_wall():
    """오른쪽 끝 월 시나 벽 (우리 벽 그림을 높이 쌓는다)"""
    img = imgs.get('wall')
    if img is None:
        return
    x = ARENA_W
    if not camera.visible(x, x + 600):
        return
    sx, sy = camera.to_screen(x, 0)
    y = sy
    while y < SCREEN_H + 20:
        img.draw_to_origin(sx, y)
        y += img.h


def draw_ground():
    img = imgs.get('street')
    l, r = camera.x - 50, camera.x + camera.view_w() + 50
    sx0, top = camera.to_screen(0, GROUND)
    render.rect(0, camera.bottom(), camera.view_w(), top - 30, (64, 60, 58))
    if img is None:
        render.rect(0, top - 30, camera.view_w(), top, (120, 116, 110))
        return
    tw = img.w
    x = l - (l % tw)
    while x < r:
        sx, _ = camera.to_screen(x, 0)
        img.draw_to_origin(sx, top - img.h)
        x += tw


def draw_hero():
    """거인화 전 사람 에렌: 주인공 시트의 달리기 첫 장"""
    import player as player_mod
    sh = player_mod.sheet('hero')
    sx, sy = camera.to_screen(1100.0, GROUND)
    size = sh.draw
    h = (sh.cell / 2 - sh.base) * size / sh.cell
    sh.image.clip_composite_draw(0, (len(sh.rows) - 1 - sh.rows.index('run')) * sh.cell, sh.cell, sh.cell,
                                 0, '', sx, sy + h, size, size)


def draw_mikasa():
    """미카사가 왼쪽 아래에서 와이어로 날아올라 손가락을 벤다"""
    import player as player_mod
    sh = player_mod.sheet('mikasa')
    k = min(1.0, t / 1.1)
    tx, ty = female.x + 40, GROUND + female.lift + FIGHTER_H * 0.95
    fx, fy = female.x - 900, GROUND + 200
    x, y = fx + (tx - fx) * k, fy + (ty - fy) * k
    sx, sy = camera.to_screen(x, y)
    row = 'wire_slash' if k > 0.75 else 'wire'
    n = sh.frames[row]
    fr = min(n - 1, int((k - 0.75) / 0.25 * n)) if row == 'wire_slash' else int(t * 20) % n
    size = sh.draw * 1.6
    sh.image.clip_composite_draw(fr * sh.cell, (len(sh.rows) - 1 - sh.rows.index(row)) * sh.cell, sh.cell, sh.cell,
                                 0.5, '', sx, sy, size, size)
    wx, wy = camera.to_screen(ARENA_W, GROUND + female.lift + FIGHTER_H)
    render.line(sx, sy, wx, wy, (225, 230, 236), 230)


def draw_crystal():
    """쓰러진 여성형이 푸른 수정에 갇힌다 (조각이 하나씩 자라난다)"""
    random.seed(7)
    k = min(1.0, t / 2.5)
    for i in range(int(46 * k)):
        x = female.x + random.uniform(-FIGHTER_H * 0.42, FIGHTER_H * 0.42)
        y = GROUND + random.uniform(0, FIGHTER_H * 0.32)
        w, h = random.uniform(14, 34), random.uniform(40, 120)
        sx, sy = camera.to_screen(x, y)
        render.rect(sx - w / 2, sy, sx + w / 2, sy + h, (170, 215, 240), 150)
        render.rect(sx - w / 2, sy + h * 0.7, sx + w / 2 - 4, sy + h, (230, 245, 255), 170)
    random.seed()


def gauge_bar(x, y, k, col, w=180, right=False):
    n, u = w // 2, 2
    x0 = x - (n + 2) * u if right else x
    render.pixel_gauge(x0, y, n, max(0.0, k), col, ghost=k, u=u, h=6)


def draw_hud():
    cx = SCREEN_W / 2
    if titan:
        render.text('에렌', 40, SCREEN_H - 34, 18, (240, 236, 224))
        gauge_bar(40, SCREEN_H - 66, titan.hp / titan.max_hp, (120, 220, 130), 360)
        render.text('미카사', 40, 52, 14, (240, 140, 140))
        gauge_bar(100, 44, mikasa / 100, (220, 80, 80), 200)
        if mikasa >= 100:
            render.text('준비됐다', 320, 52, 14, (255, 200, 190))
    render.text(BOSSES[boss][1], SCREEN_W - 40, SCREEN_H - 34, 18, (255, 220, 200), 'right')
    gauge_bar(SCREEN_W - 40, SCREEN_H - 66, female.hp / female.max_hp, (220, 80, 60), 360, right=True)
    if state == 'fight':
        render.text(f'꺾기 {breaks} / 2' if armored() else f'{phase()}단계', SCREEN_W - 40, SCREEN_H - 92, 13, (230, 190, 170), 'right')
        render.text('마우스 이동 · Q 주먹 · W 발차기 · A 막기(누르기) · S 잡기', cx, 22, 13, (210, 206, 198), 'center')
        if boss == 'armor2':
            spear_text = f'뇌창 재장전 {spear_cooldown:.1f}초' if spear_cooldown > 0 else 'R · 뇌창 발사'
            spear_color = (192, 179, 169) if spear_cooldown > 0 else (255, 219, 151)
            render.text(spear_text, SCREEN_W - 40, 43, 16, spear_color, 'right')
    if state == 'fight' and armored() and getattr(female, 'staggered', False) and female.state == 'hit':
        left = 1 - female.t / female.dur        # 휘청이는 동안: 크게 S 를 띄우고 남은 시간을 줄로 보여 준다
        render.text('S 잡기!', cx, 300, 40, (255, 230, 170), 'center', alpha=0.7 + 0.3 * math.sin(t * 10))
        gauge_bar(cx - 100, 260, left, (255, 220, 140), 200)
    if state == 'mash':
        k = mash / MASH_NEED
        render.text('S 연타!', cx, 250, 30, (255, 230, 170), 'center')
        gauge_bar(cx - 100, 210, k, (255, 220, 140), 200)
    if banner[2] > 0:
        a = min(1.0, banner[2], (3.0 - banner[2]) * 3)
        render.text(banner[0], cx, 600, 44, (245, 240, 230), 'center', FONT_TITLE, a)   # 거인 머리보다 위
        if banner[1]:
            render.text(banner[1], cx, 560, 18, (225, 220, 210), 'center', alpha=a)
    if hint[1] > 0 and hint[0]:
        big = state == 'intro'
        render.text(hint[0], cx, 300 if big else 150, 40 if big else 20, (255, 230, 170), 'center',
                    alpha=0.7 + 0.3 * math.sin(t * 6) if big else 1.0)
