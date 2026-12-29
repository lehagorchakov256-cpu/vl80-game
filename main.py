import pygame
import sys
import math
import random

try:
    import winsound
    WS = True
except ImportError:
    WS = False

# ==================== НАСТРОЙКИ ====================
W, H = 1280, 720
FPS = 60
TILE = 32                  # размер тайла (пикселей)
MAP_W, MAP_H = 200, 200    # карта в тайлах (6400x6400 мир)
MAX_FWD = 22.0
MAX_BACK = 6.0
ACCEL = 0.05
BRAKE = 0.18
FRIC = 0.015

# Тайлы
T_GRASS = 0
T_FOREST = 1
T_WATER = 2
T_MOUNTAIN = 3
T_SAND = 4
T_RAIL = 5

# Цвета
COL_GRASS = (70, 120, 60)
COL_FOREST = (30, 90, 40)
COL_WATER = (60, 130, 200)
COL_MOUNT = (130, 130, 140)
COL_SAND = (210, 190, 130)
COL_RAIL = (150, 150, 155)
COL_SLEEPER = (100, 60, 35)
COL_VL80 = (38, 92, 48)
COL_VL80_DARK = (20, 55, 28)
COL_RED = (200, 45, 40)
COL_YELLOW = (230, 200, 50)

pygame.init()
scr = pygame.display.set_mode((W, H))
pygame.display.set_caption("ВЛ80 — 2D Карта (Train Company style)")
clk = pygame.time.Clock()
f_sm = pygame.font.SysFont("Arial", 14)
f_md = pygame.font.SysFont("Arial", 18, bold=True)
f_bg = pygame.font.SysFont("Arial", 26, bold=True)

# ==================== ГЕНЕРАЦИЯ КАРТЫ ====================
random.seed(1946)

def generate_map():
    """Создаёт карту: шум для лесов, гор, воды + рельсы"""
    m = [[T_GRASS for _ in range(MAP_W)] for _ in range(MAP_H)]

    # Леса (кластеры)
    for _ in range(40):
        cx, cy = random.randint(0, MAP_W), random.randint(0, MAP_H)
        for y in range(cy - 15, cy + 15):
            for x in range(cx - 15, cx + 15):
                if 0 <= x < MAP_W and 0 <= y < MAP_H:
                    if (x - cx) ** 2 + (y - cy) ** 2 < random.randint(120, 200):
                        m[y][x] = T_FOREST

    # Горы
    for _ in range(15):
        cx, cy = random.randint(0, MAP_W), random.randint(0, MAP_H)
        for y in range(cy - 10, cy + 10):
            for x in range(cx - 10, cx + 10):
                if 0 <= x < MAP_W and 0 <= y < MAP_H:
                    if (x - cx) ** 2 + (y - cy) ** 2 < random.randint(50, 100):
                        m[y][x] = T_MOUNTAIN

    # Реки (извилистые)
    for _ in range(3):
        x = random.randint(20, MAP_W - 20)
        y = 0
        while y < MAP_H:
            m[y][x] = T_WATER
            if random.random() < 0.3:
                x += random.choice([-1, 0, 1])
                x = max(5, min(MAP_W - 5, x))
            if random.random() < 0.5:
                if x + 1 < MAP_W: m[y][x + 1] = T_WATER
                if x - 1 >= 0: m[y][x - 1] = T_WATER
            y += 1

    # Пляжи вокруг воды
    for y in range(MAP_H):
        for x in range(MAP_W):
            if m[y][x] == T_GRASS:
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < MAP_W and 0 <= ny < MAP_H and m[ny][nx] == T_WATER:
                        m[y][x] = T_SAND
                        break

    return m

# ==================== РЕЛЬСЫ ====================
def generate_rail():
    """Генерирует путь железной дороги — прямые + плавные повороты"""
    # Начинаем слева, идём вправо с небольшими изгибами
    rail = []
    x, y = 5, MAP_H // 2
    direction = 0  # 0=вправо, 1=вниз, 2=влево, 3=вверх
    steps = 0

    while x < MAP_W - 5 and steps < 2000:
        rail.append((x, y))
        steps += 1

        # Плавные изменения направления
        if random.random() < 0.05 and steps > 20:
            if direction == 0:
                if random.random() < 0.5:
                    direction = 1  # поворот вниз
                else:
                    direction = 3  # вверх
            elif direction == 1:
                direction = 0
            elif direction == 3:
                direction = 0

        # Движение
        if direction == 0: x += 1
        elif direction == 1: y += 1
        elif direction == 2: x -= 1
        elif direction == 3: y -= 1

        # Если упёрлись в воду — поворачиваем
        if not (0 <= x < MAP_W and 0 <= y < MAP_H):
            break
        if y < 5 or y > MAP_H - 5:
            direction = 0

    return rail

world_map = generate_map()
rail_path = generate_rail()

