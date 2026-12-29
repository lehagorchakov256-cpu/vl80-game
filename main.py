import pygame
import sys
import math
import random
import os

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

T_GRASS = 0
T_FOREST = 1
T_WATER = 2
T_MOUNTAIN = 3
T_SAND = 4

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
pygame.mixer.pre_init(44100, -16, 1, 512)
try:
    pygame.mixer.init()
    MIXER = True
except Exception:
    MIXER = False

scr = pygame.display.set_mode((W, H))
pygame.display.set_caption("ВЛ80 — Train Company + Кабина (V)")
clk = pygame.time.Clock()
f_sm = pygame.font.SysFont("Arial", 14)
f_bg = pygame.font.SysFont("Arial", 26, bold=True)

random.seed(1946)

# ==================== ЗАГРУЗКА ТЕКСТУР ====================
def load_img(name, size=None):
    if os.path.exists(name):
        try:
            img = pygame.image.load(name).convert_alpha()
            if size:
                img = pygame.transform.scale(img, size)
            return img
        except Exception:
            pass
    return None

# Твои текстуры (положи их рядом с main.py и назови так):
# vl80_green.png  - зелёный атлас (второй лист)
# vl80_interior.png - тёмный атлас интерьера
# vl80_gray.png   - серый атлас
# vl80_teal.png   - сине-зелёный атлас
vl80_green = load_img("vl80_green.png")
vl80_interior = load_img("vl80_interior.png")
vl80_gray = load_img("vl80_gray.png")
vl80_teal = load_img("vl80_teal.png")

# Звук гудка (если положишь horn.wav рядом)
horn_sound = None
if MIXER and os.path.exists("horn.wav"):
    try:
        horn_sound = pygame.mixer.Sound("horn.wav")
    except Exception:
        horn_sound = None

click_sound = None
if MIXER and os.path.exists("click.wav"):
    try:
        click_sound = pygame.mixer.Sound("click.wav")
    except Exception:
        click_sound = None

# ==================== КАРТА ====================
def generate_map():
    m = [[T_GRASS for _ in range(MAP_W)] for _ in range(MAP_H)]
    for _ in range(30):
        cx, cy = random.randint(0, MAP_W - 1), random.randint(0, MAP_H - 1)
        r = random.randint(8, 16)
        for y in range(max(0, cy - r), min(MAP_H, cy + r)):
            for x in range(max(0, cx - r), min(MAP_W, cx + r)):
                if (x - cx) ** 2 + (y - cy) ** 2 < r * r:
                    m[y][x] = T_FOREST
    for _ in range(10):
        cx, cy = random.randint(0, MAP_W - 1), random.randint(0, MAP_H - 1)
        r = random.randint(4, 8)
        for y in range(max(0, cy - r), min(MAP_H, cy + r)):
            for x in range(max(0, cx - r), min(MAP_W, cx + r)):
                if (x - cx) ** 2 + (y - cy) ** 2 < r * r:
                    m[y][x] = T_MOUNTAIN
    for _ in range(3):
        x = random.randint(20, MAP_W - 20)
        y = 0
        while y < MAP_H:
            m[y][x] = T_WATER
            if random.random() < 0.35:
                x = max(5, min(MAP_W - 5, x + random.choice([-1, 0, 1])))
            if random.random() < 0.5:
                if x + 1 < MAP_W: m[y][x + 1] = T_WATER
                if x - 1 >= 0: m[y][x - 1] = T_WATER
            y += 1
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

# ==================== РЕЛЬСЫ ====================
def generate_rail():
    rail = []
    x, y = 5.0, MAP_H / 2.0
    dx, dy = 1.0, 0.0
    for _ in range(1500):
        rail.append((x, y))
        if random.random() < 0.08:
            ang = random.uniform(-0.8, 0.8)
            ndx = dx * math.cos(ang) - dy * math.sin(ang)
            ndy = dx * math.sin(ang) + dy * math.cos(ang)
            ndx = max(0.5, ndx)
            L = math.hypot(ndx, ndy)
            dx, dy = ndx / L, ndy / L
        x += dx * 0.4
        y += dy * 0.4
        if x > MAP_W - 5 or y < 5 or y > MAP_H - 5:
            break
    return rail

