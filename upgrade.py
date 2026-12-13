import random

import game_world
import play_mode
from ally import Levi, Mikasa
from cannon import Cannon, CartCannon
from config import (LAYER_ALLY, LAYER_BUILDING, LAYER_WALL_CANNON, REGEN_CARD_PCT, REGEN_CARD_MAX, REGEN_TICK,
                    HEAL_CARD_BELOW, HEAL_CARD_LOW, HEAL_CARD_LOW_WEIGHT, HEAL_CARD_SURE,
                    THUNDER_SPEAR_CARD_AMMO, DEMO_CARDS)


def blade(p):
    p.blade += 0.15      # 곱하기로 불어나지 않게 더한다 (9장 = 2.35배)


def wire(p):
    p.reel_mult *= 1.3


MAX_ALLIES = 4


def ally_count():
    return len(game_world.objects(LAYER_ALLY))


def add_allies(cls, n):
    for _ in range(n):
        if ally_count() >= MAX_ALLIES:
            break
        game_world.add_object(cls(ally_count()), LAYER_ALLY)


def levi(p):
    add_allies(Levi, 1)


def mikasa(p):
    add_allies(Mikasa, 1)


def ally_heal(p):
    for a in game_world.objects(LAYER_ALLY):
        a.heal(2)


def cannon(p):
    game_world.add_object(Cannon(play_mode.cannons), LAYER_WALL_CANNON)
    play_mode.cannons += 1


def cart(p):
    c = CartCannon(len(play_mode.cart_list))
    play_mode.cart_list.append(c)
    game_world.add_object(c, LAYER_BUILDING)


def repair(p):
    play_mode.wall.repair(35)


def tornado(p):
    p.has_tornado = True


def thunder_spear(p):
    if not p.has_spear:
        p.spear_ammo = THUNDER_SPEAR_CARD_AMMO
    p.has_spear = True


SPEAR_CARD = ('뇌창 (E)', f'뇌창과 탄약 {THUNDER_SPEAR_CARD_AMMO}발 · E 장착 · 우클릭 발사', thunder_spear, 1,
              lambda: getattr(play_mode.stage, 'mode', None) == 'armor' and not play_mode.player.has_spear)


def titan(p):
    p.has_titan = True


def first_aid(p):
    p.restore_hp(p.max_hp)


def regen(p):
    p.regen += REGEN_CARD_PCT


def hurt_enough():
    p = play_mode.player
    return p.hp < p.max_hp * HEAL_CARD_BELOW


def hp_ratio():
    p = play_mode.player
    return p.hp / p.max_hp


def card_weight(u):
    """카드가 뽑힐 무게: 생명이 적으면 응급 처치가 더 잘 나온다"""
    if u[2] is first_aid and hp_ratio() < HEAL_CARD_LOW:
        return HEAL_CARD_LOW_WEIGHT
    return 1.0


def weighted_sample(cards, k):
    """무게를 따라 겹치지 않게 k 장을 뽑는다"""
    cards, picks = list(cards), []
    while cards and len(picks) < k:
        u = random.choices(cards, weights=[card_weight(c) for c in cards])[0]
        cards.remove(u)
        picks.append(u)
    return picks


def at_wall():
    """벽을 지키는 판에서 성 대포와 벽 보수 카드가 나온다."""
    return not play_mode.wall.away


def can_siege():
    return at_wall() and not getattr(play_mode.fortress, 'hidden', False)


def has_allies():
    return ally_count() > 0


def room(n):
    return lambda: ally_count() + n <= MAX_ALLIES


def unique(cls):
    """한 명뿐인 동료: 자리가 있고 아직 데려오지 않았을 때만 카드가 나온다"""
    return lambda: ally_count() + 1 <= MAX_ALLIES and not any(type(a) is cls for a in game_world.objects(LAYER_ALLY))


def can_summon_levi():
    return getattr(play_mode.stage, 'allow_levi', True) and unique_levi()


def can_summon_mikasa():
    return getattr(play_mode.stage, 'mikasa_unlocked', True) and unique_mikasa()


unique_levi = unique(Levi)
unique_mikasa = unique(Mikasa)


# (이름, 설명, 적용 함수, 최대 횟수, 나올 조건)
UPGRADES = [
    ('칼날 강화', '공격력 +15%', blade, 9, None),
    ('와이어 강화', '감는 속도 +30%', wire, 4, None),
    ('동료: 리바이', '앞장서서 달리며 가까운 거인의 목덜미를 벤다', levi, 1, can_summon_levi),
    ('동료: 미카사', '주인공 곁의 거인을 하나씩 골라 쓰러뜨린다', mikasa, 1, can_summon_mikasa),
    ('동료 치료', '모든 동료 체력 회복, 최대 체력 +20, 쓰러진 동료 즉시 복귀', ally_heal, 3, has_allies),
    ('성 대포', '성벽 위에 대포 1문. 가까운 거인을 1초에 한 발씩 자동 포격', cannon, 4, at_wall),
    ('수레 대포', '전장으로 밀고 나가 거인을 쏘고, 끝내 적 요새를 포격한다', cart, 3, can_siege),
    ('벽 보수', '우리 벽 내구도 +35', repair, 99, at_wall),
    ('회오리 베기 (W)', '발목 앞이나 무릎 꿇은 거인의 목 높이에서 회오리로 목덜미를 벤다', tornado, 1,
     lambda: not play_mode.player.has_tornado),
    ('응급 처치', '생명 100% 회복', first_aid, 99, hurt_enough),
    ('재생력', f'{REGEN_TICK:g}초마다 생명 {REGEN_CARD_PCT:.0%} 회복 (겹치면 더 많이)', regen, REGEN_CARD_MAX, None),
    # 거인화 (E) 카드는 보류: 기능(titan)은 남겨 두고 카드로는 나오지 않는다
    # ('거인화 (E)', '손을 깨물어 20초 동안 거인이 된다. Q 주먹 · W 발차기. 다시 쓰려면 30초', titan, 1,
    #  lambda: not play_mode.player.titan_locked),
    SPEAR_CARD,
]

taken = {}
rolls = 0           # 이번 판에 카드를 몇 번 뽑았나
mikasa_shown = False


def reset():
    global rolls, mikasa_shown
    taken.clear()
    rolls = 0
    mikasa_shown = False


def roll():
    """카드 세 장을 뽑고, 숲에서 미카사가 합류할 수 있게 되면 한 번은 반드시 보여 준다."""
    global rolls, mikasa_shown
    if getattr(play_mode.stage, 'mode', None) == 'armor' and not play_mode.player.has_spear:
        return [SPEAR_CARD]
    pool = [u for u in UPGRADES if taken.get(u[0], 0) < u[3] and (u[4] is None or u[4]())]
    first_mikasa = getattr(play_mode.stage, 'mikasa_unlocked', False) and not mikasa_shown
    must = [u for u in pool if (rolls < len(DEMO_CARDS) and u[0] == DEMO_CARDS[rolls])
            or (first_mikasa and u[2] is mikasa)
            or (u[2] is first_aid and hp_ratio() < HEAL_CARD_SURE)]
    rolls += 1
    rest = [u for u in pool if u not in must]
    picks = must + weighted_sample(rest, 3 - len(must))
    if any(u[2] is mikasa for u in picks):
        mikasa_shown = True
    random.shuffle(picks)
    return picks


def apply(u):
    taken[u[0]] = taken.get(u[0], 0) + 1
    u[2](play_mode.player)
