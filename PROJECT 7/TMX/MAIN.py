import os
import re
import pygame
import xml.etree.ElementTree as ET
from os import listdir
from os.path import isfile, join, exists
from spritesheet import SpriteSheet

pygame.init()
pygame.display.set_caption("Platformer - Sasuke Chidori & Enemies")

# --- НАСТРОЙКИ ---
WIDTH, HEIGHT = 1600, 900
FPS = 60
PLAYER_VEL = 5
TILE_SIZE = 32
TILESET_COLS = 32
BACKGROUND_GIDS = [645, 647, 648, 619, 620, 657, 861, 862, 863, 877, 878, 879, 676, 614, 622]

window = pygame.display.set_mode((WIDTH, HEIGHT))


# --- УТИЛИТЫ ---
def flip(sprites):
    return [pygame.transform.flip(sprite, True, False) for sprite in sprites]


def natural_key(name):
    nums = re.findall(r'\d+', name)
    if nums:
        return (re.sub(r'\d+', '{}', name), int(nums[0]))
    return (name, 0)


def find_folder_location(folder_name):
    sasuke_path = join("assets", "MainCharacters", "Sasuke")
    base_variants = ["MainCharacters", "Maincharacters", "Maincharecters", "maincharacters"]
    character_variants = ["Sasuke", "sasuke"]

    candidates = []
    for base in base_variants:
        for char in character_variants:
            candidates.append(join("assets", base, char, folder_name))
    candidates.append(join("assets", folder_name))
    candidates.append(join(folder_name))

    for c in candidates:
        if os.path.exists(c) and os.path.isdir(c):
            return c
    return None


def load_animations_from_dirs(dir_names, scale2x=False):
    animations = {}

    for d in dir_names:
        folder = find_folder_location(d)
        if not folder:
            animations[d + "_right"] = []
            animations[d + "_left"] = []
            continue

        png_files = [f for f in listdir(folder) if isfile(join(folder, f)) and f.lower().endswith('.png')]
        png_files.sort()
        if not png_files:
            animations[d + "_right"] = []
            animations[d + "_left"] = []
            continue

        png_file = png_files[0]
        full_png = join(folder, png_file)
        json_path = full_png.replace('.png', '.json')

        if not os.path.exists(json_path):
            animations[d + "_right"] = []
            animations[d + "_left"] = []
            continue

        try:
            sheet = SpriteSheet(full_png)
            frame_keys = list(sheet.data.get('frames', {}).keys())
            frame_keys.sort(key=natural_key)

            all_frames = []
            for key in frame_keys:
                try:
                    img = sheet.parse_sprite(key)
                    img = img.convert_alpha()

                    # уменьшаем в 2 раза
                    new_w, new_h = img.get_width() // 2, img.get_height() // 2

                    # chidori
                    if d == "chidori":
                        new_w = int(new_w * 1.5)
                        new_h = int(new_h * 1.5)

                    img = pygame.transform.scale(img, (new_w, new_h))
                    all_frames.append(img)
                except:
                    continue

            animations[d + "_right"] = all_frames[:]
            animations[d + "_left"] = flip(all_frames)
        except:
            animations[d + "_right"] = []
            animations[d + "_left"] = []

    return animations


def get_block_sprite(size, g_id):
    path = join("assets", "Terrain", "Terrain.png")
    final_size = size * 2
    if not os.path.exists(path):
        surface = pygame.Surface((final_size, final_size), pygame.SRCALPHA)
        surface.fill((100, 100, 100))
        return surface

    image = pygame.image.load(path).convert_alpha()
    tile_index = g_id - 1
    col = tile_index % TILESET_COLS
    row = tile_index // TILESET_COLS
    x = col * TILE_SIZE
    y = row * TILE_SIZE
    surface = pygame.Surface((size, size), pygame.SRCALPHA, 32)
    rect = pygame.Rect(x, y, size, size)
    surface.blit(image, (0, 0), rect)
    return pygame.transform.scale2x(surface)