rail_path = generate_rail()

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

        if abs(self.sp) > 0.8:
            self.click_t += dt
            interval = max(0.20, 0.80 - abs(self.sp) * 0.03)
            if self.click_t >= interval:
                self.play_click()
                self.click_t = 0
        else:
            self.click_t = 0

    def play_click(self):
        if click_sound:
            click_sound.set_volume(0.3)
            click_sound.play()
        elif WS:
            try:
                winsound.Beep(60, 40)
                winsound.Beep(50, 50)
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
    if horn_sound:
        horn_sound.set_volume(0.8)
        horn_sound.play()
    elif WS:
        try:
            winsound.Beep(200, 300)
            winsound.Beep(270, 200)
            winsound.Beep(200, 500)
        except:
            pass

# ==================== ОТРИСОВКА ====================
def draw_tile(surface, tile, sx, sy, size):
    if tile == T_GRASS:
        pygame.draw.rect(surface, COL_GRASS, (sx, sy, size, size))
    elif tile == T_FOREST:
        pygame.draw.rect(surface, COL_GRASS, (sx, sy, size, size))
        pygame.draw.circle(surface, COL_FOREST, (sx + size // 2, sy + size // 2), size // 2)
        pygame.draw.circle(surface, (20, 70, 30), (sx + size // 2, sy + size // 2), size // 3)
    elif tile == T_WATER:
        pygame.draw.rect(surface, COL_WATER, (sx, sy, size, size))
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

def draw_world(surface, cam_x, cam_y, zoom):
    tile_size = max(4, int(TILE * zoom))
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

def draw_rails(surface, cam_x, cam_y, zoom):
    tile_size = TILE * zoom
    for i in range(len(rail_path) - 1):
        x1, y1 = rail_path[i]
        x2, y2 = rail_path[i + 1]
        sx1 = x1 * tile_size - cam_x
        sy1 = y1 * tile_size - cam_y
        sx2 = x2 * tile_size - cam_x
        sy2 = y2 * tile_size - cam_y
        if (sx1 < -50 and sx2 < -50) or (sx1 > W + 50 and sx2 > W + 50):
            continue
        if (sy1 < -50 and sy2 < -50) or (sy1 > H + 50 and sy2 > H + 50):
            continue
        pygame.draw.line(surface, COL_SLEEPER,
                         (sx1, sy1), (sx2, sy2), max(4, int(6 * zoom)))
        pygame.draw.line(surface, COL_RAIL,
                         (sx1, sy1 - 2 * zoom), (sx2, sy2 - 2 * zoom), max(1, int(1.5 * zoom)))
        pygame.draw.line(surface, COL_RAIL,
                         (sx1, sy1 + 2 * zoom), (sx2, sy2 + 2 * zoom), max(1, int(1.5 * zoom)))

def draw_train(surface, tr, cam_x, cam_y, zoom):
    px, py = tr.get_pos()
    angle = tr.get_angle()
    tile_size = TILE * zoom
    sx = px * tile_size - cam_x
    sy = py * tile_size - cam_y
    if tr.shake > 0.3:
        sx += random.uniform(-tr.shake, tr.shake)
        sy += random.uniform(-tr.shake, tr.shake)

    tw = tile_size * 2.2
    th = tile_size * 0.9
    surf = pygame.Surface((max(4, int(tw)), max(4, int(th))), pygame.SRCALPHA)
    pygame.draw.rect(surf, COL_VL80, (0, 0, int(tw), int(th)), border_radius=4)
    pygame.draw.rect(surf, COL_VL80_DARK, (0, 0, int(tw), int(th)), 2, border_radius=4)
    pygame.draw.rect(surf, COL_RED, (tw * 0.75, 0, tw * 0.08, th))
    pygame.draw.rect(surf, COL_YELLOW, (tw * 0.75, th * 0.6, tw * 0.08, th * 0.2))
    pygame.draw.circle(surf, (255, 240, 150),
                       (int(tw * 0.06), int(th * 0.3)), max(2, int(th * 0.1)))
    pygame.draw.circle(surf, (255, 240, 150),
                       (int(tw * 0.06), int(th * 0.7)), max(2, int(th * 0.1)))
    pygame.draw.rect(surf, (150, 200, 230),
                     (int(tw * 0.08), int(th * 0.25), int(tw * 0.12), int(th * 0.5)))
    rotated = pygame.transform.rotate(surf, -math.degrees(angle))
    rect = rotated.get_rect(center=(int(sx), int(sy)))
    surface.blit(rotated, rect)

# ==================== ВИД ИЗ КАБИНЫ ====================
def draw_cab(surface, tr):
    # Верхняя и нижняя части
    pygame.draw.rect(surface, (20, 35, 25), (0, 0, W, 100))
    pygame.draw.rect(surface, (20, 35, 25), (0, H - 240, W, 240))
    # Боковые стойки
    pygame.draw.rect(surface, (20, 35, 25), (0, 0, 80, H))
    pygame.draw.rect(surface, (20, 35, 25), (W - 80, 0, 80, H))

    # Приборная панель
    pygame.draw.rect(surface, (70, 80, 70), (0, H - 240, W, 240))
    # Приборы (круглые)
    def gauge(cx, cy, r, val, mx, lbl):
        pygame.draw.circle(surface, (25, 25, 25), (cx, cy), r)
        pygame.draw.circle(surface, (180, 180, 170), (cx, cy), r - 2)
        pygame.draw.circle(surface, (240, 240, 235), (cx, cy), r - 6)
        ang = math.radians(-120 + max(0, min(1, val / mx)) * 240 - 90)
        pygame.draw.line(surface, (200, 40, 40), (cx, cy),
                         (cx + math.cos(ang) * (r - 18), cy + math.sin(ang) * (r - 18)), 3)
        pygame.draw.circle(surface, (40, 40, 40), (cx, cy), 6)
        t = f_sm.render(lbl, True, (30, 30, 30))
        surface.blit(t, (cx - t.get_width() // 2, cy + r + 2))

    gy = H - 150
    gauge(W // 2 - 300, gy, 40, abs(tr.sp) * 10, 100, "СКОР")
    gauge(W // 2 - 200, gy, 40, abs(tr.sp) * 15, 300, "ТОК")
    gauge(W // 2 - 100, gy, 40, 100 if tr.th > 0 else 0, 100, "ТЯГА")
    gauge(W // 2, gy, 40, 100 if tr.br else 0, 100, "ТОРМ")
    gauge(W // 2 + 100, gy, 40, 50, 100, "НАПР")

    # Рукоятка
    hx = W // 2 + 250
    hy = H - 150 - tr.th * 30
    pygame.draw.line(surface, (180, 180, 180), (hx, H - 100), (hx, int(hy)), 6)
    pygame.draw.circle(surface, (200, 30, 30), (hx, int(hy)), 18)

def draw_hud(surface, tr, cab_mode=False):
    kmh = abs(tr.sp) * 10
    t = f_bg.render(f"{kmh:5.1f} км/ч", True, (255, 255, 255))
    bg = pygame.Surface((t.get_width() + 30, t.get_height() + 10), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    surface.blit(bg, (W // 2 - t.get_width() // 2 - 15, 8))
    surface.blit(t, (W // 2 - t.get_width() // 2, 12))
    mode = "КАБИНА" if cab_mode else "КАРТА"
    mode_t = f_sm.render(mode, True, (240, 240, 200))
    surface.blit(mode_t, (20, 20))
    help_t = f_sm.render(
        "W/S — тяга | Space — тормоз | H — гудок | V — кабина/карта | колесо — зум | Esc",
        True, (240, 240, 240))
    surface.blit(help_t, (W - help_t.get_width() - 20, H - 30))

def main():
    tr = Train(rail_path)
    run = True
    last = pygame.time.get_ticks() / 1000.0
    cam_x, cam_y = 0.0, 0.0
    zoom = 1.0
    cab_mode = False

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
                if e.key == pygame.K_v: cab_mode = not cab_mode
            if e.type == pygame.MOUSEWHEEL:
                zoom *= 1 + e.y * 0.1
                zoom = max(0.5, min(2.5, zoom))

        keys = pygame.key.get_pressed()
        tr.th = 1 if keys[pygame.K_w] else (-1 if keys[pygame.K_s] else 0)
        tr.br = keys[pygame.K_SPACE]
        tr.update(dt)

        px, py = tr.get_pos()
        tile_size = TILE * zoom
        target_cam_x = px * tile_size - W // 2
        target_cam_y = py * tile_size - H // 2
        cam_x += (target_cam_x - cam_x) * 0.1
        cam_y += (target_cam_y - cam_y) * 0.1

        scr.fill((20, 20, 20))
        if cab_mode:
            draw_cab(scr, tr)
        else:
            draw_world(scr, cam_x, cam_y, zoom)
            draw_rails(scr, cam_x, cam_y, zoom)
            draw_train(scr, tr, cam_x, cam_y, zoom)
        draw_hud(scr, tr, cab_mode)

        pygame.display.flip()
        clk.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
