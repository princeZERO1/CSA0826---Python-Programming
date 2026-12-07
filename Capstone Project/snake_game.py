"""
╔══════════════════════════════════════════════════════════════╗
║        SNAKE 3D  —  Collision Objects + Physics              ║
║  Bouncing boulders, wall obstacles, shockwaves, debris       ║
╚══════════════════════════════════════════════════════════════╝

Run:   python snake_3d.py
Needs: pip install pygame

Controls:
  Arrow Keys / WASD  — move
  P                  — pause
  R                  — restart
  ESC                — quit
"""

import pygame, sys, random, math, time

# ── Window & Grid ───────────────────────────────────────────
WIN_W, WIN_H = 960, 720
GRID_COLS    = 22
GRID_ROWS    = 20
CELL         = 30

GRID_OX = (WIN_W - GRID_COLS * CELL) // 2
GRID_OY = 110

SNAKE_FPS = 9

PHYS_X = GRID_OX
PHYS_Y = GRID_OY
PHYS_W = GRID_COLS * CELL
PHYS_H = GRID_ROWS * CELL

BOULDER_RADIUS = 10
BOULDER_SPEED  = 3.0
BOULDER_COUNT  = 2
WALL_COUNT     = 4
RESTITUTION    = 0.9

# ── Colours ─────────────────────────────────────────────────
BG_TOP      = (8,  10,  24)
BG_BOT      = (16, 20,  44)
GRID_LINE   = (28, 34,  66)
FLOOR_COL   = (20, 26,  56)
BORDER_COL  = (55, 65, 130)
TEXT_COL    = (215, 225, 255)
SCORE_COL   = (0,  225, 170)
DEAD_COL    = (255,  55,  55)
PAUSE_COL   = (255, 200,   0)
WARN_COL    = (255, 140,   0)

SNAKE_HEAD_PAL = [(0, 230, 180), (0, 155, 120), (0, 95, 75)]
SNAKE_BODY_PAL = [(0, 190, 120), (0, 125, 82),  (0, 78, 52)]
SNAKE_TAIL_PAL = [(0, 148,  88), (0,  98, 62),  (0, 58, 40)]

FOOD_PALS = [
    [(255, 75, 75),   (175, 38, 38),  (115, 18, 18)],
    [(255, 198,  0),  (178, 138,  0), (118, 88,   0)],
    [(75, 178, 255),  (38, 108, 178), (18,  68, 118)],
    [(218,  75, 255), (148, 38, 178), (98,  18, 118)],
]

WALL_PAL       = [(130, 110, 80), (90, 75, 55), (60, 50, 36)]
BOULDER_COL    = (200, 160, 80)
BOULDER_SHADOW = (100,  80, 40)
BOULDER_SHEEN  = (255, 230, 150)
SHOCKWAVE_COL  = (255, 180,  60)
DEBRIS_COLS    = [(200,160,80),(160,120,60),(220,180,100)]


# ── Helper: safe alpha surface blit ────────────────────────
def alpha_int(v):
    """Clamp a float/int to a valid pygame alpha: 0..255 integer."""
    return max(0, min(255, int(v)))


def draw_circle_alpha(surf, color3, pos, radius, alpha, width=0):
    """Draw a filled or outline circle with alpha onto surf."""
    r = radius + abs(width) + 2
    if r < 1:
        return
    tmp = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    tmp.fill((0, 0, 0, 0))
    pygame.draw.circle(tmp, color3, (r, r), radius, width)
    tmp.set_alpha(alpha_int(alpha))
    surf.blit(tmp, (pos[0] - r, pos[1] - r))


def draw_rect_alpha(surf, color3, rect, alpha, border_radius=0):
    """Draw a filled rect with alpha onto surf."""
    tmp = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    tmp.fill((0, 0, 0, 0))
    pygame.draw.rect(tmp, color3, (0, 0, rect[2], rect[3]),
                     border_radius=border_radius)
    tmp.set_alpha(alpha_int(alpha))
    surf.blit(tmp, (rect[0], rect[1]))


def fill_alpha(surf, color3, alpha):
    """Fill an entire surface with color+alpha overlay."""
    tmp = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    tmp.fill((*color3, 0))
    tmp.set_alpha(alpha_int(alpha))
    surf.blit(tmp, (0, 0))


