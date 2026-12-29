import pygame
import sys
import math
import random

try:
    import winsound
    WS = True
except ImportError:
    WS = False

W, H = 1280, 720
FPS = 60
MAX_FWD = 22.0
MAX_BACK = 5.0
ACCEL = 0.045
BRAKE = 0.12
FRIC = 0.008
WORLD_LEN = 80000
SEG = 60
HORIZ = int(H * 0.46)

pygame.init()
scr = pygame.display.set_mode((W, H))
pygame.display.set_caption("ВЛ80-1946")
clk = pygame.time.Clock()
f_sm = pygame.font.SysFont("Arial", 14)
f_md = pygame.font.SysFont("Arial", 18, bold=True)
f_bg = pygame.font.SysFont("Arial", 28, bold=True)

random.seed(1946)
terr = [random.choice([0,0,0,1,1,2,3]) for _ in range(WORLD_LEN // SEG + 200)]
trees = []
for i, t in enumerate(terr):
    if t == 0:
        for _ in range(random.randint(4, 8)):
            trees.append((i * SEG + random.randint(0, SEG),
                          random.choice([-1, 1]) * random.randint(6, 35),
                          random.randint(60, 150)))

def beep(f, d):
    if WS:
        try: winsound.Beep(f, d)
        except: pass

def horn():
    beep(220, 200); beep(330, 200); beep(220, 400)

class Train:
    def __init__(self):
        self.x = 0.0
        self.sp = 0.0
        self.th = 0
        self.br = False
        self.dist = 0.0
        self.ct = 0.0
        self.sh = 0.0

    def update(self, dt):
        if self.th > 0:
            self.sp = min(self.sp + ACCEL * dt * 60, MAX_FWD)
        elif self.th < 0:
            self.sp = max(self.sp - ACCEL * dt * 60, -MAX_BACK)
        elif self.br:
            self.sp = max(0, self.sp - BRAKE * dt * 60) if self.sp > 0 else min(0, self.sp + BRAKE * dt * 60)
        else:
            self.sp = max(0, self.sp - FRIC * dt * 60) if self.sp > 0 else min(0, self.sp + FRIC * dt * 60)

        self.x = max(0, min(WORLD_LEN, self.x + self.sp * dt * 60))
        self.dist += abs(self.sp * dt * 60)
        self.sh = min(1.0, abs(self.sp) / MAX_FWD) * 2.5

        if abs(self.sp) > 1.5:
            self.ct += dt
            if self.ct >= max(0.25, 0.9 - abs(self.sp) * 0.025):
                beep(90, 30)
                self.ct = 0
        else:
            self.ct = 0

def draw_sky(s):
    for y in range(HORIZ + 2):
        t = y / HORIZ
        s.fill((int(95 + 100*t), int(155 + 65*t), int(225 + 15*t)), (0, y, W, 1))
    pygame.draw.circle(s, (255, 250, 220), (W - 180, 90), 45)
    pygame.draw.circle(s, (255, 255, 240), (W - 180, 90), 30)

def draw_world(s, cx_w):
    cx = W // 2
    # земля
    for i in range(0, H - HORIZ, 30):
        t = i / (H - HORIZ)
        s.fill((int(70-15*t), int(120-20*t), int(60-15*t)), (0, HORIZ + i, W, 30))
    # насыпь
    pygame.draw.polygon(s, (120, 105, 90), [(cx-20, HORIZ+20), (cx+20, HORIZ+20), (W+100, H), (-100, H)])
    # рельсы
    pygame.draw.line(s, (150,150,155), (cx-4, HORIZ+20), (cx-80, H), 6)
    pygame.draw.line(s, (150,150,155), (cx+4, HORIZ+20), (cx+80, H), 6)
    # шпалы
    for i in range(60):
        dz = (int(cx_w // 3) + i) * 3 - cx_w
        if dz < 2: continue
        sc = 1.0 / (1 + dz * 0.06)
        y = HORIZ + 20 + (H - HORIZ - 20) * (1 - sc)
        w = int(40 + 500 * sc)
        h = max(1, int(3 + 25 * sc))
        if 0 <= y < H:
            pygame.draw.rect(s, (95,60,35), (cx - w//2, int(y), w, h))

    # горы
    for i in range(int(cx_w // SEG), min(len(terr), int(cx_w // SEG) + 30)):
        if terr[i] == 1:
            dz = i * SEG - cx_w
            if 5 < dz < 2500:
                sc = 1.0 / (1 + dz * 0.008)
                h = int(160 * sc * 4)
                w = int(SEG * sc * 6)
                if h > 5:
                    pygame.draw.polygon(s, (120,130,140), [(cx-w, HORIZ+5), (cx, HORIZ+5-h), (cx+w, HORIZ+5)])
                    if h > 30:
                        pygame.draw.polygon(s, (235,240,245), [(cx, HORIZ+5-h), (cx-w//4, HORIZ+5-h*0.7), (cx+w//4, HORIZ+5-h*0.7)])

    # реки
    for i in range(int(cx_w // SEG), min(len(terr), int(cx_w // SEG) + 15)):
        if terr[i] == 2:
            dz = i * SEG - cx_w
            if 5 < dz < 1200:
                sc = 1.0 / (1 + dz * 0.02)
                y = HORIZ + 30 + (H - HORIZ - 30) * (1 - sc)
                w = int(W * 0.5 + 800 * sc)
                h = max(4, int(60 * sc))
                pygame.draw.ellipse(s, (70,140,200), (W//2 - w//2, int(y), w, h))
                pygame.draw.line(s, (130,130,130), (W//2-w//2, int(y)), (W//2+w//2, int(y)), 2)

    # деревья
    vis = [t for t in trees if 5 < t[0] - cx_w < 1400]
    vis.sort(key=lambda t: -t[0])
    for wx, off, hgt in vis:
        dz = wx - cx_w
        sc = 1.0 / (1 + dz * 0.03)
        sx = cx + int(off * sc * 120)
        by = HORIZ + 30 + int((H - HORIZ - 30) * (1 - sc))
        th = int(hgt * sc * 1.5)
        cr = max(2, int(hgt * sc * 0.8))
        if th > 2:
            pygame.draw.rect(s, (85,55,35), (sx-2, by-th, 4, th))
            pygame.draw.circle(s, (40,105,45), (sx, by-th-cr//2), cr)

def draw_cab(s, tr):
    ox = int(random.uniform(-tr.sh, tr.sh)) if tr.sh > 0.3 else 0
    oy = int(random.uniform(-tr.sh, tr.sh)) if tr.sh > 0.3 else 0

    gx, gy = 100 + ox, 60 + oy
    gw, gh = W - 200, int(H * 0.44)

    # рама кабины (зелёная)
    G = (38, 92, 48); GD = (20, 55, 28)
    s.fill(GD, (0, 0, W, gy))
    s.fill(GD, (0, gy + gh, W, H - gy - gh))
    s.fill(GD, (0, gy, gx, gh))
    s.fill(GD, (gx + gw, gy, W - gx - gw, gh))
    pygame.draw.rect(s, G, (gx-12, gy-12, gw+24, gh+24), 10)

    # блик стекла
    sh = pygame.Surface((gw, gh), pygame.SRCALPHA)
    pygame.draw.polygon(sh, (255,255,255,18), [(0,0),(gw//3,0),(gw//3-100,gh),(0,gh)])
    s.blit(sh, (gx, gy))

    # дворники
    wy = gy + gh - 40
    pygame.draw.line(s, (20,20,20), (gx+gw//2-100, wy), (gx+gw//2-20, gy+40), 4)
    pygame.draw.line(s, (20,20,20), (gx+gw//2+20, wy), (gx+gw//2+100, gy+40), 4)

    # боковые окна
    pygame.draw.rect(s, (15,25,20), (0, gy+20, gx-20, gh-60))
    pygame.draw.rect(s, G, (0, gy+20, gx-20, gh-60), 4)

    # панель
    pt = gy + gh + 10
    ph = H - pt
    s.fill((105,115,100), (0, pt, W, ph))
    s.fill((140,150,130), (0, pt, W, 6))
    s.fill((70,78,68), (0, pt+6, W, 10))

    # приборы
    def gauge(cx_g, cy_g, r, val, mx, lbl):
        pygame.draw.circle(s, (25,25,25), (cx_g, cy_g), r)
        pygame.draw.circle(s, (180,180,170), (cx_g, cy_g), r-2)
        pygame.draw.circle(s, (240,240,235), (cx_g, cy_g), r-6)
        for a in range(-120, 121, 30):
            ang = math.radians(a - 90)
            pygame.draw.line(s, (40,40,40),
                             (cx_g + math.cos(ang)*(r-14), cy_g + math.sin(ang)*(r-14)),
                             (cx_g + math.cos(ang)*(r-22), cy_g + math.sin(ang)*(r-22)), 2)
        ang = math.radians(-120 + max(0, min(1, val/mx))*240 - 90)
        pygame.draw.line(s, (200,40,40), (cx_g, cy_g),
                         (cx_g + math.cos(ang)*(r-18), cy_g + math.sin(ang)*(r-18)), 3)
        pygame.draw.circle(s, (40,40,40), (cx_g, cy_g), 6)
        t = f_sm.render(lbl, True, (30,30,30))
        s.blit(t, (cx_g - t.get_width()//2, cy_g + r + 2))

    gy0 = pt + 70
    gauge(W//2 - 360, gy0, 42, abs(tr.sp)*3.6, 100, "СКОР")
    gauge(W//2 - 260, gy0, 42, abs(tr.sp)*15, 300, "ТОК")
    gauge(W//2 - 160, gy0, 42, 100 if tr.th > 0 else 0, 100, "ТЯГА")
    gauge(W//2 - 60,  gy0, 42, 100 if tr.br else 0, 100, "ТОРМ")
    gauge(W//2 + 60,  gy0, 28, 50, 100, "НАПР")
    gauge(W//2 + 130, gy0, 28, 25, 50, "ТМ")
    gauge(W//2 + 200, gy0, 28, 40, 100, "ТЦ")
    gauge(W//2 + 270, gy0, 28, 10, 100, "МАСЛО")

    # кнопки слева
    for i in range(4):
        for j in range(3):
            bx, by = 40 + i*50, pt + 40 + j*50
            pygame.draw.circle(s, (20,20,20), (bx, by), 14)
            col = (200,50,50) if (i+j)%3==0 else (60,60,60)
            pygame.draw.circle(s, col, (bx, by), 10)

    # контроллер тяги
    lx, lby = W - 110, pt + 60
    pygame.draw.rect(s, (50,55,45), (lx-40, lby, 80, 180))
    hy = lby + 90 - tr.th * 45
    pygame.draw.line(s, (180,180,180), (lx, lby+180), (lx, int(hy)), 6)
    pygame.draw.circle(s, (200,30,30), (lx, int(hy)), 22)
    t = f_sm.render("ТЯГА", True, (255,255,255))
    s.blit(t, (lx - t.get_width()//2, lby + 190))

    # тормозной кран
    bxp, byp = W - 220, pt + 40
    pygame.draw.rect(s, (150,30,25), (bxp-15, byp, 30, 50))
    pygame.draw.rect(s, (200,40,35), (bxp-20, byp+50, 40, 30))
    ang = 45 if tr.br else -45
    col = (255,100,100) if tr.br else (150,30,25)
    pygame.draw.line(s, col, (bxp, byp+30),
                     (bxp + int(40*math.cos(math.radians(ang))),
                      byp + 30 - int(40*math.sin(math.radians(ang)))), 10)
    t = f_sm.render("ТОРМОЗ", True, (255,255,255))
    s.blit(t, (bxp - t.get_width()//2, byp + 90))

    # поручень слева
    s.fill((160,160,160), (30, gy+100, 8, 250))
    s.fill((160,160,160), (70, gy+100, 8, 250))
    s.fill((160,160,160), (30, gy+100, 48, 8))
    s.fill((160,160,160), (30, gy+342, 48, 8))

    # козырёк
    s.fill((15,35,20), (0, 0, W, 40))
    pygame.draw.ellipse(s, (255,245,200), (W//2-50, 10, 100, 18))

    # номер
    nt = f_md.render("ВЛ80-1946", True, (255,255,255))
    nb = pygame.Rect(W//2 - nt.get_width()//2 - 10, pt+5, nt.get_width()+20, nt.get_height()+6)
    s.fill((30,30,30), nb)
    pygame.draw.rect(s, (200,45,40), nb, 2)
    s.blit(nt, (nb.x+10, nb.y+3))

def draw_hud(s, tr):
    kmh = abs(tr.sp) * 3.6
    t = f_bg.render(f"{kmh:5.1f} км/ч", True, (255,255,255))
    bg = pygame.Surface((t.get_width()+30, t.get_height()+10), pygame.SRCALPHA)
    bg.fill((0,0,0,140))
    s.blit(bg, (W//2 - t.get_width()//2 - 15, 8))
    s.blit(t, (W//2 - t.get_width()//2, 12))

    pos = f_sm.render(f"Путь: {tr.x/1000:.2f} км / {WORLD_LEN/1000:.0f} км", True, (240,240,240))
    s.blit(pos, (20, H-30))

    help_t = f_sm.render("W — вперёд  S — назад  Space — тормоз  H — гудок  Esc — выход", True, (240,240,240))
    s.blit(help_t, (W - help_t.get_width() - 20, H-30))

def main():
    tr = Train()
    run = True
    last = pygame.time.get_ticks() / 1000.0

    while run:
        now = pygame.time.get_ticks() / 1000.0
        dt = min(0.1, now - last)
        last = now

        for e in pygame.event.get():
            if e.type == pygame.QUIT: run = False
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE: run = False
                if e.key == pygame.K_h: horn()

        keys = pygame.key.get_pressed()
        tr.th = 1 if keys[pygame.K_w] else (-1 if keys[pygame.K_s] else 0)
        tr.br = keys[pygame.K_SPACE]

        tr.update(dt)

        draw_sky(scr)
        draw_world(scr, tr.x)
        draw_cab(scr, tr)
        draw_hud(scr, tr)

        pygame.display.flip()
        clk.tick(FPS)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
