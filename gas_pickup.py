"""층별 발판에서 주인공이 주울 수 있는 와이어 가스 보급통."""
import camera
import effect
import game_world
import map_data
import render
from config import (GAS_CANISTER_CAPACITY, GAS_PICKUP_ARENA_INSET, GAS_PICKUP_FIRST, GAS_PICKUP_REACH,
                    GAS_PICKUP_RESPAWN, GAS_PICKUP_SIZE, GAS_PICKUP_SPACING, GAS_PICKUP_UPPER_EVERY,
                    LANE_Y, LAYER_BUILDING, TOP_FLOOR)


def upper_floor(x, preferred):
    """올라갈 수 있는 발판을 높은 층부터 찾고, 길이 없으면 1층에 둔다."""
    margin = GAS_PICKUP_REACH[0]
    for floor in range(preferred, 0, -1):
        segment = map_data.segment_at(floor, x)
        if segment is None:
            continue
        left, right = segment
        if left + margin <= x <= right - margin and any(left <= ax <= right for ax, _, _ in map_data.anchors[floor]):
            return floor
    return 0


def place_supplies(player, solo_boss, *, bounds=None):
    left, right = bounds if bounds is not None else player.move_bounds
    if solo_boss:
        sites = (left + GAS_PICKUP_ARENA_INSET, right - GAS_PICKUP_ARENA_INSET)
    else:
        sites = range(round(left) + GAS_PICKUP_FIRST, round(right), GAS_PICKUP_SPACING)
    for i, x in enumerate(sites):
        floor = 0
        if not solo_boss and i % GAS_PICKUP_UPPER_EVERY == 1:
            preferred = 1 + (i // GAS_PICKUP_UPPER_EVERY) % TOP_FLOOR
            floor = upper_floor(x, preferred)
        game_world.add_object(GasPickup(x, player, floor), LAYER_BUILDING)


class GasPickup:
    def __init__(self, x, player, floor):
        self.x = x
        self.y = LANE_Y[floor] + GAS_PICKUP_SIZE / 2
        self.player = player
        self.cooldown = 0.0
        self.image = render.image('gas_canister.png', pixel=True)

    def update(self, dt):
        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - dt)
            return
        p = self.player
        if p.dead or p.held or p.titan_phase or p.auto_x is not None or camera.shots:
            return
        px, py = p.center()
        rx, ry = GAS_PICKUP_REACH
        if abs(px - self.x) > rx or abs(py - self.y) > ry:
            return
        p.gas += GAS_CANISTER_CAPACITY
        self.cooldown = GAS_PICKUP_RESPAWN
        effect.add(effect.FloatText(self.x, self.y + 24, f'가스 +{GAS_CANISTER_CAPACITY:g}', (170, 235, 210)))

    def draw(self):
        if self.cooldown > 0 or not camera.visible(self.x, self.x):
            return
        sx, sy = camera.to_screen(self.x, self.y)
        self.image.draw(sx, sy, GAS_PICKUP_SIZE, GAS_PICKUP_SIZE)
