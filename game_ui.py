import io
import math
import os

import chess
import chess.svg
import pygame

import config




# ----------------------------------
# تنظیمات ظاهری قابل تغییر
# ----------------------------------

PIECES_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "assets",
    "pieces",
)

# اندازه مهره نسبت به خانه (۱.۰ = هم‌اندازه خانه)
PIECE_SCALE = 0.95

# فونت پنل: اولین فونتی که روی سیستم پیدا شود استفاده می‌شود.
PANEL_FONTS = ("bahnschrift", "segoeui", "calibri", "arial")

# کیفیت نرم‌سازی لبه‌ها: شکل‌ها بزرگ رسم و کوچک می‌شوند
ICON_SUPERSAMPLE = 4

PIECE_LETTERS = {
    chess.KING: "K",
    chess.QUEEN: "Q",
    chess.ROOK: "R",
    chess.BISHOP: "B",
    chess.KNIGHT: "N",
    chess.PAWN: "P",
}

# نمایش انگلیسی نتیجه‌ها (فونت‌های Pygame فارسی را درست نشان نمی‌دهند)
RESULT_EN = {"برد": "Win", "باخت": "Loss", "مساوی": "Draw"}

# تبدیل اندازه‌های پایه به اندازه‌ی متناسب با مقیاس مانیتور
S = config.scaled