# --- КЛАСС ИГРОКА ---
class Player(pygame.sprite.Sprite):
    GRAVITY = 1
    ANIMATION_DELAY = 8  # чем больше — тем медленнее листание кадров

    def __init__(self, x, y, width=64, height=64):
        super().__init__()

        # Загружаем idle, run и chidori
        self.SPRITES = load_animations_from_dirs(["idle", "run", "chidori"], scale2x=False)

        self.rect = pygame.Rect(x, y, width, height)
        self.x_vel = 0
        self.y_vel = 0
        self.direction = "right"
        self.animation_count = 0
        self.fall_count = 0
        self.jump_count = 0

        # --- Chidori ---
        self.is_chidori = False
        # длительность будем считать по количеству кадров chidori
        chidori_frames = len(self.SPRITES.get("chidori_right", []))
        if chidori_frames > 0:
            # показать ВСЕ кадры chidori (каждый по ANIMATION_DELAY тиков)
            self.CHIDORI_DURATION = chidori_frames * self.ANIMATION_DELAY
        else:
            # запасной вариант — 37 кадров
            self.CHIDORI_DURATION = 37 * self.ANIMATION_DELAY
        self.chidori_timer = 0
        self.CHIDORI_SPEED = 5

        # fallback если нет кадров
        fallback = pygame.Surface((64, 64), pygame.SRCALPHA)
        fallback.fill((0, 0, 255))
        fallback = pygame.transform.scale2x(fallback)

        idle_key = "idle_right"
        idle_sprites = self.SPRITES.get(idle_key, [fallback])
        if not idle_sprites:
            idle_sprites = [fallback]
        self.sprite = idle_sprites[0]
        self.update()

    def jump(self):
        self.y_vel = -self.GRAVITY * 10
        self.animation_count = 0
        self.jump_count += 1
        if self.jump_count == 1:
            self.fall_count = 0

    def start_chidori(self):
        # запускаем способность, если уже не активна
        if self.is_chidori:
            return
        self.is_chidori = True
        self.animation_count = 0
        self.chidori_timer = self.CHIDORI_DURATION
        self.x_vel = self.CHIDORI_SPEED if self.direction == "right" else -self.CHIDORI_SPEED

    def move(self, dx, dy):
        self.rect.x += dx
        self.rect.y += dy

    def move_left(self, vel):
        # во время chidori управление по X отключаем
        if not self.is_chidori:
            self.x_vel = -vel
        if self.direction != "left":
            self.direction = "left"
            self.animation_count = 0

    def move_right(self, vel):
        if not self.is_chidori:
            self.x_vel = vel
        if self.direction != "right":
            self.direction = "right"
            self.animation_count = 0

    def loop(self, fps):
        # гравитация
        self.y_vel += min(1, (self.fall_count / fps) * self.GRAVITY * 0.5)
        self.move(self.x_vel, self.y_vel)
        self.fall_count += 1
        self.update_sprite()

    def landed(self):
        self.fall_count = 0
        self.y_vel = 0
        self.jump_count = 0

    def hit_head(self):
        self.y_vel = 0

    def update_sprite(self):
        # выбираем анимацию
        if self.is_chidori:
            sprite_sheet = "chidori"
        else:
            if self.y_vel < 0:
                sprite_sheet = "idle"   # можно заменить на jump
            elif self.x_vel != 0:
                sprite_sheet = "run"
            else:
                sprite_sheet = "idle"

        sprite_sheet_name = sprite_sheet + "_" + self.direction
        sprites = self.SPRITES.get(sprite_sheet_name, [])

        if sprites:
            sprite_index = (self.animation_count // self.ANIMATION_DELAY) % len(sprites)
            self.sprite = sprites[sprite_index]
            self.animation_count += 1

        # таймер chidori — теперь длится столько, сколько нужно на все кадры
        if self.is_chidori:
            self.chidori_timer -= 1
            if self.chidori_timer <= 0:
                self.is_chidori = False
                self.x_vel = 0

        self.update()

    def update(self):
        x, y = self.rect.topleft
        self.rect = self.sprite.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.sprite)

    def draw(self, win, offset_x, offset_y):
        win.blit(self.sprite, (self.rect.x - offset_x, self.rect.y - offset_y))


