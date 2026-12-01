"""카메라: 위치(x, y)와 배율(zoom).

배율 1 = 지금 화면, 0.5 = 두 배 넓게 (뒤로 뺀 화면), 1.3 = 가까이 당긴 화면.
세상(배경 땅, 거인, 주인공)은 world_scale() 를 켠 채 그리면 배율만큼 줄거나 커진다.
체력바·글자 같은 화면 정보는 screen_scale() 로 되돌린 뒤 그린다.

배율을 켠 동안 그리는 좌표는 '논리 화면 좌표'다: 가로 0 ~ view_w(), 세로 bottom() ~ SCREEN_H.
to_screen 이 세상 좌표를 이 좌표로 바꿔 주므로 그리는 쪽은 바꿀 것이 없다.

연출: play([...]) 에 장면 목록을 주면 카메라가 그 순서대로 움직이고, 끝나면 다시 주인공을 따라간다.
"""
import random
from contextlib import contextmanager

from sdl2 import SDL_RenderSetScale
import pico2d.pico2d as p2

from config import SCREEN_W, SCREEN_H, MAP_W

FOLLOW_AT = 0.42        # 따라갈 때 주인공을 화면 왼쪽에서 이 비율 자리에 둔다
MIN_X = -260.0          # 왼쪽 끝: 우리 벽이 화면 왼쪽에 넓게 보이게 맵 밖까지 조금 더 보여 준다
ZOOM_MIN, ZOOM_MAX = 0.4, 1.4
ZOOM_FOLLOW = 3.0       # 따라갈 때 배율이 목표 배율로 다가가는 빠르기 (클수록 빠르게)
TRACK_BLEND = 0.5       # 연출에서 움직이는 것을 따라가기 시작할 때 붙는 시간
BAR_H = 64              # 연출 때 위아래에 깔리는 검은 띠 높이 (화면 픽셀)

x = 0.0                 # 보이는 세상의 왼쪽 끝
y = 0.0                 # 보이는 세상의 아래 끝 (0 = 땅이 화면 바닥)
zoom = 1.0
target_zoom = 1.0       # 따라갈 때 맞춰 가는 배율 (카메라 종류가 정한다)
follow_at = FOLLOW_AT
shake_time = 0.0
shake_amp = 5.0
shake_dx, shake_dy = 0.0, 0.0

# 연출 장면 목록: dict(x=보여줄 세상 x (None 이면 주인공), y=아래 끝, zoom=배율, move=이동 시간, hold=멈춤 시간)
shots = []
shot_t = 0.0
shot_from = None        # 이번 장면을 시작할 때의 (가운데 x, 아래 y, 배율)
bars = 0.0              # 검은 띠가 나온 정도 0~1
cinema = False          # 결말처럼 영화 장면: 연출이 없어도 검은 띠를 계속 두른다
bar_h = BAR_H           # 지금 검은 띠 높이
follow_y = 0.0          # 따라갈 때의 화면 아래 끝 높이 (높은 층에 오르면 위로 따라간다)
right_edge = MAP_W       # 이어지는 초대형 거인 연출에서는 오른쪽에 원경을 더 보여 준다


# ------------------------------------------------ 보이는 범위
def view_w():
    return SCREEN_W / zoom


def view_h():
    return SCREEN_H / zoom


def bottom():
    """배율을 켠 동안 화면 바닥의 논리 y. 배율 1 이면 0, 뒤로 빼면 아래로 내려간다"""
    return SCREEN_H * (1 - 1 / zoom)


def center_x():
    return x + view_w() / 2


def letterbox_floor_y(ground, scale):
    """땅이 아래 검은 띠보다 조금 위에 보이도록 잡는 카메라 높이."""
    return ground - (bar_h + 12) / scale


def clamp_x(v):
    return max(MIN_X, min(right_edge - view_w(), v))


# ------------------------------------------------ 좌표 바꾸기
def to_screen(wx, wy):
    return wx - x + shake_dx, wy - y + bottom() + shake_dy


def to_world(sx, sy):
    return sx + x, sy - bottom() + y


def from_window(px, py):
    """창 픽셀 좌표(왼쪽 아래 0) → 논리 화면 좌표 (마우스용)"""
    return px / zoom, py / zoom + bottom()


def to_window(wx, wy):
    """세상 좌표 → 창 픽셀 좌표 (배율을 되돌린 화면 정보를 세상 물체 자리에 그릴 때)"""
    sx, sy = to_screen(wx, wy)
    return sx * zoom, (sy - bottom()) * zoom


def visible(x1, x2, margin=80):
    return x2 > x - margin and x1 < x + view_w() + margin


