"""
╔══════════════════════════════════════════════════════════════════╗
║          SNAKE 3D  —  ULTIMATE EDITION                           ║
║  Power-ups · Enemy Types · Sound · Leaderboard · Difficulty      ║
╚══════════════════════════════════════════════════════════════════╝

Run:   python snake_3d.py
Needs: pip install pygame

Controls:
  Arrow Keys / WASD  — move
  P                  — pause / resume
  R                  — restart (from game-over screen)
  ESC                — quit
"""

import pygame, sys, random, math, time, json, os

# ═══════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════
WIN_W, WIN_H  = 980, 740
GRID_COLS     = 22
GRID_ROWS     = 20
CELL          = 30
GRID_OX       = (WIN_W - GRID_COLS * CELL) // 2
GRID_OY       = 115

PHYS_X, PHYS_Y = GRID_OX, GRID_OY
PHYS_W, PHYS_H = GRID_COLS * CELL, GRID_ROWS * CELL

BOULDER_RADIUS = 10
RESTITUTION    = 0.9
LEADERBOARD_FILE = "snake_scores.json"

# Difficulty presets  {snake_fps, boulder_speed, boulder_count, wall_count}
DIFFICULTIES = {
    "Easy":   dict(snake_fps=7,  boulder_speed=2.0, boulder_count=1, wall_count=2),
    "Medium": dict(snake_fps=9,  boulder_speed=3.0, boulder_count=2, wall_count=4),
    "Hard":   dict(snake_fps=12, boulder_speed=4.5, boulder_count=3, wall_count=6),
}

# Power-up types
PU_SHIELD  = "shield"   # snake immune to boulders for 8 s
PU_SPEED   = "speed"    # snake slows down for 5 s (easier to dodge)
PU_MAGNET  = "magnet"   # food teleports toward snake head for 6 s

PU_DURATION = {PU_SHIELD: 480, PU_SPEED: 300, PU_MAGNET: 360}  # frames
PU_COLORS   = {PU_SHIELD: (80, 160, 255), PU_SPEED: (255, 220, 0), PU_MAGNET: (220, 80, 255)}
PU_ICONS    = {PU_SHIELD: "🛡", PU_SPEED: "⚡", PU_MAGNET: "🧲"}

# ═══════════════════════════════════════════════════════════
# COLOURS
# ═══════════════════════════════════════════════════════════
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
DIM         = (60,  70, 110)

SNAKE_HEAD_PAL = [(0, 230, 180), (0, 155, 120), (0, 95, 75)]
SNAKE_BODY_PAL = [(0, 190, 120), (0, 125, 82),  (0, 78, 52)]
SNAKE_TAIL_PAL = [(0, 148,  88), (0,  98, 62),  (0, 58, 40)]
SHIELD_PAL     = [(80,180,255),  (40,110,180),   (20,60,120)]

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
MISSILE_COL    = (255,  60,  60)
SAW_COL        = (180, 180, 200)
SAW_TEETH      = (220, 220, 240)

# ═══════════════════════════════════════════════════════════
# SOUND  (pure pygame.sndarray synthesiser — no files needed)
# ═══════════════════════════════════════════════════════════
_snd_cache = {}

def _make_tone(freq, duration_ms, vol=0.4, wave="sine", sample_rate=22050):
    key = (freq, duration_ms, wave)
    if key in _snd_cache:
        return _snd_cache[key]
    n = int(sample_rate * duration_ms / 1000)
    import array as arr
    buf = arr.array('h')
    for i in range(n):
        t = i / sample_rate
        if wave == "sine":
            v = math.sin(2 * math.pi * freq * t)
        elif wave == "square":
            v = 1.0 if math.sin(2 * math.pi * freq * t) > 0 else -1.0
        elif wave == "noise":
            v = random.uniform(-1, 1)
        else:
            v = 0
        fade = min(1.0, min(i, n-i) / (sample_rate * 0.01))
        buf.append(int(v * vol * fade * 32767))
    # stereo
    stereo = arr.array('h')
    for s in buf:
        stereo.append(s)
        stereo.append(s)
    snd = pygame.sndarray.make_sound(
        pygame.sndarray.array(
            pygame.sndarray.make_sound(stereo).get_buffer()  # dummy
        )
    )
    # simpler: use pygame.mixer.Sound from bytes
    import struct
    raw = struct.pack(f'<{len(stereo)}h', *stereo)
    snd = pygame.mixer.Sound(buffer=raw)
    _snd_cache[key] = snd
    return snd

class SoundEngine:
    def __init__(self):
        self.ok = False
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            self.ok = True
        except Exception:
            pass
        self._tones = {}

    def _tone(self, freq, ms, vol=0.35, wave="sine"):
        if not self.ok:
            return
        try:
            snd = _make_tone(freq, ms, vol, wave)
            snd.set_volume(vol)
            snd.play()
        except Exception:
            pass

    def eat(self):        self._tone(880,  80,  0.4, "sine")
    def powerup(self):    self._tone(1200, 120, 0.5, "sine")
    def die(self):        self._tone(120,  400, 0.6, "square")
    def bounce(self):     self._tone(300,  60,  0.2, "square")
    def missile_warn(self): self._tone(660, 100, 0.3, "square")
    def level_up(self):
        for f in [523, 659, 784, 1047]:
            self._tone(f, 80, 0.4, "sine")
            time.sleep(0.05)
    def menu_select(self): self._tone(440, 60, 0.3, "sine")

SFX = SoundEngine()

# ═══════════════════════════════════════════════════════════
# LEADERBOARD
# ═══════════════════════════════════════════════════════════
def load_leaderboard():
    if not os.path.exists(LEADERBOARD_FILE):
        return []
    try:
        with open(LEADERBOARD_FILE) as f:
            return json.load(f)
    except Exception:
        return []

def save_leaderboard(board):
    try:
        with open(LEADERBOARD_FILE, "w") as f:
            json.dump(board[:10], f, indent=2)
    except Exception:
        pass

