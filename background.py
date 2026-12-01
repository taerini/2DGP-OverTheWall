"""구간별 배경 레이어(하늘 → 먼 배경 → 중간 배경 → 안개), 길과 와이어 지점, 떠다니는 입자."""
import json
import math
import os
import random

import camera
import map_data
import render
from config import *

FAR_P, MID_P, FOG_P = 0.12, 0.4, 0.65
STREET_LEAD = 420                # 마을 입구 전부터 화면 왼쪽에 보이는 거리
SEA_FPS = 5.0     # 먼 층을 여러 장으로 그린 구간(결말의 바다: far_px_N_0, _1 …)은 1초에 이만큼 넘겨 물결이 일렁인다
SEA_HORIZON_Y = 118 * 3  # 바다 그림의 위에서부터 수평선까지 (tools/make_bg_px.py)
# 카메라를 뒤로 뺄 때 층마다 줄어드는 정도 (0 = 하늘처럼 그대로, 1 = 땅과 똑같이). 멀수록 덜 준다
FAR_DEPTH, MID_DEPTH, FOG_DEPTH = 0.3, 0.6, 0.75
LANE_DROP = 20    # 발판 그림 아래끝이 길 높이보다 내려가는 만큼 (그림 높이 24, 풀 윗면이 길 높이)


def px(name):
    """픽셀 배경 그림 (tools/make_bg_px.py). 늘려도 번지지 않게 픽셀 그대로 키운다"""
    return render.image(name, pixel=True)


def sand_weight(x):
    """그 자리 바닥이 모래인 정도 0~1 (구간 경계에서는 섞인다)"""
    return sum(w for z, w in zone_weights(x, 1600) if ZONES[z].get('ground') == 'sand')


def grass_weight(x):
    return min(1.0, (1.0 - sand_weight(x)) * 5)


