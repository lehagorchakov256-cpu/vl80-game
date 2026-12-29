import pygame
import sys
import math
import random
import time

try:
    import winsound
    WS = True
except ImportError:
    WS = False

# ==================== НАСТРОЙКИ ====================
W, H = 1280, 720
FPS = 60
TILE = 32
MAP_W, MAP_H = 200, 200

MAX_FWD = 18.0
MAX_BACK = 5.0
ACCEL = 0.045
BRAKE = 0.16
FRIC = 0.012

# Тайлы
T_GRASS = 0
T_FOREST = 1
T_WATER = 2
T_MOUNTAIN = 3
T_SAND = 4

# Цвета
COL_GRASS = (72, 122, 62)
COL_FOREST = (34, 94, 44)
COL_WATER = (58, 128, 200)
COL_MOUNT = (130, 130, 140)
COL_MOUNT_TOP = (230, 235, 240)
COL_SAND = (210, 190, 130)
COL_VL80 = (38, 92, 48)
COL_VL80_DARK = (20, 55, 28)
COL_RED = (200, 45, 40)
COL_YELLOW = (230, 200, 50)
COL_RAIL = (180, 180, 185)
COL_SLEEPER = (100, 60, 35)

pygame.init()
scr = pygame.display.set_mode((W, H))
pygame.display.set_caption("ВЛ80 — GTA5-style Top-Down Simulator")
clk = pygame.time.Clock()
f_sm = pygame.font.SysFont("Arial", 14)
f_bg = pygame.font.SysFont("Arial", 26, bold=True)

# ==================== ГЕНЕРАЦИЯ КАРТЫ ====================
random.seed(1946)

def generate_map():
    m = [[T_GRASS for _ in range(MAP_W)] for _ in range(MAP_H)]

    # Леса (кластеры)
    for _ in range(30):
        cx, cy = random.randint(0, MAP_W), random.randint(0, MAP_H)
        for y in range(max(0, cy - 12), min(MAP_H, cy + 12)):
            for x in range(max(0, cx - 12), min(MAP_W, cx + 12)):
                if (x - cx) ** 2 + (y - cy) ** 2 < random.randint(80, 160):
                    m[y][x] = T_FOREST

    # Горы
    for _ in range(10):
        cx, cy = random.randint(0, MAP_W), random.randint(0, MAP_H)
        for y in range(max(0, cy - 8), min(MAP_H, cy + 8)):
            for x in range(max(0, cx - 8), min(MAP_W, cx + 8)):
                if (x - cx) ** 2 + (y - cy) ** 2 < random.randint(40, 80):
                    m[y][x] = T_MOUNTAIN

    # Реки (плавные)
    for _ in range(3):
        x = random.randint(20, MAP_W - 20)
        y = 0
        while y < MAP_H:
            m[y][x] = T_WATER
            if random.random() < 0.35:
                x += random.choice([-1, 0, 1])
                x = max(5, min(MAP_W - 5, x))
            if random.random() < 0.5:
                if x + 1 < MAP_W: m[y][x + 1] = T_WATER
                if x - 1 >= 0: m[y][x - 1] = T_WATER
            y += 1

    # Пляжи
    for y in range(MAP_H):
        for x in range(MAP_W):
            if m[y][x] == T_GRASS:
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < MAP_W and 0 <= ny < MAP_H and m[ny][nx] == T_WATER:
                        m[y][x] = T_SAND
                        break
    return m

world_map = generate_map()

# ==================== РЕЛЬСЫ (единая система) ====================
def generate_rail():
    """Рельсовый путь — плавная кривая с поворотами"""
    rail = []
    x, y = 5.0, MAP_H / 2.0
    dx, dy = 1.0, 0.0
    for _ in range(1500):
        rail.append((x, y))
        # Плавные изменения направления
        if random.random() < 0.08:
            angle = random.uniform(-0.8, 0.8)
            ndx = dx * math.cos(angle) - dy * math.sin(angle)
            ndy = dx * math.sin(angle) + dy * math.cos(angle)
            # больше вправо
            ndx = max(0.5, ndx)
            L = math.hypot(ndx, ndy)
            dx, dy = ndx / L, ndy / L
        x += dx * 0.4
        y += dy * 0.4
        if x > MAP_W - 5 or y < 5 or y > MAP_H - 5:
            break
    return rail

