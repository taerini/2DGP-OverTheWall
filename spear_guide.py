"""뇌창 사용법: 직접 따라 해 본다.
1) 큰 E 키캡 → 눌러서 뇌창 장착  2) 다시 E → 칼 장착
3) 작은 창: 거인 한 마리, 오른쪽 버튼이 눌리는 마우스, 날아가는 뇌창, 펑  4) 5발뿐이니 신중하게."""
import math

import play_mode
import render
from config import SCREEN_H, SCREEN_W

ENTER_READY = 0.6    # 장면이 뜬 뒤 이만큼 지나야 Enter 로 넘어간다 (실수로 바로 넘기지 않게)

GOLD = (244, 203, 100)
WHITE = (246, 240, 226)
STEPS = ('equip', 'sheathe', 'fire', 'ammo')
CX, CY = SCREEN_W / 2, SCREEN_H * 0.64        # 화면 가운데 위
step = None          # 지금 단계 번호 (None = 꺼짐)
t = 0.0              # 지금 단계에 머문 시간
nice_t = 0.0         # "좋아!" 를 보여 줄 남은 시간


def start():
    global step, t, nice_t
    step, t, nice_t = 0, 0.0, 0.0


def stop():
    global step
    step = None


def running():
    return step is not None and step < len(STEPS)


def done():
    return step is not None and step >= len(STEPS)


def next_step():
    global step, t, nice_t
    step, t, nice_t = step + 1, 0.0, 0.9


def update(dt):
    global t, nice_t
    if not running():
        return
    t += dt
    nice_t = max(0.0, nice_t - dt)
    p = play_mode.player
    name = STEPS[step]
    if name == 'equip' and p.spear_equipped and t > 0.3:
        next_step()
    elif name == 'sheathe' and not p.spear_equipped and t > 0.3:
        next_step()


def waiting_enter():
    """Enter 를 눌러야 넘어가는 장면 (발사 장면, 5발 안내)"""
    return running() and STEPS[step] in ('fire', 'ammo')


def press_enter():
    if waiting_enter() and t >= ENTER_READY:
        next_step()


def draw_enter_hint(y):
    if t < ENTER_READY:
        return
    blink = 0.55 + 0.45 * math.sin(t * 5)
    l, b, r, tp = CX - 78, y - 13, CX - 4, y + 13                 # Enter 키캡
    render.rect(l, b, r, tp, (14, 12, 18), 255 * blink)
    render.rect(l + 2, b + 2, r - 2, tp - 2, (136, 132, 122), 255 * blink)
    render.rect(l + 2, b + 6, r - 2, tp - 2, (206, 200, 186), 255 * blink)
    render.text('Enter', (l + r) / 2, y + 1, 13, (30, 28, 36), 'center', alpha=blink, shadow=False)
    render.text('눌러서 다음', CX + 40, y - 1, 16, GOLD, 'center', alpha=blink)


def draw():
    if not running():
        return
    name = STEPS[step]
    a = min(1.0, t / 0.25)
    if nice_t > 0:
        render.text('좋아!', CX, CY + 120, 22, GOLD, 'center', alpha=min(1.0, nice_t / 0.3))
    if name in ('equip', 'sheathe'):
        draw_key_step(name, a)
    elif name == 'fire':
        draw_fire_demo(a)
    else:
        draw_ammo(a)


def draw_key_step(name, a):
    # 큰 E 키캡: 누르라고 위아래로 살짝 눌린다
    u = 5
    press = 1 if int(t * 2.5) % 2 else 0
    w = 20 * u
    render.pixel_panel(CX - 190, CY - 92, CX + 190, CY + 140, alpha=0.82 * a)
    render.pixel_key(CX - w / 2, CY - 20 - press * u, 'E', True, u=u, alpha=a)
    title, what = ('E 를 눌러 보자', '뇌창 장착') if name == 'equip' else ('다시 E 를 눌러 보자', '칼 장착')
    render.text(title, CX, CY + 108, 26, WHITE, 'center', alpha=a)
    render.text(what, CX, CY - 60, 24, GOLD, 'center', alpha=a)