def add_score(name, score, difficulty):
    board = load_leaderboard()
    board.append({"name": name, "score": score, "diff": difficulty,
                  "date": time.strftime("%Y-%m-%d")})
    board.sort(key=lambda x: x["score"], reverse=True)
    board = board[:10]
    save_leaderboard(board)
    return board

# ═══════════════════════════════════════════════════════════
# DRAWING HELPERS  (no pygame.Color, no raw RGBA tuples)
# ═══════════════════════════════════════════════════════════
def alpha_int(v):
    return max(0, min(255, int(v)))

def draw_circle_alpha(surf, color3, pos, radius, alpha, width=0):
    r = max(1, radius + abs(width) + 2)
    tmp = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
    pygame.draw.circle(tmp, color3, (r, r), radius, width)
    tmp.set_alpha(alpha_int(alpha))
    surf.blit(tmp, (pos[0]-r, pos[1]-r))

def draw_rect_alpha(surf, color3, rect, alpha, border_radius=0):
    if rect[2] < 1 or rect[3] < 1:
        return
    tmp = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    pygame.draw.rect(tmp, color3, (0, 0, rect[2], rect[3]),
                     border_radius=border_radius)
    tmp.set_alpha(alpha_int(alpha))
    surf.blit(tmp, (rect[0], rect[1]))

def black_overlay(surf, alpha):
    ov = pygame.Surface(surf.get_size())
    ov.set_alpha(alpha_int(alpha))
    ov.fill((0, 0, 0))
    surf.blit(ov, (0, 0))

# ═══════════════════════════════════════════════════════════
# GRID HELPERS
# ═══════════════════════════════════════════════════════════
def cell_to_screen(c, r):
    return GRID_OX + c*CELL, GRID_OY + r*CELL

def cell_center(c, r):
    x, y = cell_to_screen(c, r)
    return x + CELL//2, y + CELL//2

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

