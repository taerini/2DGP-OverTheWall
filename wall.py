import random

import camera
import effect
import render
import sound
from config import *

MAX_HP = 100.0
WALL_LEFT = -3000       # 왼쪽으로 이어지는 성벽 끝 (시작 장면에서 화면을 가득 채운다)
# 성문: 벽은 옆에서 본 단면이라, 문은 벽 앞면(오른쪽 면)에 붙은 두꺼운 문짝을 옆에서 본 모습이다.
# 열릴 때 벽 앞면을 따라 위로 올라가고, 뒤에 있던 문간(어둠)으로 주인공이 걸어 나온다
GATE_H = 330            # 문 높이 (약 3층)
GATE_SLOT = 18          # 문짝 뒤 벽 앞면에 파인 문간 폭
GATE_CX = WALL_X - 20.0 # 주인공이 나오기 시작하는 x (문간 안)


class Wall:
    """우리 벽. 내구도가 0 이 되면 패배. 시작할 때 성문이 열리고 주인공이 나온다."""

    def __init__(self):
        self.tile = render.image('wall_px.png', pixel=True)
        self.end = render.image('wall_px_end.png', pixel=True)
        self.gate = render.image('gate_px_side.png', pixel=True)
        self.cracks = render.image('cracks.png')
        self.breaking = render.image('wall_break_px.png', pixel=True)
        self.break_t = None       # 무너지기 시작한 뒤 지난 시간 (None 이면 멀쩡하다)
        self.hp = MAX_HP
        self.hit_t = 9.0          # 마지막으로 맞은 뒤 지난 시간
        self.gate_open = 0.0      # 성문이 열린 정도 0~1
        self.away = False         # 벽을 방어하지 않는 판에서는 피해를 받지 않는다

    def threat_counts(self, giants, player_x):
        """살아 있는 거인 중 벽으로 가거나 이미 벽을 때리는 수."""
        approaching = attacking = 0
        for g in giants:
            if not g.alive() or g.kneel_t > 0:
                continue
            if g.state == 'wall':
                attacking += 1
            elif (g.state == 'walk' and WALL_X < g.x < player_x and g.dir < 0 and not g.chasing
                  and not g.waiting and not g.planted and g.guard is None
                  and g.rally_t <= 0 and g.entrance_x is None):
                approaching += 1
        return approaching, attacking

    def damage(self, amount):
        if self.away:
            return
        self.hp = max(0.0, self.hp - amount)
        self.hit_t = 0.0
        if self.hp <= 0 and self.break_t is None:   # 거인들에게 맞아 버티지 못하면 무너진다
            self.shatter()

    def repair(self, amount):
        self.hp = min(MAX_HP, self.hp + amount)

    def shatter(self):
        """무너지기 시작한다 (거인들에게 맞아 버티지 못했거나 초대형 거인이 밟았을 때)"""
        self.hp = 0.0
        self.hit_t = 0.0
        self.break_t = 0.0
        camera.shake(1.4, 28)
        sound.sfx('colossal_wall_break')
        frame_w = self.breaking.w // WALL_BREAK_FRAMES
        for _ in range(30):                     # 무너지는 자리에서 먼지가 피어오른다
            effect.steam(WALL_X - frame_w + WALL_BREAK_PAD + random.uniform(0, frame_w),
                         random.uniform(0, WALL_HEIGHT * 0.8), 2, 90, (150, 140, 130), 120)

    def update(self, dt):
        self.hit_t += dt
        if self.break_t is not None:
            self.break_t += dt

    def draw(self):
        if not camera.visible(WALL_LEFT, WALL_X):
            return
        frame_w = self.breaking.w // WALL_BREAK_FRAMES
        end_x = WALL_X - (self.end.w if self.break_t is None else frame_w - WALL_BREAK_PAD)
        # 왼쪽으로 이어지는 성벽 (화면에 보이는 칸만)
        tw = self.tile.w
        x = WALL_LEFT + max(0, int((camera.x - WALL_LEFT) // tw) - 1) * tw
        while x < end_x and x < camera.x + camera.view_w():
            sx, sy = camera.to_screen(x, 0)
            w = min(tw, end_x - x)
            self.tile.clip_draw_to_origin(0, 0, int(w), self.tile.h, sx, sy)
            x += tw
        sx, sy = camera.to_screen(end_x, 0)
        if self.break_t is not None:            # 무너지는 장면: 오른쪽 끝을 여러 장 그림으로 바꾼다
            f = min(WALL_BREAK_FRAMES - 1, int(self.break_t * WALL_BREAK_FPS))
            self.breaking.clip_draw_to_origin(f * frame_w, 0, frame_w, self.breaking.h, sx, sy)
            return
        self.end.draw_to_origin(sx, sy)
        self.draw_gate()
        k = 1 - self.hp / MAX_HP
        if k > 0.05:
            sx, sy = camera.to_screen(WALL_X - self.cracks.w, 0)
            self.cracks.opacify(min(1.0, k * 1.3))
            self.cracks.draw_to_origin(sx, sy)
            self.cracks.opacify(1.0)

    def draw_gate(self):
        """벽 앞면의 문간(어둠) 위로, 옆에서 본 문짝이 열린 만큼 올라가 있다"""
        x1, y1 = camera.to_screen(WALL_X - GATE_SLOT, LANE_Y[0])
        render.rect(x1, y1, x1 + GATE_SLOT, y1 + GATE_H, (12, 12, 16))           # 문간: 벽 속으로 난 길
        render.rect(x1, y1 + GATE_H, x1 + GATE_SLOT, y1 + GATE_H + 6, (70, 66, 62))  # 문간 위 돌 턱
        lift = GATE_H * self.gate_open * 1.02
        gx, gy = camera.to_screen(WALL_X - self.gate.w * 0.6, LANE_Y[0] + lift - 12)
        self.gate.draw_to_origin(gx, gy)