class Background:
    def __init__(self):
        self.after_mid = None    # 언덕 층 바로 앞에 덧그리는 함수 (판이 정한다)
        self.mid_k = 1.0         # 언덕 층을 얼마나 보일지 (결말: 벽 너머로는 언덕이 없다)
        self.sky = [px(f"sky_px_{z['bg']}.png") for z in ZONES]
        self.far = [px(f"far_px_{z['bg']}.png") for z in ZONES]
        self.far_frames = []                     # 구간마다 일렁이는 장들 (없으면 빈 목록)
        for z in ZONES:
            frames = []
            while os.path.exists(f"resource/far_px_{z['bg']}_{len(frames)}.png"):
                frames.append(px(f"far_px_{z['bg']}_{len(frames)}.png"))
            self.far_frames.append(frames)
        self.t = 0.0
        self.town_transition = None
        self.town_mix = 0.0
        self.town_left = None        # 시가지 배경이 시작되는 x. 이보다 왼쪽(숲·들판)으로 가면 시가지 배경이 걷힌다
        self.flares = []
        self.ending = False
        self.fire_origin = None
        self.fire_time = 0.0
        self.fire_front = None       # 이 x 보다 왼쪽은 아직 불타지 않는다 (초대형 거인이 지나간 곳만 탄다)
        self.fire_lit = {}           # 불붙는 자리 → 불붙은 때 (자리마다 붙은 뒤 서서히 커진다)
        self.fire_sites = None       # 시가지 배경의 불 자리 (그림 폭, [x, 바닥에서 높이, 불 키])
        self.mid = [px(f"mid_px_{z['bg']}.png") for z in ZONES]
        self.streets = {}
        for i, zone in enumerate(ZONES):
            bg = zone['bg']
            if zone.get('street') and bg not in self.streets:
                self.streets[bg] = (px(f'street_px_{bg}.png'), i)
        # 와이어 지점 나무: 종류별 그림이 있으면(prop_px_이름_0.png …) 나무마다 섞어 쓴다
        self.prop_img = []
        for z in ZONES:
            name = z['prop']
            imgs = []
            while os.path.exists(f'resource/prop_px_{name}_{len(imgs)}.png'):
                imgs.append(px(f'prop_px_{name}_{len(imgs)}.png'))
            self.prop_img.append(imgs or [px(f'prop_px_{name}.png')])
        # 땅·발판: 모든 구간이 같은 그림을 구간 색으로 물들여 쓴다
        self.lane_mid = px('lane_px_mid.png')
        self.lane_left = px('lane_px_left.png')
        self.lane_right = px('lane_px_right.png')
        self.ground = px('ground_px.png')
        self.sand = px('ground_sand_px.png')     # 모래밭 구간(ground='sand')의 바닥
        self.moon = render.image('moon.png')
        self.fog = render.image('fog.png')
        self.shafts = render.image('shafts.png')
        self.vignette = render.image('vignette.png')
        self.dot = render.image('dot.png')
        self.time = 0.0
        self.particles = [self.new_particle(True) for _ in range(70)]

    # ------------------------------------------------ 입자
    def new_particle(self, anywhere=False):
        return [random.uniform(0, SCREEN_W), random.uniform(0, SCREEN_H) if anywhere else random.uniform(-20, SCREEN_H + 20),
                random.uniform(0, 6.28), random.uniform(0.6, 1.4), random.uniform(0.3, 1.0)]

    def update(self, dt):
        self.t += dt
        self.time += dt
        self.flares = [(x, age + dt, color) for x, age, color in self.flares
                       if age + dt < FLARE_RISE + FLARE_HOLD + FLARE_FADE]
        if self.town_transition:
            self.town_mix = min(1.0, self.town_mix + dt / ARMOR_ENTRY_BLEND)
        if self.fire_origin is not None:
            self.fire_time += dt
        cx = camera.center_x()
        fx = ZONES[max(zone_weights(cx), key=lambda p: p[1])[0]]['fx']
        for p in self.particles:
            p[2] += dt
            if fx == 'dust':      # 흰 먼지: 천천히 떨어짐
                p[0] += (8 + 6 * math.sin(p[2])) * dt
                p[1] -= 12 * p[3] * dt
            elif fx == 'firefly':  # 반딧불: 이리저리 떠다님
                p[0] += 14 * math.sin(p[2] * 0.7 + p[3] * 5) * dt
                p[1] += 10 * math.cos(p[2] * 0.9 + p[3] * 3) * dt
            elif fx == 'cold':     # 차가운 먼지
                p[0] -= 6 * dt
                p[1] -= 6 * p[3] * dt
            elif fx == 'sand':     # 바닷바람에 날리는 모래
                p[0] -= (40 + 20 * p[3]) * dt
                p[1] += 4 * math.sin(p[2] * 2 + p[3] * 4) * dt
            elif fx == 'ember':    # 불씨: 위로 솟음
                p[0] += 18 * math.sin(p[2] * 1.3) * dt
                p[1] += 40 * p[3] * dt
            else:           # 재
                p[0] -= 10 * dt
                p[1] -= 18 * p[3] * dt
            if p[1] < -20:
                p[1] = SCREEN_H + 10
            elif p[1] > SCREEN_H + 20:
                p[1] = -10
            if p[0] < -20:
                p[0] = SCREEN_W + 10
            elif p[0] > SCREEN_W + 20:
                p[0] = -10

    # ------------------------------------------------ 그리기
    def launch_flare(self, color):
        """먼 배경 좌표에 신호탄을 고정한다. 남아 있는 연기 오른쪽만 고른다."""
        scale = camera.layer_zoom(FAR_DEPTH)
        left = camera.x * FAR_P
        step = SCREEN_W / (scale * FLARE_ZONES)
        rightmost = max((x for x, _, _ in self.flares), default=left - step)
        wall_screen, _ = camera.to_window(WALL_X, 0)
        visible_from = left + max(0, wall_screen + 62) / scale
        choices = []
        for i in range(FLARE_ZONES):
            lo = max(left + (i + 0.16) * step, rightmost + step * 0.3, visible_from)
            hi = left + (i + 0.84) * step
            if lo < hi:
                choices.append((lo, hi))
        if not choices:
            return False
        self.flares.append((random.uniform(*random.choice(choices)), 0.0, color))
        return True

    def draw_flares(self):
        if not self.flares:
            return
        scale = camera.layer_zoom(FAR_DEPTH)
        camera.world_scale(scale)
        img = render.image('flare_column.png')
        base = 185 + SCREEN_H * (1 - 1 / scale) - camera.y * FAR_DEPTH
        for x, age, color in self.flares:
            height = int(img.h * min(1.0, age / FLARE_RISE) ** 0.65)
            if height == 0:
                continue
            opacity = 0.83 * min(1.0, (FLARE_RISE + FLARE_HOLD + FLARE_FADE - age) / FLARE_FADE)
            render.tint(img, FLARE_COLORS[color], opacity)
            img.clip_draw_to_origin(0, 0, img.w, height, x - camera.x * FAR_P - 36,
                                    base, 72, 420 * height / img.h)
        render.untint(img)
        camera.screen_scale()

    def ignite_town(self, x):
        self.fire_origin, self.fire_time = x, 0.0

    def burn_behind(self, x):
        """초대형 거인이 지나간 자리(x 오른쪽)까지 불길을 넓힌다."""
        if self.fire_origin is None:
            self.ignite_town(x)
        self.fire_front = x if self.fire_front is None else min(self.fire_front, x)

    def fire_heat(self):
        """화면 x(창 픽셀) → 그 자리가 타는 정도 0~1. 변신한 곳에서 번지고, 초대형이 지나간 곳만 탄다."""
        origin, _ = camera.to_window(self.fire_origin, 0)
        spread = (230 + self.fire_time * 1180) * camera.zoom
        softness = max(88, 580 * camera.zoom)
        strength = min(1.0, self.fire_time / 0.65)
        # 왼쪽 끝: 변신 때 붙은 불은 변신한 자리 둘레(FIRE_START_RADIUS)까지만 번지고 남는다.
        # 그보다 왼쪽은 초대형이 걸어 지나간 곳(fire_front)만 탄다. 한 번 탄 곳은 꺼지지 않는다
        left = self.fire_origin - FIRE_START_RADIUS
        if self.fire_front is not None:
            left = min(left, self.fire_front)
        front = camera.to_window(left, 0)[0]

        def heat(x):
            k = strength * camera.smooth((spread - abs(x - origin)) / softness)
            return k * camera.smooth((x - front) / softness + 0.5)
        return heat

    def draw_town_fire(self):
        """불탄 자리 하늘까지 붉게: 땅 쪽은 진한 불빛, 위로 갈수록 연기 낀 검붉은 색 (불길과 연기는 가까운 배경 뒤에서 그린다)."""
        camera.screen_scale()
        heat_at = self.fire_heat()
        bands = 8
        for x in range(0, SCREEN_W, 20):
            heat = heat_at(x + 10)
            if heat <= 0:
                continue
            for k in range(bands):
                t = k / bands                  # 0 = 땅, 1 = 하늘 꼭대기
                a = heat * (FIRE_SKY_TINT + 70 * (1 - t) ** 2)
                color = tuple(round(lo + (hi - lo) * t) for lo, hi in zip((128, 40, 16), (92, 40, 34)))
                render.rect(x, SCREEN_H * k / bands, x + 20, SCREEN_H * (k + 1) / bands, color, a)

    def draw_town_fire_behind(self, alpha, y, depth):
        """시가지 가까운 배경 바로 뒤: 집 지붕 뒤와 골목에서 불길이 솟고 검은 연기가 오른다.
        자리마다 초대형이 지나간 때 작게 붙어 서서히 커진다. 아랫부분은 앞의 지붕에 가린다."""
        if self.fire_origin is None or self.fire_sites is None or alpha <= 0.01:
            return
        heat_at = self.fire_heat()
        s = camera.layer_zoom(depth)
        camera.world_scale(s)
        b = SCREEN_H * (1 - 1 / s) - camera.y * depth
        img = render.image('town_fire_haze_px.png', pixel=True)
        smoke = render.image('town_smoke_px.png', pixel=True)
        scw = smoke.w // FIRE_SMOKE_FRAMES
        fog = render.image('puff.png')
        width, sites = self.fire_sites
        cw, chh = img.w // FIRE_HAZE_FRAMES, img.h
        first = int((camera.x * MID_P) // width) - 1
        for rep in range(first, first + int(SCREEN_W / s / width) + 3):
            base_x = rep * width - camera.x * MID_P
            for i, (sx, sy, size) in enumerate(sites):
                x = base_x + sx
                if not -200 < x < SCREEN_W / s + 200:
                    continue
                heat = heat_at(x * s)
                key = (rep, i)
                lit = self.fire_lit.get(key)
                if lit is None:
                    if heat <= 0.05:
                        continue
                    # 처음 보는 자리: 불길 앞머리 근처면 지금 막 붙고, 한참 뒤쪽이면 이미 다 번진 불
                    lit = self.fire_lit[key] = self.time - (FIRE_GROW if heat > 0.95 else 0.0)
                h = (i * 7919 + rep * 104729) % 1000 / 1000
                grow = camera.smooth((self.time - lit) / (FIRE_GROW * (0.7 + 0.6 * h))) * max(heat, 0.35)
                if grow <= 0.01:
                    continue
                base = y + b + sy
                # 뒤에서 비치는 불빛
                render.tint(fog, (214, 110, 58), 0.30 * grow * alpha)
                fog.draw(x, base + size * 0.3, size * 2.2, size * 1.4)
                # 연기 기둥: 무늬가 위로 흘러가며 피어오르고, 위로 갈수록 넓게 퍼져 바람에 눕는다 (자리 셋 중 둘만)
                if h > 0.3:
                    sframe = int(self.time * FIRE_SMOKE_FPS + i * 5) % FIRE_SMOKE_FRAMES
                    sw = size * (1.6 + 0.8 * h) * (0.6 + 0.4 * grow)
                    sh = sw * smoke.h / scw
                    smoke.opacify(min(1.0, 0.9 * grow * alpha))
                    smoke.clip_draw(sframe * scw, 0, scw, smoke.h, x + sw * 0.12, base + sh / 2 - sw * 0.2, sw, sh)
                # 불길: 배경과 같은 크기의 픽셀, 자리마다 깜빡이는 빠르기가 다르다
                frame = int(self.time * (6 + 4 * h) + i * 2) % FIRE_HAZE_FRAMES
                w = size * grow * (0.9 + 0.1 * math.sin(self.time * 3 + i))   # 불 너비 = 자리 크기, 조금씩 숨 쉰다
                ht = w * chh / cw
                img.opacify(alpha)
                img.clip_draw(frame * cw, 0, cw, chh, x, base + ht / 2 - ht * 0.12, w, ht)   # 밑동은 앞 지붕 뒤에 묻는다
        render.untint(fog)
        img.opacify(1.0)
        smoke.opacify(1.0)

    def enter_armor_town(self, left=None, now=False):
        """시간시나 안쪽 시가지 배경을 덮는다. left 보다 왼쪽에서는 원래 구간 배경(숲·들판)이 보인다."""
        bg = ARMOR_TOWN['bg']
        self.town_transition = tuple(px(f'{layer}_px_{bg}.png') for layer in ('sky', 'far', 'mid'))
        self.town_mix = 1.0 if now else 0.0
        self.town_left = left
        with open(f'resource/fire_sites_{bg}.json') as f:     # tools/make_bg_px.py 가 집 자리에서 뽑았다
            data = json.load(f)
        self.fire_sites = (data['width'], data['sites'])

    def tile(self, img, parallax, y, alpha, depth, *, street_start=None, bottom_crop=0, weight=None):
        """img 를 가로로 이어 깐다. depth 만큼 카메라 배율을 따라 줄어든다 (화면 바닥에 붙인 채)"""
        if alpha <= 0.01:
            return
        s = camera.layer_zoom(depth)
        camera.world_scale(s)
        img.opacify(alpha)
        b = SCREEN_H * (1 - 1 / s) - camera.y * depth   # 위로 올라가면 가까운 층일수록 많이 내려간다
        if street_start is not None:
            sx = -(camera.x - street_start) * parallax - STREET_LEAD
            if -img.w < sx < SCREEN_W / s:
                img.draw_to_origin(sx, y + b)
            return
        off = -(camera.x * parallax) % img.w
        sx = off - img.w
        while sx < SCREEN_W / s:
            if weight:
                start = max(0, int(-sx) // 24 * 24)
                end = min(img.w, int(SCREEN_W / s - sx) + 24)
                for col in range(start, end, 24):
                    width = min(24, img.w - col)
                    opacity = alpha * weight((sx + col + width / 2) * s)
                    if opacity > 0.01:
                        img.opacify(opacity)
                        img.clip_draw_to_origin(col, 0, width, img.h, sx + col, y + b)
            elif bottom_crop:
                img.clip_draw_to_origin(0, bottom_crop, img.w, img.h - bottom_crop, sx, y + b + bottom_crop)
            else:
                img.draw_to_origin(sx, y + b)
            sx += img.w

    def draw_back(self):
        cx = camera.center_x()
        weights = zone_weights(cx, 2000 if self.ending else 600)
        camera.screen_scale()                   # 하늘과 달은 줄이지 않는다
        # 하늘: 첫 구간을 깔고 다음 구간을 겹친다
        for i, (z, w) in enumerate(weights):
            self.sky[z].opacify(1.0 if i == 0 else w)
            self.sky[z].draw_to_origin(0, 0, SCREEN_W, SCREEN_H)
        self.draw_flares()
        for z, w in weights:
            if ZONES[z].get('moon'):
                self.moon.opacify(w)
                self.moon.draw(1010 - camera.x * 0.02 % 200, 560)
            frames = self.far_frames[z]
            img = frames[int(self.t * SEA_FPS) % len(frames)] if frames else self.far[z]
            sea_mix = 1.0 - self.mid_k if self.ending and ZONES[z].get('ground') == 'sand' else 1.0
            if self.ending and ZONES[z].get('ground') == 'sand':
                self.tile(img, FAR_P, 0, w * self.mid_k, FAR_DEPTH, bottom_crop=img.h - SEA_HORIZON_Y)
            self.tile(img, FAR_P, 0, 0.0 if ZONES[z].get('hide_far') else w * sea_mix, FAR_DEPTH)
        for z, w in weights:
            if self.ending and ZONES[z].get('ground') == 'sand':
                self.tile(self.mid[z], MID_P, -40, self.mid_k, MID_DEPTH,
                          weight=lambda sx: sand_weight(camera.x + sx / camera.zoom))
            else:
                self.tile(self.mid[z], MID_P, -40, 0.0 if ZONES[z].get('hide_mid') else w * self.mid_k, MID_DEPTH)
        for bg, (img, zone) in self.streets.items():
            alpha = sum(w for z, w in weights if ZONES[z]['bg'] == bg)
            self.tile(img, MID_P, -40, alpha * self.mid_k, MID_DEPTH, street_start=ZONE_STARTS[zone])
        town = self.town_mix
        if self.town_left is not None:      # 시가지에서 멀어질수록 걷힌다
            town *= camera.smooth((cx - self.town_left) / TOWN_FADE + 1)
        if self.town_transition and town > 0.01:
            sky, far, mid = self.town_transition
            camera.screen_scale()
            sky.opacify(town)
            sky.draw_to_origin(0, 0, SCREEN_W, SCREEN_H)
            self.tile(far, FAR_P, 0, town, FAR_DEPTH)
            self.draw_town_fire_behind(town, -40, MID_DEPTH)
            self.tile(mid, MID_P, -40, town, MID_DEPTH)
        if self.after_mid:
            self.after_mid()                    # 판마다 언덕 앞에 그리는 것 (결말의 벽)
        # 안개 띠
        s = camera.layer_zoom(FOG_DEPTH)
        camera.world_scale(s)
        b, right = SCREEN_H * (1 - 1 / s), SCREEN_W / s
        fog_col = zone_color(cx, 'fog')
        render.tint(self.fog, fog_col, 0.75)
        off = -(camera.x * FOG_P) % 512
        sx = off - 512
        while sx < right:
            self.fog.draw_to_origin(sx, -20 + b, 512, 230)
            sx += 512
        render.tint(self.fog, fog_col, 0.3)
        sx = (-(camera.x * 0.8) % 512) - 512
        while sx < right:
            self.fog.draw_to_origin(sx, 250 + b, 512, 160)
            sx += 512
        render.untint(self.fog)
        if self.fire_origin is not None:
            self.draw_town_fire()
        camera.world_scale()                    # 이 뒤로는 세상 배율 (거인, 땅, 주인공)

    def draw_lane(self, x1, x2, ly):
        """위층 발판 하나"""
        self.draw_strip(self.lane_mid, x1, x2, ly - LANE_DROP, 128)
        sx, sy = camera.to_screen(x1, ly - LANE_DROP)
        img = self.lane_left
        render.tint(img, zone_color(x1, 'rim'))
        img.draw_to_origin(sx - 18, sy)
        sx, sy = camera.to_screen(x2, ly - LANE_DROP)
        img = self.lane_right
        render.tint(img, zone_color(x2, 'rim'))
        img.draw_to_origin(sx - 6, sy)

    def draw_terrain(self):
        for i in range(map_data.top_floor() + 1):
            ly = LANE_Y[i]
            for x1, x2 in map_data.lanes[i]:
                if not camera.visible(x1, x2):
                    continue
                if i == 0:
                    _, bottom = camera.to_screen(0, ly - 78)
                    render.rect(0, camera.bottom(), camera.view_w(), bottom + 2, GROUND_FILL)   # 땅 그림 아래 빈칸
                    self.draw_strip(self.ground, x1, x2, ly - 78, self.ground.w,
                                    grass_weight if self.ending else None)
                    self.draw_strip(self.sand, x1, x2, ly - 78, self.sand.w, sand_weight)   # 모래밭: 풀밭 위에 섞어 덮는다
                else:
                    self.draw_lane(x1, x2, ly)
            for ax, _, z in map_data.anchors[i]:
                if not camera.visible(ax - 70, ax + 70):
                    continue
                imgs = self.prop_img[z]
                img = imgs[int(ax * 7.3) % len(imgs)]          # 자리마다 정해진 종류 (매 프레임 같은 나무)
                render.tint(img, zone_color(ax, 'rim'))
                sx, sy = camera.to_screen(ax, ly)
                img.draw(sx, sy + img.h / 2 - 1)

    def draw_strip(self, img, x1, x2, y, tw, weight=None):
        """img 를 tw 폭 타일로 x1~x2 에 깐다. 타일마다 그 자리 구간 색으로 물들인다.
        weight(x) 를 주면 그 자리에서 그만큼만 보이게 (0 이면 건너뛴다)"""
        step = 64 if weight else tw
        x = x1 + max(0, int((camera.x - step - x1) // step)) * step
        end = min(x2, camera.x + camera.view_w() + tw)
        while x < end:
            source_x = int((x - x1) % tw) if weight else 0
            w = min(step, tw - source_x, x2 - x)
            a = 1.0 if weight is None else weight(x + w / 2)
            if a <= 0.01:
                x += w
                continue
            render.tint(img, zone_color(x + w / 2, 'rim'), a)
            sx, sy = camera.to_screen(x, y)
            if w >= tw:
                img.draw_to_origin(sx, sy)
            else:
                img.clip_draw_to_origin(source_x, 0, int(w), img.h, sx, sy)
            x += w

    def draw_front(self):
        camera.screen_scale()                   # 빛줄기·입자·비네트는 화면에 붙은 효과: 줄이지 않는다
        cx = camera.center_x()
        weights = zone_weights(cx)
        for z, w in weights:
            if ZONES[z].get('shafts'):
                self.shafts.opacify(w * (0.55 + 0.15 * math.sin(self.time * 0.5)))
                self.shafts.draw_to_origin(0, 0)
        col = zone_color(cx, 'particle')
        fx = ZONES[max(weights, key=lambda p: p[1])[0]]['fx']
        for x, y, ph, size, a in self.particles:
            alpha = a
            if fx == 'firefly':
                alpha = a * (0.5 + 0.5 * math.sin(ph * 2.5))
            render.tint(self.dot, col, alpha * 0.8)
            s = 6 * size if fx in ('firefly', 'ember') else 4 * size
            self.dot.draw(x, y, s, s)
        render.untint(self.dot)
        if self.ending and self.mid_k > 0:
            self.draw_sand_dust()
        self.vignette.opacify(1.0)
        self.vignette.draw_to_origin(0, 0, SCREEN_W, SCREEN_H)

    def draw_sand_dust(self):
        strength = sand_weight(camera.center_x()) * self.mid_k
        if strength <= 0.01:
            return
        haze = render.image('puff.png')
        _, ground_y = camera.to_window(0, LANE_Y[0])
        for i in range(14):
            phase = i * 3.73
            x = (i * 103 - self.t * (90 + 23 * (i % 4))) % (SCREEN_W + 320) - 160
            y = ground_y + 7 + (i % 5) * 8 + 8 * math.sin(self.t + phase)
            gust = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(1.3 * self.t + phase)) ** 2
            render.tint(haze, (230, 207, 160), 0.39 * strength * gust)
            haze.draw(x, y, 155 + (i % 3) * 46, 20 + (i % 4) * 6)
        render.untint(haze)
