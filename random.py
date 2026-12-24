import pygame
import random
import math
import sys

# Optional numpy import for procedural brown-noise rain audio
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# --- Configuration ---
WIDTH, HEIGHT = 900, 600
FPS = 60

# Warm Color Palette
BG_DARK = (24, 20, 28)
WALL_COLOR = (45, 34, 42)
FLOOR_COLOR = (34, 24, 26)
WINDOW_NIGHT = (18, 26, 44)
WINDOW_FRAME = (72, 52, 48)
RAIN_COLOR = (130, 160, 200, 140)
MANTEL_COLOR = (84, 54, 44)
BRICK_COLOR = (68, 42, 42)
CAT_COLOR = (218, 142, 86)
MUG_COLOR = (225, 215, 200)
TEXT_COLOR = (235, 220, 200)

pygame.init()
pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Rainy Cabin — A Cozy Experience")
clock = pygame.time.Clock()
font = pygame.font.SysFont("georgia", 18, italic=True)
small_font = pygame.font.SysFont("georgia", 14)

# --- Procedural Rain Audio ---
def create_rain_sound():
    if not HAS_NUMPY:
        return None
    sample_rate = 22050
    duration = 4.0
    n_samples = int(sample_rate * duration)
    # Generate white noise and integrate it into warm brown noise
    white = np.random.uniform(-1, 1, n_samples)
    brown = np.cumsum(white)
    # Normalize and soften volume
    brown = brown / np.max(np.abs(brown)) * 0.12
    # Stereo slight offset
    stereo = np.column_stack((brown, np.roll(brown, 100)))
    sound_array = (stereo * 32767).astype(np.int16)
    return pygame.sndarray.make_sound(sound_array)

rain_sound = create_rain_sound()
if rain_sound:
    rain_sound.play(loops=-1)

# --- Particle Classes ---
class Raindrop:
    def __init__(self, win_rect):
        self.win = win_rect
        self.reset()
        self.y = random.uniform(self.win.top, self.win.bottom)

    def reset(self):
        self.x = random.uniform(self.win.left, self.win.right)
        self.y = self.win.top - random.uniform(5, 50)
        self.speed = random.uniform(6, 11)
        self.length = random.uniform(8, 16)

    def update(self):
        self.y += self.speed
        self.x -= 1.2  # Slight wind slant
        if self.y > self.win.bottom or self.x < self.win.left:
            self.reset()

    def draw(self, surf):
        end_x = self.x - 1.5
        end_y = self.y + self.length
        pygame.draw.line(surf, RAIN_COLOR, (self.x, self.y), (end_x, end_y), 1)

class Ember:
    def __init__(self, x, y, intensity):
        self.x = x + random.uniform(-35, 35)
        self.y = y + random.uniform(-10, 5)
        self.vx = random.uniform(-0.4, 0.4)
        self.vy = random.uniform(-1.5, -0.5) * (0.5 + intensity * 0.8)
        self.life = 1.0
        self.decay = random.uniform(0.01, 0.025)
        self.size = random.uniform(2, 5)

    def update(self):
        self.x += self.vx + math.sin(self.y * 0.05) * 0.3
        self.y += self.vy
        self.life -= self.decay

    def draw(self, surf):
        if self.life > 0:
            r = 255
            g = int(max(60, min(220, self.life * 220)))
            b = int(max(0, (self.life - 0.5) * 100))
            radius = max(1, int(self.size * self.life))
            pygame.draw.circle(surf, (r, g, b), (int(self.x), int(self.y)), radius)

class Steam:
    def __init__(self, x, y):
        self.x = x + random.uniform(-8, 8)
        self.y = y
        self.vy = random.uniform(-0.6, -0.3)
        self.life = 1.0
        self.phase = random.uniform(0, math.pi * 2)

    def update(self):
        self.y += self.vy
        self.phase += 0.05
        self.x += math.sin(self.phase) * 0.4
        self.life -= 0.008

    def draw(self, surf):
        if self.life > 0:
            alpha = int(self.life * 90)
            s = pygame.Surface((12, 12), pygame.SRCALPHA)
            pygame.draw.circle(s, (240, 240, 245, alpha), (6, 6), int(5 * (1.2 - self.life * 0.5)))
            surf.blit(s, (self.x - 6, self.y - 6))

class FloatingHeart:
    def __init__(self, x, y):
        self.x = x + random.uniform(-15, 15)
        self.y = y
        self.vy = -0.8
        self.life = 1.0

    def update(self):
        self.y += self.vy
        self.life -= 0.015

    def draw(self, surf):
        if self.life > 0:
            alpha = int(self.life * 255)
            txt = small_font.render("♥", True, (240, 120, 130))
            txt.set_alpha(alpha)
            surf.blit(txt, (self.x, self.y))

# --- Scene Objects ---
window_rect = pygame.Rect(90, 90, 240, 260)
fireplace_rect = pygame.Rect(460, 220, 240, 230)
hearth_rect = pygame.Rect(500, 310, 160, 140)
cat_rect = pygame.Rect(350, 430, 90, 55)
mug_rect = pygame.Rect(735, 425, 36, 42)
record_rect = pygame.Rect(140, 415, 95, 35)

