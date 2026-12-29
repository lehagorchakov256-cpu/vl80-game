import pygame
import sys
import math
import random
import array

# ==================== НАСТРОЙКИ ====================
WIDTH, HEIGHT = 1280, 720
FPS = 60

# Физика
MAX_SPEED_FWD = 25.0
MAX_SPEED_BACK = 8.0
ACCELERATION = 0.3
BRAKE_FORCE = 0.7
FRICTION = 0.08

# Мир
WORLD_LENGTH = 50000          # длина мира в "метрах"
SEGMENT_SIZE = 50             # размер одного участка рельсов
RAIL_HEIGHT = 1.0             # высота ж/д полотна над землёй
HORIZON_Y = int(HEIGHT * 0.48)

# Цвета
SKY_DAY_TOP = (100, 160, 230)
SKY_DAY_BOT = (200, 225, 245)
SKY_NIGHT_TOP = (10, 15, 40)
SKY_NIGHT_BOT = (30, 40, 70)
FOG_COLOR = (190, 210, 230)

# ==================== ИНИЦИАЛИЗАЦИЯ ====================
pygame.init()
pygame.mixer.pre_init(44100, -16, 1, 512)
try:
    pygame.mixer.init()
    MIXER_OK = True
except Exception:
    MIXER_OK = False

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("ВЛ80 — Открытый мир (первое лицо)")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 20, bold=True)
font_small = pygame.font.SysFont("Arial", 14)
font_big = pygame.font.SysFont("Arial", 30, bold=True)

# ==================== ГЕНЕРАЦИЯ ЗВУКОВ ====================
def make_sound(wave_func, duration=0.5, freq=440):
    """Генерирует звук как массив байтов для pygame.mixer"""
    sr = 44100
    n = int(sr * duration)
    buf = array.array('h')
    for i in range(n):
        t = i / sr
        val = wave_func(t, freq, duration)
        buf.append(int(max(-1, min(1, val)) * 32767))
    return pygame.mixer.Sound(buffer=buf.tobytes()) if MIXER_OK else None

def horn_wave(t, freq, dur):
    """Гудок: сумма двух частот с плавным затуханием"""
    env = min(1.0, t * 10) * min(1.0, (dur - t) * 6)
    return (math.sin(2 * math.pi * freq * t) * 0.6 +
            math.sin(2 * math.pi * (freq * 1.5) * t) * 0.3) * env

def click_wave(t, freq, dur):
    """Стук колёс: короткий щелчок"""
    env = math.exp(-t * 40)
    return math.sin(2 * math.pi * 90 * t) * env * 0.8

horn_sound = make_sound(horn_wave, 1.2, 220) if MIXER_OK else None
click_sound = make_sound(click_wave, 0.15, 90) if MIXER_OK else None

# ==================== ГЕНЕРАЦИЯ МИРА ====================
random.seed(42)

# Тип местности для каждого сегмента
# 0 = равнина/лес, 1 = горы, 2 = река/мост, 3 = поле
terrain = []
for i in range(WORLD_LENGTH // SEGMENT_SIZE + 100):
    r = random.random()
    if r < 0.45:
        terrain.append(0)  # лес
    elif r < 0.7:
        terrain.append(1)  # горы
    elif r < 0.85:
        terrain.append(2)  # река
    else:
        terrain.append(3)  # поле

# Деревья: (позиция в мире, сторона, высота)
trees = []
for i in range(len(terrain)):
    if terrain[i] == 0:
        for _ in range(random.randint(3, 7)):
            wx = i * SEGMENT_SIZE + random.randint(0, SEGMENT_SIZE)
            side = random.choice([-1, 1])
            offset = random.randint(8, 40)
            height = random.randint(60, 140)
            trees.append((wx, side * offset, height))

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self):
        self.x = 0.0              # позиция в мире (метры)
        self.speed = 0.0          # м/с
        self.throttle = 0
        self.braking = False
        self.distance = 0.0
        self.horn_timer = 0.0
        self.click_timer = 0.0
        self.cab_shake = 0.0

    def update(self, dt):
        # Газ / тормоз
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

        # Ограничения мира
        if self.x < 0:
            self.x = 0
            self.speed = 0
        if self.x > WORLD_LENGTH:
            self.x = WORLD_LENGTH
            self.speed = 0

        # Тряска кабины от скорости
        self.cab_shake = min(1.0, abs(self.speed) / MAX_SPEED_FWD) * 4

        # Стук колёс: каждые N метров
        if abs(self.speed) > 1 and click_sound:
            self.click_timer += dt
            interval = max(0.15, 0.6 - abs(self.speed) * 0.015)
            if self.click_timer >= interval:
                click_sound.set_volume(min(0.7, 0.2 + abs(self.speed) * 0.02))
                click_sound.play()
                self.click_timer = 0
        else:
            self.click_timer = 0

        # Гудок (по нажатию H)
        if self.horn_timer > 0:
            self.horn_timer -= dt

