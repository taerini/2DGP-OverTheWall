"""결말에서 성문을 차례로 빠져나오는 말 탄 기수."""
from config import RIDE_FPS, RIDE_GALLOP_TIMING, RIDE_STAND_BELOW, WALL_X


class Rider:
    def __init__(self, index, delay, offset, scale):
        self.delay, self.offset, self.scale = delay, offset, scale
        self.x, self.speed = WALL_X - 72.0, 0.0
        self.stride, self.gallop_rate = RIDE_GALLOP_TIMING[index % len(RIDE_GALLOP_TIMING)]
        self.started = False
        self.in_formation = False

    def update(self, dt, leader):
        if leader.ride_clock < self.delay:
            return
        if not self.started:
            self.started = True
            dt = min(dt, leader.ride_clock - self.delay)
        pace = leader.speed_cap
        target = leader.x + self.offset
        if self.in_formation:
            self.x, self.speed = target, leader.vx
        elif self.x >= WALL_X + 38 and abs(target - self.x) < 2.0:
            # 자기 자리에 들어오면 남은 구간은 속도와 간격을 주인공에게 맞춘다.
            self.in_formation = True
            self.x, self.speed = target, leader.vx
        else:
            if self.x < WALL_X + 38:
                goal_speed, accel = pace * 0.9, 620
            else:
                goal_speed = max(0.0, min(pace * 1.30, leader.vx + (target - self.x) * 1.55))
                accel = 320
            self.speed += max(-accel * dt, min(accel * dt, goal_speed - self.speed))
            self.x += self.speed * dt
        self.stride += dt * RIDE_FPS * self.gallop_rate * self.speed / pace

    def frame(self, meta):
        if self.speed < RIDE_STAND_BELOW:
            return meta['stand']
        return 1 + int(self.stride) % meta['gallop']