rail_path = generate_rail()

# Добавляем рельсы на карту
rail_set = set()
for (rx, ry) in rail_path:
    ix, iy = int(rx), int(ry)
    if 0 <= ix < MAP_W and 0 <= iy < MAP_H:
        world_map[iy][ix] = T_WATER if world_map[iy][ix] == T_WATER else world_map[iy][ix]
        rail_set.add((ix, iy))

# Станции
stations = []
for i in range(20, len(rail_path) - 20, 60):
    rx, ry = rail_path[i]
    stations.append((rx, ry, f"Ст. {len(stations) + 1}"))

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self, rail):
        self.rail = rail
        self.rail_idx = 0.0
        self.sp = 0.0
        self.th = 0
        self.br = False
        self.shake = 0.0
        self.click_t = 0.0
        self.double_click = False
        self.horn_playing = False

    def update(self, dt):
        if self.th > 0:
            self.sp = min(self.sp + ACCEL * dt * 60, MAX_FWD)
        elif self.th < 0:
            self.sp = max(self.sp - ACCEL * dt * 60, -MAX_BACK)
        elif self.br:
            if self.sp > 0:
                self.sp = max(self.sp - BRAKE * dt * 60, 0)
            elif self.sp < 0:
                self.sp = min(self.sp + BRAKE * dt * 60, 0)
        else:
            if self.sp > 0:
                self.sp = max(self.sp - FRIC * dt * 60, 0)
            elif self.sp < 0:
                self.sp = min(self.sp + FRIC * dt * 60, 0)

        self.rail_idx += self.sp * dt
        if self.rail_idx < 0:
            self.rail_idx = 0
            self.sp = 0
        if self.rail_idx >= len(self.rail) - 1:
            self.rail_idx = len(self.rail) - 1
            self.sp = 0

        self.shake = min(1.0, abs(self.sp) / MAX_FWD) * 3.0

        # Реалистичный стук колёс (тук-тук)
        if abs(self.sp) > 0.8:
            self.click_t += dt
            interval = max(0.18, 0.7 - abs(self.sp) * 0.025)
            if self.click_t >= interval:
                self.play_click()
                self.click_t = 0
        else:
            self.click_t = 0

    def play_click(self):
        """Двойной стук колёс на стыке рельсов"""
        if not WS:
            return
        try:
            winsound.Beep(85, 30)
            winsound.Beep(70, 30)
        except:
            pass

    def get_pos(self):
        i = int(self.rail_idx)
        if i >= len(self.rail) - 1:
            return self.rail[-1]
        t = self.rail_idx - i
        x1, y1 = self.rail[i]
        x2, y2 = self.rail[i + 1]
        return (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)

    def get_angle(self):
        i = int(self.rail_idx)
        if i >= len(self.rail) - 1:
            return 0
        x1, y1 = self.rail[i]
        x2, y2 = self.rail[i + 1]
        return math.atan2(y2 - y1, x2 - x1)

# ==================== ЗВУКИ ====================
def play_horn():
    """Двухтональный гудок ВЛ80 с эхом"""
    if not WS:
        return
    try:
        # Основной тон (низкий) + высокий + эхо
        winsound.Beep(180, 250)
        winsound.Beep(240, 250)
        winsound.Beep(180, 600)
        winsound.Beep(150, 300)
    except:
        pass

