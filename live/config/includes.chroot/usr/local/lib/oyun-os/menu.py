"""The console's own menu: games in a row or a grid, a menu on the left, quick settings on the right.

Every length is in units of 1/1080 of the screen's height.
"""
import hashlib
import math
import shutil
import subprocess
import time

import pygame

import durum
import kapak
import kurulum
import oyunlar

TEXT, SOFT, DIM, DARK = (238, 241, 246), (196, 204, 218), (169, 180, 198), (13, 17, 23)
PANEL, CARD, FOOT = (23, 29, 39), (37, 43, 53), (5, 7, 11)
BLUE, GREEN, LOW = (59, 139, 234), (89, 191, 64), (255, 150, 120)
COLORS = [  # background and detail of the drawn covers
    ((19, 42, 94), (232, 128, 74)), ((15, 74, 60), (255, 209, 102)), ((74, 18, 89), (255, 79, 139)),
    ((90, 36, 21), (255, 179, 71)), ((7, 58, 92), (79, 209, 255)), ((70, 20, 40), (255, 140, 120)),
    ((38, 52, 70), (150, 220, 190)), ((52, 40, 96), (190, 160, 255)),
]
IDLE = 300  # seconds until the screen goes dark
RECENT, FAVOURITES, ALL = "Son oynananlar", "Favoriler", "Bütün oyunlar"
SIDE = ["Ana sayfa", "Kütüphane", "Oyun ekle", None, "Gamepad", "Wi-Fi", "Ayarlar", None, "Kapat"]


def background(width, height):
    """Dark blue with two soft lights. Drawn small and stretched."""
    small = pygame.Surface((64, 36))
    for y in range(36):
        for x in range(64):
            first = max(0, 1 - math.hypot((x / 64 - .22) * 2.3, (y / 36 - .3) * 2.2))
            second = max(0, 1 - math.hypot((x / 64 - .8) * 3, (y / 36 - .1) * 2.6))
            small.set_at((x, y), [min(255, int(base + first * a + second * b)) for base, a, b in
                                  zip(DARK, (20, 45, 80), (15, 25, 45))])
    return pygame.transform.smoothscale(small, (width, height))


