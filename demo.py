"""자동 시연: python main.py demo

지난 이야기부터 바다 엔딩까지 컴퓨터가 대신 플레이한다.
- 이야기 장면: 대사를 읽을 시간만큼 기다렸다 넘긴다.
- 1판: 숲 입구부터 달려 여성형과 싸운다. 강화 카드는 건너뛴다.
- 2판: 투석을 지나 짐승에게 접근하고, 갑옷과 싸운 뒤 초대형까지 쓰러뜨린다.
- 3판(결말): 모래밭을 지나며 자막을 보고 바닷가까지 간다.
각 모드는 ON 일 때만 아래 함수를 부른다.
"""
import random

import camera
from config import *

ON = False
READ_TIME = 1.8          # 대사가 다 나온 뒤 넘기기까지
SPEED = 3                # 빨리 감기: 한 번 그릴 때 이만큼 갱신한다 (흐름 보기용)
STOP_NEAR = 42.0         # 목표가 가까우면 이동 입력을 놓아 감속하다 멈춘다
_slash_cd = 0


def story(sm):
    """story_mode.update 가 부른다: 다 읽었으면 넘긴다"""
    text = sm.lines[sm.i][2]
    if sm.t >= len(text) / sm.TYPE_SPEED + READ_TIME:
        sm.advance()


_boss_t = 0.0
# 결말: 자막 한 줄을 다 보면 다음 자막 자리 앞으로 건너뛴다 (지금 x 가 이 사이면 → 이 자리로)
ENDING_SKIPS = []   # 결말은 짧아져서 건너뛰지 않고 끝까지 간다
_female_t = 0.0
_skip_done = False


def play(pm):
    """play_mode.update 가 부른다 (시작 장면이 끝난 뒤): 1판을 대신 달린다"""
    global _female_t, _slash_cd
    import stage1
    if pm.stage is not stage1:
        if getattr(pm.stage, 'solo_boss', False):
            pm.stage.demo_step()
        else:
            boss_play(pm)
        return
    p = pm.player
    pm.pending_upgrades = 0
    p.max_hp = p.hp = 1e9
    if not stage1.started:                       # 성문을 나오면 숲 입구로 옮긴다
        p.x = ZONE_W
        camera.reset(p.x)
        _female_t = 0.0
    fem = stage1.female
    if fem is not None and not fem.alive():
        p.move_dir = 1
        return
    if fem is not None and camera.in_shot():
        p.move_dir = 0
        return
    if fem is not None:
        _female_t += pm.game_framework.frame_time
        p.invuln = 1.0
        dx = fem.x - p.x
        p.move_dir = int(dx > STOP_NEAR) - int(dx < -STOP_NEAR)
        _slash_cd -= 1
        if _slash_cd <= 0 and abs(dx) < fem.reach_x():
            p.slash()
            _slash_cd = 22
        if _female_t >= 12.0:                    # 시연이 길어지면 숲을 빠져나간다
            fem.hit('raw', fem.max_hp * 2)
    else:
        p.move_dir = 1
        _slash_cd -= 1
        if _slash_cd <= 0:
            p.slash()                             # 지나가는 거인도 벤다
            _slash_cd = 40


def fight(fm):
    """격투 모드의 전투를 자동으로 진행한다."""
    if fm.state == 'intro' and fm.t > 2.0:
        fm.start_transform()
    elif fm.state == 'fight' and fm.armored():
        armor_fight(fm)
    elif fm.state == 'fight':
        ti, fe = fm.titan, fm.female
        ti.hp = max(ti.hp, ti.max_hp * 0.25)      # 시연은 지지 않게
        fm.mouse_x = fe.x - (1 if fe.x > ti.x else -1) * fm.FIGHTER_H * 0.3
        if fe.state in ('jab', 'fkick') and random.random() < 0.04:
            fm.guard_key = True
        elif fm.guard_key and (not fe.busy() or random.random() < 0.03):
            fm.guard_key = False
        if not ti.busy() and random.random() < 0.12:
            r = random.random()
            ti.attack('grab' if fe.state == 'harden' or r < 0.15 else 'punch' if r < 0.6 else 'kick')
    elif fm.state == 'mash' and random.random() < 0.18:
        fm.mash += 1


def boss_play(pm):
    """2판과 3판의 자동 시연."""
    global _boss_t, _skip_done
    import boss_stage
    p = pm.player
    pm.win_mouse = None
    pm.pending_upgrades = 0
    p.max_hp = p.hp = 1e9
    p.move_dir = 1
    dt = 1 / 60
    if boss_stage.mode == 'ending':             # 걸으며 자막을 보고, 긴 구간은 건너뛴다
        for at, to in ENDING_SKIPS:
            if at <= p.x < to - 400 and boss_stage.sub is not None and boss_stage.sub[2] > boss_stage.SUB_TIME - 0.2:
                p.x = to
                camera.reset(p.x)
                break
        return
    if camera.in_shot():                         # 등장 연출은 그대로 보여 준다
        return
    if boss_stage.mode == 'beast':
        beast = next((g for g in pm.giants() if g.kind == 'thrower'), None)
        if beast is not None and beast.alive() and (_boss_t > 0 or p.x >= beast.x - 700):
            p.x, p.vx = beast.x - 700, 0.0
            p.move_dir = 0
            p.invuln = 1.0                      # 가까이서 직접 던지는 모습을 보여 준다
            _boss_t += dt
            if _boss_t > 8.0:
                beast.hit('neck', 9999)
                _boss_t = 0.0
        return
    col = next((g for g in pm.giants() if g.kind == 'colossal'), None)
    if col is None:
        if p.x < 0.12 * ZONE_W and pm.play_time > 3:
            p.x = 0.12 * ZONE_W
            camera.reset(p.x)
    elif col.alive():
        climb_stairs(pm, p, col)


