# تنظیمات اصلی بازی شطرنج هوشمند

import sys



UI_SCALE = None

BASE_SQUARE = 90
BASE_WINDOW_HEIGHT = BASE_SQUARE * 8 + 90


def _windows_dpi_info():
    """(مقیاس مانیتور، ارتفاع صفحه به پیکسل) را برمی‌گرداند و برنامه را DPI-aware می‌کند"""
    try:
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

        user32 = ctypes.windll.user32

        try:
            dpi = user32.GetDpiForSystem()
        except Exception:
            hdc = user32.GetDC(0)
            dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
            user32.ReleaseDC(0, hdc)

        scale = dpi / 96.0 if dpi else 1.0
        screen_h = user32.GetSystemMetrics(1)

        return scale, screen_h

    except Exception:
        return 1.0, 0


def _detect_scale():
    if UI_SCALE:
        return float(UI_SCALE)

    if not sys.platform.startswith("win"):
        return 1.0

    scale, screen_h = _windows_dpi_info()

    # اگر پنجره از ارتفاع صفحه بزرگ‌تر شد، کوچک‌ترش می‌کند
    if screen_h:
        scale = min(scale, screen_h / (BASE_WINDOW_HEIGHT + 80))

    return max(0.6, round(scale, 2))


SCALE = _detect_scale()


def scaled(value):
    """اندازه‌ی پایه را متناسب با مقیاس رابط بزرگ می‌کند"""
    result = int(round(value * SCALE))
    if value > 0 and result < 1:
        return 1
    return result


# ----------------------------------
# پنجره و چیدمان (همه‌چیز از اندازه‌ی خانه و مقیاس محاسبه می‌شود)
# ----------------------------------

WINDOW_TITLE = "Chess AI | Modern Chess"
FPS = 60

SQUARE_SIZE = scaled(BASE_SQUARE)
BOARD_SIZE = SQUARE_SIZE * 8

BOARD_X = scaled(70)
BOARD_Y = scaled(24)

FRAME_RECT = (
    scaled(24),
    scaled(12),
    BOARD_SIZE + scaled(58),
    BOARD_SIZE + scaled(54),
)

PANEL_X = BOARD_SIZE + scaled(106)
PANEL_Y = scaled(12)
PANEL_WIDTH = scaled(340)
PANEL_HEIGHT = BOARD_SIZE + scaled(54)

WINDOW_WIDTH = PANEL_X + PANEL_WIDTH + scaled(24)
WINDOW_HEIGHT = BOARD_SIZE + scaled(90)


# ----------------------------------
# راهنمای حرکت‌ها
# ----------------------------------

