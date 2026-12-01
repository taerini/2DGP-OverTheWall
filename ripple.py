"""화면이 원 모양으로 일렁이며 퍼지는 충격파 (포효 등).

월드 그림을 화면 크기 텍스처에 먼저 그린 뒤, 작은 칸으로 나눠 다시 그린다.
퍼지는 원 근처의 칸은 원 바깥쪽으로 조금 밀린 자리의 그림을 가져와 굴절된 것처럼 보인다.
충격파가 없을 때는 평소처럼 바로 그린다 (비용 없음).
"""
import math

import pico2d.pico2d as p2
from sdl2 import (SDL_CreateTexture, SDL_GetRenderTarget, SDL_SetRenderTarget, SDL_RenderCopy, SDL_Rect, SDL_RenderClear,
                  SDL_SetRenderDrawColor, SDL_PIXELFORMAT_RGBA8888, SDL_TEXTUREACCESS_TARGET)

import camera
from config import SCREEN_W, SCREEN_H

TILE = 16            # 나눠 그리는 칸 크기 (px). 작을수록 매끈하지만 느리다 (16 이면 한 장 약 6ms)
_waves = []          # [월드 x, 월드 y, 지난 시간, 최대 반지름, 수명, 세기, 띠 폭]
_tex = None
_previous = None


def add(wx, wy, r_max=1400.0, life=1.3, amp=16.0, width=90.0, delay=0.0):
    """(wx, wy) 에서 퍼지는 충격파 하나. amp 는 칸이 밀리는 최대 거리(px), width 는 일렁이는 띠 폭"""
    _waves.append([wx, wy, -delay, r_max, life, amp, width])


def clear():
    _waves.clear()


def update(dt):
    for w in _waves:
        w[2] += dt
    _waves[:] = [w for w in _waves if w[2] < w[4]]


def active():
    return any(w[2] > 0 for w in _waves)


def begin():
    """이제부터 그리는 월드 그림을 텍스처에 받는다"""
    global _tex, _previous
    if _tex is None:
        _tex = SDL_CreateTexture(p2.renderer, SDL_PIXELFORMAT_RGBA8888, SDL_TEXTUREACCESS_TARGET, SCREEN_W, SCREEN_H)
    _previous = SDL_GetRenderTarget(p2.renderer)
    SDL_SetRenderTarget(p2.renderer, _tex)
    SDL_SetRenderDrawColor(p2.renderer, 0, 0, 0, 255)
    SDL_RenderClear(p2.renderer)


def end():
    """받아 둔 그림을 칸마다 일렁이게 밀어서 화면에 그린다"""
    SDL_SetRenderTarget(p2.renderer, _previous)
    waves = []
    for wx, wy, t, r_max, life, amp, width in _waves:
        if t <= 0:
            continue
        k = t / life
        sx, sy = camera.to_screen(wx, wy)
        r = r_max * (1 - (1 - k) ** 2.2)                  # 처음엔 빠르게, 끝에서 느리게 퍼진다
        waves.append((sx, SCREEN_H - sy, r, amp * (1 - k) ** 1.3, width))
    src, dst = SDL_Rect(), SDL_Rect()
    for ty in range(0, SCREEN_H, TILE):
        for tx in range(0, SCREEN_W, TILE):
            cx, cy = tx + TILE / 2, ty + TILE / 2
            dx = dy = 0.0
            for wx, wy, r, a, wid in waves:
                ox, oy = cx - wx, cy - wy
                d = math.hypot(ox, oy) or 1.0
                f = (d - r) / wid
                if -2.5 < f < 2.5:
                    push = a * math.sin(f * math.pi) * math.exp(-f * f)   # 띠 안쪽은 당기고 바깥은 민다
                    dx += ox / d * push
                    dy += oy / d * push
            src.x, src.y, src.w, src.h = int(tx - dx), int(ty - dy), TILE, TILE
            dst.x, dst.y, dst.w, dst.h = tx, ty, TILE, TILE
            SDL_RenderCopy(p2.renderer, _tex, src, dst)
