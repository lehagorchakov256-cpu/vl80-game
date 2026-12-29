import pygame
import sys
import math
import random
import os

try:
    import winsound
    WINSOUND_OK = True
except ImportError:
    WINSOUND_OK = False

# ==================== НАСТРОЙКИ ====================
WIDTH, HEIGHT = 1280, 720
FPS = 60

# Физика (реалистичная, тяжёлый поезд)
MAX_SPEED_FWD = 22.0          # м/с (~80 км/ч)
MAX_SPEED_BACK = 5.0          # м/с (~18 км/ч)
ACCELERATION = 0.045          # очень плавный разгон
BRAKE_FORCE = 0.12            # плавное торможение
FRICTION = 0.008              # естественное замедление
KMH_FACTOR = 3.6

# Мир
WORLD_LENGTH = 80000
SEGMENT_SIZE = 60
HORIZON_Y = int(HEIGHT * 0.46)

# Цвета
SKY_TOP = (95, 155, 225)
SKY_BOT = (195, 220, 240)
GROUND_FAR = (70, 120, 60)
GROUND_NEAR = (55, 100, 45)
FOG_COLOR = (190, 210, 230)
VL80_GREEN = (38, 92, 48)
VL80_GREEN_DARK = (20, 55, 28)
VL80_RED = (200, 45, 40)
VL80_YELLOW = (230, 200, 50)
CAB_PANEL = (105, 115, 100)
CAB_PANEL_DARK = (70, 78, 68)

# ==================== ИНИЦИАЛИЗАЦИЯ ====================
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("ВЛ80-1946 — Симулятор (открытый мир)")
clock = pygame.time.Clock()
font_small = pygame.font.SysFont("Arial", 14)
font = pygame.font.SysFont("Arial", 18, bold=True)
font_big = pygame.font.SysFont("Arial", 28, bold=True)

# ==================== ЗВУК ЧЕРЕЗ WINSOUND ====================
def play_horn():
    """Гудок через встроенный winsound (Windows)"""
    if WINSOUND_OK:
        try:
            winsound.Beep(220, 250)
            winsound.Beep(330, 250)
            winsound.Beep(220, 500)
        except Exception:
            pass

def play_click():
    """Короткий стук колёс"""
    if WINSOUND_OK:
        try:
            winsound.Beep(90, 30)
        except Exception:
            pass

# ==================== ГЕНЕРАЦИЯ МИРА ====================
random.seed(1946)

terrain = []
for i in range(WORLD_LENGTH // SEGMENT_SIZE + 200):
    r = random.random()
    if r < 0.45:
        terrain.append(0)  # лес
    elif r < 0.70:
        terrain.append(1)  # горы
    elif r < 0.85:
        terrain.append(2)  # река
    else:
        terrain.append(3)  # поле

# Деревья: (мировая X, боковое смещение, высота, тип)
trees = []
for i in range(len(terrain)):
    if terrain[i] == 0:
        for _ in range(random.randint(4, 9)):
            wx = i * SEGMENT_SIZE + random.randint(0, SEGMENT_SIZE)
            side = random.choice([-1, 1])
            offset = random.randint(6, 35)
            height = random.randint(60, 160)
            trees.append((wx, side * offset, height))

# Столбы ЛЭП
poles = []
for i in range(0, len(terrain), 4):
    wx = i * SEGMENT_SIZE
    side = 1
    poles.append((wx, side * 7))

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self):
        self.x = 0.0
        self.speed = 0.0
        self.throttle = 0
        self.braking = False
        self.distance = 0.0
        self.click_timer = 0.0
        self.shake = 0.0

    def update(self, dt):
        if self.throttle > 0:
            self.speed = min(self.speed + ACCELERATION * dt * 60,
                             MAX_SPEED_FWD)
        elif self.throttle < 0:
            self.speed = max(self.speed - ACCELERATION * dt * 60,
                             -MAX_SPEED_BACK)
        elif self.braking:
            if self.speed > 0:
                self.speed = max(self.speed - BRAKE_FORCE * dt * 60, 0)
            elif self.speed < 0:
                self.speed = min(self.speed + BRAKE_FORCE * dt * 60, 0)
        else:
            if self.speed > 0:
                self.speed = max(self.speed - FRICTION * dt * 60, 0)
            elif self.speed < 0:
                self.speed = min(self.speed + FRICTION * dt * 60, 0)

        self.x += self.speed * dt * 60
        self.distance += abs(self.speed * dt * 60)

        if self.x < 0:
            self.x = 0
            self.speed = 0
        if self.x > WORLD_LENGTH:
            self.x = WORLD_LENGTH
            self.speed = 0

        self.shake = min(1.0, abs(self.speed) / MAX_SPEED_FWD) * 3.0

        # Стук колёс
        if abs(self.speed) > 1.5:
            self.click_timer += dt
            interval = max(0.25, 0.9 - abs(self.speed) * 0.025)
            if self.click_timer >= interval:
                play_click()
                self.click_timer = 0
        else:
            self.click_timer = 0