LEGAL_MOVE_DOT_RADIUS = SQUARE_SIZE // 6
CAPTURE_RING_WIDTH = max(4, SQUARE_SIZE // 15)

SHOW_LEGAL_MOVES = True
SHOW_LAST_MOVE = True


# ----------------------------------
# رنگ‌های ثابت (مستقل از تم)
# ----------------------------------

CHECK_COLOR = (214, 60, 55, 200)

TEXT_COLOR = (245, 240, 229)
TEXT_MUTED_COLOR = (175, 168, 155)

PANEL_ALPHA = 238
CARD_ALPHA = 220


# ----------------------------------
# تم‌ها
# هر تم رنگ صفحه، پس‌زمینه، کارت‌ها و رنگ تاکید را مشخص می‌کند.
# برای ساخت تم جدید، یکی از بلوک‌ها را کپی کن و اسم و رنگ‌ها را عوض کن.
# ----------------------------------

THEMES = {
    "Emerald Gold": {
        "LIGHT_SQUARE": (238, 233, 213),
        "DARK_SQUARE": (35, 98, 66),
        "SELECTED_COLOR": (240, 200, 80, 90),
        "SELECTED_BORDER": (232, 190, 70),
        "LAST_MOVE_COLOR": (214, 176, 60, 105),
        "LEGAL_MOVE_COLOR": (15, 55, 35, 150),
        "CAPTURE_RING_COLOR": (15, 55, 35, 160),
        "BACKGROUND_TOP": (31, 25, 20),
        "BACKGROUND_BOTTOM": (10, 9, 9),
        "CARD_COLOR": (24, 21, 19),
        "CARD_INNER_COLOR": (17, 15, 14),
        "BORDER_COLOR": (83, 68, 45),
        "FRAME_BORDER": (158, 126, 61),
        "ACCENT_COLOR": (224, 184, 103),
        "ACCENT_DARK": (142, 106, 48),
        "ACCENT_TEXT_COLOR": (35, 26, 13),
        "BUTTON_COLOR": (218, 177, 96),
        "BUTTON_HOVER_COLOR": (239, 201, 120),
    },
    "Walnut": {
        "LIGHT_SQUARE": (240, 217, 181),
        "DARK_SQUARE": (181, 136, 99),
        "SELECTED_COLOR": (246, 222, 120, 110),
        "SELECTED_BORDER": (240, 200, 90),
        "LAST_MOVE_COLOR": (226, 196, 92, 100),
        "LEGAL_MOVE_COLOR": (60, 36, 16, 140),
        "CAPTURE_RING_COLOR": (60, 36, 16, 160),
        "BACKGROUND_TOP": (36, 26, 19),
        "BACKGROUND_BOTTOM": (12, 9, 7),
        "CARD_COLOR": (28, 22, 18),
        "CARD_INNER_COLOR": (20, 16, 13),
        "BORDER_COLOR": (92, 70, 48),
        "FRAME_BORDER": (170, 128, 78),
        "ACCENT_COLOR": (232, 184, 112),
        "ACCENT_DARK": (150, 108, 52),
        "ACCENT_TEXT_COLOR": (40, 26, 12),
        "BUTTON_COLOR": (226, 180, 108),
        "BUTTON_HOVER_COLOR": (242, 202, 132),
    },
    "Ice Blue": {
        "LIGHT_SQUARE": (222, 231, 240),
        "DARK_SQUARE": (86, 124, 164),
        "SELECTED_COLOR": (120, 205, 245, 100),
        "SELECTED_BORDER": (130, 210, 245),
        "LAST_MOVE_COLOR": (90, 170, 215, 100),
        "LEGAL_MOVE_COLOR": (10, 32, 54, 150),
        "CAPTURE_RING_COLOR": (10, 32, 54, 165),
        "BACKGROUND_TOP": (20, 30, 44),
        "BACKGROUND_BOTTOM": (8, 12, 18),
        "CARD_COLOR": (21, 31, 45),
        "CARD_INNER_COLOR": (14, 21, 32),
        "BORDER_COLOR": (52, 76, 104),
        "FRAME_BORDER": (112, 162, 204),
        "ACCENT_COLOR": (130, 205, 235),
        "ACCENT_DARK": (60, 120, 160),
        "ACCENT_TEXT_COLOR": (8, 28, 42),
        "BUTTON_COLOR": (120, 196, 228),
        "BUTTON_HOVER_COLOR": (150, 214, 240),
    },
    "Royal Purple": {
        "LIGHT_SQUARE": (232, 226, 244),
        "DARK_SQUARE": (118, 98, 168),
        "SELECTED_COLOR": (206, 176, 255, 100),
        "SELECTED_BORDER": (210, 180, 255),
        "LAST_MOVE_COLOR": (172, 132, 236, 100),
        "LEGAL_MOVE_COLOR": (32, 16, 58, 150),
        "CAPTURE_RING_COLOR": (32, 16, 58, 165),
        "BACKGROUND_TOP": (30, 22, 44),
        "BACKGROUND_BOTTOM": (11, 8, 17),
        "CARD_COLOR": (30, 24, 42),
        "CARD_INNER_COLOR": (20, 15, 30),
        "BORDER_COLOR": (78, 62, 108),
        "FRAME_BORDER": (146, 116, 208),
        "ACCENT_COLOR": (200, 166, 255),
        "ACCENT_DARK": (122, 90, 184),
        "ACCENT_TEXT_COLOR": (30, 16, 52),
        "BUTTON_COLOR": (192, 156, 248),
        "BUTTON_HOVER_COLOR": (212, 182, 255),
    },
    "Coral Slate": {
        "LIGHT_SQUARE": (236, 236, 236),
        "DARK_SQUARE": (122, 132, 146),
        "SELECTED_COLOR": (252, 176, 146, 100),
        "SELECTED_BORDER": (252, 156, 124),
        "LAST_MOVE_COLOR": (236, 134, 104, 100),
        "LEGAL_MOVE_COLOR": (24, 26, 32, 150),
        "CAPTURE_RING_COLOR": (24, 26, 32, 165),
        "BACKGROUND_TOP": (32, 33, 38),
        "BACKGROUND_BOTTOM": (11, 11, 13),
        "CARD_COLOR": (33, 34, 39),
        "CARD_INNER_COLOR": (22, 23, 27),
        "BORDER_COLOR": (74, 76, 86),
        "FRAME_BORDER": (198, 116, 98),
        "ACCENT_COLOR": (244, 138, 112),
        "ACCENT_DARK": (170, 84, 64),
        "ACCENT_TEXT_COLOR": (44, 16, 8),
        "BUTTON_COLOR": (242, 132, 106),
        "BUTTON_HOVER_COLOR": (252, 158, 134),
    },
}

DEFAULT_THEME = "Emerald Gold"
CURRENT_THEME = DEFAULT_THEME


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def apply_theme(name):
    """رنگ‌های تم انتخابی را روی ماژول config اعمال می‌کند."""
    global CURRENT_THEME

    theme = THEMES[name]
    values = globals()

    for key, value in theme.items():
        values[key] = value

    values["BUTTON_SECONDARY"] = _mix(theme["CARD_COLOR"], (255, 255, 255), 0.05)
    values["BUTTON_SECONDARY_HOVER"] = _mix(theme["CARD_COLOR"], (255, 255, 255), 0.12)
    values["COORD_COLOR"] = _mix(theme["ACCENT_COLOR"], (255, 255, 255), 0.55)

    CURRENT_THEME = name


apply_theme(DEFAULT_THEME)


# ----------------------------------
# بازیکنان
# ----------------------------------

PLAYER_COLOR = "white"
AI_COLOR = "black"


# ----------------------------------
# تنظیمات هوش مصنوعی
# ----------------------------------

AI_DEPTH = 2

PIECE_VALUES = {
    "pawn": 100,
    "knight": 320,
    "bishop": 330,
    "rook": 500,
    "queen": 900,
    "king": 20000,
}