"""결말에서 성문을 차례로 빠져나오는 말 탄 기수."""
from config import RIDE_BEACH_APPROACH, RIDE_BEACH_STOPS, RIDE_FPS, RIDE_GALLOP_TIMING, RIDE_STAND_BELOW, WALL_X


class Rider:
    def __init__(self, index, delay, offset, scale):
        self.delay, self.offset, self.scale = delay, offset, scale
        self.x, self.speed = WALL_X - 72.0, 0.0
        self.stride, self.gallop_rate = RIDE_GALLOP_TIMING[index % len(RIDE_GALLOP_TIMING)]
        self.stop_offset, self.brake = RIDE_BEACH_STOPS[index]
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
        if leader.x >= leader.ride_to - RIDE_BEACH_APPROACH:
            self.update_beach_stop(dt, leader.ride_to + self.offset + self.stop_offset)
        elif self.in_formation:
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

    def update_beach_stop(self, dt, stop_x):
        if self.speed <= 0:
            return
        # 자기 감속 거리까지 달린 뒤, 남은 프레임 시간 동안 속도를 줄인다.
        brake_distance = self.speed ** 2 / (2 * self.brake)
        coast_time = min(dt, max(0.0, (stop_x - self.x - brake_distance) / self.speed))
        self.x += self.speed * coast_time
        brake_time = min(dt - coast_time, self.speed / self.brake)
        self.x += self.speed * brake_time - 0.5 * self.brake * brake_time ** 2
        self.speed = max(0.0, self.speed - self.brake * brake_time)

    def frame(self, meta):
        if self.speed < RIDE_STAND_BELOW:
            return meta['stand']
        return 1 + int(self.stride) % meta['gallop']