# --- БЛОКИ ---
class Block(pygame.sprite.Sprite):
    def __init__(self, x, y, size, g_id):
        super().__init__()
        self.image = get_block_sprite(size, g_id)
        self.rect = self.image.get_rect(topleft=(x, y))
        self.mask = pygame.mask.from_surface(self.image)

    def draw(self, win, offset_x, offset_y):
        win.blit(self.image, (self.rect.x - offset_x, self.rect.y - offset_y))


# --- ВРАГ ---
class Enemy(pygame.sprite.Sprite):
    GRAVITY = 1

    def __init__(self, x, y, patrol_width=200, speed=2, size=50):
        super().__init__()

        # пока простой красный квадрат
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self.image.fill((255, 50, 50))

        self.rect = self.image.get_rect(topleft=(x, y))
        self.start_x = x
        self.patrol_width = patrol_width
        self.x_vel = speed
        self.y_vel = 0
        self.fall_count = 0
        self.mask = pygame.mask.from_surface(self.image)

    def apply_gravity(self, fps):
        self.y_vel += min(1, (self.fall_count / fps) * self.GRAVITY * 0.5)
        self.rect.y += self.y_vel
        self.fall_count += 1

    def handle_vertical_collision(self, blocks):
        for block in blocks:
            if pygame.sprite.collide_mask(self, block):
                if self.y_vel > 0:
                    self.rect.bottom = block.rect.top
                    self.y_vel = 0
                    self.fall_count = 0
                elif self.y_vel < 0:
                    self.rect.top = block.rect.bottom
                    self.y_vel = 0

    def handle_horizontal(self, blocks):
        # движение по X
        self.rect.x += self.x_vel

        # столкновение со стенами/блоками
        for block in blocks:
            if pygame.sprite.collide_mask(self, block):
                if self.x_vel > 0:
                    self.rect.right = block.rect.left
                else:
                    self.rect.left = block.rect.right
                # разворачиваемся
                self.x_vel *= -1

        # ограничение патруля
        if self.rect.x < self.start_x - self.patrol_width:
            self.rect.x = self.start_x - self.patrol_width
            self.x_vel = abs(self.x_vel)
        elif self.rect.x > self.start_x + self.patrol_width:
            self.rect.x = self.start_x + self.patrol_width
            self.x_vel = -abs(self.x_vel)

    def loop(self, fps, blocks):
        self.apply_gravity(fps)
        self.handle_vertical_collision(blocks)
        self.handle_horizontal(blocks)
        self.mask = pygame.mask.from_surface(self.image)

    def draw(self, win, offset_x, offset_y):
        win.blit(self.image, (self.rect.x - offset_x, self.rect.y - offset_y))


# --- ФОН ---
def get_background(name):
    path = join("assets", "Background", name)
    if os.path.exists(path):
        return pygame.image.load(path).convert()
    bg = pygame.Surface((256, 256))
    bg.fill((135, 206, 235))
    return bg


def draw_background(win, bg_image, offset_x, offset_y):
    bg_width, bg_height = bg_image.get_size()
    tiles_x = WIDTH // bg_width + 2
    tiles_y = HEIGHT // bg_height + 2
    for x in range(tiles_x):
        for y in range(tiles_y):
            win.blit(bg_image, (x * bg_width - offset_x % bg_width, y * bg_height - offset_y % bg_height))


# --- КОЛЛИЗИИ
def handle_vertical_collision(player, blocks, dy):
    for block in blocks:
        if pygame.sprite.collide_mask(player, block):
            if dy > 0:
                player.rect.bottom = block.rect.top
                player.landed()
            elif dy < 0:
                player.rect.top = block.rect.bottom
                player.hit_head()


def collide(player, blocks, dx):
    player.move(dx, 0)
    player.update()
    for block in blocks:
        if pygame.sprite.collide_mask(player, block):
            player.move(-dx, 0)
            player.update()
            return block
    player.move(-dx, 0)
    player.update()
    return None