# Проверяем/строим рельсы на карте
for (rx, ry) in rail_path:
    if 0 <= rx < MAP_W and 0 <= ry < MAP_H:
        if world_map[ry][rx] == T_WATER:
            world_map[ry][rx] = T_RAIL  # мост
        else:
            world_map[ry][rx] = T_RAIL

# ==================== СТАНЦИИ ====================
stations = []
for i in range(10, len(rail_path) - 10, 25):
    rx, ry = rail_path[i]
    stations.append((rx, ry, f"Ст. {len(stations) + 1}"))

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self, rail):
        self.rail = rail
        self.rail_idx = 0.0      # позиция вдоль рельсы
        self.sp = 0.0            # скорость (тайлы/сек)
        self.th = 0
        self.br = False
        self.shake = 0.0
        self.click_t = 0.0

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

        # Двигаемся по рельсе
        self.rail_idx += self.sp * dt

        if self.rail_idx < 0:
            self.rail_idx = 0
            self.sp = 0
        if self.rail_idx >= len(self.rail) - 1:
            self.rail_idx = len(self.rail) - 1
            self.sp = 0

        self.shake = min(1.0, abs(self.sp) / MAX_FWD) * 2.0

        # Стук колёс
        if abs(self.sp) > 0.5:
            self.click_t += dt
            if self.click_t >= max(0.15, 0.6 - abs(self.sp) * 0.01):
                if WS:
                    try: winsound.Beep(85, 25)
                    except: pass
                self.click_t = 0
        else:
            self.click_t = 0

    def get_pos(self):
        """Позиция поезда в тайлах (float)"""
        i = int(self.rail_idx)
        if i >= len(self.rail) - 1:
            return self.rail[-1]
        t = self.rail_idx - i
        x1, y1 = self.rail[i]
        x2, y2 = self.rail[i + 1]
        return (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)

    def get_angle(self):
        """Направление поезда"""
        i = int(self.rail_idx)
        if i >= len(self.rail) - 1:
            return 0
        x1, y1 = self.rail[i]
        x2, y2 = self.rail[i + 1]
        return math.atan2(y2 - y1, x2 - x1)

