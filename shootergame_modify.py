from pygame import *
from random import *
from time import time as timer
import math as mt   # di-import SETELAH pygame supaya tidak tertimpa pygame.math


# =====================================================
# PENGATURAN (silakan diubah untuk balancing)
# =====================================================
win_width = 700
win_height = 500
window = display.set_mode((win_width, win_height))
display.set_caption("Shooter Game")

FPS = 40
RELOAD_TIME = 3      # detik reload (sama seperti kode asli)
TWIN_DELAY = 0.5     # jeda tembakan Space Twins (detik)
TECH_EVERY = 2       # cincin listrik keluar tiap N kali tembak


# font
font.init()
font_big = font.Font(None, 72)
font1 = font.Font(None, 50)
font2 = font.Font(None, 36)
font_card = font.Font(None, 30)
font_small = font.Font(None, 24)


# =====================================================
# LOAD GAMBAR (kalau file tidak ada, dibuat placeholder)
# =====================================================
_img_cache = {}


def load_img(name, size, fallback=(90, 90, 120)):
    k = (name, size)
    if k in _img_cache:
        return _img_cache[k]
    try:
        img = transform.scale(image.load(name).convert_alpha(), size)
    except Exception:
        print('[!] gambar tidak ditemukan, pakai placeholder:', name)
        img = Surface(size)
        img.fill(fallback)
        draw.rect(img, (255, 255, 255), img.get_rect(), 2)
        label = font_small.render(name.replace('.png', '').replace('.jpg', ''), True, (255, 255, 255))
        img.blit(label, label.get_rect(center=img.get_rect().center))
    _img_cache[k] = img
    return img


background = load_img("galaxy.jpg", (win_width, win_height), (5, 5, 30))


# musik
mixer.init()
current_music = None

# daftar musik, dicoba dari yang paling atas; kalau file tidak ada pakai yang berikutnya
MUSIC_NORMAL = ['newmusic.ogg']
MUSIC_BOSS = ['boss.ogg']


def play_music(choices):
    # ganti musik latar; kalau musik yang sama sudah main, tidak diulang dari awal
    global current_music
    for name in choices:
        if name == current_music:
            return
        try:
            mixer.music.load(name)
            mixer.music.play(-1)
            current_music = name
            return
        except Exception:
            print('[!] musik tidak ditemukan / gagal dimuat:', name)
    print('[!] tidak ada file musik yang bisa diputar')


play_music(MUSIC_NORMAL)           # musik biasa
fire_sound = mixer.Sound('fire.ogg')


# timer
clock = time.Clock()


# =====================================================
# DATA CARD
# =====================================================
CARDS = {
    'laser': dict(name='Laser', desc='Tembakan berubah jadi laser yang menembus musuh',
                  file='laser card.png', unique=True, color=(0, 150, 200)),
    'twins': dict(name='Space Twins', desc='2 astronot menembak laser di kiri & kanan roket (damage kecil)',
                  file='space card.png', unique=True, color=(150, 90, 200)),
    'tech': dict(name='Block of Tech', desc='Mengeluarkan lingkaran listrik yang menyambar musuh',
                 file='tech card.png', unique=True, color=(40, 120, 220)),
    'dmg': dict(name='Damage Up', desc='Damage +1',
                file='dmg up.png', unique=False, color=(200, 60, 60)),
    'shoot': dict(name='Shoot Faster', desc='Tembak lebih cepat dan peluru bertambah',
                  file='shoot card.png', unique=False, color=(220, 150, 40)),
    'inv': dict(name='Inventory Up', desc='Amunisi sebelum reload +5 (5 jadi 10)',
                file='inv card.png', unique=False, color=(60, 160, 90)),
    'health': dict(name='Health Up', desc='+1 heart dan sembuhkan 1 heart',
                   file='health up.png', unique=False, color=(220, 70, 120)),
}
card_imgs = {k: load_img(c['file'], (150, 210), c['color']) for k, c in CARDS.items()}
card_rects = [Rect(95 + i * 180, 130, 150, 210) for i in range(3)]


