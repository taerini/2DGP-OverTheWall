"""길 구간과 와이어 지점. 매 판 같은 맵이 나오도록 시드를 고정한다."""
import math
import random

from config import *

# 위쪽 길이 시작되는 x (오른쪽으로 갈수록 위로 갈라진다)
LANE_START = [WALL_X, 700, 1500, 2500, 3500, 4500]

lanes = []      # lanes[i] = [(x1, x2), ...]
anchors = []    # anchors[i] = [(x, 길 y, 구간), ...]


def build():
    rnd = random.Random(2026)
    lanes.clear()
    anchors.clear()
    lanes.append([(0, MAP_W)])
    for i in range(1, FLOORS):
        segs = []
        x = LANE_START[i] + rnd.uniform(0, 200)
        end = FORTRESS_X - 120
        while x < end - 300:
            length = rnd.uniform(520, 1250)
            x2 = min(end, x + length)
            segs.append((x, x2))
            x = x2 + rnd.uniform(150, 300)
        lanes.append(segs)

    for i, segs in enumerate(lanes):
        row = []
        for x1, x2 in segs:
            x = max(x1, WALL_X + 260) + rnd.uniform(40, 120)
            while x < x2 - 40:
                z = zone_of(x)
                if not (i == 0 and x > FORTRESS_X - 150):
                    row.append((x, LANE_Y[i], z))
                x += rnd.uniform(*ZONES[z]['gap'])   # 들판은 드물고 숲은 빽빽하다
        anchors.append(row)
    town = next((i for i, zone in enumerate(ZONES) if zone['bg'] == BEAST_TOWN['bg']), None)
    if town is not None:
        start = ZONE_STARTS[town]
        if math.isfinite(start):
            space_beast_anchors(start, start + BEAST_SHOW_X + BEAST_AFTER_SHOW - BEAST_CLEAR)
    for i in range(FLOORS, FLOORS_MAX):      # 높은 층: 평소에는 길이 없다 (초대형 구간에서 계단을 깐다)
        lanes.append([])
        anchors.append([])


def segment_at(lane, x):
    for x1, x2 in lanes[lane]:
        if x1 <= x <= x2:
            return x1, x2
    return None


def approach_spawn(x, preferred_lane, *, other_lanes=(), skip=(), limit=None):
    """화면 밖 x 부터 선호하는 층에서 거인이 출발할 발판을 찾는다."""
    if limit is None:
        limit = world_right()
    for lane in (*range(preferred_lane, -1, -1), *other_lanes):
        if lane in skip:
            continue
        if lane == 0:
            return x, 0
        for left, right in lanes[lane]:
            start = max(x, left + GIANT_SPAWN_LANE_PAD)
            if start > min(limit, x + GIANT_LEAP_GAP + GIANT_SPAWN_LANE_PAD):
                break
            if start <= right - GIANT_SPAWN_LANE_PAD:
                return start, lane
    return x, 0


def landing_lane(x, y_prev, y_now):
    """y_prev → y_now 로 내려오면서 지나친 길 중 가장 높은 것"""
    for i in range(len(lanes) - 1, -1, -1):
        ly = LANE_Y[i]
        if y_prev >= ly - 0.01 and y_now <= ly and segment_at(i, x):
            return i
    return None


def floor_at(y):
    """높이 y 가 몇 층인가 (0~TOP_FLOOR). 길 윗면 사이를 한 층으로 친다 (맨 아래 길 아래는 0층, 맨 위 길 위는 4층)"""
    f = 0
    for i in range(top_floor() + 1):
        if y >= LANE_Y[i]:
            f = i
    return f


def find_anchor(px, py, cx, cy, skip=None, near=None):
    """클릭한 곳 근처의 나무나 살아 있는 거인에게 와이어를 건다.
    거는 높이는 클릭한 높이를 그 나무의 걸 수 있는 범위(길 위 ANCHOR_LOW ~ ANCHOR_H) 안으로 맞춘 곳.
    주인공 바로 곁(30px 안)의 나무와, skip 으로 받은 나무 (나무 x, 길 y) 는 건너뛴다.
    near 를 주면 클릭한 곳에서 가로로 그만큼 안에 있는 나무·거인에만 건다 (아무 데나 눌러 먼 곳으로 날아가지 않게)"""
    best = None
    for ax, ly, z in anchors[floor_at(cy)]:
        ay = max(ly + ANCHOR_LOW, min(ly + ANCHOR_H, cy))
        if math.hypot(ax - px, ay - py) < 30:
            continue
        if skip is not None and abs(ax - skip[0]) < 1 and ly == skip[1]:
            continue
        gap = abs(ax - cx)
        if near is not None and gap > near:
            continue
        if best is None or gap < best[0]:
            best = (gap, (ax, ay), (ax, ly))
    global hooked_giant
    hooked_giant = None
    g = giant_anchor(px, py, cx, cy, near)
    if g is not None and (best is None or g[0] < best[0] or g[0] <= g[2].size * 0.15):
        hooked_giant = g[2]
        return g[1]
    return best[1] if best else None