# ═══════════════════════════════════════════════════════════
# 3-D CUBE DRAWING
# ═══════════════════════════════════════════════════════════
def draw_cube(surf, col, row, palette, height=8):
    x, y = cell_to_screen(col, row)
    w = h = CELL - 2
    top, left, right = palette
    draw_rect_alpha(surf, (0,0,0), (x+3, y+h+2, w, h//3+2), 50)
    pygame.draw.rect(surf, left,  (x,       y+h, w//2, height))
    pygame.draw.rect(surf, right, (x+w//2,  y+h, w//2, height))
    pygame.draw.rect(surf, top,   (x, y, w, h), border_radius=3)
    hi = tuple(min(255, c+55) for c in top)
    sh = tuple(max(0,   c-55) for c in top)
    pygame.draw.line(surf, hi, (x,   y),   (x+w, y),   1)
    pygame.draw.line(surf, hi, (x,   y),   (x,   y+h), 1)
    pygame.draw.line(surf, sh, (x+w, y),   (x+w, y+h), 1)
    pygame.draw.line(surf, sh, (x,   y+h), (x+w, y+h), 1)

def draw_food_cube(surf, col, row, palette, tick):
    pulse = abs(math.sin(tick * 0.09)) * 0.28 + 0.85
    bp = [tuple(min(255, int(c*pulse)) for c in p) for p in palette]
    draw_cube(surf, col, row, bp)
    x, y = cell_to_screen(col, row)
    w = CELL - 2
    draw_rect_alpha(surf, palette[0], (x-6, y-6, w+12, w+12), 55, border_radius=7)

def draw_wall_cube(surf, col, row):
    draw_cube(surf, col, row, WALL_PAL, height=14)
    x, y = cell_to_screen(col, row)
    w = CELL - 2
    dk = (50, 40, 28)
    pygame.draw.line(surf, dk, (x+4,    y+6),   (x+w-6, y+10), 1)
    pygame.draw.line(surf, dk, (x+8,    y+15),  (x+w-4, y+18), 1)
    pygame.draw.line(surf, dk, (x+w//2, y+4),   (x+w//2-4, y+20), 1)

def draw_powerup_cube(surf, col, row, pu_type, tick):
    col3 = PU_COLORS[pu_type]
    pulse = abs(math.sin(tick * 0.12)) * 0.3 + 0.8
    bp = [tuple(min(255, int(c*pulse)) for c in col3),
          tuple(max(0, int(c*0.6)) for c in col3),
          tuple(max(0, int(c*0.4)) for c in col3)]
    draw_cube(surf, col, row, bp, height=10)
    # pulsing halo
    cx, cy = cell_center(col, row)
    a = int(80 + 60 * abs(math.sin(tick * 0.1)))
    draw_circle_alpha(surf, col3, (cx, cy), CELL, a, width=2)

# ═══════════════════════════════════════════════════════════
# PARTICLES & SHOCKWAVE
# ═══════════════════════════════════════════════════════════
class Particle:
    __slots__ = ('x','y','vx','vy','life','max_life','color','size','gravity')
    def __init__(self, x, y, color, speed=4, gravity=0.18, size=None):
        self.x, self.y = float(x), float(y)
        angle = random.uniform(0, math.tau)
        spd   = random.uniform(speed*0.4, speed)
        self.vx = math.cos(angle)*spd
        self.vy = math.sin(angle)*spd - random.uniform(0, speed*0.5)
        self.life = self.max_life = random.randint(20, 38)
        self.color   = tuple(color[:3])
        self.size    = size or random.randint(3, 7)
        self.gravity = gravity
    def update(self):
        self.x += self.vx; self.y += self.vy
        self.vy += self.gravity; self.vx *= 0.97; self.life -= 1
    def draw(self, surf):
        if self.size < 1: return
        draw_circle_alpha(surf, self.color, (int(self.x), int(self.y)),
                          self.size, 255*self.life/self.max_life)

class Shockwave:
    def __init__(self, x, y, color=SHOCKWAVE_COL):
        self.x, self.y = float(x), float(y)
        self.radius = 4.0; self.max_r = 48.0
        self.color  = tuple(color[:3]); self.alive = True
    def update(self):
        self.radius += 3.5
        if self.radius >= self.max_r: self.alive = False
    def draw(self, surf):
        p = self.radius / self.max_r
        draw_circle_alpha(surf, self.color, (int(self.x), int(self.y)),
                          int(self.radius), 220*(1-p), width=max(1,int(3*(1-p))))

# ═══════════════════════════════════════════════════════════
# BOULDER  (bouncing physics ball)
# ═══════════════════════════════════════════════════════════
class Boulder:
    def __init__(self, walls_set, speed=3.0):
        self.r = BOULDER_RADIUS
        edge = random.randint(0,3)
        if   edge==0: self.x=random.uniform(PHYS_X+self.r,PHYS_X+PHYS_W-self.r); self.y=float(PHYS_Y+self.r)
        elif edge==1: self.x=random.uniform(PHYS_X+self.r,PHYS_X+PHYS_W-self.r); self.y=float(PHYS_Y+PHYS_H-self.r)
        elif edge==2: self.x=float(PHYS_X+self.r); self.y=random.uniform(PHYS_Y+self.r,PHYS_Y+PHYS_H-self.r)
        else:         self.x=float(PHYS_X+PHYS_W-self.r); self.y=random.uniform(PHYS_Y+self.r,PHYS_Y+PHYS_H-self.r)
        cx=PHYS_X+PHYS_W/2+random.uniform(-60,60); cy=PHYS_Y+PHYS_H/2+random.uniform(-60,60)
        dx,dy=cx-self.x,cy-self.y; dist=math.hypot(dx,dy) or 1
        spd=random.uniform(speed*0.7, speed*1.4)
        self.vx=dx/dist*spd; self.vy=dy/dist*spd
        self.spin=random.uniform(-4,4); self.angle=0.0
        self.alive=True; self.wall_set=walls_set

    @staticmethod
    def wall_rect(wc,wr):
        x,y=cell_to_screen(wc,wr); return pygame.Rect(x,y,CELL-1,CELL-1)

    def update(self, dt, others):
        if not self.alive: return []
        events=[]
        self.x+=self.vx; self.y+=self.vy
        self.angle=(self.angle+self.spin)%360
        bounced=False
        if self.x-self.r<PHYS_X:         self.x=PHYS_X+self.r;           self.vx= abs(self.vx)*RESTITUTION; bounced=True
        if self.x+self.r>PHYS_X+PHYS_W:  self.x=PHYS_X+PHYS_W-self.r;   self.vx=-abs(self.vx)*RESTITUTION; bounced=True
        if self.y-self.r<PHYS_Y:         self.y=PHYS_Y+self.r;           self.vy= abs(self.vy)*RESTITUTION; bounced=True
        if self.y+self.r>PHYS_Y+PHYS_H:  self.y=PHYS_Y+PHYS_H-self.r;   self.vy=-abs(self.vy)*RESTITUTION; bounced=True
        if bounced: events.append(('wall_bounce',self.x,self.y))
        for (wc,wr) in self.wall_set:
            wr=self.wall_rect(wc,wr)
            cx=clamp(self.x,wr.left,wr.right); cy=clamp(self.y,wr.top,wr.bottom)
            dx,dy=self.x-cx,self.y-cy; dist=math.hypot(dx,dy)
            if 0<dist<self.r:
                nx,ny=dx/dist,dy/dist; self.x+=nx*(self.r-dist); self.y+=ny*(self.r-dist)
                dot=self.vx*nx+self.vy*ny; self.vx=(self.vx-2*dot*nx)*RESTITUTION; self.vy=(self.vy-2*dot*ny)*RESTITUTION
                events.append(('wall_bounce',self.x,self.y))
        for other in others:
            if other is self or not other.alive: continue
            dx,dy=other.x-self.x,other.y-self.y; dist=math.hypot(dx,dy); md=self.r+other.r
            if 0<dist<md:
                nx,ny=dx/dist,dy/dist; ov=(md-dist)/2
                self.x-=nx*ov; self.y-=ny*ov; other.x+=nx*ov; other.y+=ny*ov
                p=(self.vx-other.vx)*nx+(self.vy-other.vy)*ny
                self.vx-=p*nx*RESTITUTION; self.vy-=p*ny*RESTITUTION
                other.vx+=p*nx*RESTITUTION; other.vy+=p*ny*RESTITUTION
                events.append(('boulder_collision',(self.x+other.x)/2,(self.y+other.y)/2))
        return events

    def draw(self, surf):
        if not self.alive: return
        ix,iy=int(self.x),int(self.y)
        draw_rect_alpha(surf,(0,0,0),(ix-self.r*2,iy+self.r-4,self.r*4,self.r*2),50)
        pygame.draw.circle(surf,BOULDER_SHADOW,(ix+2,iy+2),self.r)
        pygame.draw.circle(surf,BOULDER_COL,   (ix,  iy),  self.r)
        rad=math.radians(self.angle); ex=int(math.cos(rad)*(self.r-3)); ey=int(math.sin(rad)*(self.r-3))
        pygame.draw.line(surf,BOULDER_SHADOW,(ix-ex,iy-ey),(ix+ex,iy+ey),2)
        pygame.draw.circle(surf,BOULDER_SHEEN,(ix-self.r//3,iy-self.r//3),self.r//4)
        spd=math.hypot(self.vx,self.vy)
        if spd>3.5:
            draw_circle_alpha(surf,WARN_COL,(ix,iy),self.r+4,min(200,int(spd*20)),width=2)

# ═══════════════════════════════════════════════════════════
# HOMING MISSILE  (new enemy)
# ═══════════════════════════════════════════════════════════
class Missile:
    def __init__(self):
        # Spawn outside grid edges
        edge=random.randint(0,3)
        if   edge==0: self.x=random.uniform(PHYS_X,PHYS_X+PHYS_W); self.y=float(PHYS_Y-20)
        elif edge==1: self.x=random.uniform(PHYS_X,PHYS_X+PHYS_W); self.y=float(PHYS_Y+PHYS_H+20)
        elif edge==2: self.x=float(PHYS_X-20); self.y=random.uniform(PHYS_Y,PHYS_Y+PHYS_H)
        else:         self.x=float(PHYS_X+PHYS_W+20); self.y=random.uniform(PHYS_Y,PHYS_Y+PHYS_H)
        self.vx=0.0; self.vy=0.0
        self.speed=2.2
        self.angle=0.0
        self.alive=True
        self.trail=[]
        self.warn_played=False

    def update(self, target_x, target_y):
        if not self.alive: return
        self.trail.append((int(self.x), int(self.y)))
        if len(self.trail)>12: self.trail.pop(0)
        # Home toward target
        dx,dy=target_x-self.x, target_y-self.y
        dist=math.hypot(dx,dy) or 1
        self.vx+= (dx/dist*self.speed - self.vx)*0.1
        self.vy+= (dy/dist*self.speed - self.vy)*0.1
        # Cap speed
        spd=math.hypot(self.vx,self.vy)
        if spd>self.speed*1.5: self.vx*=self.speed*1.5/spd; self.vy*=self.speed*1.5/spd
        self.x+=self.vx; self.y+=self.vy
        self.angle=math.degrees(math.atan2(self.vy,self.vx))
        # Out of bounds → remove
        if (self.x<PHYS_X-40 or self.x>PHYS_X+PHYS_W+40 or
            self.y<PHYS_Y-40 or self.y>PHYS_Y+PHYS_H+40):
            self.alive=False

    def draw(self, surf):
        if not self.alive: return
        # Trail
        for i,(tx,ty) in enumerate(self.trail):
            a=int(180*i/max(1,len(self.trail)))
            draw_circle_alpha(surf,(255,120,40),(tx,ty),max(1,3-i//4),a)
        # Body
        ix,iy=int(self.x),int(self.y)
        rad=math.radians(self.angle)
        # Draw arrow/missile shape via rotated points
        pts=[]
        for (px,py) in [(10,0),(-6,4),(-3,0),(-6,-4)]:
            rx=px*math.cos(rad)-py*math.sin(rad)+ix
            ry=px*math.sin(rad)+py*math.cos(rad)+iy
            pts.append((int(rx),int(ry)))
        if len(pts)>=3:
            pygame.draw.polygon(surf, MISSILE_COL, pts)
            pygame.draw.polygon(surf, (255,200,200), pts, 1)
        # Warning ring
        draw_circle_alpha(surf,MISSILE_COL,(ix,iy),14,100,width=2)

# ═══════════════════════════════════════════════════════════
# ROTATING SAW  (new enemy)
# ═══════════════════════════════════════════════════════════
class Saw:
    TEETH = 10
    def __init__(self):
        self.c = random.randint(2, GRID_COLS-3)
        self.r = random.randint(2, GRID_ROWS-3)
        # Move along a simple bouncing path
        self.vx = random.choice([-1,1]) * random.uniform(0.8,1.5)
        self.vy = random.choice([-1,1]) * random.uniform(0.8,1.5)
        self.px, self.py = cell_center(self.c, self.r)
        self.px, self.py = float(self.px), float(self.py)
        self.angle = 0.0
        self.radius = CELL//2 - 2
        self.alive  = True

    def update(self, walls_set):
        if not self.alive: return
        self.px += self.vx; self.py += self.vy
        self.angle = (self.angle + 4) % 360
        # Bounce off grid boundary
        if self.px-self.radius<PHYS_X:         self.px=PHYS_X+self.radius;         self.vx=abs(self.vx)
        if self.px+self.radius>PHYS_X+PHYS_W:  self.px=PHYS_X+PHYS_W-self.radius; self.vx=-abs(self.vx)
        if self.py-self.radius<PHYS_Y:         self.py=PHYS_Y+self.radius;         self.vy=abs(self.vy)
        if self.py+self.radius>PHYS_Y+PHYS_H:  self.py=PHYS_Y+PHYS_H-self.radius; self.vy=-abs(self.vy)
        # Update grid cell
        self.c, self.r = int((self.px-PHYS_X)//CELL), int((self.py-PHYS_Y)//CELL)
        self.c = clamp(self.c, 0, GRID_COLS-1)
        self.r = clamp(self.r, 0, GRID_ROWS-1)

    def draw(self, surf):
        if not self.alive: return
        ix, iy = int(self.px), int(self.py)
        R  = self.radius
        # Outer glow
        draw_circle_alpha(surf, SAW_COL, (ix,iy), R+4, 60)
        # Teeth
        for i in range(self.TEETH):
            a0 = math.radians(self.angle + i*360/self.TEETH)
            a1 = math.radians(self.angle + (i+0.5)*360/self.TEETH)
            x0,y0 = ix+int(math.cos(a0)*R),     iy+int(math.sin(a0)*R)
            x1,y1 = ix+int(math.cos(a1)*(R+5)), iy+int(math.sin(a1)*(R+5))
            x2,y2 = ix+int(math.cos(a1)*R),     iy+int(math.sin(a1)*R)
            pygame.draw.polygon(surf, SAW_TEETH, [(x0,y0),(x1,y1),(x2,y2)])
        # Hub
        pygame.draw.circle(surf, SAW_COL,   (ix,iy), R-2)
        pygame.draw.circle(surf, (80,80,100),(ix,iy), R//2)
        pygame.draw.circle(surf, (200,200,220),(ix,iy), R//4)

    def hits(self, snake_cell):
        sc, sr = snake_cell
        gc, gr = int((self.px-PHYS_X)//CELL), int((self.py-PHYS_Y)//CELL)
        return sc==gc and sr==gr

# ═══════════════════════════════════════════════════════════
# POWER-UP ITEM
# ═══════════════════════════════════════════════════════════
class PowerUp:
    def __init__(self, pu_type, col, row):
        self.pu_type = pu_type
        self.col, self.row = col, row
        self.alive = True

# ═══════════════════════════════════════════════════════════
# BACKGROUND + GRID
# ═══════════════════════════════════════════════════════════
def make_background():
    surf = pygame.Surface((WIN_W, WIN_H))
    for y in range(WIN_H):
        t=y/WIN_H
        r=int(BG_TOP[0]+(BG_BOT[0]-BG_TOP[0])*t)
        g=int(BG_TOP[1]+(BG_BOT[1]-BG_TOP[1])*t)
        b=int(BG_TOP[2]+(BG_BOT[2]-BG_TOP[2])*t)
        pygame.draw.line(surf,(r,g,b),(0,y),(WIN_W,y))
    return surf

def draw_grid(surf):
    gw,gh=GRID_COLS*CELL,GRID_ROWS*CELL; ox,oy=GRID_OX,GRID_OY
    pygame.draw.rect(surf,FLOOR_COL, (ox-2,oy-2,gw+4,gh+4))
    pygame.draw.rect(surf,BORDER_COL,(ox-2,oy-2,gw+4,gh+4),2,border_radius=4)
    for c in range(GRID_COLS+1): pygame.draw.line(surf,GRID_LINE,(ox+c*CELL,oy),(ox+c*CELL,oy+gh),1)
    for r in range(GRID_ROWS+1): pygame.draw.line(surf,GRID_LINE,(ox,oy+r*CELL),(ox+gw,oy+r*CELL),1)

# ═══════════════════════════════════════════════════════════
# HUD
# ═══════════════════════════════════════════════════════════
def draw_hud(surf, font, big_font, game):
    t=big_font.render("SNAKE  3D",True,SCORE_COL)
    surf.blit(t,(WIN_W//2-t.get_width()//2,12))
    for i,(label,col) in enumerate([
        (f"Score : {game.score}",     SCORE_COL),
        (f"Best  : {game.high_score}",TEXT_COL),
        (f"Level : {game.level}  [{game.difficulty}]",TEXT_COL),
    ]):
        surf.blit(font.render(label,True,col),(26,14+i*26))

    # Right side: enemy/boulder counts
    lines=[
        (f"Boulders : {len(game.boulders)}",WARN_COL),
        (f"Missiles : {sum(1 for m in game.missiles if m.alive)}",(255,100,100)),
        (f"Saws     : {sum(1 for s in game.saws if s.alive)}",(200,200,220)),
        (f"Walls    : {len(game.walls)}",(130,110,80)),
    ]
    for i,(label,col) in enumerate(lines):
        t2=font.render(label,True,col)
        surf.blit(t2,(WIN_W-t2.get_width()-26,14+i*26))

    # Active power-up bar
    py_bar = GRID_OY + PHYS_H + 8
    for i,(pu,frames) in enumerate(game.active_powerups.items()):
        col3=PU_COLORS[pu]; icon=PU_ICONS[pu]
        total=PU_DURATION[pu]; ratio=frames/total
        bx=GRID_OX+i*160; bw=150; bh=14
        pygame.draw.rect(surf,(40,40,70),(bx,py_bar,bw,bh),border_radius=4)
        fw=int(bw*ratio)
        if fw>0: pygame.draw.rect(surf,col3,(bx,py_bar,fw,bh),border_radius=4)
        pygame.draw.rect(surf,col3,(bx,py_bar,bw,bh),2,border_radius=4)
        lt=font.render(f"{icon} {pu.upper()}",True,col3)
        surf.blit(lt,(bx+2,py_bar-20))

    # Boulder warning
    if game.snake and not game.dead:
        hx,hy=cell_center(*game.snake[0])
        for b in game.boulders:
            if math.hypot(b.x-hx,b.y-hy)<CELL*2.5:
                w=font.render("⚠ BOULDER INCOMING!",True,WARN_COL)
                surf.blit(w,(WIN_W//2-w.get_width()//2,GRID_OY-30)); break
        for m in game.missiles:
            if m.alive and math.hypot(m.x-hx,m.y-hy)<CELL*3:
                w=font.render("🎯 MISSILE LOCKED!",True,(255,80,80))
                surf.blit(w,(WIN_W//2-w.get_width()//2,GRID_OY-52)); break

    ctrl=font.render("←↑→↓/WASD Move  |  P Pause  |  R Restart  |  ESC Quit",True,DIM)
    surf.blit(ctrl,(WIN_W//2-ctrl.get_width()//2,WIN_H-24))

    if game.dead:
        black_overlay(surf, 140)
        m1=big_font.render("GAME  OVER",True,DEAD_COL)
        m2=font.render(f"Score: {game.score}   High: {game.high_score}   Press R to restart",True,TEXT_COL)
        surf.blit(m1,(WIN_W//2-m1.get_width()//2,WIN_H//2-50))
        surf.blit(m2,(WIN_W//2-m2.get_width()//2,WIN_H//2+16))
    elif game.paused:
        black_overlay(surf,120)
        m=big_font.render("PAUSED",True,PAUSE_COL)
        surf.blit(m,(WIN_W//2-m.get_width()//2,WIN_H//2-24))

# ═══════════════════════════════════════════════════════════
# SNAKE GAME
# ═══════════════════════════════════════════════════════════
class SnakeGame:
    def __init__(self, difficulty="Medium"):
        self.difficulty = difficulty
        self.high_score = 0
        cfg=DIFFICULTIES[difficulty]
        self.base_fps   = cfg["snake_fps"]
        self.base_bspd  = cfg["boulder_speed"]
        self.base_bcount= cfg["boulder_count"]
        self.base_wcount= cfg["wall_count"]
        self.reset()

    def reset(self):
        mid_c,mid_r=GRID_COLS//2,GRID_ROWS//2
        self.snake     = [(mid_c,mid_r),(mid_c-1,mid_r),(mid_c-2,mid_r)]
        self.direction = (1,0); self.next_dir=(1,0)
        self.score=0; self.level=1
        self.dead=False; self.paused=False; self.tick=0; self.food_idx=0
        self.particles=[]; self.shockwaves=[]
        self.walls=self._place_walls(self.base_wcount)
        self.boulders=[Boulder(self.walls,self.base_bspd) for _ in range(self.base_bcount)]
        self.missiles=[]
        self.saws=[]
        self.powerups=[]
        self.active_powerups={}   # pu_type -> frames_remaining
        self._place_food()
        self._missile_timer=0
        self._saw_timer=0
        self._pu_timer=0

    def _place_walls(self,count):
        occ=set(getattr(self,'snake',[]))
        walls=set(); attempts=0
        while len(walls)<count and attempts<500:
            attempts+=1
            c=random.randint(2,GRID_COLS-3); r=random.randint(2,GRID_ROWS-3)
            if (c,r) not in occ: walls.add((c,r)); occ.add((c,r))
        return walls

    def _place_food(self):
        occ=set(self.snake)|self.walls
        while True:
            pos=(random.randint(0,GRID_COLS-1),random.randint(0,GRID_ROWS-1))
            if pos not in occ:
                self.food=pos; self.food_idx=(self.food_idx+1)%len(FOOD_PALS); break

    def _place_powerup(self):
        occ=set(self.snake)|self.walls|{self.food}
        occ|={(pu.col,pu.row) for pu in self.powerups}
        for _ in range(100):
            c=random.randint(0,GRID_COLS-1); r=random.randint(0,GRID_ROWS-1)
            if (c,r) not in occ:
                pu_type=random.choice([PU_SHIELD,PU_SPEED,PU_MAGNET])
                self.powerups.append(PowerUp(pu_type,c,r)); break

    def turn(self,dc,dr):
        if (dc,dr)!=(-self.direction[0],-self.direction[1]):
            self.next_dir=(dc,dr)

    def step(self):
        if self.dead or self.paused: return
        self.direction=self.next_dir
        hc,hr=self.snake[0]
        nc=(hc+self.direction[0])%GRID_COLS
        nr=(hr+self.direction[1])%GRID_ROWS
        new_head=(nc,nr)

        shielded=PU_SHIELD in self.active_powerups

        if new_head in self.snake[1:] or new_head in self.walls:
            self._die(); return

        # Saw collision (grid-based)
        for saw in self.saws:
            if saw.alive and saw.hits(new_head) and not shielded:
                self._die(); return

        self.snake.insert(0,new_head)

        # Food
        if new_head==self.food:
            pts=10*self.level; self.score+=pts
            self.high_score=max(self.high_score,self.score)
            fx,fy=cell_center(*self.food)
            self._burst(fx,fy,FOOD_PALS[self.food_idx][0],18)
            self.shockwaves.append(Shockwave(fx,fy,FOOD_PALS[self.food_idx][0]))
            SFX.eat()
            self._place_food()
            new_lvl=self.score//60+1
            if new_lvl>self.level:
                self.level=new_lvl
                self.boulders.append(Boulder(self.walls,self.base_bspd+self.level*0.3))
                nw=self._place_walls(2); self.walls|=nw
                for b in self.boulders: b.wall_set=self.walls
                SFX.level_up()
        else:
            self.snake.pop()

        # Power-up pickup
        for pu in self.powerups:
            if pu.alive and (pu.col,pu.row)==new_head:
                pu.alive=False
                self.active_powerups[pu.pu_type]=PU_DURATION[pu.pu_type]
                self._burst(*cell_center(pu.col,pu.row),PU_COLORS[pu.pu_type],20,speed=5)
                self.shockwaves.append(Shockwave(*cell_center(pu.col,pu.row),PU_COLORS[pu.pu_type]))
                SFX.powerup()

        self.powerups=[p for p in self.powerups if p.alive]

        # Magnet: nudge food toward head
        if PU_MAGNET in self.active_powerups and random.random()<0.15:
            hc2,hr2=self.snake[0]
            fc,fr=self.food
            dc2=hc2-fc; dr2=hr2-fr
            nc2=fc+(1 if dc2>0 else -1 if dc2<0 else 0)
            nr2=fr+(1 if dr2>0 else -1 if dr2<0 else 0)
            nc2=clamp(nc2,0,GRID_COLS-1); nr2=clamp(nr2,0,GRID_ROWS-1)
            if (nc2,nr2) not in self.snake and (nc2,nr2) not in self.walls:
                self.food=(nc2,nr2)

    def _die(self):
        self.dead=True; self.high_score=max(self.high_score,self.score)
        hx,hy=cell_center(*self.snake[0])
        self._burst(hx,hy,DEAD_COL,35,speed=6)
        self.shockwaves.append(Shockwave(hx,hy,DEAD_COL)); SFX.die()

    def _burst(self,x,y,color,count,speed=4):
        for _ in range(count): self.particles.append(Particle(x,y,color,speed=speed))

    def update_physics(self, dt):
        if self.paused or self.dead: return
        self.tick+=1

        # Power-up timers
        expired=[k for k,v in self.active_powerups.items() if v<=0]
        for k in expired: del self.active_powerups[k]
        for k in self.active_powerups: self.active_powerups[k]-=1

        # Spawn missile periodically
        self._missile_timer+=1
        spawn_interval=max(180,360-self.level*20)
        if self._missile_timer>=spawn_interval:
            self._missile_timer=0
            if sum(1 for m in self.missiles if m.alive)<self.level+1:
                self.missiles.append(Missile()); SFX.missile_warn()

        # Spawn saw periodically
        self._saw_timer+=1
        saw_interval=max(240,480-self.level*25)
        if self._saw_timer>=saw_interval:
            self._saw_timer=0
            if sum(1 for s in self.saws if s.alive)<self.level:
                self.saws.append(Saw())

        # Spawn power-up periodically
        self._pu_timer+=1
        if self._pu_timer>=300:
            self._pu_timer=0
            if len([p for p in self.powerups if p.alive])<2:
                self._place_powerup()

        # Update missiles
        shielded=PU_SHIELD in self.active_powerups
        if self.snake:
            hx,hy=cell_center(*self.snake[0])
            for m in self.missiles:
                m.update(hx,hy)
                if m.alive and math.hypot(m.x-hx,m.y-hy)<12:
                    if not shielded:
                        self._die()
                    self._burst(int(m.x),int(m.y),MISSILE_COL,20,speed=5)
                    self.shockwaves.append(Shockwave(m.x,m.y,MISSILE_COL))
                    m.alive=False

        # Update saws
        for saw in self.saws: saw.update(self.walls)

        # Remove dead enemies
        self.missiles=[m for m in self.missiles if m.alive]
        self.saws=[s for s in self.saws if s.alive]

        # Boulder physics
        all_events=[]
        for b in self.boulders: all_events.extend(b.update(dt,self.boulders))
        for (kind,ex,ey) in all_events:
            if kind=='boulder_collision':
                self.shockwaves.append(Shockwave(ex,ey,SHOCKWAVE_COL))
                self._burst(ex,ey,random.choice(DEBRIS_COLS),6,speed=3); SFX.bounce()
            elif kind=='wall_bounce':
                self._burst(ex,ey,BOULDER_COL,4,speed=2)

        # Boulder vs snake head
        if self.snake:
            hx,hy=cell_center(*self.snake[0])
            for b in self.boulders:
                if b.alive and math.hypot(b.x-hx,b.y-hy)<b.r+CELL//2:
                    if not shielded: self._die()
                    b.vx*=-0.5; b.vy*=-0.5; break

        # Boulder vs food
        if self.snake and not self.dead:
            fc,fr=self.food; fx,fy=cell_center(fc,fr)
            for b in self.boulders:
                if b.alive and math.hypot(b.x-fx,b.y-fy)<b.r+CELL//2:
                    self.score+=25*self.level; self.high_score=max(self.high_score,self.score)
                    self._burst(fx,fy,FOOD_PALS[self.food_idx][0],22,speed=5)
                    self.shockwaves.append(Shockwave(fx,fy,(255,255,100)))
                    self._place_food(); b.vx*=-RESTITUTION; b.vy*=-RESTITUTION; break

        # Particles + shockwaves
        self.particles=[p for p in self.particles if p.life>0]
        self.shockwaves=[s for s in self.shockwaves if s.alive]
        for p in self.particles:  p.update()
        for s in self.shockwaves: s.update()

    def draw(self, surf):
        for (wc,wr) in self.walls: draw_wall_cube(surf,wc,wr)
        for pu in self.powerups:
            if pu.alive: draw_powerup_cube(surf,pu.col,pu.row,pu.pu_type,self.tick)

        # Snake
        n=len(self.snake)
        shielded=PU_SHIELD in self.active_powerups
        for i,(c,r) in enumerate(self.snake):
            if shielded:
                pal=SHIELD_PAL
            elif i==0:
                pal=SNAKE_HEAD_PAL
            elif i<n-1:
                t2=i/max(1,n-2)
                pal=[tuple(int(SNAKE_BODY_PAL[j][k]*(1-t2*0.38)) for k in range(3)) for j in range(3)]
            else:
                pal=SNAKE_TAIL_PAL
            draw_cube(surf,c,r,pal)
            if i==0: self._draw_eyes(surf,c,r)

        # Shield glow
        if shielded and self.snake:
            hx,hy=cell_center(*self.snake[0])
            a=int(80+40*abs(math.sin(self.tick*0.15)))
            draw_circle_alpha(surf,(80,160,255),(hx,hy),CELL+4,a,width=3)

        draw_food_cube(surf,*self.food,FOOD_PALS[self.food_idx],self.tick)

        for s in self.shockwaves: s.draw(surf)
        for b in self.boulders:   b.draw(surf)
        for m in self.missiles:   m.draw(surf)
        for s in self.saws:       s.draw(surf)
        for p in self.particles:  p.draw(surf)

    def _draw_eyes(self,surf,c,r):
        x,y=cell_to_screen(c,r); dc,dr=self.direction
        cx,cy=x+CELL//2,y+CELL//2; perp=(-dr,dc)
        for sign in (+1,-1):
            ox=dc*5+perp[0]*5*sign; oy=dr*5+perp[1]*5*sign
            pygame.draw.circle(surf,(255,255,255),(cx+ox,cy+oy),3)
            pygame.draw.circle(surf,(10,10,10),(cx+ox+dc,cy+oy+dr),2)

# ═══════════════════════════════════════════════════════════
# SCREENS
# ═══════════════════════════════════════════════════════════
def draw_button(surf, font, text, rect, hovered, color=SCORE_COL):
    col = tuple(min(255, c+40) for c in color) if hovered else color
    bg  = (30,36,70) if not hovered else (45,55,100)
    pygame.draw.rect(surf, bg,  rect, border_radius=8)
    pygame.draw.rect(surf, col, rect, 2, border_radius=8)
    t=font.render(text,True,col)
    surf.blit(t,(rect[0]+rect[2]//2-t.get_width()//2,
                 rect[1]+rect[3]//2-t.get_height()//2))

def difficulty_screen(screen, bg, font, big_font):
    clock=pygame.time.Clock()
    buttons={d:pygame.Rect(WIN_W//2-120, 240+i*80, 240, 50)
             for i,d in enumerate(["Easy","Medium","Hard"])}
    lb_btn=pygame.Rect(WIN_W//2-120, 520, 240, 44)
    while True:
        mx,my=pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
                pygame.quit(); sys.exit()
            if event.type==pygame.MOUSEBUTTONDOWN:
                for d,r in buttons.items():
                    if r.collidepoint(mx,my): SFX.menu_select(); return d, False
                if lb_btn.collidepoint(mx,my): SFX.menu_select(); return None, True

        screen.blit(bg,(0,0))
        black_overlay(screen, 60)
        t=big_font.render("SNAKE  3D",True,SCORE_COL)
        screen.blit(t,(WIN_W//2-t.get_width()//2, 100))
        sub=font.render("ULTIMATE  EDITION",True,DIM)
        screen.blit(sub,(WIN_W//2-sub.get_width()//2,158))
        choose=font.render("— Select Difficulty —",True,TEXT_COL)
        screen.blit(choose,(WIN_W//2-choose.get_width()//2,208))

        col_map={"Easy":(80,220,100),"Medium":SCORE_COL,"Hard":(255,80,80)}
        for d,r in buttons.items():
            draw_button(screen,font,d,r,r.collidepoint(mx,my),col_map[d])
        draw_button(screen,font,"🏆  Leaderboard",lb_btn,lb_btn.collidepoint(mx,my),(200,180,80))

        pygame.display.flip(); clock.tick(60)

def leaderboard_screen(screen, bg, font, big_font):
    clock=pygame.time.Clock(); board=load_leaderboard()
    back=pygame.Rect(WIN_W//2-80,WIN_H-70,160,44)
    while True:
        mx,my=pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_RETURN):
                return
            if event.type==pygame.MOUSEBUTTONDOWN and back.collidepoint(mx,my): return

        screen.blit(bg,(0,0)); black_overlay(screen,70)
        t=big_font.render("LEADERBOARD",True,(200,180,80))
        screen.blit(t,(WIN_W//2-t.get_width()//2,40))
        pygame.draw.line(screen,(200,180,80),(100,100),(WIN_W-100,100),1)

        headers=["Rank","Name","Score","Difficulty","Date"]
        col_x=[100,200,420,580,730]
        for i,(h,cx) in enumerate(zip(headers,col_x)):
            ht=font.render(h,True,DIM); screen.blit(ht,(cx,120))

        if not board:
            nt=font.render("No scores yet — play a game!",True,TEXT_COL)
            screen.blit(nt,(WIN_W//2-nt.get_width()//2,220))
        for i,entry in enumerate(board):
            y=150+i*42; col=(200,180,80) if i==0 else TEXT_COL
            rank_colors=[(200,180,80),(180,180,180),(180,120,60)]
            rc=rank_colors[i] if i<3 else TEXT_COL
            for val,cx in zip(
                [f"#{i+1}",entry.get("name","???"),str(entry.get("score",0)),
                 entry.get("diff","?"),entry.get("date","?")], col_x):
                screen.blit(font.render(val,True,rc if cx==100 else col),(cx,y))

        draw_button(screen,font,"← Back",back,back.collidepoint(mx,my))
        pygame.display.flip(); clock.tick(60)

def name_entry_screen(screen, bg, font, big_font, score, difficulty):
    clock=pygame.time.Clock(); name=""; active=True
    ok_btn=pygame.Rect(WIN_W//2-80,400,160,44)
    while active:
        mx,my=pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type==pygame.QUIT: pygame.quit(); sys.exit()
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_RETURN and name.strip():
                    active=False
                elif event.key==pygame.K_BACKSPACE:
                    name=name[:-1]
                elif len(name)<12 and event.unicode.isprintable():
                    name+=event.unicode
            if event.type==pygame.MOUSEBUTTONDOWN:
                if ok_btn.collidepoint(mx,my) and name.strip(): active=False

        screen.blit(bg,(0,0)); black_overlay(screen,80)
        t=big_font.render("GAME  OVER",True,DEAD_COL)
        screen.blit(t,(WIN_W//2-t.get_width()//2,120))
        s=font.render(f"Score: {score}  |  {difficulty}",True,SCORE_COL)
        screen.blit(s,(WIN_W//2-s.get_width()//2,195))
        p=font.render("Enter your name for the leaderboard:",True,TEXT_COL)
        screen.blit(p,(WIN_W//2-p.get_width()//2,250))
        # Input box
        ib=pygame.Rect(WIN_W//2-120,290,240,44)
        pygame.draw.rect(screen,(30,36,70),ib,border_radius=6)
        pygame.draw.rect(screen,SCORE_COL,ib,2,border_radius=6)
        nt=big_font.render(name+"_",True,SCORE_COL)
        screen.blit(nt,(ib.x+10,ib.y+6))
        draw_button(screen,font,"✔  Save Score",ok_btn,ok_btn.collidepoint(mx,my))
        pygame.display.flip(); clock.tick(60)

    board=add_score(name.strip() or "Anonymous", score, difficulty)
    return board

# ═══════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════
def main():
    pygame.init()
    screen   = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("Snake 3D — Ultimate Edition")
    clock    = pygame.time.Clock()
    font     = pygame.font.SysFont("consolas", 18, bold=True)
    big_font = pygame.font.SysFont("consolas", 42, bold=True)
    bg       = make_background()

    while True:
        # Difficulty / menu screen
        difficulty, show_lb = difficulty_screen(screen, bg, font, big_font)
        if show_lb:
            leaderboard_screen(screen, bg, font, big_font)
            continue

        game      = SnakeGame(difficulty)
        last_step = time.time()
        score_saved = False

        while True:
            dt = clock.tick(60) / 1000.0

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
                    if k == pygame.K_r and game.dead:
                        break
                    if k == pygame.K_ESCAPE:
                        pygame.quit(); sys.exit()
            else:
                # Save score on first death
                if game.dead and not score_saved:
                    score_saved = True
                    if game.score > 0:
                        name_entry_screen(screen, bg, font, big_font,
                                          game.score, difficulty)

                # Snake step
                if not game.dead:
                    spd_mult = 0.6 if PU_SPEED in game.active_powerups else 1.0
                    interval = spd_mult / (game.base_fps + (game.level-1)*0.8)
                    now = time.time()
                    if now - last_step >= interval:
                        game.step(); last_step = now

                game.update_physics(dt * 60)

                screen.blit(bg, (0, 0))
                draw_grid(screen)
                game.draw(screen)
                draw_hud(screen, font, big_font, game)
                pygame.display.flip()
                continue
            break  # R pressed → back to menu

if __name__ == "__main__":
    main()
