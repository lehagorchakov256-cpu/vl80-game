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

# Физика (реалистично, как в Train Company)
MAX_FWD = 28.0
MAX_BACK = 6.0
ACCEL = 0.06
BRAKE = 0.18
FRIC = 0.01

WORLD_LEN = 80000
SEG = 40
TRAIN_LEN = 6  # длина поезда в "сегментах"

# Цвета
SKY_TOP = (120, 170, 225)
SKY_BOT = (215, 235, 250)
GROUND_FAR = (70, 120, 60)
GROUND_NEAR = (50, 95, 40)
FOG = (200, 215, 230)
VL80_GREEN = (38, 92, 48)
VL80_RED = (200, 45, 40)
VL80_YELLOW = (230, 200, 50)
CAB_PANEL = (105, 115, 100)
CAB_DARK = (70, 78, 68)

pygame.init()
scr = pygame.display.set_mode((W, H))
pygame.display.set_caption("ВЛ80-1946 — Train Company Style")
clk = pygame.time.Clock()
f_sm = pygame.font.SysFont("Arial", 14)
f_md = pygame.font.SysFont("Arial", 18, bold=True)
f_bg = pygame.font.SysFont("Arial", 28, bold=True)

# ==================== ГЕНЕРАЦИЯ МИРА ====================
random.seed(1946)
terr = [random.choice([0, 0, 1, 1, 2, 2, 3]) for _ in range(WORLD_LEN // SEG + 200)]

# деревья: (мировой X, смещение, высота)
trees = []
for i, t in enumerate(terr):
    if t == 0:
        for _ in range(random.randint(3, 7)):
            trees.append((i * SEG + random.randint(0, SEG),
                          random.choice([-1, 1]) * random.randint(8, 30),
                          random.randint(60, 140)))

# столбы ЛЭП
poles = [(i * SEG * 4, 7) for i in range(len(terr) // 4)]

# станции (мировой X, имя)
stations = []
for i in range(5, len(terr) - 5, 12):
    stations.append((i * SEG, f"Станция {len(stations) + 1}"))

# ==================== ЗВУКИ (процедурные) ====================
def beep(freq, dur_ms, vol=None):
    if WS:
        try:
            winsound.Beep(int(freq), int(dur_ms))
        except Exception:
            pass

def play_horn():
    """Двухтональный гудок с эхом (как ВЛ80)"""
    if WS:
        try:
            # основной тон
            winsound.Beep(220, 300)
            winsound.Beep(330, 200)
            winsound.Beep(220, 400)
            # эхо (тише)
            winsound.Beep(180, 200)
            winsound.Beep(280, 200)
            winsound.Beep(180, 400)
        except Exception:
            pass

class TrainAudio:
    """Процедурный стук колёс и гул"""
    def __init__(self):
        self.click_t = 0.0
        self.rail_t = 0.0
        self.hum_t = 0.0

    def update(self, dt, speed):
        """Обновляет таймеры звуков"""
        if abs(speed) < 0.5:
            return

        # Стук колёс (тук-тук) — зависит от скорости
        self.click_t += dt
        interval = max(0.12, 0.55 - abs(speed) * 0.012)
        if self.click_t >= interval:
            # Первый стук
            beep(85, 25)
            self.click_t = 0
            # Второй стук через 40 мс
            time.sleep(0.04)
            beep(70, 25)

        # Гул двигателя (низкий)
        self.hum_t += dt
        if self.hum_t >= 0.8:
            beep(55, 40)
            self.hum_t = 0

    def on_brake(self):
        """Звук тормоза"""
        beep(400, 120)

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self):
        self.x = 0.0
        self.sp = 0.0
        self.th = 0
        self.br = False
        self.dist = 0.0
        self.audio = TrainAudio()
        self.shake = 0.0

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

        self.x = max(0, min(WORLD_LEN, self.x + self.sp * dt * 60))
        self.dist += abs(self.sp * dt * 60)
        self.shake = min(1.0, abs(self.sp) / MAX_FWD) * 2.0

        self.audio.update(dt, self.sp)

# ==================== ОТРИСОВКА МИРА (вид сверху-сбоку) ====================
def draw_sky(s):
    for y in range(H):
        t = y / H
        s.fill((int(120 + 95 * t), int(170 + 65 * t), int(225 + 25 * t)), (0, y, W, 1))

def draw_world(s, cam_x):
    """Вид как в Train Company: сверху-сбоку, камера позади поезда"""
    cx = W // 2
    # горизонт
    hz = int(H * 0.4)

    # земля (градиент)
    for i in range(0, H - hz, 20):
        t = i / (H - hz)
        col = (int(70 - 20*t), int(120 - 25*t), int(60 - 20*t))
        s.fill(col, (0, hz + i, W, 20))

    # рельсы (сверху-сбоку: уходящие в перспективу)
    for i in range(60):
        seg_i = int(cam_x // 3) + i
        dz = seg_i * 3 - cam_x
        if dz < 2:
            continue
        sc = 1.0 / (1 + dz * 0.05)
        y = hz + 20 + (H - hz - 20) * (1 - sc)
        w = int(30 + 600 * sc)
        h = max(1, int(3 + 30 * sc))
        x = cx - w // 2
        if 0 <= y < H:
            pygame.draw.rect(s, (100, 70, 40), (x, int(y), w, h))

    # две рельсы
    pygame.draw.line(s, (160, 160, 165), (cx - 10, hz + 20), (cx - 100, H), 6)
    pygame.draw.line(s, (160, 160, 165), (cx + 10, hz + 20), (cx + 100, H), 6)

    # горы
    for i in range(int(cam_x // SEG), min(len(terr), int(cam_x // SEG) + 40)):
        if terr[i] == 1:
            dz = i * SEG - cam_x
            if 5 < dz < 2000:
                sc = 1.0 / (1 + dz * 0.01)
                h_px = int(200 * sc * 4)
                w_px = int(SEG * sc * 5)
                if h_px > 5:
                    pts = [(cx - w_px, hz + 5), (cx, hz + 5 - h_px), (cx + w_px, hz + 5)]
                    pygame.draw.polygon(s, (120, 130, 145), pts)
                    if h_px > 40:
                        snow = [(cx, hz + 5 - h_px),
                                (cx - w_px // 3, hz + 5 - h_px * 0.7),
                                (cx + w_px // 3, hz + 5 - h_px * 0.7)]
                        pygame.draw.polygon(s, (235, 240, 245), snow)

    # реки
    for i in range(int(cam_x // SEG), min(len(terr), int(cam_x // SEG) + 20)):
        if terr[i] == 2:
            dz = i * SEG - cam_x
            if 5 < dz < 1500:
                sc = 1.0 / (1 + dz * 0.02)
                y = hz + 30 + (H - hz - 30) * (1 - sc)
                w = int(W * 0.4 + 700 * sc)
                h = max(4, int(60 * sc))
                x = cx - w // 2
                pygame.draw.ellipse(s, (70, 140, 200), (x, int(y), w, h))
                pygame.draw.ellipse(s, (150, 200, 240),
                                    (x + w // 4, int(y + h * 0.2),
                                     w // 2, max(1, h // 3)))

    # деревья
    for wx, off, hgt in trees:
        dz = wx - cam_x
        if dz < 5 or dz > 1200:
            continue
        sc = 1.0 / (1 + dz * 0.03)
        sx = cx + int(off * sc * 120)
        by = hz + 30 + int((H - hz - 30) * (1 - sc))
        th = int(hgt * sc * 1.5)
        cr = max(2, int(hgt * sc * 0.8))
        if th > 2:
            pygame.draw.rect(s, (85, 55, 35), (sx - 2, by - th, 4, th))
            pygame.draw.circle(s, (40, 105, 45), (sx, by - th - cr // 2), cr)

    # столбы ЛЭП
    for wx, off in poles:
        dz = wx - cam_x
        if dz < 5 or dz > 1200:
            continue
        sc = 1.0 / (1 + dz * 0.04)
        sx = cx + int(off * sc * 100)
        by = hz + 30 + int((H - hz - 30) * (1 - sc))
        ph = int(180 * sc)
        if ph > 5:
            pygame.draw.rect(s, (90, 90, 90), (sx - 2, by - ph, 4, ph))
            pygame.draw.line(s, (90, 90, 90),
                             (sx - int(20 * sc), by - ph + int(10 * sc)),
                             (sx + int(20 * sc), by - ph + int(10 * sc)), 2)

    # станции
    for wx, name in stations:
        dz = wx - cam_x
        if 20 < dz < 800:
            sc = 1.0 / (1 + dz * 0.04)
            sx = cx + int(80 * sc)  # станция справа от путей
            by = hz + 30 + int((H - hz - 30) * (1 - sc))
            # дом
            sw = int(120 * sc)
            sh = int(60 * sc)
            pygame.draw.rect(s, (180, 170, 150), (sx - sw // 2, by - sh, sw, sh))
            pygame.draw.polygon(s, (150, 60, 50),
                                [(sx - sw // 2, by - sh),
                                 (sx, by - sh - int(20 * sc)),
                                 (sx + sw // 2, by - sh)])
            # платформа
            pygame.draw.rect(s, (160, 160, 160),
                             (sx - sw // 2 - 10, by, sw + 20, max(2, int(6 * sc))))

# ==================== ПОЕЗД (вид сверху-сбоку) ====================
def draw_train_side(s, tr, cam_x):
    """Рисуем ВЛ80 вид сбоку — как в Train Company"""
    cx = W // 2
    hz = int(H * 0.4)

    # Позиция локомотива на экране
    dz = tr.x - cam_x
    sc = 1.0 / (1 + dz * 0.04)
    base_y = hz + 30 + (H - hz - 30) * (1 - sc)
    train_h = int(70 * sc * 2)
    train_w = int(180 * sc * 2)
    tx = cx - train_w // 2
    ty = base_y - train_h

    if train_w < 5:
        return

    # === Корпус ===
    pygame.draw.rect(s, VL80_GREEN, (tx, ty, train_w, train_h))
    pygame.draw.rect(s, (25, 60, 30), (tx, ty, train_w, train_h), 3)

    # Крыша (серый)
    pygame.draw.rect(s, (60, 60, 60), (tx + train_w * 0.1, ty - train_h * 0.15,
                                       train_w * 0.8, train_h * 0.15))
    # Полоса красная
    pygame.draw.rect(s, VL80_RED, (tx, ty + train_h * 0.55,
                                   train_w, train_h * 0.15))
    # Полоса жёлтая
    pygame.draw.rect(s, VL80_YELLOW, (tx, ty + train_h * 0.7,
                                      train_w, train_h * 0.05))

    # Окна
    win_w = train_w * 0.1
    win_h = train_h * 0.25
    for i in range(3):
        wx = tx + train_w * 0.15 + i * train_w * 0.22
        pygame.draw.rect(s, (150, 200, 230), (wx, ty + train_h * 0.15, win_w, win_h))
        pygame.draw.rect(s, (20, 20, 20), (wx, ty + train_h * 0.15, win_w, win_h), 2)

    # Фары
    pygame.draw.circle(s, (255, 240, 150),
                       (tx + train_w * 0.05, ty + train_h * 0.5), max(3, int(train_h * 0.1)))
    pygame.draw.circle(s, (255, 240, 150),
                       (tx + train_w * 0.95, ty + train_h * 0.5), max(3, int(train_h * 0.1)))

    # Колёса (как у ВЛ80 — 6 осей)
    for i in range(6):
        wx = tx + train_w * 0.1 + i * train_w * 0.16
        pygame.draw.circle(s, (30, 30, 30),
                           (int(wx), int(ty + train_h * 0.9)), max(3, int(train_h * 0.12)))

    # Токоприёмник (на крыше)
    pygame.draw.line(s, (80, 80, 80),
                     (tx + train_w * 0.45, ty - train_h * 0.15),
                     (tx + train_w * 0.55, ty - train_h * 0.35), max(2, int(train_h * 0.03)))
    pygame.draw.line(s, (80, 80, 80),
                     (tx + train_w * 0.45, ty - train_h * 0.35),
                     (tx + train_w * 0.6, ty - train_h * 0.35), max(2, int(train_h * 0.03)))

    # Тряска
    if tr.shake > 0.3:
        shx = random.randint(-2, 2)
        shy = random.randint(-2, 2)
        # сдвиг всего
        # (в реальности рисуем с тряской — упрощённо)

def draw_hud(s, tr):
    kmh = abs(tr.sp) * 3.6
    t = f_bg.render(f"{kmh:5.1f} км/ч", True, (255, 255, 255))
    bg = pygame.Surface((t.get_width() + 30, t.get_height() + 10), pygame.SRCALPHA)
    bg.fill((0, 0, 0, 140))
    s.blit(bg, (W // 2 - t.get_width() // 2 - 15, 8))
    s.blit(t, (W // 2 - t.get_width() // 2, 12))

    pos = f_sm.render(
        f"Позиция: {tr.x/1000:.2f} км / {WORLD_LEN/1000:.0f} км   |   Пробег: {tr.dist/1000:.2f} км",
        True, (240, 240, 240))
    s.blit(pos, (20, H - 30))

    help_t = f_sm.render(
        "W — тяга вперёд  |  S — назад  |  Space — тормоз  |  H — гудок  |  Esc — выход",
        True, (240, 240, 240))
    s.blit(help_t, (W - help_t.get_width() - 20, H - 30))

def main():
    tr = Train()
    run = True
    last = pygame.time.get_ticks() / 1000.0

    while run:
        now = pygame.time.get_ticks() / 1000.0
        dt = min(0.1, now - last)
        last = now

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                run = False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    run = False
                if e.key == pygame.K_h:
                    play_horn()

        keys = pygame.key.get_pressed()
        tr.th = 1 if keys[pygame.K_w] else (-1 if keys[pygame.K_s] else 0)
        tr.br = keys[pygame.K_SPACE]

        tr.update(dt)

        draw_sky(scr)
        draw_world(scr, tr.x)
        draw_train_side(scr, tr, tr.x)
        draw_hud(scr, tr)

        pygame.display.flip()
        clk.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