def anchor_tree(cx, cy, px, py, skip=None):
    """find_anchor 가 고르는 나무 자체 (나무 x, 길 y)"""
    best = None
    for ax, ly, z in anchors[floor_at(cy)]:
        ay = max(ly + ANCHOR_LOW, min(ly + ANCHOR_H, cy))
        if math.hypot(ax - px, ay - py) < 30 or (skip is not None and abs(ax - skip[0]) < 1 and ly == skip[1]):
            continue
        if best is None or abs(ax - cx) < best[0]:
            best = (abs(ax - cx), (ax, ly))
    return best[1] if best else None


def top_floor():
    """지금 길이 있는 가장 높은 층"""
    return max(i for i in range(len(lanes)) if lanes[i] or i < FLOORS)


def tall():
    return top_floor() >= FLOORS


def world_right():
    return lanes[0][0][1]


def extend_forest(right):
    """기존 숲을 건드리지 않고 오른쪽에 같은 간격의 발판과 나무를 잇는다."""
    old_right = world_right()
    rnd = random.Random(round(old_right))
    lanes[0][0] = (lanes[0][0][0], right)
    for floor in range(FLOORS):
        if floor == 0:
            new_spans = [(old_right, right)]
        else:
            new_spans = []
            x = lanes[floor][-1][1] + rnd.uniform(150, 300)
            end = right - (MAP_W - FORTRESS_X) - 120
            while x < end - 300:
                stop = min(end, x + rnd.uniform(520, 1250))
                new_spans.append((x, stop))
                x = stop + rnd.uniform(150, 300)
            lanes[floor].extend(new_spans)
        for left, stop in new_spans:
            x = left + rnd.uniform(60, 150)
            while x < stop - 40:
                zone = zone_of(x)
                anchors[floor].append((x, LANE_Y[floor], zone))
                x += rnd.uniform(*ZONES[zone]['gap'])


def extend_city(left, right):
    """기존 도시 발판 사이의 간격은 두고, 양 끝에 부족한 발판을 이어 깐다."""
    ground_left, ground_right = lanes[0][0]
    lanes[0][0] = (ground_left, max(ground_right, right))
    anchors[0].extend((x, LANE_Y[0], zone_of(x))
                      for x in range(round(max(left, ground_right)) + 150, round(right) - 60, 680))
    for floor in range(1, FLOORS):
        row = lanes[floor]
        city = [(a, b) for a, b in row if a < right and b > left]
        missing = [(left, right)]
        if city:
            missing = [(left, city[0][0] - 120), (city[-1][1] + 120, right)]
        for start, end in missing:
            x = start
            while x < end:
                stop = min(end, x + 790 + (floor * 79) % 180)
                row.append((x, stop))
                if end - stop <= 170:
                    row[-1] = (x, end)
                    break
                x = stop + 120
        row.sort()
    for floor in range(FLOORS):
        for a, b in lanes[floor]:
            start, end = max(left, a), min(right, b)
            if end - start < 95:
                continue
            if not any(start <= x <= end for x, _, _ in anchors[floor]):
                if floor == 0:
                    sites = range(round(start) + 150, round(end) - 60, 680)
                else:
                    sites = (start + min(100, (end - start) / 2), end - min(75, (end - start) / 2))
                anchors[floor].extend((x, LANE_Y[floor], zone_of(x)) for x in set(sites))
        anchors[floor].sort()


_high = None      # 위층(초대형 구간)을 깔 수 있는 x 범위 (왼쪽, 오른쪽)


def raise_city(left, right):
    """도시 입구부터 끝까지 아랫길을 이어 두고, 위층을 12층(FLOORS_MAX)까지 연다.
    위층은 화면 둘레에만 깔고(raise_near), 같은 자리에는 늘 같은 발판이 나온다."""
    global _high
    clear_stairs()
    extend_city(left, right)
    _high = (left, right)


def high_segments(floor, a, b):
    """floor 층의 a~b 사이 발판. 층마다 주기와 시작점이 달라 구멍이 엇갈린다 (구멍으로 떨어져 내려간다)."""
    lo, hi = _high
    period = HIGH_LANE_PERIOD + (floor * 53) % 240
    off = lo + (floor * 397) % period
    k = math.floor((max(a, lo) - off) / period)
    while True:
        s = off + k * period
        e = s + period - HIGH_LANE_GAP
        if s > min(b, hi):
            return
        s, e = max(s, lo), min(e, hi)
        if e - s >= 160:
            yield s, e
        k += 1


def raise_near(a, b):
    """a~b 에만 위층 발판과 와이어 거는 곳을 깐다. 그 밖은 화면에 안 보이니 비워 둔다."""
    if _high is None:
        return
    for floor in range(FLOORS, FLOORS_MAX):
        segs = list(high_segments(floor, a, b))
        lanes[floor][:] = segs
        row = []
        for s, e in segs:
            first = math.ceil((s + 70 - 58 * (floor % 4)) / 345)
            for n in range(first, math.floor((e - 35 - 58 * (floor % 4)) / 345) + 1):
                x = n * 345 + 58 * (floor % 4)
                row.append((x, LANE_Y[floor], zone_of(x)))
        anchors[floor][:] = row