# ==================== ОТРИСОВКА ====================
def draw_tile(surface, tile, sx, sy, size, screen_pos):
    if tile == T_GRASS:
        pygame.draw.rect(surface, COL_GRASS, (sx, sy, size, size))
        r = random.Random(screen_pos[0] * 31 + screen_pos[1] * 17)
        for _ in range(3):
            px = sx + r.randint(2, size - 4)
            py = sy + r.randint(2, size - 4)
            pygame.draw.circle(surface, (85, 135, 75), (px, py), 2)
    elif tile == T_FOREST:
        pygame.draw.rect(surface, COL_GRASS, (sx, sy, size, size))
        pygame.draw.circle(surface, COL_FOREST, (sx + size // 2, sy + size // 2), size // 2)
        pygame.draw.circle(surface, (20, 70, 30), (sx + size // 2, sy + size // 2), size // 3)
    elif tile == T_WATER:
        pygame.draw.rect(surface, COL_WATER, (sx, sy, size, size))
        pygame.draw.line(surface, (100, 170, 230), (sx, sy + size // 2), (sx + size // 2, sy + size // 2), 1)
    elif tile == T_MOUNTAIN:
        pygame.draw.rect(surface, COL_GRASS, (sx, sy, size, size))
        pts = [(sx + size // 2, sy + 4),
               (sx + 4, sy + size - 4),
               (sx + size - 4, sy + size - 4)]
        pygame.draw.polygon(surface, COL_MOUNT, pts)
        pygame.draw.polygon(surface, COL_MOUNT_TOP,
                            [(sx + size // 2, sy + 4),
                             (sx + size // 2 - 5, sy + 14),
                             (sx + size // 2 + 5, sy + 14)])
    elif tile == T_SAND:
        pygame.draw.rect(surface, COL_SAND, (sx, sy, size, size))

def draw_rails(surface, cam_x, cam_y, zoom):
    """Рисует рельсы поверх карты по пути rail_path"""
    tile_size = TILE * zoom
    for i in range(len(rail_path) - 1):
        x1, y1 = rail_path[i]
        x2, y2 = rail_path[i + 1]
        sx1 = x1 * tile_size - cam_x
        sy1 = y1 * tile_size - cam_y
        sx2 = x2 * tile_size - cam_x
        sy2 = y2 * tile_size - cam_y
        # Пропускаем далёкие
        if (sx1 < -50 and sx2 < -50) or (sx1 > W + 50 and sx2 > W + 50):
            continue
        if (sy1 < -50 and sy2 < -50) or (sy1 > H + 50 and sy2 > H + 50):
            continue
        # Шпалы
        mx = (sx1 + sx2) / 2
        my = (sy1 + sy2) / 2
        pygame.draw.line(surface, COL_SLEEPER,
                         (sx1, sy1), (sx2, sy2), max(4, int(6 * zoom)))
        # Рельсы
        pygame.draw.line(surface, COL_RAIL,
                         (sx1, sy1 - 2 * zoom), (sx2, sy2 - 2 * zoom), max(1, int(1.5 * zoom)))
        pygame.draw.line(surface, COL_RAIL,
                         (sx1, sy1 + 2 * zoom), (sx2, sy2 + 2 * zoom), max(1, int(1.5 * zoom)))

def draw_world(surface, cam_x, cam_y, zoom):
    tile_size = TILE * zoom
    start_x = max(0, int(cam_x // tile_size) - 2)
    start_y = max(0, int(cam_y // tile_size) - 2)
    end_x = min(MAP_W, int((cam_x + W) // tile_size) + 2)
    end_y = min(MAP_H, int((cam_y + H) // tile_size) + 2)

    for ty in range(start_y, end_y):
        for tx in range(start_x, end_x):
            tile = world_map[ty][tx]
            sx = int(tx * tile_size - cam_x)
            sy = int(ty * tile_size - cam_y)
            draw_tile(surface, tile, sx, sy, tile_size, (tx, ty))

def draw_train(surface, tr, cam_x, cam_y, zoom):
    """Рисует ВЛ80 сверху, строго на рельсах"""
    px, py = tr.get_pos()
    angle = tr.get_angle()
    tile_size = TILE * zoom
    sx = px * tile_size - cam_x
    sy = py * tile_size - cam_y

    # Тряска
    if tr.shake > 0.3:
        sx += random.uniform(-tr.shake, tr.shake)
        sy += random.uniform(-tr.shake, tr.shake)

    # Размер поезда
    tw = tile_size * 2.2
    th = tile_size * 0.9

    surf = pygame.Surface((int(tw), int(th)), pygame.SRCALPHA)
    # Корпус
    pygame.draw.rect(surf, COL_VL80, (0, 0, int(tw), int(th)), border_radius=4)
    pygame.draw.rect(surf, COL_VL80_DARK, (0, 0, int(tw), int(th)), 2, border_radius=4)
    # Красная полоса
    pygame.draw.rect(surf, COL_RED, (tw * 0.75, 0, tw * 0.08, th))
    # Жёлтая
    pygame.draw.rect(surf, COL_YELLOW, (tw * 0.75, th * 0.6, tw * 0.08, th * 0.2))
    # Фары
    pygame.draw.circle(surf, (255, 240, 150), (int(tw * 0.06), int(th * 0.3)), max(2, int(th * 0.1)))
    pygame.draw.circle(surf, (255, 240, 150), (int(tw * 0.06), int(th * 0.7)), max(2, int(th * 0.1)))
    # Окна кабины
    pygame.draw.rect(surf, (150, 200, 230), (int(tw * 0.08), int(th * 0.25),
                                             int(tw * 0.12), int(th * 0.5)))
    # Окна вагона
    for i in range(3):
        pygame.draw.rect(surf, (150, 200, 230),
                         (int(tw * 0.28 + i * tw * 0.15), int(th * 0.3),
                          int(tw * 0.08), int(th * 0.4)))
    # Токоприёмник
    pygame.draw.line(surf, (80, 80, 80),
                     (int(tw * 0.6), int(th * 0.2)),
                     (int(tw * 0.65), int(th * 0.05)), 2)
    pygame.draw.line(surf, (80, 80, 80),
                     (int(tw * 0.65), int(th * 0.05)),
                     (int(tw * 0.75), int(th * 0.05)), 2)

    rotated = pygame.transform.rotate(surf, -math.degrees(angle))
    rect = rotated.get_rect(center=(int(sx), int(sy)))
    surface.blit(rotated, rect)

def draw_hud(surface, tr):
    kmh = abs(tr.sp) * 10
    t = f_bg.render(f"{kmh:5.1f} км/ч", True, (255, 255, 255))
    bg = pygame.Surface((t.get_width() + 30, t.get_height() + 10), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    surface.blit(bg, (W // 2 - t.get_width() // 2 - 15, 8))
    surface.blit(t, (W // 2 - t.get_width() // 2, 12))

    px, py = tr.get_pos()
    pos_txt = f_sm.render(f"X: {px:.0f}  Y: {py:.0f}", True, (240, 240, 240))
    surface.blit(pos_txt, (20, H - 30))

    help_t = f_sm.render(
        "W — вперёд | S — назад | Space — тормоз | H — гудок | Q/E — поворот камеры | +/- — зум | Esc — выход",
        True, (240, 240, 240))
    surface.blit(help_t, (W - help_t.get_width() - 20, H - 30))

# ==================== ГЛАВНЫЙ ЦИКЛ ====================
def main():
    tr = Train(rail_path)
    run = True
    last = pygame.time.get_ticks() / 1000.0

    # Камера GTA5-style: сверху под углом, с поворотом
    cam_x, cam_y = 0.0, 0.0
    zoom = 1.0
    cam_angle = 0.0  # угол поворота камеры

    while run:
        now = pygame.time.get_ticks() / 1000.0
        dt = min(0.1, now - last)
        last = now

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                run = False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE: run = False
                if e.key == pygame.K_h: play_horn()
            if e.type == pygame.MOUSEWHEEL:
                zoom *= 1 + e.y * 0.1
                zoom = max(0.5, min(2.5, zoom))

        keys = pygame.key.get_pressed()
        tr.th = 1 if keys[pygame.K_w] else (-1 if keys[pygame.K_s] else 0)
        tr.br = keys[pygame.K_SPACE]

        # Поворот камеры
        if keys[pygame.K_q]: cam_angle -= 2
        if keys[pygame.K_e]: cam_angle += 2

        tr.update(dt)

        # Камера следует за поездом
        px, py = tr.get_pos()
        tile_size = TILE * zoom
        target_cam_x = px * tile_size - W // 2
        target_cam_y = py * tile_size - H // 2
        cam_x += (target_cam_x - cam_x) * 0.1
        cam_y += (target_cam_y - cam_y) * 0.1

        # Отрисовка
        scr.fill((20, 20, 20))
        draw_world(scr, cam_x, cam_y, zoom)
        draw_rails(scr, cam_x, cam_y, zoom)
        draw_train(scr, tr, cam_x, cam_y, zoom)
        draw_hud(scr, tr)

        pygame.display.flip()
        clk.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