def mix(a, b, t):
    """ترکیب دو رنگ: t=0 رنگ a، t=1 رنگ b"""
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class GameUI:

    # تعداد اولیه هر مهره (به‌جز شاه) برای محاسبه مهره‌های گرفته‌شده
    START_COUNTS = {
        chess.PAWN: 8,
        chess.KNIGHT: 2,
        chess.BISHOP: 2,
        chess.ROOK: 2,
        chess.QUEEN: 1,
    }

    DRAW_REASONS = {
        chess.Termination.STALEMATE: "Stalemate",
        chess.Termination.INSUFFICIENT_MATERIAL: "Insufficient material",
        chess.Termination.FIVEFOLD_REPETITION: "Fivefold repetition",
        chess.Termination.SEVENTYFIVE_MOVES: "75-move rule",
        chess.Termination.THREEFOLD_REPETITION: "Threefold repetition",
        chess.Termination.FIFTY_MOVES: "50-move rule",
    }

    def __init__(self):
        pygame.init()

        self.screen = pygame.display.set_mode(
            (config.WINDOW_WIDTH, config.WINDOW_HEIGHT)
        )
        pygame.display.set_caption(config.WINDOW_TITLE)
        self.clock = pygame.time.Clock()

        # فونت‌ها (فونت واقعی بولد، نه بولد مصنوعی)
        self.f_title = self._font(S(28), bold=True)
        self.f_big = self._font(S(22), bold=True)
        self.f_text = self._font(S(18))
        self.f_bold = self._font(S(18), bold=True)
        self.f_small = self._font(S(14))
        self.f_coord = self._font(S(22), bold=True)
        self.f_banner = self._font(S(46), bold=True)
        self.f_mono = self._font(S(16))

        self.ai_depth = config.AI_DEPTH
        self.theme_name = config.CURRENT_THEME

        # کش‌ها
        self._icon_cache = {}
        self._card_cache = {}
        self._shape_cache = {}
        self._swatch_cache = {}
        self._glow_cache = {}
        self._san_key = None
        self._san_list = []
        self._capture_key = None
        self._capture_points = {chess.WHITE: 0, chess.BLACK: 0}

        # وضعیت بنر پایان بازی و آمار هوش مصنوعی
        self.banner_dismissed = False
        self.banner_close_rect = None
        self.ai_stats = None  # (تعداد وضعیت‌ها، زمان به ثانیه، عمق، تعداد برش‌ها)
        self.stats_open = False
        self.stats_manager = None
        self.stats_close_rect = pygame.Rect(0, 0, 0, 0)
        self.stats_table_rect = pygame.Rect(0, 0, 0, 0)
        self.stats_scroll_offset = 0
        self.move_scroll_offset = 0
        self._last_history_row_count = 0

        # تصاویر مهره‌ها
        self.raw_pieces = self._load_raw_pieces()
        self.draw_size = int(config.SQUARE_SIZE * PIECE_SCALE)
        edge = max(1, S(1))

        self.pieces = {
            key: pygame.transform.smoothscale(
                img, (self.draw_size, self.draw_size)
            )
            for key, img in self.raw_pieces.items()
        }

        # حاشیه‌ی ظریف تیره دور مهره‌های سفید (کنتراست روی خانه‌های روشن)
        for key in list(self.pieces):
            if key[0] == chess.WHITE:
                self.pieces[key] = self._outlined(
                    self.pieces[key], (30, 22, 10, 170), edge
                )

        # مهره‌های کارت بازیکنان
        card_size = S(62)
        self.card_pieces = {}
        for color in (chess.WHITE, chess.BLACK):
            img = pygame.transform.smoothscale(
                self.raw_pieces[(color, chess.PAWN)], (card_size, card_size)
            )
            if color == chess.BLACK:
                # حاشیه‌ی روشن تا مهره‌ی سیاه روی زمینه‌ی تیره گم نشود
                img = self._outlined(img, (240, 230, 205, 215), edge)
            self.card_pieces[color] = img

        self.piece_shadow = self._make_piece_shadow()

        self._build_layout()
        self.background = self._make_background()

    # ==================================
    # چیدمان پنل (از اندازه‌ی پنجره محاسبه می‌شود)
    # ==================================

    def _build_layout(self):
        px = config.PANEL_X
        pw = config.PANEL_WIDTH
        top = config.PANEL_Y
        total = config.PANEL_HEIGHT

        players_h = S(228)
        turn_y = top + players_h + S(18)

        self.players_rect = pygame.Rect(px, top, pw, players_h)
        self.turn_rect = pygame.Rect(px, turn_y, pw, top + total - turn_y)

        r = self.turn_rect
        pad = S(16)
        bx = px + pad
        bw = pw - 2 * pad
        half = (bw - S(10)) // 2

        # از پایین کارت به بالا چیده می‌شود
        undo_y = r.bottom - S(18) - S(44)
        new_y = undo_y - S(10) - S(50)
        theme_y = new_y - S(12) - S(40)

        self.undo_button = pygame.Rect(bx, undo_y, half, S(44))
        self.settings_button = pygame.Rect(
            bx + half + S(10), undo_y, half, S(44)
        )
        self.new_game_button = pygame.Rect(bx, new_y, bw, S(50))
        self.theme_row = pygame.Rect(bx, theme_y, bw, S(40))

        self.status_rect = pygame.Rect(bx, r.y + S(94), bw, S(44))
        self.stats_rect = pygame.Rect(bx, r.y + S(150), bw, S(60))

        # دکمه آمار در همان کارت موجود قرار می‌گیرد و چیدمان اصلی را جابه‌جا نمی‌کند.
        self.stats_button = pygame.Rect(
            self.stats_rect.right - S(108),
            self.stats_rect.y + S(10),
            S(96),
            self.stats_rect.height - S(20),
        )

        hist_y = r.y + S(220)
        self.history_rect = pygame.Rect(
            bx, hist_y, bw, max(S(60), theme_y - S(12) - hist_y)
        )

        # دایره‌های انتخاب تم
        names = list(config.THEMES)
        size, gap = S(30), S(10)
        total_w = len(names) * size + (len(names) - 1) * gap
        x = self.theme_row.right - total_w

        self.theme_swatches = []
        for name in names:
            rect = pygame.Rect(
                x, self.theme_row.centery - size // 2, size, size
            )
            self.theme_swatches.append((name, rect))
            x += size + gap

    # ==================================
    # فونت
    # ==================================

    def _font(self, size, bold=False):
        for name in PANEL_FONTS:
            path = pygame.font.match_font(name, bold=bold)
            if path:
                return pygame.font.Font(path, size)
        return pygame.font.Font(None, size + S(6))

    # ==================================
    # تم
    # ==================================

    def set_theme(self, name):
        config.apply_theme(name)
        self.theme_name = name
        self._card_cache.clear()
        self.background = self._make_background()

    def next_theme(self):
        names = list(config.THEMES)
        index = names.index(self.theme_name)
        self.set_theme(names[(index + 1) % len(names)])

    def handle_theme_click(self, pos):
        """اگر روی یکی از دایره‌های تم کلیک شد، تم عوض می‌شود و True برمی‌گردد"""
        for name, rect in self.theme_swatches:
            if rect.collidepoint(pos):
                if name != self.theme_name:
                    self.set_theme(name)
                return True
        return False

    # ==================================
    # شکل‌های نرم (رسم بزرگ و کوچک‌سازی برای لبه‌های بدون دندانه)
    # ==================================

    @staticmethod
    def _supersample_for(size):
        area = size[0] * size[1]
        if area <= 120_000:
            return 4
        if area <= 400_000:
            return 3
        return 2

    def _rounded(self, size, radius, fill, border=None, border_width=0, alpha=255):
        key = ("round", size, radius, fill, border, border_width, alpha)
        cached = self._shape_cache.get(key)
        if cached is not None:
            return cached

        w, h = size
        ss = self._supersample_for(size)

        big = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        big.fill((*(border or fill), 0))

        rect = (0, 0, w * ss, h * ss)
        pygame.draw.rect(big, (*fill, alpha), rect, border_radius=radius * ss)

        if border and border_width > 0:
            pygame.draw.rect(
                big, (*border, 255), rect, border_width * ss,
                border_radius=radius * ss,
            )

        surf = pygame.transform.smoothscale(big, (w, h))
        self._shape_cache[key] = surf
        return surf

    def _outline(self, size, radius, color, width):
        key = ("outline", size, radius, color, width)
        cached = self._shape_cache.get(key)
        if cached is not None:
            return cached

        w, h = size
        ss = self._supersample_for(size)

        big = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        big.fill((*color, 0))

        pygame.draw.rect(
            big, (*color, 255), (0, 0, w * ss, h * ss), width * ss,
            border_radius=radius * ss,
        )

        surf = pygame.transform.smoothscale(big, (w, h))
        self._shape_cache[key] = surf
        return surf

    def _glow(self, size, color, max_alpha):
        """درخشش دایره‌ای نرم پشت مهره‌ها"""
        key = (size, color, max_alpha)
        cached = self._glow_cache.get(key)
        if cached is not None:
            return cached

        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        for radius in range(c, 0, -1):
            t = 1 - radius / c
            alpha = int(max_alpha * (t ** 1.6))
            pygame.draw.circle(surf, (*color, alpha), (c, c), radius)

        self._glow_cache[key] = surf
        return surf

    def _swatch(self, name):
        size = S(30)
        key = (name, size)
        cached = self._swatch_cache.get(key)
        if cached is not None:
            return cached

        theme = config.THEMES[name]
        ss = 4
        big_size = size * ss
        half = big_size // 2

        big = pygame.Surface((big_size, big_size))
        big.fill(theme["DARK_SQUARE"])

        pygame.draw.rect(big, theme["LIGHT_SQUARE"], (0, 0, half, half))
        pygame.draw.rect(
            big, theme["LIGHT_SQUARE"], (half, half, half, half)
        )
        pygame.draw.circle(
            big,
            theme["ACCENT_COLOR"],
            (half, half),
            5 * ss * size // 30,
        )

        surf = pygame.transform.smoothscale(big, (size, size)).convert_alpha()

        mask = self._rounded((size, size), S(9), (255, 255, 255))
        surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

        self._swatch_cache[key] = surf
        return surf

    # ==================================
    # بارگذاری مهره‌ها
    # ==================================

    def _load_raw_pieces(self):
        images = {}

        for color in (chess.WHITE, chess.BLACK):
            for piece_type in range(1, 7):
                piece = chess.Piece(piece_type, color)

                images[(color, piece_type)] = (
                    self._load_png(piece)
                    or self._load_svg(piece)
                    or self._fallback_piece(piece)
                )

        return images

    def _load_png(self, piece):
        prefix = "w" if piece.color == chess.WHITE else "b"
        path = os.path.join(
            PIECES_DIR, f"{prefix}{PIECE_LETTERS[piece.piece_type]}.png"
        )

        try:
            return pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError):
            return None

    def _load_svg(self, piece):
        try:
            svg = chess.svg.piece(piece, size=256)
            return pygame.image.load(
                io.BytesIO(svg.encode("utf-8")), "piece.svg"
            ).convert_alpha()
        except Exception:
            return None

    def _fallback_piece(self, piece):
        size = 256
        surf = pygame.Surface((size, size), pygame.SRCALPHA)

        fill = (250, 250, 250) if piece.color == chess.WHITE else (30, 30, 30)
        edge = (30, 30, 30) if piece.color == chess.WHITE else (235, 235, 235)

        pygame.draw.circle(surf, fill, (size // 2, size // 2), size // 2 - 30)
        pygame.draw.circle(surf, edge, (size // 2, size // 2), size // 2 - 30, 8)

        font = pygame.font.Font(None, 120)
        text = font.render(PIECE_LETTERS[piece.piece_type], True, edge)
        surf.blit(text, text.get_rect(center=(size // 2, size // 2)))

        return surf

    def _outlined(self, img, color, width):
        """یک حاشیه‌ی نیمه‌شفاف دور مهره می‌کشد"""
        mask = pygame.mask.from_surface(img, 40)
        silhouette = mask.to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))

        out = pygame.Surface(img.get_size(), pygame.SRCALPHA)

        for dx in range(-width, width + 1):
            for dy in range(-width, width + 1):
                if dx or dy:
                    out.blit(silhouette, (dx, dy))

        out.blit(img, (0, 0))
        return out

    # ==================================
    # سایه مهره‌ها
    # ==================================

    def _make_piece_shadow(self):
        size = config.SQUARE_SIZE
        shadow = pygame.Surface((size, size), pygame.SRCALPHA)

        for i in range(7):
            rect = pygame.Rect(
                0, 0,
                size * 0.58 - i * S(3),
                size * 0.15 - i * S(1) * 0.6,
            )
            rect.center = (size // 2, int(size * 0.90))
            pygame.draw.ellipse(shadow, (0, 0, 0, 22), rect)

        return shadow

    # ==================================
    # پس‌زمینه (رنگ‌ها از تم انتخابی)
    # ==================================

    def _make_background(self):
        w = config.WINDOW_WIDTH
        h = config.WINDOW_HEIGHT
        accent = config.ACCENT_COLOR

        bg = pygame.Surface((w, h))

        top = config.BACKGROUND_TOP
        bottom = config.BACKGROUND_BOTTOM

        for y in range(h):
            t = y / h
            color = tuple(
                int(top[i] + (bottom[i] - top[i]) * t)
                for i in range(3)
            )
            pygame.draw.line(bg, color, (0, y), (w, y))

        # رگه‌های ظریف
        texture = pygame.Surface((w, h), pygame.SRCALPHA)
        spacing = S(47)

        for i in range(h // spacing + 2):
            y = i * spacing + S(12)
            points = []

            for x in range(0, w + S(20), S(20)):
                wave = math.sin(x * 0.012 / config.SCALE + i * 0.8) * S(5)
                points.append((x, int(y + wave)))

            pygame.draw.lines(texture, (*accent, 9), False, points, 1)

        for i in range(-S(500), w + S(500), S(260)):
            pygame.draw.line(
                texture,
                (*accent, 8),
                (i, 0),
                (i - S(280), h),
                max(1, S(2)),
            )

        bg.blit(texture, (0, 0))

        # درخشش اطراف صفحه
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        max_r = S(260)

        for cx, cy in (
            (0, h // 2),
            (w, h // 2),
            (w // 2, 0),
            (w // 2, h),
        ):
            for radius in range(max_r, 0, -S(8)):
                alpha = int(24 * (1 - radius / max_r) ** 2)
                pygame.draw.circle(glow, (*accent, alpha), (cx, cy), radius)

        bg.blit(glow, (0, 0))

        return bg.convert()

    # ==================================
    # آیکون‌های واضح (رسم با کیفیت ۴ برابر)
    # ==================================

    def _icon(self, name, color, size=28):
        px = S(size)
        key = (name, color, px)
        cached = self._icon_cache.get(key)

        if cached is not None:
            return cached

        ss = ICON_SUPERSAMPLE
        s = px * ss
        u = s / 28.0
        c = s / 2

        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        surf.fill((*color[:3], 0))

        def P(x, y):
            return (c + x * u, c + y * u)

        def dot(p, radius):
            pygame.draw.circle(
                surf, color,
                (round(p[0]), round(p[1])),
                max(1, round(radius)),
            )

        def line(p1, p2, width):
            a, b = P(*p1), P(*p2)
            pygame.draw.line(surf, color, a, b, max(1, round(width * u)))
            dot(a, width * u / 2)
            dot(b, width * u / 2)

        def ring(center, radius, width):
            pygame.draw.circle(
                surf,
                color,
                P(*center),
                round(radius * u),
                max(1, round(width * u)),
            )

        if name == "crown":
            pygame.draw.polygon(
                surf,
                color,
                [
                    P(-10, 5), P(-11, -6), P(-5, -1), P(0, -9),
                    P(5, -1), P(11, -6), P(10, 5),
                ],
            )
            bx, by = P(-10, 7)
            pygame.draw.rect(
                surf,
                color,
                (bx, by, 20 * u, 4 * u),
                border_radius=round(1.5 * u),
            )
            for tip in ((-11, -6.5), (0, -9.5), (11, -6.5)):
                dot(P(*tip), 1.7 * u)

        elif name == "refresh":
            r, w = 8, 2.6
            for deg in range(60, 336, 3):
                a = math.radians(deg)
                dot(P(r * math.cos(a), -r * math.sin(a)), w * u / 2)

            a = math.radians(60)
            p = (r * math.cos(a), -r * math.sin(a))
            d = (math.sin(a), math.cos(a))
            n = (-d[1], d[0])
            tip = (p[0] + d[0] * 4.6, p[1] + d[1] * 4.6)
            b1 = (p[0] + n[0] * 3.8, p[1] + n[1] * 3.8)
            b2 = (p[0] - n[0] * 3.8, p[1] - n[1] * 3.8)
            pygame.draw.polygon(surf, color, [P(*tip), P(*b1), P(*b2)])

        elif name == "undo":
            line((9, 0), (-6, 0), 2.8)
            pygame.draw.polygon(
                surf, color, [P(-11.5, 0), P(-3, -7), P(-3, 7)]
            )

        elif name == "gear":
            ring((0, 0), 5.6, 2.8)
            ring((0, 0), 2.2, 1.8)
            for k in range(8):
                ang = k * math.pi / 4
                line(
                    (7.2 * math.cos(ang), 7.2 * math.sin(ang)),
                    (10.4 * math.cos(ang), 10.4 * math.sin(ang)),
                    3.2,
                )

        elif name == "alert":
            ring((0, 0), 11, 2)
            line((0, -5.5), (0, 1.5), 2.6)
            dot(P(0, 5.6), 1.6 * u)

        elif name == "close":
            line((-6, -6), (6, 6), 2.6)
            line((6, -6), (-6, 6), 2.6)

        elif name == "chart":
            line((-10, 10), (-10, -9), 2)
            line((-10, 10), (11, 10), 2)
            for x, height in ((-5, 7), (1, 12), (7, 17)):
                pygame.draw.rect(
                    surf,
                    color,
                    pygame.Rect(
                        c + x * u,
                        c + 8 * u - height * u,
                        3.2 * u,
                        height * u,
                    ),
                    border_radius=max(1, round(u)),
                )

        icon = pygame.transform.smoothscale(surf, (px, px))
        self._icon_cache[key] = icon

        return icon

    def _blit_icon(self, name, color, center, size=28):
        icon = self._icon(name, color, size)
        self.screen.blit(icon, icon.get_rect(center=center))

    # ==================================
    # کارت‌های پنل (سایه نرم، لبه‌ی صاف، کش‌شده)
    # ==================================

    def _card_surface(self, size, fill, border, radius, shadow):
        w, h = size
        pad = max(S(14), 7 * S(2))

        surf = pygame.Surface(
            (w + pad * 2, h + pad * 2 + S(6)),
            pygame.SRCALPHA,
        )

        if shadow:
            step = S(2)
            for i in range(7, 0, -1):
                grow = i * step
                layer = self._rounded(
                    (w + grow * 2, h + grow * 2),
                    radius + i * S(1),
                    (0, 0, 0),
                    alpha=9 + (7 - i) * 3,
                )
                surf.blit(layer, (pad - grow, pad - grow + S(5)))

        body = self._rounded(
            size,
            radius,
            fill,
            border,
            max(1, S(1)),
            alpha=config.CARD_ALPHA,
        )
        surf.blit(body, (pad, pad))

        # خط روشن ظریف بالای کارت
        pygame.draw.line(
            surf,
            (255, 240, 215, 34),
            (pad + radius, pad + 1),
            (pad + w - radius, pad + 1),
            1,
        )

        return surf, pad

    def _card(self, rect, fill=None, border=None, radius=None, shadow=True):
        fill = fill or config.CARD_COLOR
        border = border or config.BORDER_COLOR
        radius = S(20) if radius is None else radius

        key = (rect.size, fill, border, radius, shadow)
        cached = self._card_cache.get(key)

        if cached is None:
            cached = self._card_surface(rect.size, fill, border, radius, shadow)
            self._card_cache[key] = cached

        surf, pad = cached
        self.screen.blit(surf, (rect.x - pad, rect.y - pad))

    # ==================================
    # ابزار متن و هایلایت
    # ==================================

    def _text(self, font, text, color, pos, center=False):
        surf = font.render(str(text), True, color)
        rect = (
            surf.get_rect(center=pos)
            if center
            else surf.get_rect(topleft=pos)
        )
        self.screen.blit(surf, rect)
        return rect

    def _highlight(self, square, color):
        overlay = pygame.Surface(
            (config.SQUARE_SIZE, config.SQUARE_SIZE),
            pygame.SRCALPHA,
        )
        overlay.fill(color)
        self.screen.blit(overlay, self.square_to_xy(square))

    # ==================================
    # تبدیل مختصات
    # ==================================

    def square_to_xy(self, square):
        col = chess.square_file(square)
        row = 7 - chess.square_rank(square)

        return (
            config.BOARD_X + col * config.SQUARE_SIZE,
            config.BOARD_Y + row * config.SQUARE_SIZE,
        )

    def get_square_from_mouse(self, pos):
        x = pos[0] - config.BOARD_X
        y = pos[1] - config.BOARD_Y

        if not (0 <= x < config.BOARD_SIZE and 0 <= y < config.BOARD_SIZE):
            return None

        return chess.square(
            x // config.SQUARE_SIZE,
            7 - y // config.SQUARE_SIZE,
        )

    # ==================================
    # قاب صفحه شطرنج
    # ==================================

    def draw_frame(self):
        frame = pygame.Rect(config.FRAME_RECT)

        body = self._rounded(
            frame.size,
            S(16),
            config.CARD_INNER_COLOR,
            config.FRAME_BORDER,
            max(1, S(2)),
        )
        self.screen.blit(body, frame.topleft)

        inner = frame.inflate(-S(9), -S(9))
        ring = self._outline(
            inner.size,
            S(12),
            mix(config.FRAME_BORDER, config.CARD_INNER_COLOR, 0.65),
            max(1, S(1)),
        )
        self.screen.blit(ring, inner.topleft)

        board_rect = pygame.Rect(
            config.BOARD_X,
            config.BOARD_Y,
            config.BOARD_SIZE,
            config.BOARD_SIZE,
        )
        pygame.draw.rect(
            self.screen,
            config.FRAME_BORDER,
            board_rect.inflate(S(4), S(4)),
            max(1, S(1)),
        )

        for i in range(8):
            self._text(
                self.f_coord,
                str(8 - i),
                config.COORD_COLOR,
                (
                    config.BOARD_X - S(24),
                    config.BOARD_Y
                    + i * config.SQUARE_SIZE
                    + config.SQUARE_SIZE // 2,
                ),
                center=True,
            )

            self._text(
                self.f_coord,
                chr(ord("a") + i),
                config.COORD_COLOR,
                (
                    config.BOARD_X
                    + i * config.SQUARE_SIZE
                    + config.SQUARE_SIZE // 2,
                    config.BOARD_Y + config.BOARD_SIZE + S(22),
                ),
                center=True,
            )

    # ==================================
    # رسم صفحه شطرنج
    # ==================================

    def draw_board(self):
        for square in chess.SQUARES:
            x, y = self.square_to_xy(square)

            is_light = (
                chess.square_file(square) + chess.square_rank(square)
            ) % 2 == 1

            color = config.LIGHT_SQUARE if is_light else config.DARK_SQUARE

            pygame.draw.rect(
                self.screen,
                color,
                (x, y, config.SQUARE_SIZE, config.SQUARE_SIZE),
            )

    def draw_last_move(self, board):
        if not config.SHOW_LAST_MOVE or not board.move_stack:
            return

        last = board.peek()
        self._highlight(last.from_square, config.LAST_MOVE_COLOR)
        self._highlight(last.to_square, config.LAST_MOVE_COLOR)

    def draw_selected(self, selected_square):
        if selected_square is None:
            return

        self._highlight(selected_square, config.SELECTED_COLOR)

        x, y = self.square_to_xy(selected_square)
        size = config.SQUARE_SIZE
        thick = max(2, S(3))

        pygame.draw.rect(
            self.screen,
            config.SELECTED_BORDER,
            (x, y, size, size),
            thick,
        )

        pygame.draw.rect(
            self.screen,
            mix(config.SELECTED_BORDER, (255, 255, 255), 0.4),
            (
                x + thick,
                y + thick,
                size - 2 * thick,
                size - 2 * thick,
            ),
            max(1, S(1)),
        )

    def draw_check(self, board):
        if not board.is_check():
            return

        king_square = board.king(board.turn)

        if king_square is None:
            return

        size = config.SQUARE_SIZE
        glow = pygame.Surface((size, size), pygame.SRCALPHA)

        r, g, b, a = config.CHECK_COLOR
        max_radius = int(size * 0.72)

        for radius in range(max_radius, 0, -2):
            t = 1 - radius / max_radius
            alpha = int(a * (t ** 1.4))
            pygame.draw.circle(
                glow,
                (r, g, b, alpha),
                (size // 2, size // 2),
                radius,
            )

        self.screen.blit(glow, self.square_to_xy(king_square))

    def draw_pieces(self, board):
        squares = sorted(
            board.piece_map().keys(),
            key=lambda sq: -chess.square_rank(sq),
        )

        size = config.SQUARE_SIZE

        for square in squares:
            piece = board.piece_at(square)
            x, y = self.square_to_xy(square)

            self.screen.blit(self.piece_shadow, (x, y))

            image = self.pieces[(piece.color, piece.piece_type)]

            px = x + (size - self.draw_size) // 2
            py = y + size - self.draw_size

            self.screen.blit(image, (px, py))

    def _marker(self, capture):
        """نقطه‌ی حرکت مجاز یا حلقه‌ی ضربه (نرم و بدون دندانه)"""
        size = config.SQUARE_SIZE
        color = (
            config.CAPTURE_RING_COLOR
            if capture
            else config.LEGAL_MOVE_COLOR
        )

        key = ("marker", capture, size, color)
        cached = self._shape_cache.get(key)

        if cached is not None:
            return cached

        ss = 4
        big = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
        big.fill((*color[:3], 0))
        c = size * ss // 2

        if capture:
            pygame.draw.circle(
                big,
                color,
                (c, c),
                (size // 2 - S(3)) * ss,
                config.CAPTURE_RING_WIDTH * ss,
            )
        else:
            pygame.draw.circle(
                big,
                color,
                (c, c),
                config.LEGAL_MOVE_DOT_RADIUS * ss,
            )

        surf = pygame.transform.smoothscale(big, (size, size))
        self._shape_cache[key] = surf
        return surf

    def draw_legal_moves(self, board, selected_square):
        if not config.SHOW_LEGAL_MOVES or selected_square is None:
            return

        # در سطح سخت (عمق ۳) راهنمای حرکت‌های مجاز و حلقه‌ی گرفتن نمایش
        # داده نمی‌شود؛ بازیکن باید خودش حرکت‌های قانونی را تشخیص دهد.
        if self.ai_depth >= 3:
            return

        for move in board.legal_moves:
            if move.from_square != selected_square:
                continue

            self.screen.blit(
                self._marker(board.is_capture(move)),
                self.square_to_xy(move.to_square),
            )

    # ==================================
    # بنر پایان بازی (فقط وقتی بازی تمام شده)
    # ==================================

    def handle_banner_click(self, pos):
        """اگر روی دکمه‌ی بستن بنر کلیک شد، بنر بسته می‌شود و True برمی‌گردد"""
        if self.banner_close_rect and self.banner_close_rect.collidepoint(pos):
            self.banner_dismissed = True
            self.banner_close_rect = None
            return True
        return False

    def draw_game_over(self, board, hover_pos=None):
        # در این پروژه ادعای تکرار سه‌باره و قانون ۵۰ حرکت خودکار پذیرفته می‌شود.
        outcome = board.outcome(claim_draw=True)

        # بازی تمام نشده: بنر ریست می‌شود
        if outcome is None:
            self.banner_dismissed = False
            self.banner_close_rect = None
            return

        if self.banner_dismissed:
            self.banner_close_rect = None
            return

        player_color = (
            chess.WHITE if config.PLAYER_COLOR == "white" else chess.BLACK
        )

        if outcome.winner is None:
            title = "Draw"
            subtitle = self.DRAW_REASONS.get(outcome.termination, "Game drawn")
            title_color = config.ACCENT_COLOR
        else:
            winner_name = "White" if outcome.winner == chess.WHITE else "Black"
            subtitle = f"Checkmate - {winner_name} wins"

            if outcome.winner == player_color:
                title = "You Win!"
                title_color = config.ACCENT_COLOR
            else:
                title = "You Lose"
                title_color = (232, 110, 100)

        # کم‌نور کردن صفحه
        dim = pygame.Surface(
            (config.BOARD_SIZE, config.BOARD_SIZE),
            pygame.SRCALPHA,
        )
        dim.fill((0, 0, 0, 125))
        self.screen.blit(dim, (config.BOARD_X, config.BOARD_Y))

        # کارت نتیجه
        cx = config.BOARD_X + config.BOARD_SIZE // 2
        cy = config.BOARD_Y + config.BOARD_SIZE // 2

        card = pygame.Rect(0, 0, S(420), S(190))
        card.center = (cx, cy)
        self._card(card, radius=S(22))

        ring = self._outline(card.size, S(22), config.ACCENT_DARK, max(1, S(2)))
        self.screen.blit(ring, card.topleft)

        self._text(
            self.f_banner, title, title_color,
            (cx, card.y + S(66)), center=True,
        )
        self._text(
            self.f_text, subtitle, config.TEXT_COLOR,
            (cx, card.y + S(118)), center=True,
        )
        self._text(
            self.f_small, "Close to start a new game", config.TEXT_MUTED_COLOR,
            (cx, card.y + S(152)), center=True,
        )

        # دکمه‌ی بستن (X) بالای سمت راست کارت
        close = pygame.Rect(0, 0, S(34), S(34))
        close.topright = (card.right - S(14), card.y + S(14))
        self.banner_close_rect = close

        hovering = hover_pos is not None and close.collidepoint(hover_pos)
        fill = (
            config.BUTTON_SECONDARY_HOVER
            if hovering
            else config.BUTTON_SECONDARY
        )
        self.screen.blit(
            self._rounded(
                close.size, S(10), fill, config.BORDER_COLOR, max(1, S(1))
            ),
            close.topleft,
        )
        self._blit_icon("close", config.TEXT_COLOR, close.center, 24)

    # ==================================
    # دکمه‌ها
    # ==================================

    def _button(self, rect, label, icon_name, hover_pos, primary=False):
        hovering = hover_pos is not None and rect.collidepoint(hover_pos)

        if primary:
            fill = (
                config.BUTTON_HOVER_COLOR if hovering else config.BUTTON_COLOR
            )
            border = config.ACCENT_DARK
            fg = config.ACCENT_TEXT_COLOR
        else:
            fill = (
                config.BUTTON_SECONDARY_HOVER
                if hovering
                else config.BUTTON_SECONDARY
            )
            border = config.BORDER_COLOR
            fg = config.TEXT_COLOR

        radius = S(13)

        # سایه دکمه
        self.screen.blit(
            self._rounded(rect.size, radius, (0, 0, 0), alpha=150),
            (rect.x, rect.y + S(3)),
        )

        self.screen.blit(
            self._rounded(rect.size, radius, fill, border, max(1, S(1))),
            rect.topleft,
        )

        # درخشش نیمه‌شفاف نیمه بالای دکمه اصلی
        if primary:
            gloss = self._rounded(rect.size, radius, (255, 255, 255), alpha=30)
            self.screen.blit(
                gloss,
                rect.topleft,
                area=pygame.Rect(0, 0, rect.width, rect.height // 2),
            )

        text = self.f_bold.render(label, True, fg)

        total = S(28) + S(10) + text.get_width()
        start = rect.centerx - total // 2

        self._blit_icon(icon_name, fg, (start + S(14), rect.centery), 28)

        self.screen.blit(
            text,
            (start + S(38), rect.centery - text.get_height() // 2),
        )

    # ==================================
    # امتیاز بازیکنان
    # ==================================

    def _captured_points(self, board, color):
        """
        امتیاز بازیکن = ارزش مهره‌های حریف که گرفته است
        (سرباز ۱، اسب و فیل ۳، رخ ۵، وزیر ۹)
        """
        # شمارش مستقیم از روی گرفتن‌های واقعی در تاریخچه‌ی حرکت‌ها.
        # مقایسه‌ی تعداد مهره‌ها با تعداد اولیه (روش قبلی) با ترفیع پیاده
        # اشتباه می‌شد: پیاده‌ی ترفیع‌یافته «گرفته‌شده» حساب می‌شد.
        # مهره‌ی ایجادشده با ترفیع هم هنگام گرفته‌شدن به‌عنوان پیاده
        # (هویت اصلی‌اش) حساب می‌شود، نه وزیر/رخ اصلیِ شروع بازی.
        key = tuple(board.move_stack)

        if key != self._capture_key:
            temp = chess.Board()
            promoted = set()
            totals = {chess.WHITE: 0, chess.BLACK: 0}

            for move in key:
                capturer = temp.turn
                captured_type = None
                captured_sq = move.to_square

                if temp.is_en_passant(move):
                    captured_type = chess.PAWN
                    captured_sq = chess.square(
                        chess.square_file(move.to_square),
                        chess.square_rank(move.from_square),
                    )
                elif temp.is_capture(move):
                    captured_type = temp.piece_type_at(move.to_square)

                if captured_type is not None:
                    if captured_sq in promoted:
                        captured_type = chess.PAWN
                        promoted.discard(captured_sq)

                    if captured_type != chess.KING:
                        totals[capturer] += (
                            config.PIECE_VALUES[
                                chess.piece_name(captured_type)
                            ]
                            // 100
                        )

                if move.from_square in promoted:
                    promoted.discard(move.from_square)
                    promoted.add(move.to_square)

                if move.promotion:
                    promoted.add(move.to_square)

                temp.push(move)

            self._capture_key = key
            self._capture_points = totals

        return self._capture_points[color]

    def _draw_score(self, right, top, value):
        label = self.f_small.render("SCORE", True, config.TEXT_MUTED_COLOR)
        self.screen.blit(label, (right - label.get_width(), top + S(6)))

        number = self.f_title.render(str(value), True, config.ACCENT_COLOR)
        self.screen.blit(number, (right - number.get_width(), top + S(24)))

    # ==================================
    # کارت بازیکنان
    # ==================================

    def draw_players(self, board):
        r = self.players_rect
        self._card(r)

        you_white = config.PLAYER_COLOR == "white"
        you_color = chess.WHITE if you_white else chess.BLACK
        ai_color = chess.BLACK if you_white else chess.WHITE

        def tile(y, color):
            t = pygame.Rect(r.x + S(18), y, S(66), S(66))

            # زمینه‌ی خنثی و هماهنگ با تم (نه رنگ صفحه‌ی شطرنج)
            fill = mix(config.CARD_INNER_COLOR, config.ACCENT_COLOR, 0.10)
            self.screen.blit(
                self._rounded(
                    t.size, S(14), fill, config.FRAME_BORDER, max(1, S(2))
                ),
                t.topleft,
            )

            # درخشش نرم پشت مهره: برای مهره‌ی سیاه قوی‌تر
            if color == chess.BLACK:
                glow = self._glow(
                    t.width - S(6),
                    mix(config.ACCENT_COLOR, (255, 255, 255), 0.55),
                    150,
                )
            else:
                glow = self._glow(t.width - S(6), config.ACCENT_COLOR, 70)

            self.screen.blit(glow, glow.get_rect(center=t.center))

            img = self.card_pieces[color]
            self.screen.blit(
                img,
                img.get_rect(center=(t.centerx, t.centery + S(2))),
            )

            return t

        t1 = tile(r.y + S(22), you_color)
        tx = t1.right + S(18)

        self._text(self.f_big, "You", config.TEXT_COLOR, (tx, t1.y + S(6)))
        self._text(
            self.f_text,
            f"({config.PLAYER_COLOR.capitalize()})",
            config.TEXT_MUTED_COLOR,
            (tx, t1.y + S(36)),
        )
        self._draw_score(
            r.right - S(22), t1.y, self._captured_points(board, you_color)
        )

        # جداکننده VS
        vy = r.y + S(112)
        mid = r.centerx
        line_w = max(1, S(2))

        pygame.draw.line(
            self.screen, config.ACCENT_DARK,
            (r.x + S(20), vy), (mid - S(28), vy), line_w,
        )
        pygame.draw.line(
            self.screen, config.ACCENT_DARK,
            (mid + S(28), vy), (r.right - S(20), vy), line_w,
        )

        self._text(
            self.f_title, "VS", config.ACCENT_COLOR, (mid, vy), center=True
        )

        t2 = tile(r.y + S(140), ai_color)

        self._text(
            self.f_big, "Computer", config.TEXT_COLOR, (tx, t2.y - S(4))
        )
        self._text(
            self.f_text,
            f"({config.AI_COLOR.capitalize()})",
            config.TEXT_MUTED_COLOR,
            (tx, t2.y + S(22)),
        )
        self._text(
            self.f_small,
            f"Depth: {self.ai_depth}",
            config.TEXT_MUTED_COLOR,
            (tx, t2.y + S(46)),
        )
        self._draw_score(
            r.right - S(22), t2.y, self._captured_points(board, ai_color)
        )

    # ==================================
    # آمار هوش مصنوعی و لیست حرکت‌ها
    # ==================================

    def _san_history(self, board):
        """لیست حرکت‌ها به نماد جبری (کش‌شده تا فقط با تغییر بازی دوباره ساخته شود)"""
        key = tuple(board.move_stack)

        if key != self._san_key:
            temp = chess.Board()
            sans = []

            for move in key:
                sans.append(temp.san(move))
                temp.push(move)

            self._san_key = key
            self._san_list = sans

        return self._san_list

    def _draw_ai_stats(self, hover_pos=None):
        sr = self.stats_rect
        self._card(
            sr, fill=config.CARD_INNER_COLOR, radius=S(12), shadow=False
        )

        if self.ai_stats:
            # عمق سوم عنصر، عمق واقعاً تکمیل‌شده است (نه عمق هدف سطح بازی).
            nodes, seconds, completed_depth = self.ai_stats[:3]
            cuts = self.ai_stats[3] if len(self.ai_stats) > 3 else 0
            nodes_text = f"{nodes:,}"
            time_text = f"{seconds:.2f}s"
            cuts_text = f"{cuts:,} cuts"
            depth_text = f"Depth done: {completed_depth}"
        else:
            nodes_text = time_text = cuts_text = "-"
            depth_text = "Depth done: -"

        third = sr.width // 3

        # اگر متن در ستون اول جا نشد، نسخه‌ی کوتاه‌تر استفاده می‌شود.
        if self.f_small.size(depth_text)[0] > third - S(16):
            depth_text = depth_text.replace("Depth done", "Done")

        self._text(
            self.f_small,
            depth_text,
            config.TEXT_MUTED_COLOR,
            (sr.x + S(12), sr.y + S(48)),
        )

        for i, (label, value) in enumerate(
            (("NODES", nodes_text), ("AI TIME", time_text))
        ):
            x = sr.x + S(12) + i * third
            self._text(
                self.f_small, label, config.TEXT_MUTED_COLOR, (x, sr.y + S(7))
            )
            self._text(
                self.f_big, value, config.ACCENT_COLOR, (x, sr.y + S(27))
            )

        self._text(
            self.f_small,
            cuts_text,
            config.TEXT_MUTED_COLOR,
            (sr.x + third + S(2), sr.y + S(48)),
        )
        pygame.draw.line(
            self.screen,
            config.BORDER_COLOR,
            (sr.x + 2 * third, sr.y + S(10)),
            (sr.x + 2 * third, sr.bottom - S(10)),
            max(1, S(1)),
        )
        self._button(self.stats_button, "Stats", "chart", hover_pos)

    def _draw_history(self, board):
        hr = self.history_rect
        self._card(
            hr, fill=config.CARD_INNER_COLOR, radius=S(12), shadow=False
        )
        self._text(
            self.f_small, "MOVES", config.TEXT_MUTED_COLOR,
            (hr.x + S(14), hr.y + S(8)),
        )
        count = self.f_small.render(
            str(len(board.move_stack)), True, config.ACCENT_COLOR
        )
        self.screen.blit(
            count, (hr.right - S(14) - count.get_width(), hr.y + S(8))
        )

        sans = self._san_history(board)
        if not sans:
            self.move_scroll_offset = 0
            self._last_history_row_count = 0
            self._text(
                self.f_mono, "No moves yet", config.TEXT_MUTED_COLOR,
                (hr.x + S(14), hr.y + S(40)),
            )
            return

        last_index = len(sans) - 1
        rows = [
            (
                i // 2 + 1,
                i,
                sans[i],
                sans[i + 1] if i + 1 < len(sans) else "",
            )
            for i in range(0, len(sans), 2)
        ]

        # با ثبت حرکت جدید، خودکار به آخرین حرکت می‌رود.
        if len(rows) != self._last_history_row_count:
            self.move_scroll_offset = 0
            self._last_history_row_count = len(rows)

        row_h = S(24)
        top = hr.y + S(34)
        bottom = hr.bottom - S(8)
        visible = max(1, (bottom - top) // row_h)
        max_offset = max(0, len(rows) - visible)

        self.move_scroll_offset = max(
            0, min(self.move_scroll_offset, max_offset)
        )
        end = len(rows) - self.move_scroll_offset
        shown = rows[max(0, end - visible):end]

        old_clip = self.screen.get_clip()
        self.screen.set_clip(
            pygame.Rect(hr.x + S(8), top, hr.width - S(22), bottom - top)
        )

        y = top
        for number, white_index, white, black in shown:
            self._text(
                self.f_mono, f"{number}.", config.TEXT_MUTED_COLOR,
                (hr.x + S(14), y),
            )
            self._text(
                self.f_mono,
                white,
                (
                    config.ACCENT_COLOR
                    if white_index == last_index
                    else config.TEXT_COLOR
                ),
                (hr.x + S(58), y),
            )
            self._text(
                self.f_mono,
                black,
                (
                    config.ACCENT_COLOR
                    if white_index + 1 == last_index
                    else config.TEXT_COLOR
                ),
                (hr.x + S(160), y),
            )
            y += row_h

        self.screen.set_clip(old_clip)

        # اسکرول‌بار باریک طلایی
        if len(rows) > visible:
            track = pygame.Rect(hr.right - S(8), top, S(3), bottom - top)
            pygame.draw.rect(
                self.screen, config.BORDER_COLOR, track, border_radius=S(2)
            )

            thumb_h = max(S(14), int(track.height * visible / len(rows)))
            travel = max(0, track.height - thumb_h)
            # offset=0 یعنی آخرین حرکت‌ها؛ نشانگر پایین است.
            thumb_y = track.y + int(
                travel * (1 - self.move_scroll_offset / max(1, max_offset))
            )
            pygame.draw.rect(
                self.screen,
                config.ACCENT_COLOR,
                pygame.Rect(track.x - S(1), thumb_y, S(5), thumb_h),
                border_radius=S(3),
            )

    def handle_history_scroll(self, wheel_y, mouse_pos):
        """چرخ بالا = حرکت‌های قدیمی‌تر، چرخ پایین = حرکت‌های جدیدتر."""
        if not self.history_rect.collidepoint(mouse_pos):
            return False

        self.move_scroll_offset = max(
            0, self.move_scroll_offset + int(wheel_y) * 3
        )
        return True

    def set_stats_manager(self, manager):
        self.stats_manager = manager

    def handle_stats_click(self, pos):
        # پنجره آمار modal است: کلیک‌ها فقط برای بستن بررسی می‌شوند.
        if self.stats_open:
            if self.stats_close_rect.collidepoint(pos):
                self.stats_open = False
            return True

        if self.stats_button.collidepoint(pos):
            self.stats_open = True
            self.stats_scroll_offset = 0
            return True

        return False

    def handle_stats_scroll(self, wheel_y, mouse_pos):
        if self.stats_open and self.stats_table_rect.collidepoint(mouse_pos):
            self.stats_scroll_offset = max(
                0, self.stats_scroll_offset - int(wheel_y) * 2
            )
            return True

        return False

    def draw_stats_overlay(self, manager, hover_pos=None):
        if not self.stats_open:
            return

        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((5, 7, 12, 205))
        self.screen.blit(shade, (0, 0))

        w = min(config.WINDOW_WIDTH - S(48), S(760))
        h = min(config.WINDOW_HEIGHT - S(48), S(650))
        panel = pygame.Rect(0, 0, w, h)
        panel.center = (config.WINDOW_WIDTH // 2, config.WINDOW_HEIGHT // 2)
        self._card(
            panel,
            fill=config.CARD_COLOR,
            border=config.ACCENT_DARK,
            radius=S(22),
            shadow=True,
        )

        self._text(
            self.f_title, "Game Statistics", config.TEXT_COLOR,
            (panel.x + S(28), panel.y + S(22)),
        )
        self.stats_close_rect = pygame.Rect(
            panel.right - S(54), panel.y + S(18), S(34), S(34)
        )
        close_color = (
            config.ACCENT_COLOR
            if hover_pos and self.stats_close_rect.collidepoint(hover_pos)
            else config.TEXT_MUTED_COLOR
        )
        pygame.draw.circle(
            self.screen, close_color, self.stats_close_rect.center,
            S(15), max(1, S(2)),
        )
        self._text(
            self.f_bold, "×", close_color,
            self.stats_close_rect.center, center=True,
        )

        summary = manager.get_summary()
        cards_y = panel.y + S(76)
        gap = S(12)
        card_w = (panel.width - S(56) - 3 * gap) // 4

        metrics = [
            ("WINS", str(summary["wins"]), (74, 175, 112)),
            ("LOSSES", str(summary["losses"]), (218, 91, 83)),
            ("DRAWS", str(summary["draws"]), (130, 151, 181)),
            ("WIN RATE", f'{summary["win_rate"]:.1f}%', config.ACCENT_COLOR),
        ]

        for i, (label, value, color) in enumerate(metrics):
            rect = pygame.Rect(
                panel.x + S(28) + i * (card_w + gap),
                cards_y,
                card_w,
                S(86),
            )
            self._card(
                rect,
                fill=config.CARD_INNER_COLOR,
                border=config.BORDER_COLOR,
                radius=S(13),
                shadow=False,
            )
            self._text(
                self.f_small, label, config.TEXT_MUTED_COLOR,
                (rect.x + S(10), rect.y + S(10)),
            )
            self._text(
                self.f_big, value, color, (rect.x + S(10), rect.y + S(40))
            )

        table_y = cards_y + S(106)
        self._text(
            self.f_bold, "Recent Games", config.TEXT_COLOR,
            (panel.x + S(28), table_y),
        )

        table = pygame.Rect(
            panel.x + S(28),
            table_y + S(34),
            panel.width - S(56),
            panel.bottom - table_y - S(54),
        )
        self.stats_table_rect = table
        self._card(
            table, fill=config.CARD_INNER_COLOR, radius=S(12), shadow=False
        )

        hy = table.y + S(10)
        self._text(
            self.f_small, "RESULT", config.TEXT_MUTED_COLOR,
            (table.x + S(16), hy),
        )
        self._text(
            self.f_small, "DIFFICULTY", config.TEXT_MUTED_COLOR,
            (table.x + table.width // 3, hy),
        )
        self._text(
            self.f_small, "STATUS", config.TEXT_MUTED_COLOR,
            (table.x + 2 * table.width // 3, hy),
        )
        pygame.draw.line(
            self.screen,
            config.BORDER_COLOR,
            (table.x + S(12), table.y + S(34)),
            (table.right - S(12), table.y + S(34)),
            max(1, S(1)),
        )

        # ۱۰ بازی آخر، جدیدترین اول
        history = list(reversed(manager.get_history()))[:10]
        if not history:
            self._text(
                self.f_text, "No games recorded yet",
                config.TEXT_MUTED_COLOR, table.center, center=True,
            )
            return

        row_h = S(30)
        top = table.y + S(42)
        visible = max(1, (table.height - S(50)) // row_h)
        max_offset = max(0, len(history) - visible)
        self.stats_scroll_offset = max(
            0, min(self.stats_scroll_offset, max_offset)
        )
        start = self.stats_scroll_offset

        old_clip = self.screen.get_clip()
        self.screen.set_clip(
            pygame.Rect(
                table.x + S(8), top, table.width - S(16),
                table.bottom - top - S(6),
            )
        )

        for i, item in enumerate(history[start:start + visible]):
            y = top + i * row_h
            result = item.get("result", "-")
            color = (
                (74, 175, 112)
                if result == "برد"
                else (
                    (218, 91, 83)
                    if result == "باخت"
                    else (160, 170, 185)
                )
            )

            self._text(
                self.f_small, RESULT_EN.get(result, result), color,
                (table.x + S(16), y),
            )
            self._text(
                self.f_small, str(item.get("difficulty", "-")),
                config.TEXT_COLOR, (table.x + table.width // 3, y),
            )
            self._text(
                self.f_small, str(item.get("status", "-")),
                config.TEXT_COLOR, (table.x + 2 * table.width // 3, y),
            )

        self.screen.set_clip(old_clip)

    # ==================================
    # ردیف انتخاب تم
    # ==================================

    def _draw_theme_row(self, hover_pos):
        row = self.theme_row

        self._text(
            self.f_small, "THEME", config.TEXT_MUTED_COLOR,
            (row.x, row.y + S(1)),
        )
        self._text(
            self.f_small, self.theme_name, config.ACCENT_COLOR,
            (row.x, row.y + S(19)),
        )

        for name, rect in self.theme_swatches:
            self.screen.blit(self._swatch(name), rect.topleft)

            selected = name == self.theme_name
            hovering = hover_pos is not None and rect.collidepoint(hover_pos)

            if selected:
                ring_rect = rect.inflate(S(8), S(8))
                color = config.ACCENT_COLOR
                width = max(1, S(2))
                radius = S(12)
            else:
                ring_rect = rect.inflate(S(4), S(4))
                color = (
                    config.TEXT_MUTED_COLOR
                    if hovering
                    else config.BORDER_COLOR
                )
                width = max(1, S(1))
                radius = S(11)

            self.screen.blit(
                self._outline(ring_rect.size, radius, color, width),
                ring_rect.topleft,
            )

    # ==================================
    # کارت وضعیت بازی
    # ==================================

    def draw_turn_card(self, board, status_text, hover_pos):
        r = self.turn_rect
        self._card(r)

        bx = r.x + S(16)
        bw = r.width - S(32)

        # نوبت
        self._blit_icon(
            "crown", config.ACCENT_COLOR, (bx + S(24), r.y + S(42)), 38
        )

        if board.is_checkmate():
            turn_text = "Checkmate"
        elif board.is_stalemate():
            turn_text = "Stalemate"
        else:
            turn_text = (
                f"Turn: {'White' if board.turn == chess.WHITE else 'Black'}"
            )

        title = self.f_title.render(turn_text, True, config.TEXT_COLOR)
        self.screen.blit(
            title,
            (bx + S(62), r.y + S(42) - title.get_height() // 2),
        )

        pygame.draw.line(
            self.screen,
            config.BORDER_COLOR,
            (bx, r.y + S(78)),
            (bx + bw, r.y + S(78)),
            max(1, S(1)),
        )

        # وضعیت بازی
        in_check = board.is_check() and not board.is_checkmate()

        if in_check:
            message = "Check!"
            fill = (58, 26, 24)
            border = (200, 80, 72)
            fg = (240, 130, 120)
        else:
            message = status_text
            fill = mix(config.CARD_INNER_COLOR, config.ACCENT_COLOR, 0.14)
            border = config.ACCENT_DARK
            fg = config.ACCENT_COLOR

        sr = self.status_rect

        self.screen.blit(
            self._rounded(sr.size, S(12), fill, border, max(1, S(1))),
            sr.topleft,
        )

        self._blit_icon("alert", fg, (sr.x + S(26), sr.centery), 28)

        msg = self.f_text.render(message, True, fg)
        self.screen.blit(
            msg,
            (sr.x + S(48), sr.centery - msg.get_height() // 2),
        )

        # آمار هوش مصنوعی، لیست حرکت‌ها و تم
        self._draw_ai_stats(hover_pos)
        self._draw_history(board)
        self._draw_theme_row(hover_pos)

        # دکمه‌ها
        self._button(
            self.new_game_button, "New Game", "refresh", hover_pos,
            primary=True,
        )
        self._button(self.undo_button, "Undo", "undo", hover_pos)
        self._button(
            self.settings_button, f"Depth: {self.ai_depth}", "gear", hover_pos
        )

    # ==================================
    # رسم کامل رابط بازی
    # ==================================

    def draw(
        self,
        board,
        selected_square=None,
        status_text="",
        hover_pos=None,
    ):
        self.screen.blit(self.background, (0, 0))

        self.draw_frame()
        self.draw_board()
        self.draw_last_move(board)
        self.draw_selected(selected_square)
        self.draw_check(board)
        self.draw_pieces(board)
        self.draw_legal_moves(board, selected_square)
        self.draw_game_over(board, hover_pos)
        self.draw_players(board)
        self.draw_turn_card(board, status_text, hover_pos)

        if self.stats_open and self.stats_manager is not None:
            self.draw_stats_overlay(self.stats_manager, hover_pos)

        pygame.display.flip()

    def close(self):
        pygame.quit()