def handle_move(player, blocks):
    keys = pygame.key.get_pressed()

    # ВАЖНО: не трогаем x_vel, если идёт chidori
    if not player.is_chidori:
        player.x_vel = 0

    left = keys[pygame.K_LEFT] or keys[pygame.K_a]
    right = keys[pygame.K_RIGHT] or keys[pygame.K_d]

    # Горизонтальное управление только когда НЕ chidori
    if not player.is_chidori:
        collide_left = collide(player, blocks, -PLAYER_VEL * 2) if left else None
        collide_right = collide(player, blocks, PLAYER_VEL * 2) if right else None

        if left and not collide_left:
            player.move_left(PLAYER_VEL)
        if right and not collide_right:
            player.move_right(PLAYER_VEL)

    # Вертикальные коллизии всегда считаем
    handle_vertical_collision(player, blocks, player.y_vel)


# --- КАРТА ---
def load_level_from_tmx(level_name):
    objects = []
    tmx_path = join("assets", 'Maps', 'level 1.tmx')
    if not os.path.exists(tmx_path):
        # запасной пол, если карты нет
        for i in range(-20, 60):
            objects.append(Block(i * 64, 800, 32, 1))
        return objects

    tree = ET.parse(tmx_path)
    root = tree.getroot()
    tile_width = int(root.get('tilewidth'))
    map_width = int(root.get('width'))
    block_size = tile_width * 2
    layer = root.find('layer')
    data = layer.find('data')
    gids = [int(x) for x in data.text.strip().split(',') if x.strip()]
    for idx, gid in enumerate(gids):
        if gid == 0:
            continue
        col = idx % map_width
        row = idx // map_width
        x = col * block_size
        y = row * block_size
        objects.append(Block(x, y, tile_width, gid))
    return objects


# --- ГЛАВНАЯ ---
def main(window):
    clock = pygame.time.Clock()
    bg_image = get_background("Gray.png")

    player = Player(200, 600, 50, 50)
    blocks = load_level_from_tmx("Maps/level 1.tmx")

    # Враги
    enemies = [
        Enemy(600, 600, patrol_width=200, speed=2, size=50),
        Enemy(1200, 600, patrol_width=150, speed=2, size=50),
    ]

    offset_x = offset_y = 0
    run = True

    while run:
        dt = clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and player.jump_count < 2:
                    player.jump()
                elif event.key == pygame.K_ESCAPE:
                    run = False
                elif event.key == pygame.K_1:
                    player.start_chidori()

        player.loop(FPS)
        handle_move(player, blocks)

        # апдейтим врагов
        for enemy in enemies:
            enemy.loop(FPS, blocks)

        # камера
        offset_x = player.rect.centerx - WIDTH // 2
        offset_y = player.rect.centery - HEIGHT // 2

        # РЕНДЕР
        draw_background(window, bg_image, offset_x, offset_y)

        for block in blocks:
            block.draw(window, offset_x, offset_y)

        for enemy in enemies:
            enemy.draw(window, offset_x, offset_y)

        player.draw(window, offset_x, offset_y)

        # --- столкновение с врагами ---
        dead_enemies = []

        for enemy in enemies:
            if pygame.sprite.collide_mask(player, enemy):
                # 1) Если активен Chidori — враг умирает при любом касании
                if player.is_chidori:
                    dead_enemies.append(enemy)
                    continue

                # 2) Если игрок падает сверху — тапок по голове
                if player.y_vel > 0 and player.rect.bottom <= enemy.rect.top + 10:
                    dead_enemies.append(enemy)
                    player.y_vel = -15
                    player.fall_count = 0
                else:
                    # 3) Иначе — игрок умирает
                    print("Игрок умер от врага")
                    run = False
                    break

        # удаляем всех убитых врагов
        for e in dead_enemies:
            if e in enemies:
                enemies.remove(e)

        pygame.display.update()

    pygame.quit()


if __name__ == "__main__":
    main(window)