# ==================== ОТРИСОВКА ====================
def draw_tile(surface, tile, x, y, size):
    if tile == T_GRASS:
        pygame.draw.rect(surface, COL_GRASS, (x, y, size, size))
        # трава — пятнышки
        r = random.Random(x * 31 + y * 17)
        for _ in range(3):
            px = x + r.randint(2, size - 4)
            py = y + r.randint(2, size - 4)
            pygame.draw.circle(surface, (80, 135, 70), (px, py), 2)
    elif tile == T_FOREST:
        pygame.draw.rect(surface, COL_GRASS, (x, y, size, size))
        pygame.draw.circle(surface, COL_FOREST, (x + size // 2, y + size // 2), size // 2)
        pygame.draw.circle(surface, (20, 70, 30), (x + size // 2, y + size // 2), size // 3)
    elif tile == T_WATER:
        pygame.draw.rect(surface, COL_WATER, (x, y, size, size))
        pygame.draw.line(surface, (100, 170, 230), (x, y + size // 2), (x + size // 2, y + size // 2), 1)
        pygame.draw.line(surface, (40, 100, 170), (x + size // 2, y + size // 2), (x + size, y + size // 2), 1)
    elif tile == T_MOUNTAIN:
        pygame.draw.rect(surface, COL_GRASS, (x, y, size, size))
        pts = [(x + size // 2, y + 4),
               (x + 4, y + size - 4),
               (x + size - 4, y + size - 4)]
        pygame.draw.polygon(surface, COL_MOUNT, pts)
        pygame.draw.polygon(surface, (230, 235, 240),
                            [(x + size // 2, y + 4),
                             (x + size // 2 - 5, y + 14),
                             (x + size // 2 + 5, y + 14)])
    elif tile == T_SAND:
        pygame.draw.rect(surface, COL_SAND, (x, y, size, size))
    elif tile == T_RAIL:
        pygame.draw.rect(surface, COL_GRASS, (x, y, size, size))
        pygame.draw.rect(surface, COL_SLEEPER, (x + 4, y + size // 2 - 2, size - 8, 4))
        pygame.draw.line(surface, COL_RAIL, (x, y + size // 2 - 4), (x + size, y + size // 2 - 4), 2)
        pygame.draw.line(surface, COL_RAIL, (x, y + size // 2 + 4), (x + size, y + size // 2 + 4), 2)

def draw_world(surface, cam_x, cam_y, zoom):
    """Рисует видимую область карты"""
    tile_size = int(TILE * zoom)
    start_x = max(0, int(cam_x // tile_size) - 2)
    start_y = max(0, int(cam_y // tile_size) - 2)
    end_x = min(MAP_W, int((cam_x + W) // tile_size) + 2)
    end_y = min(MAP_H, int((cam_y + H) // tile_size) + 2)

    for ty in range(start_y, end_y):
        for tx in range(start_x, end_x):
            tile = world_map[ty][tx]
            sx = int(tx * tile_size - cam_x)
            sy = int(ty * tile_size - cam_y)
            draw_tile(surface, tile, sx, sy, tile_size)

def draw_train_topdown(surface, tr, cam_x, cam_y, zoom):
    """Рисует ВЛ80 вид сверху"""
    px, py = tr.get_pos()
    angle = tr.get_angle()

    tile_size = TILE * zoom
    sx = px * tile_size - cam_x
    sy = py * tile_size - cam_y

    # Локомотив (прямоугольник повёрнутый)
    train_w = tile_size * 1.5
    train_h = tile_size * 0.6

    # Основа
    surf = pygame.Surface((int(train_w), int(train_h)), pygame.SRCALPHA)
    # Корпус
    pygame.draw.rect(surf, COL_VL80, (0, 0, int(train_w), int(train_h)), border_radius=4)
    pygame.draw.rect(surf, COL_VL80_DARK, (0, 0, int(train_w), int(train_h)), 2, border_radius=4)
    # Красная полоса
    pygame.draw.rect(surf, COL_RED, (train_w * 0.7, 0, train_w * 0.1, train_h))
    # Жёлтая
    pygame.draw.rect(surf, COL_YELLOW, (train_w * 0.7, train_h * 0.6, train_w * 0.1, train_h * 0.2))
    # Фары
    pygame.draw.circle(surf, (255, 240, 150), (int(train_w * 0.08), int(train_h * 0.25)), 3)
    pygame.draw.circle(surf, (255, 240, 150), (int(train_w * 0.08), int(train_h * 0.75)), 3)
    # Окна кабины
    pygame.draw.rect(surf, (150, 200, 230), (int(train_w * 0.1), int(train_h * 0.2),
                                             int(train_w * 0.15), int(train_h * 0.6)))

    # Поворот по углу
    rotated = pygame.transform.rotate(surf, -math.degrees(angle))
    rect = rotated.get_rect(center=(int(sx), int(sy)))
    surface.blit(rotated, rect)

    # Дым/искры при скорости
    if abs(tr.sp) > 2:
        for _ in range(2):
            dx = random.randint(-20, 20)
            dy = random.randint(-20, 20)
            pygame.draw.circle(surface, (200, 200, 200),
                               (int(sx) + dx, int(sy) + dy),
                               random.randint(1, 3))

def draw_hud(surface, tr):
    kmh = abs(tr.sp) * 10  # условный масштаб
    t = f_bg.render(f"{kmh:5.1f} км/ч", True, (255, 255, 255))
    bg = pygame.Surface((t.get_width() + 30, t.get_height() + 10), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    surface.blit(bg, (W // 2 - t.get_width() // 2 - 15, 8))
    surface.blit(t, (W // 2 - t.get_width() // 2, 12))

    # Позиция
    px, py = tr.get_pos()
    pos_txt = f_sm.render(f"X: {px:.0f}  Y: {py:.0f}  |  След. станция: {get_next_station(px, py)}", True, (240, 240, 240))
    surface.blit(pos_txt, (20, H - 30))

    help_t = f_sm.render(
        "W — вперёд | S — назад | Space — тормоз | H — гудок | +/- — зум | Esc — выход",
        True, (240, 240, 240))
    surface.blit(help_t, (W - help_t.get_width() - 20, H - 30))

def get_next_station(px, py):
    best = None
    best_d = 1e9
    for sx, sy, name in stations:
        d = (sx - px) ** 2 + (sy - py) ** 2
        if 0 < d < best_d:
            best_d = d
            best = name
    return best or "—"

# ==================== ЗВУКИ ====================
def horn():
    if WS:
        try:
            winsound.Beep(220, 200)
            winsound.Beep(330, 200)
            winsound.Beep(220, 400)
        except: pass

# ==================== ГЛАВНЫЙ ЦИКЛ ====================
def main():
    tr = Train(rail_path)
    run = True
    last = pygame.time.get_ticks() / 1000.0

    # Камера следует за поездом
    cam_x, cam_y = 0, 0
    zoom = 1.0

    while run:
        now = pygame.time.get_ticks() / 1000.0
        dt = min(0.1, now - last)
        last = now

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                run = False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE: run = False
                if e.key == pygame.K_h: horn()
                if e.key in (pygame.K_EQUALS, pygame.K_PLUS): zoom *= 1.1
                if e.key == pygame.K_MINUS: zoom /= 1.1
            if e.type == pygame.MOUSEWHEEL:
                zoom *= 1 + e.y * 0.1
                zoom = max(0.4, min(3.0, zoom))

        keys = pygame.key.get_pressed()
        tr.th = 1 if keys[pygame.K_w] else (-1 if keys[pygame.K_s] else 0)
        tr.br = keys[pygame.K_SPACE]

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
        draw_train_topdown(scr, tr, cam_x, cam_y, zoom)
        draw_hud(scr, tr)

        pygame.display.flip()
        clk.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