raindrops = [Raindrop(window_rect) for _ in range(95)]
embers = []
steams = []
hearts = []

# Game State
fire_warmth = 0.75       # 0.0 to 1.0
tea_warmth = 1.0         # 0.0 to 1.0
cat_purring = 0.0        # Timer for purr animation
lofi_playing = True
time_tick = 0
status_message = "Click the fire to stoke it, pet the cat, or sip your tea."
msg_timer = 300

def set_message(text):
    global status_message, msg_timer
    status_message = text
    msg_timer = 220

# --- Main Loop ---
running = True
while running:
    dt = clock.tick(FPS) / 1000.0
    time_tick += dt
    mouse_pos = pygame.mouse.get_pos()

    # Events
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if fireplace_rect.collidepoint(mouse_pos):
                fire_warmth = min(1.0, fire_warmth + 0.3)
                for _ in range(18):
                    embers.append(Ember(hearth_rect.centerx, hearth_rect.bottom - 15, 1.2))
                set_message("You add a dry oak log. The fire crackles warmly.")
            elif cat_rect.collidepoint(mouse_pos):
                cat_purring = 2.5
                for _ in range(3):
                    hearts.append(FloatingHeart(cat_rect.centerx, cat_rect.top))
                set_message("Mrrrp... The cat curls tighter and purrs softly.")
            elif mug_rect.collidepoint(mouse_pos):
                if tea_warmth > 0.2:
                    tea_warmth = max(0.0, tea_warmth - 0.25)
                    set_message("You take a slow sip of chamomile tea. Pure peace.")
                else:
                    tea_warmth = 1.0
                    set_message("You pour a fresh, steaming cup of tea.")
            elif record_rect.collidepoint(mouse_pos):
                lofi_playing = not lofi_playing
                if rain_sound:
                    if lofi_playing:
                        rain_sound.play(loops=-1)
                        set_message("You listen to the gentle rain against the glass.")
                    else:
                        rain_sound.stop()
                        set_message("You enjoy the quiet stillness of the cabin.")

    # Passive Updates
    fire_warmth = max(0.15, fire_warmth - 0.012 * dt)
    if cat_purring > 0:
        cat_purring = max(0.0, cat_purring - dt)

    # Spawn Particles
    if random.random() < fire_warmth * 0.7:
        embers.append(Ember(hearth_rect.centerx, hearth_rect.bottom - 15, fire_warmth))
    if tea_warmth > 0.25 and random.random() < 0.12 * tea_warmth:
        steams.append(Steam(mug_rect.centerx, mug_rect.top))

    # Update Particles
    for r in raindrops:
        r.update()
    embers = [e for e in embers if e.life > 0]
    for e in embers:
        e.update()
    steams = [s for s in steams if s.life > 0]
    for s in steams:
        s.update()
    hearts = [h for h in hearts if h.life > 0]
    for h in hearts:
        h.update()

    # --- Drawing ---
    screen.fill(WALL_COLOR)

    # Floor & Rug
    pygame.draw.rect(screen, FLOOR_COLOR, (0, 450, WIDTH, HEIGHT - 450))
    pygame.draw.ellipse(screen, (115, 52, 54), (270, 465, 420, 95))
    pygame.draw.ellipse(screen, (145, 76, 68), (290, 475, 380, 75), 3)

    # Window & Rain
    pygame.draw.rect(screen, WINDOW_NIGHT, window_rect)
    # Soft moon glow outside
    pygame.draw.circle(screen, (36, 48, 76), (window_rect.right - 55, window_rect.top + 55), 24)
    for r in raindrops:
        r.draw(screen)
    # Window Panes & Frame
    pygame.draw.rect(screen, WINDOW_FRAME, window_rect, 10)
    pygame.draw.line(screen, WINDOW_FRAME, (window_rect.centerx, window_rect.top), (window_rect.centerx, window_rect.bottom), 6)
    pygame.draw.line(screen, WINDOW_FRAME, (window_rect.left, window_rect.centery), (window_rect.right, window_rect.centery), 6)

    # Side Table & Tea
    pygame.draw.rect(screen, (64, 42, 36), (710, 465, 90, 12))
    pygame.draw.rect(screen, (52, 34, 30), (722, 477, 10, 60))
    pygame.draw.rect(screen, (52, 34, 30), (778, 477, 10, 60))
    # Mug
    pygame.draw.rect(screen, MUG_COLOR, mug_rect, border_radius=5)
    pygame.draw.arc(screen, MUG_COLOR, (mug_rect.right - 6, mug_rect.top + 8, 14, 22), -math.pi/2, math.pi/2, 3)
    for s in steams:
        s.draw(screen)

    # Small Radio / Sound Box on Left Table
    pygame.draw.rect(screen, (64, 42, 36), (120, 450, 135, 12))
    pygame.draw.rect(screen, (52, 34, 30), (132, 462, 10, 65))
    pygame.draw.rect(screen, (52, 34, 30), (232, 462, 10, 65))
    pygame.draw.rect(screen, (95, 65, 52), record_rect, border_radius=6)
    indicator_col = (140, 210, 150) if lofi_playing else (120, 90, 85)
    pygame.draw.circle(screen, indicator_col, (record_rect.left + 20, record_rect.centery), 5)

    # Fireplace Structure
    pygame.draw.rect(screen, BRICK_COLOR, fireplace_rect, border_top_left_radius=8, border_top_right_radius=8)
    pygame.draw.rect(screen, MANTEL_COLOR, (fireplace_rect.left - 18, fireplace_rect.top - 14, fireplace_rect.width + 36, 20), border_radius=4)
    pygame.draw.rect(screen, (22, 16, 18), hearth_rect, border_top_left_radius=45, border_top_right_radius=45)

    # Logs in Hearth
    pygame.draw.rect(screen, (58, 34, 24), (hearth_rect.left + 25, hearth_rect.bottom - 18, 110, 14), border_radius=5)
    pygame.draw.rect(screen, (48, 28, 20), (hearth_rect.left + 40, hearth_rect.bottom - 26, 80, 12), border_radius=5)
    # Layered Animated Fire
    flicker = math.sin(time_tick * 14) * 4 + math.cos(time_tick * 23) * 3
    flame_h = int(75 * fire_warmth + flicker)
    flame_w = int(52 * fire_warmth)
    cx, by = hearth_rect.centerx, hearth_rect.bottom - 16
    if fire_warmth > 0.1:
    # Outer orange flame
        pygame.draw.polygon(screen, (235, 105, 35), [(cx - flame_w, by), (cx + flame_w, by), (cx + flicker * 0.5, by - flame_h)])
        # Inner yellow core
        pygame.draw.polygon(screen, (255, 205, 80), [(cx - flame_w * 0.55, by), (cx + flame_w * 0.55, by), (cx - flicker * 0.3, by - flame_h * 0.65)])
        for e in embers:
            e.draw(screen)
            # Ambient Warm Glow Overlay from Fireplace
            glow_radius = int(260 + 140 * fire_warmth + flicker * 2)
            glow_surf = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
            glow_alpha = int(38 * fire_warmth)
            pygame.draw.circle(glow_surf, (255, 155, 65, glow_alpha), (glow_radius, glow_radius), glow_radius)
            screen.blit(glow_surf, (cx - glow_radius, by - 40 - glow_radius), special_flags=pygame.BLEND_RGBA_ADD)
    # Sleeping Cat (breathes gently)
    breath = math.sin(time_tick * (6.0 if cat_purring > 0 else 2.2)) * (2.5 if cat_purring > 0 else 1.5)
    body_rect = pygame.Rect(cat_rect.x, cat_rect.y - breath, cat_rect.width, cat_rect.height + breath)
    pygame.draw.ellipse(screen, CAT_COLOR, body_rect)
    # Cat Head & Ears
    head_x, head_y = cat_rect.left + 18, cat_rect.top + 12 - breath * 0.5
    pygame.draw.circle(screen, CAT_COLOR, (int(head_x), int(head_y)), 18)
    pygame.draw.polygon(screen, CAT_COLOR, [(head_x - 14, head_y - 10), (head_x - 16, head_y - 26), (head_x - 3, head_y - 16)])
    pygame.draw.polygon(screen, CAT_COLOR, [(head_x + 4, head_y - 16), (head_x + 14, head_y - 26), (head_x + 15, head_y - 10)])
    # Closed happy eyes
    pygame.draw.arc(screen, (60, 35, 25), (head_x - 10, head_y - 4, 8, 6), math.pi, 2 * math.pi, 2)
    pygame.draw.arc(screen, (60, 35, 25), (head_x + 2, head_y - 4, 8, 6), math.pi, 2 * math.pi, 2)
    # Swishing Tail
    tail_wag = math.sin(time_tick * 2.5) * 8
    pygame.draw.arc(screen, CAT_COLOR, (cat_rect.right - 25, cat_rect.bottom - 28 + tail_wag * 0.3, 42, 24), -0.5, math.pi, 7)
    for h in hearts:
        h.draw(screen)
        # Subtle Hover Highlights
        for rect, label in [(fireplace_rect, "Stoke Fire"), (cat_rect, "Pet Cat"), (mug_rect, "Sip / Refill Tea"), (record_rect, "Toggle Rain Audio")]:
            if rect.collidepoint(mouse_pos):
                hint = small_font.render(label, True, TEXT_COLOR)
                screen.blit(hint, (mouse_pos[0] + 12, mouse_pos[1] - 10))
                # Cozy Narrative Caption
            if msg_timer > 0:
                msg_timer -= 1
                alpha = min(255, msg_timer * 4)
                text_surf = font.render(status_message, True, TEXT_COLOR)
                text_surf.set_alpha(alpha)
                screen.blit(text_surf, (WIDTH // 2 - text_surf.get_width() // 2, 32))
            pygame.display.flip()
            pygame.quit()
            sys.exit()