# ==================== ОТРИСОВКА МИРА ====================
def project_point(world_x, world_y, cam_x):
    """Перспективная проекция точки (упрощённая)"""
    dz = world_x - cam_x
    if dz <= 1:
        return None
    scale = 600.0 / dz
    sx = WIDTH // 2 + world_y * scale * 0.6
    sy = HORIZON_Y - world_y * scale * 0.5
    return (sx, sy, scale, dz)

def draw_sky(surface):
    """Рисует небо (градиент)"""
    for y in range(HORIZON_Y + 100):
        t = y / (HORIZON_Y + 100)
        col = (
            int(SKY_DAY_TOP[0] * (1 - t) + SKY_DAY_BOT[0] * t),
            int(SKY_DAY_TOP[1] * (1 - t) + SKY_DAY_BOT[1] * t),
            int(SKY_DAY_TOP[2] * (1 - t) + SKY_DAY_BOT[2] * t),
        )
        pygame.draw.line(surface, col, (0, y), (WIDTH, y))

def draw_ground(surface, cam_x):
    """Земля и рельсы под ногами"""
    # Земля
    pygame.draw.rect(surface, (60, 110, 50),
                     (0, HORIZON_Y, WIDTH, HEIGHT - HORIZON_Y))

    # Рельсы уходящие вдаль (две линии к горизонту)
    cx = WIDTH // 2
    pygame.draw.line(surface, (120, 120, 120), (cx - 6, HEIGHT),
                     (cx - 2, HORIZON_Y), 5)
    pygame.draw.line(surface, (120, 120, 120), (cx + 6, HEIGHT),
                     (cx + 2, HORIZON_Y), 5)

    # Шпалы (движутся навстречу)
    for i in range(30):
        seg_idx = int(cam_x // 5) + i
        dist = (seg_idx * 5 - cam_x)
        if dist < 1:
            continue
        scale = 600.0 / dist
        if scale < 0.05:
            continue
        y = HORIZON_Y + (HEIGHT - HORIZON_Y) * (1 / (1 + dist * 0.02))
        w = max(2, int(scale * 8))
        h = max(1, int(scale * 2))
        if 0 <= y < HEIGHT:
            pygame.draw.rect(surface, (110, 70, 40),
                             (cx - w // 2, int(y), w, h))

def draw_terrain_objects(surface, cam_x):
    """Деревья, горы, реки"""
    # Деревья
    for wx, offset, height in trees:
        dz = wx - cam_x
        if dz < 3 or dz > 1500:
            continue
        scale = 600.0 / dz
        sx = WIDTH // 2 + offset * scale * 0.6
        base_y = HORIZON_Y + (HEIGHT - HORIZON_Y) * (1 / (1 + dz * 0.015))
        h_px = height * scale * 0.15
        if h_px < 3:
            continue
        if h_px > 600:
            continue
        # Ствол
        trunk_w = max(2, int(scale * 2))
        pygame.draw.rect(surface, (80, 50, 30),
                         (int(sx - trunk_w // 2), int(base_y - h_px // 3),
                          trunk_w, int(h_px // 3)))
        # Крона
        crown_r = int(h_px // 2)
        crown_y = int(base_y - h_px * 0.7)
        pygame.draw.circle(surface, (30, 90, 30), (int(sx), crown_y), crown_r)

    # Горы (на горизонте, по типу местности)
    seg_idx = int(cam_x // SEGMENT_SIZE)
    for i in range(seg_idx, min(len(terrain), seg_idx + 30)):
        if terrain[i] == 1:
            wx = i * SEGMENT_SIZE
            dz = wx - cam_x
            if dz < 5 or dz > 1200:
                continue
            scale = 600.0 / dz
            sx = WIDTH // 2
            h_px = 200 * scale * 0.15
            w_px = SEGMENT_SIZE * scale * 0.3
            if h_px < 5:
                continue
            pts = [
                (sx - w_px // 2, HORIZON_Y),
                (sx, HORIZON_Y - h_px),
                (sx + w_px // 2, HORIZON_Y),
            ]
            pygame.draw.polygon(surface, (110, 120, 130), pts)
            # Снег на вершине
            if h_px > 40:
                snow_pts = [
                    (sx, HORIZON_Y - h_px),
                    (sx - w_px // 5, HORIZON_Y - h_px * 0.75),
                    (sx + w_px // 5, HORIZON_Y - h_px * 0.75),
                ]
                pygame.draw.polygon(surface, (230, 235, 240), snow_pts)

    # Реки (синие полосы поперёк)
    for i in range(seg_idx, min(len(terrain), seg_idx + 30)):
        if terrain[i] == 2:
            wx = i * SEGMENT_SIZE
            dz = wx - cam_x
            if dz < 5 or dz > 800:
                continue
            scale = 600.0 / dz
            rx = WIDTH // 2
            rw = int(SEGMENT_SIZE * scale * 0.3)
            rh = max(3, int(40 * scale * 0.05))
            ry = HORIZON_Y + (HEIGHT - HORIZON_Y) * (1 / (1 + dz * 0.015))
            if rw < 3:
                continue
            pygame.draw.ellipse(surface, (60, 130, 200),
                                (rx - rw // 2, int(ry), rw, rh))
            # Блик
            if rw > 20:
                pygame.draw.ellipse(surface, (150, 200, 240),
                                    (rx - rw // 3, int(ry + rh * 0.2),
                                     rw // 2, max(1, rh // 3)))

def draw_fog(surface):
    """Лёгкий туман у горизонта"""
    fog = pygame.Surface((WIDTH, 120), pygame.SRCALPHA)
    for y in range(120):
        alpha = int(120 * (1 - y / 120))
        pygame.draw.line(fog, (*FOG_COLOR, alpha), (0, y), (WIDTH, y))
    surface.blit(fog, (0, HORIZON_Y - 40))

# ==================== КАБИНА ВЛ80 ====================
def draw_cab(surface, train, dt):
    """Реалистичная кабина от первого лица"""
    # Тряска
    shake_x = random.uniform(-train.cab_shake, train.cab_shake)
    shake_y = random.uniform(-train.cab_shake, train.cab_shake)

    cx = WIDTH // 2 + shake_x
    cy = HEIGHT // 2 + shake_y

    # === Рамка кабины (тёмно-зелёный, как ВЛ80) ===
    frame_color = (25, 50, 35)
    frame_light = (40, 75, 50)
    frame_dark = (15, 30, 20)

    # Лобовое стекло (большое, с рамой)
    glass_l = (cx - 400, cy - 250)
    glass_r = (cx + 400, cy - 250)
    glass_w = 800
    glass_h = 360

    # Тёмная рамка вокруг стекла
    pygame.draw.rect(surface, frame_dark,
                     (glass_l[0] - 25, glass_l[1] - 25,
                      glass_w + 50, glass_h + 50))

    # Стекло (прозрачное — мир просвечивает)
    pygame.draw.rect(surface, frame_color,
                     (glass_l[0], glass_l[1], glass_w, glass_h))

    # Внутренняя часть рамки (само окно уже нарисовано миром)
    # Окно-дырка: заливаем прозрачным? Нет — рисуем мир был до. 
    # Поэтому перекрываем рамкой только по краям:
    # Верхняя часть (над окном)
    pygame.draw.rect(surface, frame_color,
                     (0, 0, WIDTH, glass_l[1] - 25))
    # Нижняя часть (приборная панель)
    pygame.draw.rect(surface, frame_color,
                     (0, glass_l[1] + glass_h + 25, WIDTH,
                      HEIGHT - (glass_l[1] + glass_h + 25)))
    # Левая стойка
    pygame.draw.rect(surface, frame_color,
                     (0, 0, glass_l[0] - 25, HEIGHT))
    # Правая стойка
    pygame.draw.rect(surface, frame_color,
                     (glass_r[0] + 25, 0, WIDTH - glass_r[0] - 25, HEIGHT))

    # Блик на стекле
    shine = pygame.Surface((glass_w, glass_h), pygame.SRCALPHA)
    pygame.draw.polygon(shine, (255, 255, 255, 25),
                        [(0, 0), (glass_w // 3, 0),
                         (0, glass_h // 3)])
    surface.blit(shine, (glass_l[0], glass_l[1]))

    # === Приборная панель ===
    panel_y = glass_l[1] + glass_h + 25
    pygame.draw.rect(surface, (20, 35, 25),
                     (0, panel_y, WIDTH, HEIGHT - panel_y))
    # Верхняя грань панели
    pygame.draw.rect(surface, (45, 80, 55),
                     (0, panel_y, WIDTH, 8))

    # Круглые приборы
    def draw_gauge(cx_g, cy_g, radius, value, max_val, label, unit):
        # Корпус
        pygame.draw.circle(surface, (10, 10, 10), (cx_g, cy_g), radius)
        pygame.draw.circle(surface, (80, 80, 80), (cx_g, cy_g), radius, 3)
        # Деления
        for a in range(-120, 121, 30):
            ang = math.radians(a - 90)
            x1 = cx_g + math.cos(ang) * (radius - 12)
            y1 = cy_g + math.sin(ang) * (radius - 12)
            x2 = cx_g + math.cos(ang) * (radius - 20)
            y2 = cy_g + math.sin(ang) * (radius - 20)
            pygame.draw.line(surface, (200, 200, 200),
                             (x1, y1), (x2, y2), 2)
        # Стрелка
        frac = max(0, min(1, value / max_val))
        ang = math.radians(-120 + frac * 240 - 90)
        x2 = cx_g + math.cos(ang) * (radius - 15)
        y2 = cy_g + math.sin(ang) * (radius - 15)
        pygame.draw.line(surface, (255, 60, 60),
                         (cx_g, cy_g), (x2, y2), 3)
        pygame.draw.circle(surface, (200, 200, 200), (cx_g, cy_g), 5)
        # Подпись
        lbl = font_small.render(label, True, (200, 200, 200))
        surface.blit(lbl, (cx_g - lbl.get_width() // 2, cy_g + radius + 5))
        # Значение
        val_txt = font_small.render(f"{value:.0f} {unit}", True, (200, 255, 200))
        surface.blit(val_txt, (cx_g - val_txt.get_width() // 2,
                               cy_g - radius - 22))

    speed_kmh = abs(train.speed) * 3.6 * 3  # условный масштаб
    draw_gauge(WIDTH // 2 - 200, panel_y + 90, 60,
               speed_kmh, 120, "СКОРОСТЬ", "км/ч")
    draw_gauge(WIDTH // 2, panel_y + 90, 60,
               abs(train.speed) * 10, 250, "ТОК", "А")
    draw_gauge(WIDTH // 2 + 200, panel_y + 90, 60,
               100 if train.braking else 0, 100, "ТОРМОЗ", "%")

    # === Рукоятка контроллера (справа) ===
    lever_x = WIDTH - 160
    lever_y = panel_y + 60
    # Основание
    pygame.draw.rect(surface, (40, 40, 40),
                     (lever_x - 15, lever_y - 10, 30, 140))
    # Позиция рукоятки
    lever_pos = train.throttle  # -1, 0, 1
    handle_y = lever_y + 60 - lever_pos * 40
    pygame.draw.rect(surface, (180, 60, 60),
                     (lever_x - 25, int(handle_y - 10), 50, 20))
    pygame.draw.rect(surface, (220, 220, 220),
                     (lever_x - 5, int(handle_y - 5), 10, 10))
    lbl = font_small.render("ТЯГА", True, (200, 200, 200))
    surface.blit(lbl, (lever_x - lbl.get_width() // 2, lever_y + 140))

    # === Тормозная рукоятка ===
    brake_x = WIDTH - 80
    pygame.draw.rect(surface, (40, 40, 40),
                     (brake_x - 15, lever_y - 10, 30, 140))
    brake_pos = 1 if train.braking else 0
    brake_y = lever_y + 120 - brake_pos * 50
    pygame.draw.rect(surface, (220, 180, 60),
                     (brake_x - 25, int(brake_y - 10), 50, 20))
    lbl = font_small.render("ТОРМОЗ", True, (200, 200, 200))
    surface.blit(lbl, (brake_x - lbl.get_width() // 2, lever_y + 140))

    # === Левая стойка с зеркалом/пультом ===
    pygame.draw.rect(surface, (30, 55, 40),
                     (0, glass_l[1] - 25, glass_l[0] - 25, HEIGHT))
    # Маленькое окно сбоку
    pygame.draw.rect(surface, (15, 30, 20),
                     (20, glass_l[1] + 40, 100, 140))
    # Ручка/поручень
    pygame.draw.line(surface, (150, 150, 150),
                     (40, glass_l[1] + 100), (40, glass_l[1] + 250), 5)
    pygame.draw.line(surface, (150, 150, 150),
                     (130, glass_l[1] + 100), (130, glass_l[1] + 250), 5)
    pygame.draw.line(surface, (150, 150, 150),
                     (40, glass_l[1] + 100), (130, glass_l[1] + 100), 5)
    pygame.draw.line(surface, (150, 150, 150),
                     (40, glass_l[1] + 250), (130, glass_l[1] + 250), 5)

    # === Козырёк сверху ===
    pygame.draw.polygon(surface, (20, 40, 25),
                        [(0, 0), (WIDTH, 0),
                         (WIDTH, 40), (0, 40)])
    # Плафон освещения
    pygame.draw.ellipse(surface, (255, 240, 180),
                        (WIDTH // 2 - 60, 10, 120, 25))
    glow = pygame.Surface((200, 100), pygame.SRCALPHA)
    pygame.draw.ellipse(glow, (255, 240, 180, 40),
                        (0, 0, 200, 100))
    surface.blit(glow, (WIDTH // 2 - 100, 0))

# ==================== HUD ====================
def draw_hud(surface, train):
    # Скорость вверху
    speed_kmh = abs(train.speed) * 3.6 * 3
    txt = font_big.render(f"{speed_kmh:5.1f} км/ч", True, (255, 255, 255))
    surface.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 15))

    # Позиция и пробег
    pos_txt = font_small.render(
        f"Позиция: {train.x/1000:.2f} км  |  Пробег: {train.distance/1000:.2f} км  |  Мир: {WORLD_LENGTH/1000:.0f} км",
        True, (220, 220, 220))
    surface.blit(pos_txt, (20, HEIGHT - 25))

    # Подсказка
    help_txt = font_small.render(
        "W — тяга вперёд  |  S — назад  |  Space — тормоз  |  H — гудок  |  Esc — выход",
        True, (220, 220, 220))
    surface.blit(help_txt, (WIDTH - help_txt.get_width() - 20, HEIGHT - 25))

# ==================== ГЛАВНЫЙ ЦИКЛ ====================
def main():
    train = Train()
    running = True
    last_time = pygame.time.get_ticks() / 1000.0

    while running:
        now = pygame.time.get_ticks() / 1000.0
        dt = now - last_time
        last_time = now

        # События
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_h:
                    if horn_sound:
                        horn_sound.set_volume(0.9)
                        horn_sound.play()

        # Ввод
        keys = pygame.key.get_pressed()
        train.throttle = 0
        if keys[pygame.K_w]:
            train.throttle = 1
        if keys[pygame.K_s]:
            train.throttle = -1
        train.braking = keys[pygame.K_SPACE]

        train.update(dt)

        # Отрисовка мира
        draw_sky(screen)
        draw_ground(screen, train.x)
        draw_terrain_objects(screen, train.x)
        draw_fog(screen)

        # Отрисовка кабины поверх мира
        draw_cab(screen, train, dt)

        # HUD
        draw_hud(screen, train)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