def draw_fire_demo(a):
    """작은 창 안에서: 주인공이 뇌창을 겨누고 → 마우스 오른쪽 버튼 → 뇌창이 날아가 → 거인 몸에서 펑."""
    w, h = 560, 280
    l, b = CX - w / 2, CY - h / 2 + 20
    render.pixel_panel(l, b, l + w, b + h, alpha=0.85 * a)
    render.rect(l + 6, b + 6, l + w - 6, b + h - 6, (64, 78, 92), 200 * a)          # 하늘
    ground = b + 34
    render.rect(l + 6, b + 6, l + w - 6, ground, (92, 110, 74), 230 * a)          # 땅
    cycle = 2.6
    k = t % cycle
    # 거인 (오른쪽)
    armor = render.image('boss/armor.png', pixel=True)
    gx, gsize = l + w - 120, 230
    flash = 1.05 <= k < 1.25
    if flash:
        render.tint(armor, (255, 240, 220), 1.0)
    armor.clip_draw(0, armor.h - 256, 256, 256, gx, ground + gsize / 2 - 6, gsize, gsize)
    if flash:
        render.untint(armor)
    # 주인공 (왼쪽)
    hero = render.image('hero/hero.png', pixel=True)
    hx = l + 150
    idle_row = 13
    hs = 172 * 0.62
    hero.clip_draw(int(t * 10) % 16 * 172, hero.h - (idle_row + 1) * 172, 172, 172, hx, ground + hs / 2 - 8, hs, hs)
    # 마우스: 오른쪽 버튼이 0.3~0.6초에 눌린다
    pressed = 0.3 <= k < 0.65
    draw_mouse(l + 58, b + h - 80, pressed, a)
    render.text('오른쪽 클릭', l + 58, b + h - 132, 16, GOLD if pressed else WHITE, 'center', alpha=a)
    # 날아가는 뇌창
    start, target = (hx + 30, ground + 58), (gx - 14, ground + 120)
    if 0.6 <= k < 1.05:
        f = (k - 0.6) / 0.45
        x = start[0] + (target[0] - start[0]) * f
        y = start[1] + (target[1] - start[1]) * f + math.sin(math.pi * f) * 26
        spear = render.image('thunder_spear.png', pixel=True)
        ang = math.atan2(target[1] - start[1] + 26 * math.pi * math.cos(math.pi * f), target[0] - start[0])   # 포물선 방향
        spear.composite_draw(ang, '', x, y, 46, 8)
    # 펑
    if 1.05 <= k < 1.75:
        blast = render.image('thunder_spear_blast.png', pixel=True)
        n = blast.w // 144
        frame = min(n - 1, int((k - 1.05) / 0.7 * n))
        blast.clip_draw(frame * 144, 0, 144, 144, target[0], target[1], 170, 170)
    render.text('마우스로 겨누고 오른쪽 클릭: 뇌창 발사!', CX, b - 30, 24, WHITE, 'center', alpha=a)
    draw_enter_hint(b - 66)


def draw_mouse(cx, cy, pressed, a):
    """작은 픽셀 마우스. 오른쪽 버튼이 눌리면 금색으로 빛난다."""
    u = 5
    w, h = 9 * u, 14 * u
    l, b = cx - w / 2, cy - h / 2
    render.rect(l, b, l + w, b + h, (20, 18, 24), 255 * a)                          # 테두리
    render.rect(l + u, b + u, l + w - u, b + h - u, (214, 210, 200), 255 * a)       # 몸통
    top = b + h * 0.55
    render.rect(l + u, top, l + w - u, top + u, (20, 18, 24), 255 * a)              # 버튼 아래 선
    render.rect(cx - u / 2, top, cx + u / 2, b + h - u, (20, 18, 24), 255 * a)     # 가운데 선
    if pressed:
        render.rect(cx + u / 2, top + u, l + w - u, b + h - u, GOLD, 255 * a)       # 오른쪽 버튼
        render.rect(cx + u / 2, top + u, l + w - u, b + h - u, (255, 255, 255), 60 * a)


def draw_ammo(a):
    spear = render.image('thunder_spear.png', pixel=True)
    render.pixel_panel(CX - 230, CY - 52, CX + 230, CY + 124, alpha=0.82 * a)
    for i in range(5):
        x = CX - 120 + i * 60
        bob = 3 * math.sin(t * 3 + i * 0.7)
        spear.composite_draw(0.55, '', x, CY + 30 + bob, 69, 12)
    render.text('뇌창은 5발뿐!', CX, CY + 92, 28, GOLD, 'center', alpha=a)
    render.text('갑옷이 열린 틈을 노려 신중하게 쓰자', CX, CY - 22, 22, WHITE, 'center', alpha=a)
    draw_enter_hint(CY - 78)