# ── Utilities ───────────────────────────────────────────────
def cell_to_screen(c, r):
    return GRID_OX + c * CELL, GRID_OY + r * CELL

def cell_center(c, r):
    x, y = cell_to_screen(c, r)
    return x + CELL // 2, y + CELL // 2

def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ── 3D Cube ─────────────────────────────────────────────────
def draw_cube(surf, col, row, palette, height=8):
    x, y = cell_to_screen(col, row)
    w = h = CELL - 2
    top, left, right = palette

    draw_rect_alpha(surf, (0, 0, 0), (x+3, y+h+2, w, h//3+2), 50)

    pygame.draw.rect(surf, left,  (x,          y+h, w//2, height))
    pygame.draw.rect(surf, right, (x + w//2,   y+h, w//2, height))
    pygame.draw.rect(surf, top,   (x, y, w, h), border_radius=3)

    hi = tuple(min(255, c + 55) for c in top)
    pygame.draw.line(surf, hi, (x, y),     (x+w, y), 1)
    pygame.draw.line(surf, hi, (x, y),     (x, y+h), 1)
    sh = tuple(max(0, c - 55) for c in top)
    pygame.draw.line(surf, sh, (x+w, y),   (x+w, y+h), 1)
    pygame.draw.line(surf, sh, (x, y+h),   (x+w, y+h), 1)


def draw_food_cube(surf, col, row, palette, tick):
    pulse = abs(math.sin(tick * 0.09)) * 0.28 + 0.85
    bp = [tuple(min(255, int(c * pulse)) for c in p) for p in palette]
    draw_cube(surf, col, row, bp)
    x, y = cell_to_screen(col, row)
    w = CELL - 2
    draw_rect_alpha(surf, palette[0], (x-6, y-6, w+12, w+12), 55, border_radius=7)


def draw_wall_cube(surf, col, row):
    draw_cube(surf, col, row, WALL_PAL, height=14)
    x, y = cell_to_screen(col, row)
    w = CELL - 2
    dk = (50, 40, 28)
    pygame.draw.line(surf, dk, (x+4,    y+6),  (x+w-6, y+10), 1)
    pygame.draw.line(surf, dk, (x+8,    y+15), (x+w-4, y+18), 1)
    pygame.draw.line(surf, dk, (x+w//2, y+4),  (x+w//2-4, y+20), 1)


# ── Particle ────────────────────────────────────────────────
class Particle:
    __slots__ = ('x','y','vx','vy','life','max_life','color','size','gravity')

    def __init__(self, x, y, color, speed=4, gravity=0.18, size=None):
        self.x, self.y = float(x), float(y)
        angle = random.uniform(0, math.tau)
        spd   = random.uniform(speed * 0.4, speed)
        self.vx = math.cos(angle) * spd
        self.vy = math.sin(angle) * spd - random.uniform(0, speed * 0.5)
        self.life = self.max_life = random.randint(20, 38)
        self.color   = tuple(color[:3])
        self.size    = size or random.randint(3, 7)
        self.gravity = gravity

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += self.gravity
        self.vx *= 0.97
        self.life -= 1

    def draw(self, surf):
        if self.size < 1:
            return
        a = 255 * self.life / self.max_life
        draw_circle_alpha(surf, self.color,
                          (int(self.x), int(self.y)),
                          self.size, a)


# ── Shockwave ───────────────────────────────────────────────
class Shockwave:
    def __init__(self, x, y, color=SHOCKWAVE_COL):
        self.x, self.y  = float(x), float(y)
        self.radius     = 4.0
        self.max_r      = 48.0
        self.color      = tuple(color[:3])
        self.alive      = True

    def update(self):
        self.radius += 3.5
        if self.radius >= self.max_r:
            self.alive = False

    def draw(self, surf):
        progress = self.radius / self.max_r          # 0 → 1
        a        = 220 * (1.0 - progress)
        thickness = max(1, int(3 * (1.0 - progress)))
        draw_circle_alpha(surf, self.color,
                          (int(self.x), int(self.y)),
                          int(self.radius), a, width=thickness)


# ── Boulder ─────────────────────────────────────────────────
class Boulder:
    def __init__(self, walls_set):
        self.r  = BOULDER_RADIUS
        edge = random.randint(0, 3)
        if edge == 0:
            self.x = random.uniform(PHYS_X+self.r, PHYS_X+PHYS_W-self.r)
            self.y = float(PHYS_Y + self.r)
        elif edge == 1:
            self.x = random.uniform(PHYS_X+self.r, PHYS_X+PHYS_W-self.r)
            self.y = float(PHYS_Y + PHYS_H - self.r)
        elif edge == 2:
            self.x = float(PHYS_X + self.r)
            self.y = random.uniform(PHYS_Y+self.r, PHYS_Y+PHYS_H-self.r)
        else:
            self.x = float(PHYS_X + PHYS_W - self.r)
            self.y = random.uniform(PHYS_Y+self.r, PHYS_Y+PHYS_H-self.r)

        cx = PHYS_X + PHYS_W/2 + random.uniform(-60, 60)
        cy = PHYS_Y + PHYS_H/2 + random.uniform(-60, 60)
        dx, dy = cx - self.x, cy - self.y
        dist   = math.hypot(dx, dy) or 1
        spd    = random.uniform(BOULDER_SPEED*0.7, BOULDER_SPEED*1.4)
        self.vx = dx/dist * spd
        self.vy = dy/dist * spd

        self.spin      = random.uniform(-4, 4)
        self.angle     = 0.0
        self.alive     = True
        self.wall_set  = walls_set

    @staticmethod
    def wall_rect(wc, wr):
        x, y = cell_to_screen(wc, wr)
        return pygame.Rect(x, y, CELL-1, CELL-1)

    def update(self, dt, other_boulders):
        if not self.alive:
            return []
        events = []

        self.x    += self.vx
        self.y    += self.vy
        self.angle = (self.angle + self.spin) % 360

        # Boundary bounce
        bounced = False
        if self.x - self.r < PHYS_X:
            self.x  = PHYS_X + self.r
            self.vx = abs(self.vx) * RESTITUTION
            bounced = True
        if self.x + self.r > PHYS_X + PHYS_W:
            self.x  = PHYS_X + PHYS_W - self.r
            self.vx = -abs(self.vx) * RESTITUTION
            bounced = True
        if self.y - self.r < PHYS_Y:
            self.y  = PHYS_Y + self.r
            self.vy = abs(self.vy) * RESTITUTION
            bounced = True
        if self.y + self.r > PHYS_Y + PHYS_H:
            self.y  = PHYS_Y + PHYS_H - self.r
            self.vy = -abs(self.vy) * RESTITUTION
            bounced = True
        if bounced:
            events.append(('wall_bounce', self.x, self.y))

        # Wall tile collisions
        for (wc, wr) in self.wall_set:
            wr_rect = self.wall_rect(wc, wr)
            cx = clamp(self.x, wr_rect.left, wr_rect.right)
            cy = clamp(self.y, wr_rect.top,  wr_rect.bottom)
            dx, dy = self.x - cx, self.y - cy
            dist = math.hypot(dx, dy)
            if 0 < dist < self.r:
                nx, ny  = dx/dist, dy/dist
                self.x += nx * (self.r - dist)
                self.y += ny * (self.r - dist)
                dot     = self.vx*nx + self.vy*ny
                self.vx = (self.vx - 2*dot*nx) * RESTITUTION
                self.vy = (self.vy - 2*dot*ny) * RESTITUTION
                events.append(('wall_bounce', self.x, self.y))

        # Boulder–boulder collisions
        for other in other_boulders:
            if other is self or not other.alive:
                continue
            dx, dy   = other.x - self.x, other.y - self.y
            dist     = math.hypot(dx, dy)
            min_dist = self.r + other.r
            if 0 < dist < min_dist:
                nx, ny   = dx/dist, dy/dist
                overlap  = (min_dist - dist) / 2
                self.x  -= nx * overlap
                self.y  -= ny * overlap
                other.x += nx * overlap
                other.y += ny * overlap
                p        = (self.vx - other.vx)*nx + (self.vy - other.vy)*ny
                self.vx  -= p * nx * RESTITUTION
                self.vy  -= p * ny * RESTITUTION
                other.vx += p * nx * RESTITUTION
                other.vy += p * ny * RESTITUTION
                events.append(('boulder_collision',
                                (self.x+other.x)/2, (self.y+other.y)/2))
        return events

    def draw(self, surf):
        if not self.alive:
            return
        ix, iy = int(self.x), int(self.y)

        # Ellipse shadow
        draw_rect_alpha(surf, (0,0,0),
                        (ix - self.r*2, iy + self.r - 4, self.r*4, self.r*2),
                        50)

        # Body
        pygame.draw.circle(surf, BOULDER_SHADOW, (ix+2, iy+2), self.r)
        pygame.draw.circle(surf, BOULDER_COL,    (ix,   iy),   self.r)

        # Spin stripe
        rad = math.radians(self.angle)
        ex  = int(math.cos(rad) * (self.r - 3))
        ey  = int(math.sin(rad) * (self.r - 3))
        pygame.draw.line(surf, BOULDER_SHADOW,
                         (ix-ex, iy-ey), (ix+ex, iy+ey), 2)

        # Specular sheen
        pygame.draw.circle(surf, BOULDER_SHEEN,
                           (ix - self.r//3, iy - self.r//3), self.r//4)

        # Danger ring when fast
        spd = math.hypot(self.vx, self.vy)
        if spd > BOULDER_SPEED * 1.1:
            a = min(200, int(spd * 20))
            draw_circle_alpha(surf, WARN_COL,
                              (ix, iy), self.r + 4, a, width=2)


# ── Background + Grid ───────────────────────────────────────
def make_background():
    surf = pygame.Surface((WIN_W, WIN_H))
    for y in range(WIN_H):
        t = y / WIN_H
        r = int(BG_TOP[0] + (BG_BOT[0]-BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1]-BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2]-BG_TOP[2]) * t)
        pygame.draw.line(surf, (r,g,b), (0,y), (WIN_W,y))
    return surf


def draw_grid(surf):
    gw, gh = GRID_COLS*CELL, GRID_ROWS*CELL
    ox, oy = GRID_OX, GRID_OY
    pygame.draw.rect(surf, FLOOR_COL,  (ox-2, oy-2, gw+4, gh+4))
    pygame.draw.rect(surf, BORDER_COL, (ox-2, oy-2, gw+4, gh+4), 2, border_radius=4)
    for c in range(GRID_COLS+1):
        pygame.draw.line(surf, GRID_LINE, (ox+c*CELL, oy), (ox+c*CELL, oy+gh), 1)
    for r in range(GRID_ROWS+1):
        pygame.draw.line(surf, GRID_LINE, (ox, oy+r*CELL), (ox+gw, oy+r*CELL), 1)


# ── HUD ─────────────────────────────────────────────────────
def draw_hud(surf, font, big_font, game):
    t = big_font.render("SNAKE  3D", True, SCORE_COL)
    surf.blit(t, (WIN_W//2 - t.get_width()//2, 14))

    for i, (label, col) in enumerate([
        (f"Score : {game.score}",      SCORE_COL),
        (f"Best  : {game.high_score}", TEXT_COL),
        (f"Level : {game.level}",      TEXT_COL),
    ]):
        surf.blit(font.render(label, True, col), (28, 16 + i*28))

    bld_txt = font.render(f"Boulders: {len(game.boulders)}", True, WARN_COL)
    wl_txt  = font.render(f"Walls   : {len(game.walls)}",    True, (130,110,80))
    surf.blit(bld_txt, (WIN_W - bld_txt.get_width() - 28, 16))
    surf.blit(wl_txt,  (WIN_W - wl_txt.get_width()  - 28, 44))

    ctrl = font.render(
        "↑↓←→/WASD Move  |  P Pause  |  R Restart  |  ESC Quit",
        True, (70, 82, 130))
    surf.blit(ctrl, (WIN_W//2 - ctrl.get_width()//2, WIN_H - 26))

    if game.snake and not game.dead:
        hx, hy = cell_center(*game.snake[0])
        for b in game.boulders:
            if math.hypot(b.x-hx, b.y-hy) < CELL * 2.5:
                w = font.render("⚠ BOULDER INCOMING!", True, WARN_COL)
                surf.blit(w, (WIN_W//2 - w.get_width()//2, GRID_OY - 28))
                break

    if game.dead:
        overlay = pygame.Surface((WIN_W, WIN_H))
        overlay.set_alpha(130)
        overlay.fill((0, 0, 0))
        surf.blit(overlay, (0, 0))
        m1 = big_font.render("GAME  OVER", True, DEAD_COL)
        m2 = font.render(
            f"Score: {game.score}   High: {game.high_score}   Press R",
            True, TEXT_COL)
        surf.blit(m1, (WIN_W//2 - m1.get_width()//2, WIN_H//2 - 44))
        surf.blit(m2, (WIN_W//2 - m2.get_width()//2, WIN_H//2 + 18))

    elif game.paused:
        overlay = pygame.Surface((WIN_W, WIN_H))
        overlay.set_alpha(110)
        overlay.fill((0, 0, 0))
        surf.blit(overlay, (0, 0))
        m = big_font.render("PAUSED", True, PAUSE_COL)
        surf.blit(m, (WIN_W//2 - m.get_width()//2, WIN_H//2 - 24))


# ── Snake Game ───────────────────────────────────────────────
class SnakeGame:
    def __init__(self):
        self.high_score = 0
        self.reset()

    def reset(self):
        mid_c, mid_r = GRID_COLS//2, GRID_ROWS//2
        self.snake     = [(mid_c, mid_r), (mid_c-1, mid_r), (mid_c-2, mid_r)]
        self.direction = (1, 0)
        self.next_dir  = (1, 0)
        self.score     = 0
        self.level     = 1
        self.dead      = False
        self.paused    = False
        self.tick      = 0
        self.food_idx  = 0
        self.particles  = []
        self.shockwaves = []
        self.walls      = self._place_walls(WALL_COUNT)
        self.boulders   = [Boulder(self.walls) for _ in range(BOULDER_COUNT)]
        self._place_food()

    def _place_walls(self, count):
        occupied = set(self.snake) if hasattr(self, 'snake') else set()
        walls, attempts = set(), 0
        while len(walls) < count and attempts < 500:
            attempts += 1
            c = random.randint(2, GRID_COLS-3)
            r = random.randint(2, GRID_ROWS-3)
            if (c, r) not in occupied:
                walls.add((c, r))
                occupied.add((c, r))
        return walls

    def _place_food(self):
        occupied = set(self.snake) | self.walls
        while True:
            pos = (random.randint(0, GRID_COLS-1), random.randint(0, GRID_ROWS-1))
            if pos not in occupied:
                self.food     = pos
                self.food_idx = (self.food_idx + 1) % len(FOOD_PALS)
                break

    def turn(self, dc, dr):
        if (dc, dr) != (-self.direction[0], -self.direction[1]):
            self.next_dir = (dc, dr)

    def step(self):
        if self.dead or self.paused:
            return
        self.direction = self.next_dir
        hc, hr = self.snake[0]
        nc = (hc + self.direction[0]) % GRID_COLS
        nr = (hr + self.direction[1]) % GRID_ROWS
        new_head = (nc, nr)

        if new_head in self.snake[1:] or new_head in self.walls:
            self._die()
            return

        self.snake.insert(0, new_head)

        if new_head == self.food:
            self.score += 10 * self.level
            self.high_score = max(self.high_score, self.score)
            fx, fy = cell_center(*self.food)
            self._burst(fx, fy, FOOD_PALS[self.food_idx][0], 18)
            self.shockwaves.append(Shockwave(fx, fy, FOOD_PALS[self.food_idx][0]))
            self._place_food()
            new_level = self.score // 60 + 1
            if new_level > self.level:
                self.level = new_level
                self.boulders.append(Boulder(self.walls))
                new_walls = self._place_walls(2)
                self.walls |= new_walls
                for b in self.boulders:
                    b.wall_set = self.walls
        else:
            self.snake.pop()

    def _die(self):
        self.dead = True
        self.high_score = max(self.high_score, self.score)
        hx, hy = cell_center(*self.snake[0])
        self._burst(hx, hy, DEAD_COL, 35, speed=6)
        self.shockwaves.append(Shockwave(hx, hy, DEAD_COL))

    def _burst(self, x, y, color, count, speed=4):
        for _ in range(count):
            self.particles.append(Particle(x, y, color, speed=speed))

    def update_physics(self, dt):
        if self.paused or self.dead:
            return

        all_events = []
        for b in self.boulders:
            all_events.extend(b.update(dt, self.boulders))

        for (kind, ex, ey) in all_events:
            if kind == 'boulder_collision':
                self.shockwaves.append(Shockwave(ex, ey, SHOCKWAVE_COL))
                self._burst(ex, ey, random.choice(DEBRIS_COLS), 6, speed=3)
            elif kind == 'wall_bounce':
                self._burst(ex, ey, BOULDER_COL, 4, speed=2)

        # Boulder vs snake head
        if self.snake:
            hx, hy = cell_center(*self.snake[0])
            for b in self.boulders:
                if b.alive and math.hypot(b.x-hx, b.y-hy) < b.r + CELL//2:
                    self._die()
                    b.vx *= -0.5
                    b.vy *= -0.5
                    break

        # Boulder vs food (bonus)
        if self.snake and not self.dead:
            fc, fr = self.food
            fx, fy = cell_center(fc, fr)
            for b in self.boulders:
                if b.alive and math.hypot(b.x-fx, b.y-fy) < b.r + CELL//2:
                    self.score += 25 * self.level
                    self.high_score = max(self.high_score, self.score)
                    self._burst(fx, fy, FOOD_PALS[self.food_idx][0], 22, speed=5)
                    self.shockwaves.append(Shockwave(fx, fy, (255, 255, 100)))
                    self._place_food()
                    b.vx *= -RESTITUTION
                    b.vy *= -RESTITUTION
                    break

        self.particles  = [p for p in self.particles  if p.life > 0]
        self.shockwaves = [s for s in self.shockwaves if s.alive]
        for p in self.particles:  p.update()
        for s in self.shockwaves: s.update()

    def draw(self, surf):
        for (wc, wr) in self.walls:
            draw_wall_cube(surf, wc, wr)

        n = len(self.snake)
        for i, (c, r) in enumerate(self.snake):
            if i == 0:
                pal = SNAKE_HEAD_PAL
            elif i < n - 1:
                t = i / max(1, n-2)
                pal = [
                    tuple(int(SNAKE_BODY_PAL[j][k] * (1 - t*0.38)) for k in range(3))
                    for j in range(3)
                ]
            else:
                pal = SNAKE_TAIL_PAL
            draw_cube(surf, c, r, pal)
            if i == 0:
                self._draw_eyes(surf, c, r)

        draw_food_cube(surf, *self.food, FOOD_PALS[self.food_idx], self.tick)

        for s in self.shockwaves:
            s.draw(surf)
        for b in self.boulders:
            b.draw(surf)
        for p in self.particles:
            p.draw(surf)

    def _draw_eyes(self, surf, c, r):
        x, y   = cell_to_screen(c, r)
        dc, dr = self.direction
        cx, cy = x + CELL//2, y + CELL//2
        perp   = (-dr, dc)
        for sign in (+1, -1):
            ox = dc*5 + perp[0]*5*sign
            oy = dr*5 + perp[1]*5*sign
            pygame.draw.circle(surf, (255,255,255), (cx+ox, cy+oy), 3)
            pygame.draw.circle(surf, (10,10,10),    (cx+ox+dc, cy+oy+dr), 2)


# ── Main ─────────────────────────────────────────────────────
def main():
    pygame.init()
    screen   = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Snake 3D — Physics Edition")
    clock    = pygame.time.Clock()
    font     = pygame.font.SysFont("consolas", 19, bold=True)
    big_font = pygame.font.SysFont("consolas", 44, bold=True)

    bg        = make_background()
    game      = SnakeGame()
    last_step = time.time()

    while True:
        dt = clock.tick(60) / 1000.0
        game.tick += 1

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                k = event.key
                if k in (pygame.K_UP,    pygame.K_w): game.turn(0, -1)
                if k in (pygame.K_DOWN,  pygame.K_s): game.turn(0,  1)
                if k in (pygame.K_LEFT,  pygame.K_a): game.turn(-1, 0)
                if k in (pygame.K_RIGHT, pygame.K_d): game.turn( 1, 0)
                if k == pygame.K_p and not game.dead:
                    game.paused = not game.paused
                if k == pygame.K_r:
                    game.reset()
                if k == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()

        interval = 1.0 / (SNAKE_FPS + (game.level-1) * 0.8)
        now = time.time()
        if now - last_step >= interval:
            game.step()
            last_step = now

        game.update_physics(dt * 60)

        screen.blit(bg, (0, 0))
        draw_grid(screen)
        game.draw(screen)
        draw_hud(screen, font, big_font, game)
        pygame.display.flip()


if __name__ == "__main__":
    main()