# ==================== ОТРИСОВКА МИРА ====================
def draw_sky(surface):
    for y in range(HORIZON_Y + 2):
        t = y / max(1, HORIZON_Y)
        col = (
            int(SKY_TOP[0] * (1 - t) + SKY_BOT[0] * t),
            int(SKY_TOP[1] * (1 - t) + SKY_BOT[1] * t),
            int(SKY_TOP[2] * (1 - t) + SKY_BOT[2] * t),
        )
        pygame.draw.line(surface, col, (0, y), (WIDTH, y))
    # Солнце
    pygame.draw.circle(surface, (255, 250, 220),
                       (WIDTH - 180, 90), 45)
    pygame.draw.circle(surface, (255, 255, 240),
                       (WIDTH - 180, 90), 30)

def draw_ground(surface, cam_x):
    # Земля (градиент от горизонта к низу)
    band_h = 30
    for i in range(0, HEIGHT - HORIZON_Y, band_h):
        t = i / (HEIGHT - HORIZON_Y)
        col = (
            int(GROUND_FAR[0] * (1 - t) + GROUND_NEAR[0] * t),
            int(GROUND_FAR[1] * (1 - t) + GROUND_NEAR[1] * t),
            int(GROUND_FAR[2] * (1 - t) + GROUND_NEAR[2] * t),
        )
        pygame.draw.rect(surface, col,
                         (0, HORIZON_Y + i, WIDTH, band_h))

    # Рельсы с перспективой (две линии от центра к низу)
    cx = WIDTH // 2
    # Насыпь под рельсами
    pygame.draw.polygon(surface, (120, 105, 90), [
        (cx - 20, HORIZON_Y + 20),
        (cx + 20, HORIZON_Y + 20),
        (WIDTH + 100, HEIGHT),
        (-100, HEIGHT),
    ])

    # Две рельсы (сходящиеся в точку на горизонте)
    rail_pts_l = [(cx - 4, HORIZON_Y + 20), (cx - 80, HEIGHT)]
    rail_pts_r = [(cx + 4, HORIZON_Y + 20), (cx + 80, HEIGHT)]
    pygame.draw.line(surface, (150, 150, 155),
                     rail_pts_l[0], rail_pts_l[1], 6)
    pygame.draw.line(surface, (150, 150, 155),
                     rail_pts_r[0], rail_pts_r[1], 6)
    # Блик
    pygame.draw.line(surface, (220, 220, 230),
                     rail_pts_l[0], rail_pts_l[1], 2)
    pygame.draw.line(surface, (220, 220, 230),
                     rail_pts_r[0], rail_pts_r[1], 2)

    # Шпалы (движутся навстречу)
    for i in range(60):
        seg = int(cam_x // 3) + i
        wx = seg * 3
        dz = wx - cam_x
        if dz < 2:
            continue
        scale = 1.0 / (1 + dz * 0.06)
        y = HORIZON_Y + 20 + (HEIGHT - HORIZON_Y - 20) * (1 - scale)
        w = int(40 + 500 * scale)
        h = max(1, int(3 + 25 * scale))
        x = cx - w // 2
        if 0 <= y < HEIGHT:
            pygame.draw.rect(surface, (95, 60, 35),
                             (x, int(y), w, h))

def draw_far_objects(surface, cam_x):
    """Горы, деревья, реки, столбы — по перспективе"""
    # Горы на горизонте
    for i in range(int(cam_x // SEGMENT_SIZE), 
                   min(len(terrain), int(cam_x // SEGMENT_SIZE) + 40)):
        if terrain[i] == 1:
            wx = i * SEGMENT_SIZE
            dz = wx - cam_x
            if dz < 5 or dz > 2500:
                continue
            scale = 1.0 / (1 + dz * 0.008)
            h = int(160 * scale * 4)
            if h < 5:
                continue
            w = int(SEGMENT_SIZE * scale * 6)
            cx = WIDTH // 2
            # Гора (треугольник)
            pts = [(cx - w, HORIZON_Y + 5),
                   (cx, HORIZON_Y + 5 - h),
                   (cx + w, HORIZON_Y + 5)]
            col = (int(100 + 40 * scale), int(110 + 30 * scale),
                   int(120 + 30 * scale))
            pygame.draw.polygon(surface, col, pts)
            # Снег
            if h > 30:
                snow = [
                    (cx, HORIZON_Y + 5 - h),
                    (cx - w // 4, HORIZON_Y + 5 - h * 0.7),
                    (cx + w // 4, HORIZON_Y + 5 - h * 0.7),
                ]
                pygame.draw.polygon(surface, (235, 240, 245), snow)

    # Реки / мосты (горизонтальная полоса на местности)
    for i in range(int(cam_x // SEGMENT_SIZE),
                   min(len(terrain), int(cam_x // SEGMENT_SIZE) + 20)):
        if terrain[i] == 2:
            wx = i * SEGMENT_SIZE
            dz = wx - cam_x
            if dz < 5 or dz > 1200:
                continue
            scale = 1.0 / (1 + dz * 0.02)
            y = HORIZON_Y + 30 + (HEIGHT - HORIZON_Y - 30) * (1 - scale)
            w = int(WIDTH * 0.5 + 800 * scale)
            h = max(4, int(60 * scale))
            x = WIDTH // 2 - w // 2
            # Вода
            pygame.draw.ellipse(surface, (70, 140, 200),
                                (x, int(y), w, h))
            # Блик
            pygame.draw.ellipse(surface, (150, 200, 240),
                                (x + w // 4, int(y + h * 0.2),
                                 w // 2, max(1, h // 3)))
            # Перила моста
            pygame.draw.line(surface, (130, 130, 130),
                             (x, int(y)), (x + w, int(y)), max(2, int(4 * scale)))
            # Стойки перил
            for j in range(8):
                px = x + w * j // 8
                pygame.draw.line(surface, (130, 130, 130),
                                 (px, int(y)),
                                 (px, int(y - 12 * scale)), max(1, int(2 * scale)))

    # Деревья (только впереди, по лесу)
    visible = [(wx, off, h) for (wx, off, h) in trees
               if 5 < wx - cam_x < 1400]
    visible.sort(key=lambda t: -t[0])  # дальние первыми
    for wx, offset, height in visible:
        dz = wx - cam_x
        if dz < 3:
            continue
        scale = 1.0 / (1 + dz * 0.03)
        cx = WIDTH // 2
        sx = cx + int(offset * scale * 120)
        base_y = HORIZON_Y + 30 + int((HEIGHT - HORIZON_Y - 30) * (1 - scale))
        trunk_h = int(height * scale * 1.5)
        crown_r = max(2, int(height * scale * 0.8))
        if trunk_h < 2:
            continue
        # Ствол
        pygame.draw.rect(surface, (85, 55, 35),
                         (sx - max(1, int(3 * scale)),
                          base_y - trunk_h,
                          max(2, int(6 * scale)), trunk_h))
        # Крона
        crown_y = base_y - trunk_h - crown_r // 2
        col = (int(25 + 30 * scale), int(85 + 40 * scale),
               int(30 + 20 * scale))
        pygame.draw.circle(surface, col, (sx, crown_y), crown_r)

    # Столбы ЛЭП
    for wx, offset in poles:
        dz = wx - cam_x
        if dz < 5 or dz > 900:
            continue
        scale = 1.0 / (1 + dz * 0.05)
        cx = WIDTH // 2
        sx = cx + int(offset * scale * 100)
        base_y = HORIZON_Y + 30 + int((HEIGHT - HORIZON_Y - 30) * (1 - scale))
        pole_h = int(180 * scale)
        if pole_h < 5:
            continue
        # Столб
        pygame.draw.rect(surface, (90, 90, 90),
                         (sx - max(1, int(2 * scale)),
                          base_y - pole_h,
                          max(2, int(4 * scale)), pole_h))
        # Перекладина
        pygame.draw.line(surface, (90, 90, 90),
                         (sx - int(30 * scale), base_y - pole_h + int(10 * scale)),
                         (sx + int(30 * scale), base_y - pole_h + int(10 * scale)),
                         max(2, int(3 * scale)))
        # Провода (тонкие линии к следующему столбу)
        pygame.draw.line(surface, (40, 40, 40),
                         (sx - int(25 * scale), base_y - pole_h + int(12 * scale)),
                         (cx - int(25 * scale * 0.5), base_y - pole_h + int(20 * scale)),
                         1)

def draw_fog(surface):
    fog = pygame.Surface((WIDTH, 150), pygame.SRCALPHA)
    for y in range(150):
        alpha = int(140 * (1 - y / 150))
        pygame.draw.line(fog, (*FOG_COLOR, alpha), (0, y), (WIDTH, y))
    surface.blit(fog, (0, HORIZON_Y - 60))

# ==================== КАБИНА ВЛ80 ====================
def draw_cab(surface, train):
    """Кабина от первого лица — стекло прозрачное, мир виден"""
    shx = random.uniform(-train.shake, train.shake) if train.shake > 0.3 else 0
    shy = random.uniform(-train.shake, train.shake) if train.shake > 0.3 else 0
    ox, oy = int(shx), int(shy)

    # Размеры окна (лобовое стекло)
    glass_x = 100 + ox
    glass_y = 60 + oy
    glass_w = WIDTH - 200
    glass_h = int(HEIGHT * 0.44)

    # === Рамка вокруг стекла (зелёный ВЛ80) ===
    # Верхняя часть (козырёк)
    pygame.draw.rect(surface, VL80_GREEN_DARK,
                     (0, 0, WIDTH, glass_y))
    # Нижняя (переход в панель)
    pygame.draw.rect(surface, VL80_GREEN_DARK,
                     (0, glass_y + glass_h, WIDTH,
                      HEIGHT - glass_y - glass_h))
    # Левая стойка
    pygame.draw.rect(surface, VL80_GREEN_DARK,
                     (0, glass_y, glass_x, glass_h))
    # Правая стойка
    pygame.draw.rect(surface, VL80_GREEN_DARK,
                     (glass_x + glass_w, glass_y,
                      WIDTH - (glass_x + glass_w), glass_h))

    # Зелёная обводка окна
    pygame.draw.rect(surface, VL80_GREEN,
                     (glass_x - 12, glass_y - 12,
                      glass_w + 24, glass_h + 24), 10)

    # Стекло — лёгкий блик (мир остаётся видимым)
    shine = pygame.Surface((glass_w, glass_h), pygame.SRCALPHA)
    pygame.draw.polygon(shine, (255, 255, 255, 18), [
        (0, 0), (glass_w // 3, 0),
        (glass_w // 3 - 100, glass_h),
        (0, glass_h),
    ])
    surface.blit(shine, (glass_x, glass_y))

    # Дворники (две чёрные полоски)
    wipe_y = glass_y + glass_h - 40
    pygame.draw.line(surface, (20, 20, 20),
                     (glass_x + glass_w // 2 - 100, wipe_y),
                     (glass_x + glass_w // 2 - 20, glass_y + 40), 4)
    pygame.draw.line(surface, (20, 20, 20),
                     (glass_x + glass_w // 2 + 20, wipe_y),
                     (glass_x + glass_w // 2 + 100, glass_y + 40), 4)

    # === Боковые окна (левое и правое) ===
    # Левое окно
    side_l = pygame.Rect(0, glass_y + 20, glass_x - 20, glass_h - 60)
    pygame.draw.rect(surface, (15, 25, 20), side_l)
    pygame.draw.rect(surface, VL80_GREEN, side_l, 4)
    # Правое окно
    side_r = pygame.Rect(glass_x + glass_w + 20, glass_y + 20,
                         WIDTH - glass_x - glass_w - 20, glass_h - 60)
    pygame.draw.rect(surface, (15, 25, 20), side_r)
    pygame.draw.rect(surface, VL80_GREEN, side_r, 4)

    # === ПРИБОРНАЯ ПАНЕЛЬ (нижняя часть) ===
    panel_top = glass_y + glass_h + 10
    panel_h = HEIGHT - panel_top
    # Основание панели — серо-зелёная
    pygame.draw.rect(surface, CAB_PANEL,
                     (0, panel_top, WIDTH, panel_h))
    # Верхняя грань панели (блик)
    pygame.draw.rect(surface, (140, 150, 130),
                     (0, panel_top, WIDTH, 6))
    # Тёмная тень под панелью
    pygame.draw.rect(surface, CAB_PANEL_DARK,
                     (0, panel_top + 6, WIDTH, 10))

    # === Круглые приборы (как на фото) ===
    def draw_gauge(cx_g, cy_g, radius, value, max_val, label, unit):
        # Корпус
        pygame.draw.circle(surface, (25, 25, 25), (cx_g, cy_g), radius)
        pygame.draw.circle(surface, (180, 180, 170), (cx_g, cy_g), radius - 2)
        pygame.draw.circle(surface, (240, 240, 235), (cx_g, cy_g), radius - 6)
        # Деления
        for a in range(-120, 121, 30):
            ang = math.radians(a - 90)
            x1 = cx_g + math.cos(ang) * (radius - 14)
            y1 = cy_g + math.sin(ang) * (radius - 14)
            x2 = cx_g + math.cos(ang) * (radius - 22)
            y2 = cy_g + math.sin(ang) * (radius - 22)
            pygame.draw.line(surface, (40, 40, 40),
                             (x1, y1), (x2, y2), 2)
        # Красная зона (справа)
        ang1 = math.radians(60 - 90)
        ang2 = math.radians(120 - 90)
        pygame.draw.arc(surface, (200, 40, 40),
                        (cx_g - radius + 8, cy_g - radius + 8,
                         (radius - 8) * 2, (radius - 8) * 2),
                        ang1 + math.pi / 2, ang2 + math.pi / 2, 4)
        # Стрелка
        frac = max(0, min(1, value / max_val))
        ang = math.radians(-120 + frac * 240 - 90)
        x2 = cx_g + math.cos(ang) * (radius - 18)
        y2 = cy_g + math.sin(ang) * (radius - 18)
        pygame.draw.line(surface, (200, 40, 40),
                         (cx_g, cy_g), (x2, y2), 3)
        pygame.draw.circle(surface, (40, 40, 40), (cx_g, cy_g), 6)
        # Подпись под прибором
        lbl = font_small.render(label, True, (30, 30, 30))
        surface.blit(lbl, (cx_g - lbl.get_width() // 2,
                           cy_g + radius + 2))
        # Значение сверху
        val_txt = font_small.render(f"{value:.0f}", True, (255, 255, 255))
        surface.blit(val_txt, (cx_g - val_txt.get_width() // 2,
                               cy_g + radius + 18))

    speed_kmh = abs(train.speed) * KMH_FACTOR
    gy = panel_top + 70
    # Ряд 1 — большие приборы
    draw_gauge(WIDTH // 2 - 360, gy, 42, speed_kmh, 100, "СКОРОСТЬ", "км/ч")
    draw_gauge(WIDTH // 2 - 260, gy, 42, abs(train.speed) * 15, 300, "ТОК", "А")
    draw_gauge(WIDTH // 2 - 160, gy, 42, 100 if train.throttle > 0 else 0, 100, "ТЯГА", "%")
    draw_gauge(WIDTH // 2 - 60,  gy, 42, 100 if train.braking else 0, 100, "ТОРМОЗ", "%")
    # Ряд 2 — маленькие (давление, напряжение и т.д.)
    draw_gauge(WIDTH // 2 + 60,  gy, 28, 50, 100, "НАПР.", "кВ")
    draw_gauge(WIDTH // 2 + 130, gy, 28, 25, 50, "ТМ", "кгс")
    draw_gauge(WIDTH // 2 + 200, gy, 28, 40, 100, "ТЦ", "кгс")
    draw_gauge(WIDTH // 2 + 270, gy, 28, 10, 100, "МАСЛО", "кгс")

    # === Кнопки и тумблеры слева ===
    for i in range(4):
        for j in range(3):
            bx = 40 + i * 50
            by = panel_top + 40 + j * 50
            pygame.draw.circle(surface, (20, 20, 20), (bx, by), 14)
            color = (200, 50, 50) if (i + j) % 3 == 0 else (60, 60, 60)
            pygame.draw.circle(surface, color, (bx, by), 10)
            pygame.draw.circle(surface, (255, 255, 255), (bx - 3, by - 3), 3)

    # === Контроллер тяги (справа внизу) ===
    lever_x = WIDTH - 110
    lever_base_y = panel_top + 60
    # Основание
    pygame.draw.rect(surface, (50, 55, 45),
                     (lever_x - 40, lever_base_y, 80, 180))
    # Шкала
    for i, lbl_txt in enumerate(["-1", "0", "+1"]):
        yy = lever_base_y + 180 - i * 60
        t = font_small.render(lbl_txt, True, (200, 200, 200))
        surface.blit(t, (lever_x - 60, yy - 10))
    # Рукоятка
    handle_offset = -train.throttle * 45
    hy = lever_base_y + 90 + handle_offset
    pygame.draw.line(surface, (180, 180, 180),
                     (lever_x, lever_base_y + 180),
                     (lever_x, int(hy)), 6)
    pygame.draw.circle(surface, (200, 30, 30), (lever_x, int(hy)), 22)
    pygame.draw.circle(surface, (255, 100, 100), (lever_x - 5, int(hy) - 5), 8)
    lbl = font_small.render("ТЯГА", True, (255, 255, 255))
    surface.blit(lbl, (lever_x - lbl.get_width() // 2,
                       lever_base_y + 190))

    # === Тормозной кран (справа, красный, как на фото) ===
    brake_x = WIDTH - 220
    brake_y = panel_top + 40
    # Корпус крана
    pygame.draw.rect(surface, (150, 30, 25),
                     (brake_x - 15, brake_y, 30, 50))
    pygame.draw.rect(surface, (200, 40, 35),
                     (brake_x - 20, brake_y + 50, 40, 30))
    # Рукоятка
    if train.braking:
        ang = 45
        col = (255, 100, 100)
    else:
        ang = -45
        col = (150, 30, 25)
    # Поворот рукоятки
    pygame.draw.line(surface, col,
                     (brake_x, brake_y + 30),
                     (brake_x + int(40 * math.cos(math.radians(ang))),
                      brake_y + 30 - int(40 * math.sin(math.radians(ang)))),
                     10)
    lbl = font_small.render("ТОРМОЗ", True, (255, 255, 255))
    surface.blit(lbl, (brake_x - lbl.get_width() // 2, brake_y + 90))

    # === Левая стойка (пульт/поручень) ===
    pygame.draw.rect(surface, VL80_GREEN_DARK,
                     (0, glass_y, glass_x, glass_h))
    # Поручень
    pygame.draw.rect(surface, (160, 160, 160),
                     (30, glass_y + 100, 8, 250))
    pygame.draw.rect(surface, (160, 160, 160),
                     (70, glass_y + 100, 8, 250))
    pygame.draw.rect(surface, (160, 160, 160),
                     (30, glass_y + 100, 48, 8))
    pygame.draw.rect(surface, (160, 160, 160),
                     (30, glass_y + 342, 48, 8))

    # === Потолок / козырёк ===
    pygame.draw.rect(surface, (15, 35, 20),
                     (0, 0, WIDTH, 40))
    # Плафон
    pygame.draw.ellipse(surface, (255, 245, 200),
                        (WIDTH // 2 - 50, 10, 100, 18))

    # === Номер ВЛ80-1946 на панели ===
    label_txt = font.render("ВЛ80-1946", True, (255, 255, 255))
    lbl_bg = pygame.Rect(WIDTH // 2 - label_txt.get_width() // 2 - 10,
                         panel_top + 5,
                         label_txt.get_width() + 20, label_txt.get_height() + 6)
    pygame.draw.rect(surface, (30, 30, 30), lbl_bg)
    pygame.draw.rect(surface, VL80_RED, lbl_bg, 2)
    surface.blit(label_txt, (lbl_bg.x + 10, lbl_bg.y + 3))

# ==================== HUD ====================
def draw_hud(surface, train):
    # Скорость сверху
    speed_kmh = abs(train.speed) * KMH_FACTOR
    txt = font_big.render(f"{speed_kmh:5.1f} км/ч", True, (255, 255, 255))
    bg = pygame.Surface((txt.get_width() + 30, txt.get_height() + 10),
                        pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    surface.blit(bg, (WIDTH // 2 - txt.get_width() // 2 - 15, 8))
    surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 12))

    # Пробег
    pos_txt = font_small.render(
        f"Путь: {train.x/1000:.2f} км / {WORLD_LENGTH/1000:.0f} км   |   Пробег: {train.distance/1000:.2f} км",
        True, (240, 240, 240))
    bg2 = pygame.Surface((pos_txt.get_width() + 20, pos_txt.get_height() + 8),
                         pygame.SRCALPHA)
    bg2.fill((0, 0, 0, 140))
    surface.blit(bg2, (10, HEIGHT - 34))
    surface.blit(pos_txt, (20, HEIGHT - 30))

    # Подсказка
    help_txt = font_small.render(
        "W — тяга вперёд  |  S — назад  |  Space — тормоз  |  H — гудок  |  Esc — выход",
        True, (240, 240, 240))
    bg3 = pygame.Surface((help_txt.get_width() + 20, help_txt.get_height() + 8),
                         pygame.SRCALPHA)
    bg3.fill((0, 0, 0, 140))
    surface.blit(bg3, (WIDTH - help_txt.get_width() - 30, HEIGHT - 34))
    surface.blit(help_txt, (WIDTH - help_txt.get_width() - 20, HEIGHT - 30))

# ==================== ГЛАВНЫЙ ЦИКЛ ====================
def main():
    train = Train()
    running = True
    last_time = pygame.time.get_ticks() / 1000.0

    while running:
        now = pygame.time.get_ticks() / 1000.0
        dt = now - last_time
        last_time = now
        if dt > 0.1:
            dt = 0.1

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if
