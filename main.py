import pygame
import sys
import os

# ==================== НАСТРОЙКИ ====================
WIDTH, HEIGHT = 1280, 720
FPS = 60

MAX_SPEED_FORWARD = 12.0
MAX_SPEED_BACK = 5.0
ACCELERATION = 0.15
BRAKE_FORCE = 0.35
FRICTION = 0.05

RAIL_Y = 560
TRAIN_W, TRAIN_H = 260, 90

BG_COLOR = (135, 206, 235)
GROUND_COLOR = (60, 100, 40)
RAIL_COLOR = (90, 90, 90)
SLEEPER_COLOR = (110, 70, 40)
UI_COLOR = (255, 255, 255)
UI_BG = (0, 0, 0, 160)

# ==================== ИНИЦИАЛИЗАЦИЯ ====================
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("ВЛ80 — Симулятор поезда")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Arial", 22, bold=True)
font_big = pygame.font.SysFont("Arial", 34, bold=True)

# ==================== ПОЕЗД ====================
class Train:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.speed = 0.0
        self.throttle = 0
        self.braking = False
        self.distance = 0.0

        if os.path.exists("vl80.png"):
            self.image = pygame.image.load("vl80.png").convert_alpha()
            self.image = pygame.transform.scale(self.image, (TRAIN_W, TRAIN_H))
            self.use_image = True
        else:
            self.use_image = False

    def update(self, dt):
        if self.throttle > 0:
            self.speed = min(self.speed + ACCELERATION, MAX_SPEED_FORWARD)
        elif self.throttle < 0:
            self.speed = max(self.speed - ACCELERATION, -MAX_SPEED_BACK)
        elif self.braking:
            if self.speed > 0:
                self.speed = max(self.speed - BRAKE_FORCE, 0)
            elif self.speed < 0:
                self.speed = min(self.speed + BRAKE_FORCE, 0)
        else:
            if self.speed > 0:
                self.speed = max(self.speed - FRICTION, 0)
            elif self.speed < 0:
                self.speed = min(self.speed + FRICTION, 0)

        self.x += self.speed
        self.distance += abs(self.speed)

        if self.x < 50:
            self.x = 50
            self.speed = 0
        if self.x > WIDTH - TRAIN_W - 50:
            self.x = WIDTH - TRAIN_W - 50
            self.speed = 0

    def draw(self, surface):
        if self.use_image:
            surface.blit(self.image, (self.x, self.y))
        else:
            self._draw_procedural(surface)

    def _draw_procedural(self, surface):
        x, y, w, h = self.x, self.y, TRAIN_W, TRAIN_H

        body = pygame.Rect(x, y + 15, w, h - 30)
        pygame.draw.rect(surface, (40, 110, 50), body, border_radius=12)
        pygame.draw.rect(surface, (25, 70, 30), body, 4, border_radius=12)

        roof = pygame.Rect(x + 20, y + 5, w - 40, 20)
        pygame.draw.rect(surface, (60, 60, 60), roof, border_radius=8)

        cab_w = 50
        cab_l = pygame.Rect(x + 15, y + 30, cab_w, 30)
        cab_r = pygame.Rect(x + w - cab_w - 15, y + 30, cab_w, 30)
        pygame.draw.rect(surface, (170, 220, 255), cab_l, border_radius=6)
        pygame.draw.rect(surface, (170, 220, 255), cab_r, border_radius=6)
        pygame.draw.rect(surface, (0, 0, 0), cab_l, 2, border_radius=6)
        pygame.draw.rect(surface, (0, 0, 0), cab_r, 2, border_radius=6)

        for dx in (-30, 20):
            door = pygame.Rect(x + w // 2 + dx, y + 25, 22, h - 40)
            pygame.draw.rect(surface, (30, 80, 40), door, border_radius=3)
            pygame.draw.rect(surface, (15, 50, 20), door, 2, border_radius=3)

        pygame.draw.circle(surface, (255, 240, 150), (int(x + 10), int(y + h - 15)), 8)
        pygame.draw.circle(surface, (255, 240, 150), (int(x + w - 10), int(y + h - 15)), 8)

        pygame.draw.arc(surface, (80, 80, 80),
                        (x + w // 2 - 30, y - 12, 60, 30),
                        0, 3.14, 3)

        wheel_y = y + h - 10
        for wx in range(int(x + 40), int(x + w - 30), 45):
            pygame.draw.circle(surface, (30, 30, 30), (wx, int(wheel_y)), 12)
            pygame.draw.circle(surface, (120, 120, 120), (wx, int(wheel_y)), 6)

# ==================== ФОН ====================
def draw_scene(surface, distance):
    surface.fill(BG_COLOR)

    mountain_shift = -(distance * 0.2) % 400
    for i in range(-1, 5):
        mx = i * 400 + mountain_shift
        pygame.draw.polygon(surface, (100, 130, 110),
                            [(mx, 400), (mx + 150, 250), (mx + 300, 400)])

    pygame.draw.rect(surface, GROUND_COLOR,
                     (0, 450, WIDTH, HEIGHT - 450))

    sleeper_shift = -distance % 40
    for i in range(-1, WIDTH // 40 + 2):
        sx = i * 40 + sleeper_shift
        pygame.draw.rect(surface, SLEEPER_COLOR,
                         (sx, RAIL_Y, 20, 12))

    pygame.draw.rect(surface, RAIL_COLOR,
                     (0, RAIL_Y - 4, WIDTH, 4))
    pygame.draw.rect(surface, RAIL_COLOR,
                     (0, RAIL_Y + 12, WIDTH, 4))

# ==================== UI ====================
def draw_ui(surface, train):
    panel = pygame.Surface((280, 140), pygame.SRCALPHA)
    panel.fill(UI_BG)
    surface.blit(panel, (20, 20))

    speed_kmh = abs(train.speed) * 10
    speed_text = font_big.render(f"{speed_kmh:5.0f} км/ч", True, UI_COLOR)
    surface.blit(speed_text, (35, 30))

    if train.speed > 0.1:
        dir_text = font.render("▲ ВПЕРЁД", True, (100, 255, 100))
    elif train.speed < -0.1:
        dir_text = font.render("▼ НАЗАД", True, (255, 200, 100))
    else:
        dir_text = font.render("■ СТОП", True, (200, 200, 200))
    surface.blit(dir_text, (35, 75))

    if train.braking:
        brake_text = font.render("ТОРМОЗ", True, (255, 80, 80))
        surface.blit(brake_text, (35, 105))

    dist_text = font.render(f"Путь: {train.distance/100:.1f} км", True, UI_COLOR)
    surface.blit(dist_text, (20, HEIGHT - 40))

    help_text = font.render("W — вперёд   S — назад   Space — тормоз   Esc — выход",
                            True, UI_COLOR)
    surface.blit(help_text, (WIDTH - help_text.get_width() - 20, HEIGHT - 40))

# ==================== ГЛАВНЫЙ ЦИКЛ ====================
def main():
    train = Train(200, RAIL_Y - TRAIN_H + 10)
    running = True

    while running:
        dt = 1
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        keys = pygame.key.get_pressed()
        train.throttle = 0
        if keys[pygame.K_w]:
            train.throttle = 1
        if keys[pygame.K_s]:
            train.throttle = -1
        train.braking = keys[pygame.K_SPACE]

        train.update(dt)

        draw_scene(screen, train.distance)
        train.draw(screen)
        draw_ui(screen, train)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