# =====================================================
# STATUS PEMAIN (berubah karena card)
# =====================================================
class Stats:
    def reset(self):
        self.max_hp = 6          # 6 = 3 heart (1 hit = setengah heart = 1)
        self.hp = 6
        self.dmg = 1
        self.fire_delay = 0.25   # jeda antar tembakan (detik)
        self.shoot_level = 0     # jumlah card Shoot Faster
        self.bullet_count = 1
        self.max_ammo = 5        # jumlah tembakan sebelum reload
        self.laser = False
        self.twins = False
        self.tech = False
        self.shots = 0


stats = Stats()
stats.reset()


# =====================================================
# CLASS SPRITE
# =====================================================
class GameSprite(sprite.Sprite):
    # class constructor
    def __init__(self, player_image, player_x, player_y, size_x, size_y, player_speed):
        sprite.Sprite.__init__(self)
        self.image = load_img(player_image, (size_x, size_y))
        self.speed = player_speed

        self.rect = self.image.get_rect()
        self.rect.x = player_x
        self.rect.y = player_y

    # metode reset untuk menggambar
    def reset(self):
        window.blit(self.image, (self.rect.x, self.rect.y))


# class player
class Player(GameSprite):
    invul_until = 0

    # hitbox lebih kecil dari gambar supaya lebih adil
    def hitbox(self):
        return self.rect.inflate(-30, -30)

    # method untuk menggerakkan player
    def update(self):
        keys = key.get_pressed()
        if (keys[K_LEFT] or keys[K_a]) and self.rect.x > 5:
            self.rect.x -= self.speed
        if (keys[K_RIGHT] or keys[K_d]) and self.rect.x < win_width - 80:
            self.rect.x += self.speed


# musuh biasa (ufo / asteroid)
class Enemy(GameSprite):
    def __init__(self, img, x, y, size_x, size_y, speed, hp=1, points=1):
        GameSprite.__init__(self, img, x, y, size_x, size_y, speed)
        self.hp = hp
        self.points = points

    def update(self):
        global lost
        self.rect.y += self.speed
        if self.rect.y > win_height:
            lost += 1
            self.kill()


# peluru biasa pemain
class Bullet(GameSprite):
    def __init__(self, player_image, x, y, size_x, size_y, speed, damage=1, vx=0):
        GameSprite.__init__(self, player_image, x, y, size_x, size_y, speed)
        self.damage = damage
        self.vx = vx
        self.pierce = False
        self.hit_ids = set()

    def update(self):
        self.rect.y += self.speed
        self.rect.x += self.vx
        if self.rect.bottom < 0 or self.rect.right < 0 or self.rect.left > win_width:
            self.kill()