# ------------------------------------------------ 그리기 배율
def world_scale(s=None):
    """이제부터 그리는 것을 배율 s (기본: 카메라 배율) 로 줄이거나 키운다"""
    s = zoom if s is None else s
    SDL_RenderSetScale(p2.renderer, s, s)


def screen_scale():
    """배율을 되돌린다 (화면 정보용)"""
    SDL_RenderSetScale(p2.renderer, 1.0, 1.0)


def layer_zoom(depth):
    """먼 배경 층의 배율. depth 0 = 하늘처럼 아주 멀다 (줄지 않는다), 1 = 땅과 같다"""
    return 1 - (1 - zoom) * depth


@contextmanager
def fixed_view(left, bottom_y, scale):
    """보조 화면을 그리는 동안에만 카메라 좌표와 흔들림을 바꾼다."""
    global x, y, zoom, shake_dx, shake_dy
    original = x, y, zoom, shake_dx, shake_dy
    x, y, zoom, shake_dx, shake_dy = left, bottom_y, scale, 0.0, 0.0
    try:
        yield
    finally:
        x, y, zoom, shake_dx, shake_dy = original


# ------------------------------------------------ 움직임
def reset(tx):
    global x
    x = clamp_x(tx - view_w() * follow_at)


def set_view(z=1.0, at=FOLLOW_AT, now=False):
    """따라갈 때의 배율과 주인공 자리를 정한다 (카메라 종류)"""
    global target_zoom, follow_at, zoom
    target_zoom, follow_at = max(ZOOM_MIN, min(ZOOM_MAX, z)), at
    if now:
        zoom = target_zoom


def play(new_shots):
    """연출을 시작한다. 장면이 다 끝나면 주인공 따라가기로 돌아온다"""
    global shots, shot_t, shot_from
    shots = list(new_shots)
    shot_t = 0.0
    shot_from = (center_x(), y, zoom)


def in_shot():
    return bool(shots)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def update(tx, dt, *, max_zoom=None):
    global x, y, zoom, shake_time, shake_dx, shake_dy, shake_amp, shot_t, shot_from, bars
    if shots:
        update_shot(tx, dt)
    else:
        desired_zoom = min(target_zoom, max_zoom) if max_zoom is not None else target_zoom
        zoom += (desired_zoom - zoom) * min(1.0, dt * ZOOM_FOLLOW)
        k = min(1.0, dt * 5)
        x = clamp_x(x + (tx - view_w() * follow_at - x) * k)
        y += (follow_y - y) * k
    bars += ((1.0 if shots or cinema else 0.0) - bars) * min(1.0, dt * 6)
    shake_time = max(0.0, shake_time - dt)
    if shake_time > 0:
        a = shake_amp * min(1.0, shake_time * 6)
        shake_dx, shake_dy = random.uniform(-a, a), random.uniform(-a * 0.8, a * 0.8)
    else:
        shake_dx, shake_dy = 0.0, 0.0
        shake_amp = 5.0


def update_shot(tx, dt):
    global x, y, zoom, shot_t, shot_from, shots
    s = shots[0]
    shot_t += dt
    fx, fy, fz = shot_from
    tz = s.get('zoom', zoom)
    ty = s.get('y', 0.0)
    if s.get('track') is not None:  # 움직이는 것(날아가는 바위)을 따라간다: 잠깐 사이에 붙어서 그 뒤로는 그대로 따라간다
        gx = s['track']()
        k = smooth(min(1.0, shot_t / TRACK_BLEND))
    elif s.get('x') is None:        # 주인공 쪽으로: 따라가기 자리 (주인공이 움직여도 따라간다)
        gx = tx - SCREEN_W / tz * follow_at + SCREEN_W / tz / 2
        k = smooth(shot_t / max(0.01, s.get('move', 1.0)))
    else:
        gx = s['x']
        k = smooth(shot_t / max(0.01, s.get('move', 1.0)))
    zoom = fz + (tz - fz) * k
    cx = fx + (gx - fx) * k
    y = fy + (ty - fy) * k
    x = clamp_x(cx - view_w() / 2)
    if shot_t >= s.get('move', 1.0) + s.get('hold', 0.0):
        shots.pop(0)
        shot_t = 0.0
        shot_from = (center_x(), y, zoom)


def shake(t, amp=5.0):
    global shake_time, shake_amp
    shake_time = max(shake_time, t)
    shake_amp = max(shake_amp, amp)


def draw_bars():
    """연출 중 위아래 검은 띠 (화면 배율에서 그린다)"""
    if bars < 0.01:
        return
    import render
    h = bar_h * bars
    render.rect(0, 0, SCREEN_W, h, (0, 0, 0), 255)
    render.rect(0, SCREEN_H - h, SCREEN_W, SCREEN_H, (0, 0, 0), 255)