def clear_stairs():
    global _high
    _high = None
    for i in range(FLOORS, FLOORS_MAX):
        lanes[i].clear()
        anchors[i].clear()

_hidden = None    # 치워 둔 위층 (lanes, anchors)


def hide_upper(from_x=None):
    """땅만 남기고 위층 발판과 와이어 거는 곳(나무·말뚝)을 치운다 (결말).
    from_x 를 주면 그 자리부터 나무·말뚝만 치운다 (짐승 거인 판: 발판은 남고, 와이어는 거인에게 건다)"""
    global _hidden
    if _hidden is None:
        _hidden = ([list(l) for l in lanes[1:]], [list(a) for a in anchors])
    if from_x is None:
        for i in range(1, len(lanes)):
            lanes[i].clear()
        for a in anchors:                     # 땅의 나무·말뚝도 치운다
            a.clear()
        return
    for a in anchors:
        a[:] = [t for t in a if t[0] < from_x]


# ------------------------------------------------ 거인에게 와이어 걸기
hooked_giant = None  # find_anchor 가 마지막으로 고른 거인 (나무를 골랐으면 None). 와이어가 거인을 따라간다


def giant_anchor(px, py, cx, cy, near=None):
    """클릭한 곳(cx)에서 가장 가까운 살아 있는 거인 몸에 거는 자리. (거리, (x, y), 거인) 또는 None.
    거는 높이는 클릭한 높이를 허리 ~ 목덜미 사이로 맞춘 곳"""
    import play_mode
    best, best_key = None, None
    for g in play_mode.giants():
        if not g.alive():
            continue
        gap = abs(g.x - cx)
        if near is not None and gap > near + g.size * 0.3:
            continue
        _, low, _, high = g.get_bb()
        _, ny = g.nape()
        if not low - GIANT_HOOK_AIM_V <= cy <= max(high, ny) + GIANT_HOOK_AIM_V:
            continue
        hy = min(ny, max(low + g.size * GIANT_HOOK_LOW, cy))
        d = math.hypot(g.x - px, hy - py)
        if d < 60 or d > GIANT_HOOK_RANGE:     # 바로 곁이나 너무 먼 거인에는 걸지 않는다
            continue
        key = (gap, abs(cy - hy))
        if best_key is None or key < best_key:
            best = (gap, (g.x, hy), g)
            best_key = key
    return best


def add_sparse_anchors(from_x, keep_out=None):
    """from_x 뒤의 위층 발판마다 와이어 거는 곳(나무·말뚝)을 하나씩, 발판 안 아무 자리에 둔다 (짐승 거인 판).
    keep_out=(x1, x2) 사이에는 두지 않는다 (짐승 거인 둘레). restore_upper 로 함께 치워진다"""
    rnd = random.Random(int(from_x) + 7)
    for i in range(1, len(lanes)):
        for x1, x2 in lanes[i]:
            if x2 - x1 < 160 or x1 < from_x:
                continue
            x = rnd.uniform(x1 + 60, x2 - 60)
            if keep_out and keep_out[0] <= x <= keep_out[1]:
                continue
            anchors[i].append((x, LANE_Y[i], zone_of(x)))


def space_beast_anchors(start, end, *, rebuild_ground=False):
    """시간시나의 공중 발판에 기둥을 최대 두 개씩, 같은 층에서 간격을 두고 놓는다."""
    # 숲의 나무와 마을의 기둥 사이, 그리고 보스 근처는 미리 비워 둔다.
    anchors[0][:] = [point for point in anchors[0] if point[0] < end
                     and (start == 0 or abs(point[0] - start) >= BEAST_GROUND_ENTRY_GAP)]
    if rebuild_ground:
        anchors[0][:] = [point for point in anchors[0] if point[0] < start]
        first = math.ceil(start + BEAST_GROUND_ENTRY_GAP)
        anchors[0].extend((x, LANE_Y[0], zone_of(x)) for x in range(first, int(end), 680))
    for i in range(1, FLOORS):
        row = [point for point in anchors[i] if point[0] < start]
        last = start - BEAST_ANCHOR_SPACE
        for x1, x2 in lanes[i]:
            left, right = max(x1, start), min(x2, end)
            span = right - left
            if span <= 0:
                continue
            count = min(BEAST_PLATFORM_ANCHORS, max(1, int(span / BEAST_ANCHOR_SPACE)))
            for n in range(count):
                x = left + span * (n + 0.5) / count
                if x - last >= BEAST_ANCHOR_SPACE:
                    row.append((x, LANE_Y[i], zone_of(x)))
                    last = x
        anchors[i][:] = sorted(row)


def restore_upper():
    global _hidden
    if _hidden is None:
        return
    for i, l in enumerate(_hidden[0], start=1):
        lanes[i][:] = l
    for i, a in enumerate(_hidden[1]):
        anchors[i][:] = a
    _hidden = None


build()