_wire_cd = 0.0
_target = None    # 시연: 와이어로 오르는 중인 발판 (와이어 거는 곳 x, 층 높이)


def climb_stairs(pm, p, col):
    """증기 구역 바깥의 발판을 이어 타고, 목덜미가 드러났을 때 벤다."""
    global _wire_cd, _slash_cd, _boss_t, _target
    import map_data
    dt = 1 / 60
    _boss_t += dt
    p.invuln = 1.0                                 # 시연: 증기에 튕겨 나가지 않게
    p.gas = max(p.gas, WIRE_COST * p.gas_cost * 3)
    _wire_cd -= dt
    _slash_cd -= 1
    neck = col.neck_floor()
    f = p.floor()
    grounded = p.state_machine.cur_state is p.GROUND
    p.move_dir = 0
    steam_left, steam_low, steam_right, steam_high = col.steam_zone()
    if grounded and f < col.neck_floor():          # 내려앉으면 그 자리에 선다 (발판 끝으로 달려 나가 떨어지지 않게)
        p.vx = 0.0
    nx = col.nape()[0]
    if _target is not None and p.state_machine.cur_state is p.AIR:   # 와이어로 도착했다: 그 층 발판에 내려앉는다
        p.x, p.y, p.vx, p.vy = _target[0], _target[1] + 2, 0.0, -1.0
        _target = None
    if f >= neck:                                  # 목덜미 높이: 보스 쪽으로 달리며 벤다
        dx = min(nx, col.x - COLOSSAL_STAIRS[1] - 20) - p.x   # 맨 위 발판 끝까지
        p.move_dir = int(dx > STOP_NEAR) - int(dx < -STOP_NEAR)
        exposed = not col.steaming or not steam_low <= col.nape()[1] < steam_high
        if exposed and _slash_cd <= 0 and abs(p.x - col.x) < col.reach_x() + 60:
            p.slash()
            _slash_cd = 24
    elif grounded and _wire_cd <= 0 and f + 1 < len(map_data.anchors):
        x2 = col.x - COLOSSAL_STAIRS[1]
        x1 = col.x - COLOSSAL_STAIRS[0]
        cands = [(abs(ax - (p.x + 120)), ax, ly) for ax, ly, z in map_data.anchors[f + 1]
                 if x1 < ax < x2 and abs(ax - p.x) > 60
                 and not (col.steaming and steam_left <= ax <= steam_right and steam_low <= ly + 80 < steam_high)]
        if cands:
            _, ax, ly = min(cands)
            p.mouse = camera.to_screen(ax, ly + 80)
            p.fire_wire(*p.mouse)
            _wire_cd = 0.5
            _target = (ax, ly)
    lo, hi = col.x - COLOSSAL_STAIRS[0] * 0.9, col.x - COLOSSAL_STAIRS[0] * 0.4
    if f == 0 and grounded and not lo < p.x < hi:
        p.x = col.x - COLOSSAL_STAIRS[0] * 0.75          # 계단 아래(보스 왼쪽)로
        camera.reset(p.x)
    if _boss_t > 90:                                    # 시연이 너무 길어지면 끝낸다
        col.steaming = False
        col.hit('neck', 99999)


def armor_fight(fm):
    """갑옷 거인의 돌진을 막고, 휘청이면 잡아 꺾는다."""
    ti, fe = fm.titan, fm.female
    ti.hp = max(ti.hp, ti.max_hp * 0.3)
    fm.mouse_x = fe.x - (1 if fe.x > ti.x else -1) * fm.FIGHTER_H * 0.32
    fm.guard_key = fe.state in ('charge', 'armor_combo')
    if fe.state in ('armor_stomp', 'armor_grab'):
        away = 1 if ti.x > fe.x else -1
        reach = fm.FIGHTER_H * ARMOR_SPECIALS[fe.state][2]
        fm.mouse_x = fe.x + away * (reach + 90)
    if (fm.boss == 'armor2' and fm.breaks == 0 and fe.state not in ('hit', 'broken')
            and abs(ti.x - fe.x) <= fm.FIGHTER_H * 0.6):
        fm.fire_spear(fe.x, fm.GROUND + fm.FIGHTER_H * 0.55)
    if not ti.busy() and fe.state == 'hit' and getattr(fe, 'staggered', False):
        ti.attack('grab')
    elif not ti.busy() and random.random() < 0.03:
        ti.attack('punch')