class Menu:
    def __init__(self, screen, library, pages):
        self.screen, self.library, self.pages = screen, library, pages
        self.tab = RECENT if library.recent() else ALL
        self.index, self.on_tabs, self.grid = 0, False, False
        self.panel, self.mark = None, 0
        self.volume = self.brightness = None
        self.dark = False
        self.cache = {}
        self.state = None

    # --- What is shown -------------------------------------------------------
    def tabs(self):
        consoles = {game.console for game in self.library.games}
        return ([RECENT] if self.library.recent() else []) + ([FAVOURITES] if self.library.favourites() else []) + \
            [ALL] + [short for short, _ in oyunlar.NAMES.values() if short in consoles]

    def shown(self):
        if self.tab == RECENT:
            return self.library.recent()
        if self.tab == FAVOURITES:
            return self.library.favourites()
        return [game for game in self.library.games if self.tab in (ALL, game.console)]

    def settle(self):
        """Keeps tab and mark on something that exists."""
        if self.tab not in self.tabs():
            self.tab = ALL
        self.index = max(0, min(self.index, len(self.shown()) - 1))

    def quick_rows(self):
        rows = [("Ses", self.volume)] if self.volume is not None else []
        if self.brightness is not None:
            rows.append(("Parlaklık", self.brightness))
        rows.append(("Wi-Fi", {True: "Bağlı", False: "Bağlı değil", None: "Kart yok"}[durum.wifi()]))
        rows += [(f"Gamepad {number + 1}", "Bağlı") for number in range(min(2, len(self.screen.pads)))]
        return rows + [("Gamepad ekle", ""), ("Uyku", "")]

    # --- What the player does ------------------------------------------------
    def handle(self, action):
        if action == "start":
            self.panel, self.mark = (None if self.panel == "side" else "side"), 0
        elif action == "select":
            self.open_quick()
        elif self.panel == "side":
            self.handle_side(action)
        elif self.panel == "quick":
            self.handle_quick(action)
        else:
            self.handle_games(action)
        self.settle()

    def handle_side(self, action):
        entries = [entry for entry in SIDE if entry]
        if action in ("up", "down"):
            self.mark = (self.mark + (1 if action == "down" else -1)) % len(entries)
        elif action in ("back", "right"):
            self.panel = None
        elif action == "ok":
            chosen, self.panel = entries[self.mark], None
            if chosen in ("Ana sayfa", "Kütüphane"):
                self.grid = chosen == "Kütüphane"
                self.tab = RECENT if not self.grid and self.library.recent() else ALL
                self.index, self.on_tabs = 0, False
            elif chosen == "Ayarlar":
                self.settings()
            else:
                self.pages[{"Oyun ekle": "oyun", "Gamepad": "gamepad", "Wi-Fi": "wifi", "Kapat": "kapat"}[chosen]](self.screen)
                if chosen == "Oyun ekle":
                    self.library.scan()

    def open_quick(self):
        if self.panel == "quick":
            self.panel = None
            return
        self.volume, self.brightness = durum.volume(), durum.brightness()
        self.panel, self.mark = "quick", 0

    def handle_quick(self, action):
        rows = self.quick_rows()
        self.mark = min(self.mark, len(rows) - 1)
        name = rows[self.mark][0]
        if action in ("up", "down"):
            self.mark = (self.mark + (1 if action == "down" else -1)) % len(rows)
        elif action in ("left", "right") and name == "Ses":
            self.sound(5 if action == "right" else -5)
        elif action in ("left", "right") and name == "Parlaklık":
            self.brightness = durum.set_brightness(self.brightness + (5 if action == "right" else -5))
        elif action == "back":
            self.panel = None
        elif action == "ok" and name == "Uyku":
            self.panel = None
            if self.screen.choose("Uyku", ["Uyut", "Vazgeç"], "Uyandırmak için laptopun güç düğmesine bas.") == 0:
                subprocess.run(["systemctl", "suspend"], check=False)
        elif action == "ok" and name not in ("Ses", "Parlaklık"):
            self.panel = None
            self.pages["wifi" if name == "Wi-Fi" else "gamepad"](self.screen)

    def sound(self, step):
        self.volume = durum.set_volume(self.volume + step)

    def handle_games(self, action):
        games = self.shown()
        columns = self.columns() if self.grid else 1
        if action in ("lb", "rb") or (self.on_tabs and action in ("left", "right")):
            tabs = self.tabs()
            step = 1 if action in ("rb", "right") else -1
            self.tab, self.index = tabs[(tabs.index(self.tab) + step) % len(tabs)], 0
        elif action == "back":
            if self.on_tabs:
                self.on_tabs = False
            elif self.grid:
                self.grid, self.index = False, 0
                self.tab = RECENT if self.library.recent() else ALL
            else:
                self.index = 0
        elif not games:
            if action == "ok":
                self.pages["oyun"](self.screen)
                self.library.scan()
        elif self.on_tabs:
            # The tabs are below the row, but above the grid.
            if action in ("ok", "down" if self.grid else "up"):
                self.on_tabs = False
        elif action in ("left", "right"):
            self.index += 1 if action == "right" else -1
        elif action == "down":
            if not self.grid:
                self.on_tabs = True
            elif self.index // columns < (len(games) - 1) // columns:
                self.index += columns
        elif action == "up" and self.grid:
            if self.index < columns:
                self.on_tabs = True
            else:
                self.index -= columns
        elif action == "y":
            self.library.toggle_favourite(games[self.index])
        elif action == "ok":
            self.play(games[self.index])

    def play(self, game):
        self.draw_loading(game)
        status, seconds = self.start(game.command)
        if status != 0 and seconds < 5:
            self.screen.message(game.title[:40], ["Oyun açılamadı.", "Dosya bozuk veya eksik olabilir."], LOW)
            return
        self.library.played(game, seconds)
        if self.tab == ALL and not self.grid:
            self.tab = RECENT
        if self.tab == RECENT:
            self.index = 0

    def start(self, command):
        """Runs a game. Returns its exit status and how long it ran."""
        began = time.monotonic()
        try:
            process = subprocess.Popen(command)
        except OSError as error:
            print("menu:", error, flush=True)
            return 127, 0
        while process.poll() is None:
            # Gamepads that come and go are noticed, presses belong to the game.
            self.screen.actions()
            time.sleep(.1)
        self.screen.actions()
        self.screen.release()
        return process.returncode, time.monotonic() - began

    def settings(self):
        rows = [("Görüntü", "goruntu"), ("Ses", "ses"), ("Wi-Fi", "wifi"), ("Kablosuz gamepad ekle", "gamepad"),
                ("Kayıt yedeği", "yedek")]
        # An installed console has nothing to install.
        if (kurulum.state() or {}).get("usb"):
            rows.append(("Laptopa kur", "kur"))
        rows += [("Kapak resimleri", "kapak"), ("LOS hakkında", None)]
        while True:
            chosen = self.screen.choose("Ayarlar", [text for text, _ in rows])
            if chosen is None:
                return
            page = rows[chosen][1]
            if page:
                self.pages[page](self.screen)
                if page == "yedek":
                    self.library.history = self.library.read_history()
                    self.library.scan()
                elif page == "kapak":
                    self.cache.clear()
            else:
                self.about()

    def about(self):
        try:
            space = shutil.disk_usage(self.library.roms)
            room = f"Oyunlar için boş yer: {space.free / 1e9:.1f} GB / {space.total / 1e9:.1f} GB".replace(".", ",")
        except OSError:
            room = "Oyun bölümü bulunamadı."
        self.screen.message("LOS hakkında", ["Loser OS", f"{len(self.library.games)} oyun", room])

    # --- Main loop -----------------------------------------------------------
    def run(self):
        last = time.monotonic()
        checked, drawn = None, None
        while True:
            pressed = self.screen.actions()
            now = time.monotonic()
            if pressed:
                if not self.dark:
                    for action in pressed:
                        self.handle(action)
                    now = time.monotonic()
                self.dark, last, checked = False, now, None
            elif now - last > IDLE:
                self.dark = True
            if checked is None or now - checked > 3:
                checked = now
                self.state = (durum.battery(), durum.wifi(), len(self.screen.pads))
            # Nothing is drawn while nothing changes, so the laptop stays cool.
            picture = (self.state, self.dark, time.strftime("%H:%M"))
            if pressed or picture != drawn or self.screen.exposed:
                drawn, self.screen.exposed = picture, False
                self.draw()
                pygame.display.flip()
            self.screen.clock.tick(60)

    # --- Drawing -------------------------------------------------------------
    def px(self, length):
        return round(length * self.screen.height / 1080)

    @property
    def wide(self):
        return self.screen.width * 1080 / self.screen.height

    def rect(self, x, y, width, height):
        return pygame.Rect(self.px(x), self.px(y), self.px(width), self.px(height))

    def box(self, area, color, radius=0, line=0):
        pygame.draw.rect(self.screen.window, color, area, self.px(line), self.px(radius))

    def fit(self, text, font, width):
        if font.size(text)[0] <= width:
            return text
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if font.size(text[:middle].rstrip() + "…")[0] <= width else (low, middle - 1)
        return text[:low].rstrip() + "…"

    def write(self, text, x, y, size, color=TEXT, bold=False, width=None, right=False):
        """One line, y is its middle. Returns its width."""
        font = self.screen.font(max(10, self.px(size)), bold)
        image = font.render(self.fit(text, font, self.px(width)) if width else text, True, color)
        left = self.px(x) - (image.get_width() if right else 0)
        self.screen.window.blit(image, (left, self.px(y) - image.get_height() // 2))
        return image.get_width() * 1080 / self.screen.height

    def cached(self, key, make):
        key = (*key, self.screen.width, self.screen.height)
        if key not in self.cache:
            if len(self.cache) > 80:
                self.cache.clear()
            self.cache[key] = make()
        return self.cache[key]

    def draw(self):
        window = self.screen.window
        if self.dark:
            window.fill((0, 0, 0))
            minute = time.localtime().tm_min
            self.write(time.strftime("%H:%M"), 100 + minute * 37 % (self.wide - 400), 120 + minute * 61 % 800, 60, (70, 75, 85))
            return
        window.blit(self.screen.background, (0, 0))
        self.draw_top()
        if not self.library.games:
            self.draw_empty()
        elif self.grid:
            self.draw_grid()
        else:
            self.draw_home()
        self.draw_footer()
        if self.panel:
            shade = self.cached(("shade",), self.make_shade)
            window.blit(shade, (0, 0))
            (self.draw_side if self.panel == "side" else self.draw_quick)()

    def make_shade(self):
        shade = pygame.Surface((self.screen.width, self.px(996)))
        shade.set_alpha(155)
        return shade

    def draw_top(self):
        self.write("LOS", 64, 48, 36, bold=True)
        x = self.wide - 64
        x -= self.write(time.strftime("%H:%M"), x, 48, 32, right=True) + 38
        battery, wifi, pads = self.state or (None, None, 0)
        if battery:
            level, charging = battery
            x -= self.write(f"%{level}", x, 48, 32, LOW if level <= 15 and not charging else TEXT, right=True)
            if charging:
                x -= 28
                points = ((14, 0), (0, 17), (9, 17), (5, 32), (20, 13), (11, 13))
                pygame.draw.polygon(self.screen.window, GREEN, [(self.px(x + a), self.px(32 + b)) for a, b in points])
            x -= 38
        if wifi:
            self.screen.window.blit(self.cached(("wifi",), self.make_wifi), (self.px(x - 44), self.px(30)))
            x -= 44 + 38
        if pads:
            self.screen.window.blit(self.cached(("pad",), self.make_pad), (self.px(x - 52), self.px(30)))
        else:
            self.write("Gamepad'i aç", x, 48, 28, LOW, right=True)

    def icon(self, width, height, paint):
        """Draws at four times the size, which gives smooth edges."""
        scale = self.px(1000) / 1000 * 4
        large = pygame.Surface((int(width * scale), int(height * scale)), pygame.SRCALPHA)
        paint(large, lambda *points: [round(point * scale) for point in points])
        return pygame.transform.smoothscale(large, (self.px(width), self.px(height)))

    def make_wifi(self):
        def paint(image, s):
            for radius in (31, 19):
                points = [(22 + radius * math.cos(math.radians(a)), 32 - radius * math.sin(math.radians(a))) for a in range(48, 133, 3)]
                for x, y in points:
                    pygame.draw.circle(image, TEXT, s(x, y), s(2.4)[0])
            pygame.draw.circle(image, TEXT, s(22, 29), s(4.5)[0])
        return self.icon(44, 36, paint)

    def make_pad(self):
        def paint(image, s):
            pygame.draw.rect(image, TEXT, s(5, 4, 42, 22), border_radius=s(11)[0])
            pygame.draw.polygon(image, TEXT, [s(3, 26), s(7, 10), s(20, 20), s(11, 32), s(5, 33)])
            pygame.draw.polygon(image, TEXT, [s(49, 26), s(45, 10), s(32, 20), s(41, 32), s(47, 33)])
            pygame.draw.rect(image, DARK, s(10, 13, 12, 4))
            pygame.draw.rect(image, DARK, s(14, 9, 4, 12))
            pygame.draw.circle(image, DARK, s(37, 15), s(3.6)[0])
        return self.icon(52, 36, paint)

    def draw_footer(self):
        self.box(self.rect(0, 996, self.wide + 2, 90), FOOT)
        x = 64
        for key, text in (("menu", "Menü"), ("dots", "Hızlı ayarlar")):
            x = self.draw_key(key, text, x) + 44
        if self.panel:
            keys = [("A", "Seç"), ("B", "Geri")]
        elif not self.library.games:
            keys = [("A", "Nasıl eklenir?")]
        else:
            keys = [("A", "Seç" if self.on_tabs else "Oyna"), ("Y", "Favori"), ("B", "Geri")]
        width = sum(58 + self.screen.font(max(10, self.px(27))).size(text)[0] * 1080 / self.screen.height + 44 for _, text in keys)
        x = self.wide - 64 - width + 44
        for key, text in keys:
            x = self.draw_key(key, text, x) + 44

    def draw_key(self, key, text, x):
        pygame.draw.circle(self.screen.window, TEXT, (self.px(x + 22), self.px(1038)), self.px(22))
        if key == "menu":
            for y in (1029, 1037, 1045):
                self.box(self.rect(x + 13, y, 18, 3), DARK)
        elif key == "dots":
            for dot in (13, 22, 31):
                pygame.draw.circle(self.screen.window, DARK, (self.px(x + dot), self.px(1038)), max(1, self.px(2.6)))
        else:
            font = self.screen.font(max(10, self.px(25)), True)
            image = font.render(key, True, DARK)
            self.screen.window.blit(image, image.get_rect(center=(self.px(x + 22), self.px(1038))))
        return x + 58 + self.write(text, x + 58, 1038, 27)

    def draw_tabs(self, y):
        tabs = self.tabs()
        widths = [self.screen.font(max(10, self.px(28))).size(tab)[0] * 1080 / self.screen.height + 60 for tab in tabs]
        chosen = tabs.index(self.tab)
        first = 0
        while sum(widths[first:chosen + 1]) + 18 * (chosen - first) > self.wide - 128 and first < chosen:
            first += 1
        x = 64
        for tab, width in zip(tabs[first:], widths[first:]):
            area = self.rect(x, y, width, 60)
            self.box(area, TEXT if tab == self.tab else CARD, 30)
            self.write(tab, x + 30, y + 30, 28, DARK if tab == self.tab else SOFT)
            if tab == self.tab and self.on_tabs:
                self.box(area.inflate(self.px(16), self.px(16)), TEXT, 38, 4)
            x += width + 18

    def draw_empty(self):
        self.write("Henüz oyun yok", 64, 420, 60, bold=True)
        self.write("Telefonundan Wi-Fi ile gönder ya da USB'ye kopyala.", 64, 500, 34, DIM, width=self.wide - 128)
        self.button("Nasıl eklenir?", 570)

    def button(self, text, y, triangle=False):
        size = self.screen.font(max(10, self.px(34)), True).size(text)[0] * 1080 / self.screen.height
        self.box(self.rect(64, y, size + 120 + (48 if triangle else 0), 78), GREEN, 6)
        if triangle:
            pygame.draw.polygon(self.screen.window, (255, 255, 255), [
                (self.px(125), self.px(y + 22)), (self.px(125), self.px(y + 56)), (self.px(153), self.px(y + 39))])
        self.write(text, 172 if triangle else 124, y + 39, 34, (255, 255, 255), True)

    def draw_home(self):
        games = self.shown()
        self.write(self.tab, 64, 148, 34, SOFT)
        big = min(930, self.wide - 128)
        first = self.index
        while first > 0 and (self.index - first + 1) * 316 + big <= self.wide - 128:
            first -= 1
        x, chosen = 64, None
        for number in range(first, len(games)):
            if x > self.wide:
                break
            width = big if number == self.index else 290
            if number == self.index:
                chosen = x
                self.draw_glow(x, 190, width, 435)
            self.screen.window.blit(self.cover(games[number], width, 435), (self.px(x), self.px(190)))
            x += width + (38 if number == self.index else 26)
        if not self.on_tabs:
            self.box(self.rect(chosen - 12, 178, big + 24, 459), TEXT, 20, 6)
        game = games[self.index]
        self.write(game.title, 64, 690, 50, bold=True, width=self.wide - 128)
        parts = [game.console_long] + ([oyunlar.duration(game.seconds) + " oynandı", oyunlar.day(game.last)] if game.last
                                       else ["Henüz oynanmadı"]) + (["Favori"] if game.favourite else [])
        self.write("   ·   ".join(parts), 64, 746, 29, DIM, width=self.wide - 128)
        self.button("Devam et" if game.last else "Oyna", 786, True)
        self.draw_tabs(898)

    def columns(self):
        return max(2, int((self.wide - 128 + 26) // 300))

    def draw_grid(self):
        games, columns = self.shown(), self.columns()
        self.draw_tabs(106)
        width = (self.wide - 128 - 26 * (columns - 1)) / columns
        top = max(0, self.index // columns - 1)
        for number in range(top * columns, min(len(games), (top + 2) * columns)):
            x = 64 + number % columns * (width + 26)
            y = 206 + (number // columns - top) * 392
            self.screen.window.blit(self.cover(games[number], width, 366), (self.px(x), self.px(y)))
            if number == self.index and not self.on_tabs:
                self.box(self.rect(x - 9, y - 9, width + 18, 384), TEXT, 18, 6)

    def draw_glow(self, x, y, width, height):
        def make():
            size = (self.px(width + 160), self.px(height + 160))
            small = pygame.Surface((size[0] // 24, size[1] // 24), pygame.SRCALPHA)
            small.fill((*BLUE, 0))
            pygame.draw.rect(small, (*BLUE, 105), small.get_rect().inflate(-6, -6))
            return pygame.transform.smoothscale(small, size)
        self.screen.window.blit(self.cached(("glow", width, height), make), (self.px(x - 80), self.px(y - 70)))

    def cover(self, game, width, height):
        return self.cached(("cover", game.key, round(width), height), lambda: self.make_cover(game, width, height))

    def load_cover(self, game):
        path = kapak.find(game, self.library.roms.parent / "KAPAKLAR")
        if not path or not kapak.image_ok(path):
            return None
        try:
            image = pygame.image.load(str(path))
            return image.convert_alpha() if image.get_width() > 0 and image.get_height() > 0 else None
        except (pygame.error, OSError, ValueError, MemoryError):
            return None

    def make_cover(self, game, width, height):
        """Cover art when available, else a drawn cover whose colors and motif come from the name."""
        number = int(hashlib.sha256(game.title.encode()).hexdigest()[:8], 16)
        (back, detail), motif = COLORS[number % len(COLORS)], number // len(COLORS) % 5
        scale = self.screen.height / 1080 * (2 if self.screen.height <= 1200 else 1)
        image = pygame.Surface((round(width * scale), round(height * scale)), pygame.SRCALPHA)
        image.fill(back)
        shadow = [part // 2 for part in back]

        def p(x, y):
            return round(x * scale), round(y * scale)
        art, big, art_left = self.load_cover(game), width > 500, None
        if art is None:
            middle = width * (.72 if big else .5)
            if motif == 0:  # planet
                pygame.draw.circle(image, detail, p(middle, 140), round(85 * scale))
                ring = pygame.Rect(0, 0, *p(280, 44))
                ring.center = p(middle, 140)
                pygame.draw.ellipse(image, SOFT, ring, max(2, round(6 * scale)))
            elif motif == 1:  # mountains
                pygame.draw.circle(image, detail, p(middle + 60, 95), round(44 * scale))
                for x, peak, half in ((-110, 170, 90), (0, 130, 120), (110, 190, 90)):
                    pygame.draw.polygon(image, shadow, [p(middle + x - half, height - 100), p(middle + x, peak),
                                                        p(middle + x + half, height - 100)])
            elif motif == 2:  # road
                pygame.draw.circle(image, detail, p(middle, 125), round(52 * scale))
                pygame.draw.polygon(image, shadow, [p(middle, 172), p(middle - 150, height), p(middle + 150, height)])
                pygame.draw.rect(image, detail, (*p(0, 170), *p(width, 5)))
            elif motif == 3:  # castle
                pygame.draw.circle(image, detail, p(middle + 90, 70), round(30 * scale))
                for x in (-85, -20, 45):
                    pygame.draw.rect(image, shadow, (*p(middle + x, 130), *p(40, 60)))
                pygame.draw.rect(image, shadow, (*p(middle - 85, 165), *p(170, height - 265)))
                pygame.draw.rect(image, detail, (*p(middle - 16, height - 160), *p(32, 60)),
                                 border_radius=round(14 * scale))
            else:  # sea
                pygame.draw.circle(image, detail, p(middle, 110), round(48 * scale))
                for row in range(3):
                    wave = [p(x, 165 + row * 40 + 9 * math.sin(x / 26 + row * 2))
                            for x in range(0, round(width) + 8, 8)]
                    tone = [int(a + (b - a) * (row + 1) / 4) for a, b in zip(back, shadow)]
                    pygame.draw.polygon(image, tone, [*wave, p(width, height), p(0, height)])
            if height > 0:
                pygame.draw.rect(image, shadow, (*p(0, height - 112), *p(width, 112)))
        elif big:
            if height > 0:
                pygame.draw.rect(image, shadow, (*p(0, height - 112), *p(width, 112)))
            pad = 24
            ratio = min((width * .46) / art.get_width(), (height - 2 * pad) / art.get_height())
            w, h = max(1, round(art.get_width() * ratio)), max(1, round(art.get_height() * ratio))
            art_left = width - pad - w
            fitted = pygame.transform.smoothscale(art, (max(1, round(w * scale)), max(1, round(h * scale))))
            image.blit(fitted, p(art_left, (height - h) / 2))
        else:
            card_w, card_h = image.get_size()
            ratio = max(card_w / art.get_width(), card_h / art.get_height())
            w, h = max(card_w, round(art.get_width() * ratio)), max(card_h, round(art.get_height() * ratio))
            fitted = pygame.transform.smoothscale(art, (w, h))
            image.blit(fitted, ((card_w - w) // 2, (card_h - h) // 2))
            if height > 0:
                pygame.draw.rect(image, shadow, (*p(0, height - 112), *p(width, 112)))
        mask = pygame.Surface(image.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=round(10 * scale))
        image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        image = pygame.transform.smoothscale(image, (self.px(width), self.px(height)))

        font = self.screen.font(max(10, self.px(52 if big else 27)), True)
        room = self.px((max(60, art_left - 84) if art_left is not None else width - 112) if big else width - 36)
        lines = [self.fit(game.title, font, room)] if big else self.wrap(game.title, font, room)
        for row, line in enumerate(lines):
            words = font.render(line, True, (255, 255, 255))
            y = self.px(height - 56 + (row - (len(lines) - 1) / 2) * 34)
            image.blit(words, words.get_rect(midleft=(self.px(56), y)) if big else words.get_rect(center=(image.get_width() // 2, y)))
        return image.convert_alpha()

    def wrap(self, text, font, width):
        """At most two lines."""
        words, line = text.split(), ""
        for number, word in enumerate(words):
            longer = f"{line} {word}".strip()
            if font.size(longer)[0] > width:
                if not line:
                    return [self.fit(text, font, width)]
                return [line, self.fit(" ".join(words[number:]), font, width)]
            line = longer
        return [line]

    def draw_loading(self, game):
        """Stays on the screen until the game has opened its own window."""
        self.screen.window.fill(DARK)
        self.write("Açılıyor", 64, 480, 34, DIM)
        self.write(game.title, 64, 550, 60, bold=True, width=self.wide - 128)
        pygame.display.flip()

    def draw_side(self):
        self.box(self.rect(0, 0, 560, 996), PANEL)
        y, number = 70, 0
        for entry in SIDE:
            if entry is None:
                self.box(self.rect(64, y + 22, 432, 2), (47, 53, 63))
                y += 46
                continue
            if number == self.mark:
                self.box(self.rect(0, y, 560, 95), TEXT)
            self.write(entry, 64, y + 48, 38, DARK if number == self.mark else SOFT)
            y, number = y + 95, number + 1

    def draw_quick(self):
        left = self.wide - 680
        self.box(self.rect(left, 0, 682, 996), PANEL)
        self.write("Hızlı ayarlar", left + 48, 90, 42, bold=True)
        y = 152
        for number, (name, value) in enumerate(self.quick_rows()):
            slider = isinstance(value, int)
            height = 118 if slider else 84
            self.box(self.rect(left + 48, y, 584, height), CARD, 12)
            if number == self.mark:
                self.box(self.rect(left + 43, y - 5, 594, height + 10), TEXT, 16, 5)
            self.write(name, left + 76, y + 43, 30)
            self.write(f"%{value}" if slider else value or "›", left + 604, y + 43, 30, right=True)
            if slider:
                self.box(self.rect(left + 76, y + 82, 528, 14), (68, 73, 83), 7)
                if value:
                    self.box(self.rect(left + 76, y + 82, 528 * value / 100, 14), BLUE, 7)
            y += height + 22