# laser (dipakai card Laser dan Space Twins)
class Laser(sprite.Sprite):
    def __init__(self, x, y, damage, w=8, h=70, color=(0, 255, 255), speed=-24, pierce=True):
        sprite.Sprite.__init__(self)
        self.image = Surface((w, h), SRCALPHA)
        self.image.fill(color)
        draw.rect(self.image, (255, 255, 255), (w // 3, 0, max(1, w // 3), h))
        self.rect = self.image.get_rect(midbottom=(int(x), int(y)))
        self.speed = speed
        self.damage = damage
        self.pierce = pierce
        self.hit_ids = set()

    def update(self):
        self.rect.y += self.speed
        if self.rect.bottom < 0:
            self.kill()


# lingkaran listrik (card Block of Tech)
class TechRing(sprite.Sprite):
    def __init__(self, x, y, damage):
        sprite.Sprite.__init__(self)
        self.cx = float(x)
        self.cy = float(y)
        self.radius = 20.0
        self.damage = damage
        self.pierce = True
        self.hit_ids = set()
        self.build()

    def build(self):
        size = int(self.radius * 2 + 24)
        self.image = Surface((size, size), SRCALPHA)
        c = size // 2
        for color, width, jitter in (((90, 170, 255), 5, 5), ((190, 245, 255), 2, 4)):
            pts = []
            n = 28
            for i in range(n):
                a = 2 * mt.pi * i / n
                r = self.radius + randint(-jitter, jitter)
                pts.append((c + mt.cos(a) * r, c + mt.sin(a) * r))
            draw.lines(self.image, color, True, pts, width)
        self.rect = self.image.get_rect(center=(int(self.cx), int(self.cy)))

    def update(self):
        self.cy -= 5
        self.radius = min(70.0, self.radius + 0.6)
        self.build()
        if self.cy + self.radius < 0:
            self.kill()


# peluru musuh (dari boss)
class EnemyBullet(sprite.Sprite):
    def __init__(self, x, y, vx, vy):
        sprite.Sprite.__init__(self)
        self.image = Surface((16, 16), SRCALPHA)
        draw.circle(self.image, (255, 60, 60), (8, 8), 8)
        draw.circle(self.image, (255, 220, 120), (8, 8), 4)
        self.rect = self.image.get_rect(center=(int(x), int(y)))
        self.fx = float(self.rect.x)
        self.fy = float(self.rect.y)
        self.vx = vx
        self.vy = vy

    def update(self):
        self.fx += self.vx
        self.fy += self.vy
        self.rect.x = int(self.fx)
        self.rect.y = int(self.fy)
        if (self.rect.top > win_height or self.rect.bottom < 0 or
                self.rect.right < 0 or self.rect.left > win_width):
            self.kill()


# BOSS: ufo besar
class Boss(GameSprite):
    def __init__(self, stage_no):
        GameSprite.__init__(self, 'ufo.png', win_width // 2 - 110, -150, 220, 140,
                            min(2 + stage_no // 2, 7))
        self.stage = stage_no
        self.max_hp = 15 + 10 * stage_no
        self.hp = self.max_hp
        self.points = 20 + 5 * stage_no
        self.dir = 1
        self.shot_delay = max(0.6, 1.8 - 0.2 * stage_no)
        self.last_shot = timer() + 1.0

    def update(self):
        # masuk dari atas dulu
        if self.rect.y < 20:
            self.rect.y += 3
            return

        # gerak kiri-kanan
        self.rect.x += self.speed * self.dir
        if self.rect.right >= win_width:
            self.dir = -1
        if self.rect.left <= 0:
            self.dir = 1

        # menembak ke arah pemain
        now = timer()
        if now - self.last_shot >= self.shot_delay:
            self.last_shot = now
            self.shoot()

    def shoot(self):
        # makin tinggi stage / makin sedikit hp, makin banyak peluru
        n = 1 + self.stage // 2 + (1 if self.hp < self.max_hp / 2 else 0)
        n = min(n, 7)
        sx, sy = self.rect.centerx, self.rect.bottom - 20
        base = mt.atan2(ship.rect.centery - sy, ship.rect.centerx - sx)
        spd = min(5 + self.stage * 0.5, 9)
        for i in range(n):
            ang = base + (i - (n - 1) / 2) * 0.28
            enemy_bullets.add(EnemyBullet(sx, sy, mt.cos(ang) * spd, mt.sin(ang) * spd))


# Space Twins: astronot di kiri & kanan roket
class SpaceTwin(GameSprite):
    def __init__(self, side):
        GameSprite.__init__(self, 'spaceguy.png', 0, 0, 45, 55, 0)
        self.side = side   # -1 kiri, 1 kanan
        self.last_shot = 0

    def update(self):
        self.rect.centerx = ship.rect.centerx + self.side * 65
        self.rect.centery = ship.rect.centery + 15
        self.rect.clamp_ip(window.get_rect())

        now = timer()
        if now - self.last_shot >= TWIN_DELAY:
            self.last_shot = now
            dmg = max(0.5, stats.dmg * 0.5)   # damage kecil
            bullets.add(Laser(self.rect.centerx, self.rect.top + 10, dmg,
                              w=4, h=28, color=(255, 120, 255), speed=-20, pierce=False))


# =====================================================
# OBJEK & GROUP
# =====================================================
ship = Player('rocket.png', win_width // 2 - 40, win_height - 100, 80, 100, 10)

monsters = sprite.Group()        # ufo + asteroid
boss_group = sprite.Group()
bullets = sprite.Group()         # peluru / laser pemain
rings = sprite.Group()           # lingkaran listrik
enemy_bullets = sprite.Group()
twins = sprite.Group()


# =====================================================
# VARIABEL GAME
# =====================================================
score = 0
lost = 0
stage = 1
wave = 1
boss_mode = False

num_fire = 0
reload = False
last_timer = 0
last_shot = 0

state = 'intro'      # intro, banner, fight, cards, over
banner_text = ''
banner_sub = ''
banner_until = 0
banner_next = 'wave'
offered = []

intro_start = timer()
stars = [[randint(0, win_width), randint(0, win_height), uniform(1, 4)] for _ in range(70)]


def make_heart(color):
    s = Surface((24, 24), SRCALPHA)
    draw.circle(s, color, (7, 8), 7)
    draw.circle(s, color, (17, 8), 7)
    draw.polygon(s, color, [(1, 11), (23, 11), (12, 23)])
    return s


heart_empty = make_heart((70, 70, 70))
heart_full = make_heart((230, 30, 70))
heart_half = heart_empty.copy()
heart_half.blit(heart_full, (0, 0), Rect(0, 0, 12, 24))


# =====================================================
# FUNGSI BANTU
# =====================================================
def ease_out(p):
    return 1 - (1 - p) ** 3


def draw_text(txt, fnt, color, cx, y):
    surf = fnt.render(txt, True, color)
    window.blit(surf, (cx - surf.get_width() // 2, y))


def draw_wrapped(txt, fnt, color, cx, y, max_w):
    line = ''
    for word in txt.split():
        test = (line + ' ' + word).strip()
        if fnt.size(test)[0] > max_w and line:
            draw_text(line, fnt, color, cx, y)
            y += fnt.get_linesize()
            line = word
        else:
            line = test
    if line:
        draw_text(line, fnt, color, cx, y)


def waves_in_stage(s):
    return 4 + s          # stage 1 = 5 wave, stage 2 = 6 wave, dst.


def circle_hits_rect(cx, cy, r, rc):
    nx = max(rc.left, min(cx, rc.right))
    ny = max(rc.top, min(cy, rc.bottom))
    return (nx - cx) ** 2 + (ny - cy) ** 2 <= r * r


def ship_hits(group):
    hb = ship.hitbox()
    return [s for s in group if hb.colliderect(s.rect)]


def start_banner(text, next_kind, sub=''):
    global state, banner_text, banner_sub, banner_until, banner_next
    state = 'banner'
    banner_text = text
    banner_sub = sub
    banner_until = timer() + 1.8
    banner_next = next_kind


def spawn_wave():
    # jumlah musuh sengaja dibuat sedikit, naik pelan-pelan
    n_ufo = min(2 + wave + (stage - 1), 10)
    n_ast = min(max(0, (wave - 2) // 2 + (stage - 1) // 2), 4)
    hp_ufo = 1 + (stage - 1) // 2
    top_speed = min(3 + stage, 6)
    for i in range(n_ufo):
        m = Enemy('ufo.png', randint(80, win_width - 80), -40 - i * 70 - randint(0, 30),
                  80, 50, randint(2, top_speed), hp=hp_ufo, points=1)
        monsters.add(m)
    for i in range(n_ast):
        a = Enemy('asteroid.png', randint(80, win_width - 80), -120 - i * 150,
                  80, 50, randint(2, top_speed), hp=3 + (stage - 1), points=2)
        monsters.add(a)


def spawn_boss():
    global boss_mode
    boss_group.add(Boss(stage))
    boss_mode = True
    play_music(MUSIC_BOSS)         # musik boss


def start_game():
    global stage, wave, score, lost, num_fire, reload, last_timer, last_shot, boss_mode
    stats.reset()
    for g in (monsters, boss_group, bullets, rings, enemy_bullets, twins):
        g.empty()
    ship.rect.x = win_width // 2 - 40
    ship.rect.y = win_height - 100
    ship.invul_until = 0
    stage = 1
    wave = 1
    score = 0
    lost = 0
    num_fire = 0
    reload = False
    last_timer = 0
    last_shot = 0
    boss_mode = False
    play_music(MUSIC_NORMAL)
    start_banner('Wave 1/%d' % waves_in_stage(1), 'wave', 'Stage 1')


# ---------- menembak ----------
def fire_all():
    n = stats.bullet_count
    cx, top = ship.rect.centerx, ship.rect.top
    for i in range(n):
        off = i - (n - 1) / 2
        if stats.laser:
            p = Laser(cx + off * 16, top + 10, stats.dmg)
        else:
            p = Bullet('bullet.png', 0, 0, 15, 20, -15, stats.dmg, int(round(off * 3)))
            p.rect.centerx = int(cx + off * 14)
            p.rect.y = top
        bullets.add(p)

    stats.shots += 1
    if stats.tech and stats.shots % TECH_EVERY == 0:
        rings.add(TechRing(cx, top, stats.dmg))


def try_fire():
    global num_fire, reload, last_timer, last_shot
    now = timer()
    if reload or now - last_shot < stats.fire_delay:
        return
    last_shot = now
    num_fire += 1
    fire_sound.play()
    fire_all()
    if num_fire >= stats.max_ammo:
        reload = True
        last_timer = now


# ---------- damage ----------
def damage_target(t, d):
    global score
    t.hp -= d
    if t.hp <= 0:
        score += t.points
        t.kill()


def damage_ship(amount):
    global state
    stats.hp -= amount
    ship.invul_until = timer() + 1.2
    if stats.hp <= 0:
        stats.hp = 0
        state = 'over'


# ---------- card ----------
def open_cards():
    global state, offered
    pool = []
    for k, c in CARDS.items():
        if c['unique'] and getattr(stats, k):
            continue
        if k == 'shoot' and stats.shoot_level >= 5:
            continue
        pool.append(k)
    offered = sample(pool, 3)
    state = 'cards'


def apply_card(k):
    if k == 'laser':
        stats.laser = True
    elif k == 'twins':
        stats.twins = True
        twins.add(SpaceTwin(-1), SpaceTwin(1))
    elif k == 'tech':
        stats.tech = True
    elif k == 'dmg':
        stats.dmg += 1
    elif k == 'shoot':
        stats.shoot_level += 1
        stats.fire_delay = 0.25 * (0.8 ** stats.shoot_level)
        stats.bullet_count = min(5, 1 + stats.shoot_level)
    elif k == 'inv':
        stats.max_ammo += 5
    elif k == 'health':
        stats.max_hp += 2
        stats.hp = min(stats.max_hp, stats.hp + 2)


def pick_card(i):
    global stage, wave, num_fire, reload
    apply_card(offered[i])
    bullets.empty()
    rings.empty()
    stage += 1
    wave = 1
    num_fire = 0
    reload = False
    start_banner('Wave 1/%d' % waves_in_stage(stage), 'wave', 'Stage %d' % stage)


# =====================================================
# UPDATE & GAMBAR
# =====================================================
def update_world():
    global state, wave, boss_mode, num_fire, reload
    now = timer()

    # banner selesai -> mulai wave / boss
    if state == 'banner' and now >= banner_until:
        if banner_next == 'wave':
            spawn_wave()
        else:
            spawn_boss()
        state = 'fight'

    # pemain
    ship.update()
    keys = key.get_pressed()
    if keys[K_SPACE]:
        try_fire()
    if reload and now - last_timer >= RELOAD_TIME:
        num_fire = 0
        reload = False

    twins.update()
    monsters.update()
    boss_group.update()
    bullets.update()
    rings.update()
    enemy_bullets.update()

    # tembakan pemain -> musuh
    targets = monsters.sprites() + boss_group.sprites()
    for p in bullets.sprites():
        for t in targets:
            if not t.alive() or id(t) in p.hit_ids:
                continue
            if p.rect.colliderect(t.rect):
                p.hit_ids.add(id(t))
                damage_target(t, p.damage)
                if not p.pierce:
                    p.kill()
                    break
    for r in rings.sprites():
        for t in targets:
            if not t.alive() or id(t) in r.hit_ids:
                continue
            if circle_hits_rect(r.cx, r.cy, r.radius, t.rect):
                r.hit_ids.add(id(t))
                damage_target(t, r.damage)

    # musuh -> pemain
    hits = ship_hits(monsters)
    if hits and now > ship.invul_until:
        for h in hits:
            h.kill()
        damage_ship(1)          # setengah heart
    hits = ship_hits(enemy_bullets)
    for h in hits:
        h.kill()
    if hits and now > ship.invul_until and state != 'over':
        damage_ship(1)

    # perkembangan wave / boss
    if state == 'fight':
        if boss_mode:
            if len(boss_group) == 0:
                boss_mode = False
                enemy_bullets.empty()
                play_music(MUSIC_NORMAL)     # boss kalah -> musik biasa lagi
                open_cards()
        elif len(monsters) == 0:
            if wave >= waves_in_stage(stage):
                start_banner('BOSS!', 'boss', 'WARNING')
            else:
                wave += 1
                start_banner('Wave %d/%d' % (wave, waves_in_stage(stage)), 'wave', 'Stage %d' % stage)


def draw_hearts():
    n = stats.max_hp // 2
    for i in range(n):
        left = stats.hp - i * 2
        if left >= 2:
            img = heart_full
        elif left == 1:
            img = heart_half
        else:
            img = heart_empty
        window.blit(img, (win_width - 8 * 28 - 10 + (i % 8) * 28, 34 + (i // 8) * 28))


def draw_world():
    now = timer()
    window.blit(background, (0, 0))

    monsters.draw(window)
    boss_group.draw(window)
    twins.draw(window)
    if now > ship.invul_until or int(now * 12) % 2 == 0:
        ship.reset()
    bullets.draw(window)
    rings.draw(window)
    enemy_bullets.draw(window)

    # HUD
    txt_score = font2.render("Score:" + str(score), 1, (255, 255, 255))
    window.blit(txt_score, (10, 20))
    txt_lose = font2.render("Missed:" + str(lost), 1, (255, 255, 255))
    window.blit(txt_lose, (10, 50))

    if boss_mode or (state == 'banner' and banner_next == 'boss'):
        wave_txt = 'Stage %d  BOSS' % stage
    else:
        wave_txt = 'Stage %d  Wave %d/%d' % (stage, wave, waves_in_stage(stage))
    window.blit(font2.render(wave_txt, 1, (255, 255, 255)), (10, 80))

    ammo_txt = font2.render('Ammo: %d/%d' % (stats.max_ammo - num_fire, stats.max_ammo), 1, (255, 255, 255))
    window.blit(ammo_txt, (10, 470))
    if reload:
        reload_teks = font2.render('reloadd...', 1, (225, 0, 0))
        window.blit(reload_teks, (ship.rect.centerx - 50, ship.rect.y - 30))

    draw_hearts()

    # bar hp boss
    if boss_mode and len(boss_group) > 0:
        b = boss_group.sprites()[0]
        ratio = max(0, b.hp) / b.max_hp
        draw.rect(window, (60, 0, 0), (150, 8, 400, 16))
        draw.rect(window, (220, 40, 40), (150, 8, int(400 * ratio), 16))
        draw.rect(window, (255, 255, 255), (150, 8, 400, 16), 2)


def draw_banner():
    color = (255, 60, 60) if banner_next == 'boss' else (46, 160, 250)
    if banner_sub:
        draw_text(banner_sub, font1, (255, 255, 255), win_width // 2, 150)
    draw_text(banner_text, font_big, color, win_width // 2, 190)


def draw_cards():
    shade = Surface((win_width, win_height), SRCALPHA)
    shade.fill((0, 0, 0, 170))
    window.blit(shade, (0, 0))
    draw_text('Boss dikalahkan! Pilih 1 card', font1, (255, 255, 255), win_width // 2, 40)
    draw_text('klik kartu atau tekan 1 / 2 / 3', font_small, (200, 200, 200), win_width // 2, 85)

    mx, my = mouse.get_pos()
    for i, k in enumerate(offered):
        r = card_rects[i]
        draw_text(str(i + 1), font_small, (200, 200, 200), r.centerx, 110)
        window.blit(card_imgs[k], r)
        if r.collidepoint(mx, my):
            draw.rect(window, (255, 220, 80), r.inflate(10, 10), 3)
        draw_text(CARDS[k]['name'], font_card, (255, 255, 255), r.centerx, r.bottom + 10)
        draw_wrapped(CARDS[k]['desc'], font_small, (200, 200, 200), r.centerx, r.bottom + 34, 170)


def draw_gameover():
    shade = Surface((win_width, win_height), SRCALPHA)
    shade.fill((0, 0, 0, 150))
    window.blit(shade, (0, 0))
    draw_text('GAME OVER', font_big, (200, 0, 0), win_width // 2, 160)
    draw_text('Score: %d   Stage %d   Wave %d' % (score, stage, wave), font2, (255, 255, 255), win_width // 2, 240)
    draw_text('Tekan R untuk main lagi', font2, (255, 255, 255), win_width // 2, 290)


def draw_intro(t):
    # animasi pembukaan: bintang melaju, roket naik, judul zoom, teks berkedip
    window.blit(background, (0, 0))
    mult = 1 + 5 * max(0, 1 - t / 2.5)
    for s in stars:
        s[1] += s[2] * mult
        if s[1] > win_height:
            s[0] = randint(0, win_width)
            s[1] = 0
        draw.line(window, (255, 255, 255), (int(s[0]), int(s[1])),
                  (int(s[0]), int(s[1] - s[2] * mult * 1.5)), 1 if s[2] < 3 else 2)

    p = min(1, t / 1.6)
    ry = int(win_height + 20 - ease_out(p) * (win_height + 20 - 300))
    cx = win_width // 2
    flame = randint(25, 50)
    draw.polygon(window, (255, 140, 0), [(cx - 14, ry + 95), (cx + 14, ry + 95), (cx, ry + 95 + flame)])
    draw.polygon(window, (255, 230, 120), [(cx - 7, ry + 95), (cx + 7, ry + 95), (cx, ry + 95 + int(flame * 0.6))])
    window.blit(ship.image, (cx - 40, ry))

    if t > 0.8:
        p2 = min(1, (t - 0.8) / 1.0)
        title = font_big.render('SPACE SHOOTER', True, (46, 160, 250))
        title = transform.rotozoom(title, 0, 2.0 - ease_out(p2))
        title.set_alpha(int(255 * p2))
        window.blit(title, title.get_rect(center=(win_width // 2, 120)))
    if t > 2.2 and int(t * 2) % 2 == 0:
        draw_text('Tekan SPASI untuk mulai', font2, (255, 255, 255), win_width // 2, 200)


# =====================================================
# PROGRAM UTAMA
# =====================================================
run = True

while run:
    for e in event.get():
        if e.type == QUIT:
            run = False

        elif e.type == KEYDOWN:
            if state == 'intro' and e.key in (K_SPACE, K_RETURN):
                if timer() - intro_start < 2.2:
                    intro_start = timer() - 2.2     # lewati animasi
                else:
                    start_game()
            elif state in ('banner', 'fight') and e.key == K_SPACE:
                try_fire()
            elif state == 'cards' and e.key in (K_1, K_2, K_3):
                pick_card(e.key - K_1)
            elif state == 'over' and e.key == K_r:
                start_game()

        elif e.type == MOUSEBUTTONDOWN and e.button == 1 and state == 'cards':
            for i, r in enumerate(card_rects):
                if r.collidepoint(e.pos):
                    pick_card(i)
                    break

    if state == 'intro':
        draw_intro(timer() - intro_start)
    elif state in ('banner', 'fight'):
        update_world()
        draw_world()
        if state == 'banner':
            draw_banner()
    elif state == 'cards':
        draw_world()
        draw_cards()
    elif state == 'over':
        draw_world()
        draw_gameover()

    display.update()
    clock.tick(FPS)