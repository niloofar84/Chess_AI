import math

import pygame

import config
from game_ui import GameUI, RESULT_EN, S


LEVEL_COLORS = {
    "Easy": (83, 177, 123),
    "Medium": (91, 151, 207),
    "Hard": (218, 166, 76),
}


def _format_value(value, decimals=2):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{decimals}f}"
    return f"{value:,}"


def _draw_card(ui, rect):
    pygame.draw.rect(
        ui.screen,
        config.CARD_INNER_COLOR,
        rect,
        border_radius=S(10),
    )
    pygame.draw.rect(
        ui.screen,
        config.BORDER_COLOR,
        rect,
        max(1, S(1)),
        border_radius=S(10),
    )


def draw_bar_chart(ui, rect, title, labels, values, suffix="", decimals=2):
    _draw_card(ui, rect)

    ui._text(
        ui.f_bold,
        title,
        config.TEXT_COLOR,
        (rect.x + S(12), rect.y + S(8)),
    )

    chart = pygame.Rect(
        rect.x + S(34),
        rect.y + S(43),
        rect.width - S(48),
        rect.height - S(76),
    )

    valid_values = [
        float(value)
        for value in values
        if value is not None and math.isfinite(float(value))
    ]

    if not valid_values:
        ui._text(
            ui.f_small,
            "No data",
            config.TEXT_MUTED_COLOR,
            rect.center,
            center=True,
        )
        return

    maximum = max(valid_values)
    maximum = maximum if maximum > 0 else 1.0

    pygame.draw.line(
        ui.screen,
        config.BORDER_COLOR,
        (chart.x, chart.bottom),
        (chart.right, chart.bottom),
        max(1, S(1)),
    )

    count = max(1, len(labels))
    slot_width = chart.width / count
    bar_width = max(S(12), int(slot_width * 0.42))

    for index, label in enumerate(labels):
        value = values[index] if index < len(values) else None
        center_x = int(chart.x + slot_width * (index + 0.5))

        if value is None:
            value_text = "—"
            bar_height = 0
        else:
            numeric_value = max(0.0, float(value))
            bar_height = int(chart.height * numeric_value / maximum)
            value_text = _format_value(value, decimals)

        color = LEVEL_COLORS.get(label, config.ACCENT_COLOR)

        if bar_height > 0:
            bar = pygame.Rect(
                center_x - bar_width // 2,
                chart.bottom - bar_height,
                bar_width,
                bar_height,
            )
            pygame.draw.rect(
                ui.screen,
                color,
                bar,
                border_radius=S(4),
            )

        value_surface = ui.f_small.render(
            f"{value_text}{suffix if value is not None else ''}",
            True,
            config.TEXT_COLOR,
        )
        value_rect = value_surface.get_rect(
            center=(center_x, chart.y - S(8))
        )
        ui.screen.blit(value_surface, value_rect)

        label_surface = ui.f_small.render(
            label,
            True,
            config.TEXT_MUTED_COLOR,
        )
        label_rect = label_surface.get_rect(
            center=(center_x, chart.bottom + S(18))
        )
        ui.screen.blit(label_surface, label_rect)


def draw_line_chart(ui, rect, metrics):
    _draw_card(ui, rect)

    ui._text(
        ui.f_bold,
        "Last Game - AI Thinking Time",
        config.TEXT_COLOR,
        (rect.x + S(12), rect.y + S(8)),
    )

    chart = pygame.Rect(
        rect.x + S(42),
        rect.y + S(48),
        rect.width - S(58),
        rect.height - S(86),
    )

    valid = []
    for item in metrics:
        if not isinstance(item, dict):
            continue
        try:
            seconds = float(item.get("seconds"))
            move_number = int(item.get("move_number", 0))
        except (TypeError, ValueError, OverflowError):
            continue

        if math.isfinite(seconds) and seconds >= 0:
            valid.append((move_number, seconds))

    if not valid:
        ui._text(
            ui.f_small,
            "No data",
            config.TEXT_MUTED_COLOR,
            rect.center,
            center=True,
        )
        return

    values = [item[1] for item in valid]
    minimum = min(values)
    maximum = max(values)
    spread = maximum - minimum

    # کمی فضای خالی بالا و پایین نمودار برای جلوگیری از برخورد برچسب‌ها
    if spread < 0.001:
        spread = max(maximum * 0.25, 0.1)
        minimum = max(0.0, minimum - spread / 2)
        maximum = maximum + spread / 2
    else:
        padding = spread * 0.18
        minimum = max(0.0, minimum - padding)
        maximum += padding

    value_range = max(maximum - minimum, 0.001)

    pygame.draw.line(
        ui.screen,
        config.BORDER_COLOR,
        (chart.x, chart.bottom),
        (chart.right, chart.bottom),
        max(1, S(1)),
    )
    pygame.draw.line(
        ui.screen,
        config.BORDER_COLOR,
        (chart.x, chart.y),
        (chart.x, chart.bottom),
        max(1, S(1)),
    )

    points = []
    for index, (_, seconds) in enumerate(valid):
        if len(valid) == 1:
            x = chart.centerx
        else:
            x = chart.x + int(index * chart.width / (len(valid) - 1))

        ratio = (seconds - minimum) / value_range
        y = chart.bottom - int(ratio * chart.height)
        points.append((x, y))

    if len(points) > 1:
        pygame.draw.lines(
            ui.screen,
            config.ACCENT_COLOR,
            False,
            points,
            max(2, S(2)),
        )

    # فقط حداکثر ۷ برچسب نشان داده می‌شود تا متن‌ها روی هم نیفتند.
    label_count = min(7, len(points))
    if label_count == 1:
        label_indices = [0]
    else:
        label_indices = sorted({
            round(i * (len(points) - 1) / (label_count - 1))
            for i in range(label_count)
        })

    for index, point in enumerate(points):
        pygame.draw.circle(
            ui.screen,
            config.ACCENT_COLOR,
            point,
            max(3, S(4)),
        )

        if index not in label_indices:
            continue

        label = f"{values[index]:.2f}s"
        surface = ui.f_small.render(label, True, config.TEXT_COLOR)

        # برچسب‌ها به‌صورت یکی‌درمیان بالا و پایین نقطه قرار می‌گیرند.
        vertical_offset = S(13) if len(label_indices) > 4 and label_indices.index(index) % 2 else -S(13)
        label_rect = surface.get_rect(
            center=(point[0], point[1] + vertical_offset)
        )

        label_rect.left = max(chart.x, label_rect.left)
        label_rect.right = min(chart.right, label_rect.right)
        label_rect.top = max(rect.y + S(34), label_rect.top)
        label_rect.bottom = min(chart.bottom - S(2), label_rect.bottom)

        ui.screen.blit(surface, label_rect)

    first_label = ui.f_small.render(str(valid[0][0]), True, config.TEXT_MUTED_COLOR)
    last_label = ui.f_small.render(str(valid[-1][0]), True, config.TEXT_MUTED_COLOR)

    ui.screen.blit(
        first_label,
        (chart.x - first_label.get_width() // 2, chart.bottom + S(8)),
    )
    ui.screen.blit(
        last_label,
        (chart.right - last_label.get_width() // 2, chart.bottom + S(8)),
    )


class AnalyticsGameUI(GameUI):
    """رابط بازی با پنجره آمار دو‌تب و امکان پاک‌کردن سابقه."""

    def __init__(self):
        super().__init__()
        self.stats_tab = "summary"
        self.stats_tab_rects = {}
        self.clear_history_rect = pygame.Rect(0, 0, 0, 0)
        self.confirm_clear = False
        self.confirm_yes_rect = pygame.Rect(0, 0, 0, 0)
        self.confirm_no_rect = pygame.Rect(0, 0, 0, 0)
        self.clear_message = ""

    def handle_stats_click(self, pos):
        if self.stats_open:
            if self.confirm_clear:
                if self.confirm_yes_rect.collidepoint(pos):
                    self.confirm_clear = False
                    try:
                        self.stats_manager.clear_history()
                        self.stats_scroll_offset = 0
                        self.clear_message = "History cleared"
                    except (OSError, AttributeError):
                        self.clear_message = "Could not clear history"
                    return True

                if self.confirm_no_rect.collidepoint(pos):
                    self.confirm_clear = False
                    return True

                return True

            if self.stats_close_rect.collidepoint(pos):
                self.stats_open = False
                self.confirm_clear = False
                return True

            if self.clear_history_rect.collidepoint(pos):
                self.confirm_clear = True
                return True

            for tab_name, rect in self.stats_tab_rects.items():
                if rect.collidepoint(pos):
                    self.stats_tab = tab_name
                    self.stats_scroll_offset = 0
                    return True

            return True

        if self.stats_button.collidepoint(pos):
            self.stats_open = True
            self.stats_tab = "summary"
            self.stats_scroll_offset = 0
            self.clear_message = ""
            return True

        return False

    def draw_stats_overlay(self, manager, hover_pos=None):
        if not self.stats_open:
            return

        self._stats_manager = manager

        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((5, 7, 12, 205))
        self.screen.blit(shade, (0, 0))

        width = min(config.WINDOW_WIDTH - S(48), S(760))
        height = min(config.WINDOW_HEIGHT - S(48), S(650))

        panel = pygame.Rect(0, 0, width, height)
        panel.center = (
            config.WINDOW_WIDTH // 2,
            config.WINDOW_HEIGHT // 2,
        )

        self._card(
            panel,
            fill=config.CARD_COLOR,
            border=config.ACCENT_DARK,
            radius=S(22),
            shadow=True,
        )

        self._draw_stats_header(panel, hover_pos)

        if self.stats_tab == "performance":
            self._draw_performance_tab(manager, panel)
        else:
            self._draw_summary_tab(manager, panel)

        if self.clear_message:
            self._text(
                self.f_small,
                self.clear_message,
                config.TEXT_MUTED_COLOR,
                (panel.centerx, panel.bottom - S(10)),
                center=True,
            )

        if self.confirm_clear:
            self._draw_clear_confirmation(panel)

    def _draw_stats_header(self, panel, hover_pos):
        self._text(
            self.f_title,
            "Game Statistics",
            config.TEXT_COLOR,
            (panel.x + S(28), panel.y + S(18)),
        )

        self.stats_close_rect = pygame.Rect(
            panel.right - S(54),
            panel.y + S(16),
            S(34),
            S(34),
        )

        close_color = (
            config.ACCENT_COLOR
            if hover_pos and self.stats_close_rect.collidepoint(hover_pos)
            else config.TEXT_MUTED_COLOR
        )

        pygame.draw.circle(
            self.screen,
            close_color,
            self.stats_close_rect.center,
            S(15),
            max(1, S(2)),
        )
        self._text(
            self.f_bold,
            "×",
            close_color,
            self.stats_close_rect.center,
            center=True,
        )

        self.clear_history_rect = pygame.Rect(
            panel.right - S(170),
            panel.y + S(17),
            S(100),
            S(32),
        )

        clear_hover = (
            hover_pos
            and self.clear_history_rect.collidepoint(hover_pos)
        )
        clear_color = (
            (130, 55, 50)
            if clear_hover
            else config.CARD_INNER_COLOR
        )

        pygame.draw.rect(
            self.screen,
            clear_color,
            self.clear_history_rect,
            border_radius=S(7),
        )
        pygame.draw.rect(
            self.screen,
            config.BORDER_COLOR,
            self.clear_history_rect,
            max(1, S(1)),
            border_radius=S(7),
        )
        self._text(
            self.f_small,
            "Clear History",
            config.TEXT_COLOR,
            self.clear_history_rect.center,
            center=True,
        )

        tab_y = panel.y + S(60)
        tab_h = S(34)
        tab_gap = S(8)
        tab_width = S(150)

        self.stats_tab_rects = {
            "summary": pygame.Rect(
                panel.x + S(28),
                tab_y,
                tab_width,
                tab_h,
            ),
            "performance": pygame.Rect(
                panel.x + S(28) + tab_width + tab_gap,
                tab_y,
                S(190),
                tab_h,
            ),
        }

        tab_labels = {
            "summary": "Summary",
            "performance": "AI Performance",
        }

        for name, rect in self.stats_tab_rects.items():
            selected = self.stats_tab == name
            fill = config.BUTTON_COLOR if selected else config.CARD_INNER_COLOR
            border = config.ACCENT_COLOR if selected else config.BORDER_COLOR
            color = config.ACCENT_TEXT_COLOR if selected else config.TEXT_MUTED_COLOR

            pygame.draw.rect(
                self.screen,
                fill,
                rect,
                border_radius=S(8),
            )
            pygame.draw.rect(
                self.screen,
                border,
                rect,
                max(1, S(1)),
                border_radius=S(8),
            )
            self._text(
                self.f_small,
                tab_labels[name],
                color,
                rect.center,
                center=True,
            )

    def _draw_clear_confirmation(self, panel):
        shade = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))

        box = pygame.Rect(0, 0, S(330), S(150))
        box.center = panel.center

        self._card(
            box,
            fill=config.CARD_COLOR,
            border=config.ACCENT_COLOR,
            radius=S(12),
            shadow=True,
        )

        self._text(
            self.f_bold,
            "Clear all game history?",
            config.TEXT_COLOR,
            (box.centerx, box.y + S(32)),
            center=True,
        )
        self._text(
            self.f_small,
            "This action cannot be undone.",
            config.TEXT_MUTED_COLOR,
            (box.centerx, box.y + S(60)),
            center=True,
        )

        self.confirm_yes_rect = pygame.Rect(
            box.x + S(35),
            box.bottom - S(48),
            S(110),
            S(32),
        )
        self.confirm_no_rect = pygame.Rect(
            box.right - S(145),
            box.bottom - S(48),
            S(110),
            S(32),
        )

        pygame.draw.rect(
            self.screen,
            (130, 55, 50),
            self.confirm_yes_rect,
            border_radius=S(7),
        )
        pygame.draw.rect(
            self.screen,
            config.BUTTON_COLOR,
            self.confirm_no_rect,
            border_radius=S(7),
        )

        self._text(
            self.f_small,
            "Delete",
            config.TEXT_COLOR,
            self.confirm_yes_rect.center,
            center=True,
        )
        self._text(
            self.f_small,
            "Cancel",
            config.ACCENT_TEXT_COLOR,
            self.confirm_no_rect.center,
            center=True,
        )

    def handle_stats_scroll(self, wheel_y, mouse_pos):
        if not self.stats_open:
            return False

        if (
            self.stats_tab == "summary"
            and self.stats_table_rect.collidepoint(mouse_pos)
        ):
            self.stats_scroll_offset = max(
                0,
                self.stats_scroll_offset - int(wheel_y) * 2,
            )
            return True

        return False

    def _draw_summary_tab(self, manager, panel):
        summary = manager.get_summary()

        cards_y = panel.y + S(108)
        gap = S(12)
        card_w = (panel.width - S(56) - 3 * gap) // 4

        metrics = [
            ("WINS", str(summary["wins"]), (74, 175, 112)),
            ("LOSSES", str(summary["losses"]), (218, 91, 83)),
            ("DRAWS", str(summary["draws"]), (130, 151, 181)),
            ("WIN RATE", f'{summary["win_rate"]:.1f}%', config.ACCENT_COLOR),
        ]

        for index, (label, value, color) in enumerate(metrics):
            rect = pygame.Rect(
                panel.x + S(28) + index * (card_w + gap),
                cards_y,
                card_w,
                S(82),
            )
            self._card(
                rect,
                fill=config.CARD_INNER_COLOR,
                border=config.BORDER_COLOR,
                radius=S(13),
                shadow=False,
            )
            self._text(
                self.f_small,
                label,
                config.TEXT_MUTED_COLOR,
                (rect.x + S(10), rect.y + S(8)),
            )
            self._text(
                self.f_big,
                value,
                color,
                (rect.x + S(10), rect.y + S(38)),
            )

        table_y = cards_y + S(100)
        self._text(
            self.f_bold,
            "Recent Games",
            config.TEXT_COLOR,
            (panel.x + S(28), table_y),
        )

        table = pygame.Rect(
            panel.x + S(28),
            table_y + S(32),
            panel.width - S(56),
            panel.bottom - table_y - S(48),
        )
        self.stats_table_rect = table

        self._card(
            table,
            fill=config.CARD_INNER_COLOR,
            radius=S(12),
            shadow=False,
        )

        header_y = table.y + S(9)
        columns = (
            ("RESULT", table.x + S(16)),
            ("DIFFICULTY", table.x + table.width // 3),
            ("STATUS", table.x + 2 * table.width // 3),
        )

        for label, x in columns:
            self._text(
                self.f_small,
                label,
                config.TEXT_MUTED_COLOR,
                (x, header_y),
            )

        pygame.draw.line(
            self.screen,
            config.BORDER_COLOR,
            (table.x + S(12), table.y + S(32)),
            (table.right - S(12), table.y + S(32)),
            max(1, S(1)),
        )

        history = list(reversed(manager.get_history()))[:50]

        if not history:
            self._text(
                self.f_text,
                "No games recorded yet",
                config.TEXT_MUTED_COLOR,
                table.center,
                center=True,
            )
            return

        row_h = S(28)
        top = table.y + S(40)
        bottom = table.bottom - S(8)
        visible = max(1, (bottom - top) // row_h)
        max_offset = max(0, len(history) - visible)

        self.stats_scroll_offset = max(
            0,
            min(self.stats_scroll_offset, max_offset),
        )

        shown = history[
            self.stats_scroll_offset:self.stats_scroll_offset + visible
        ]

        old_clip = self.screen.get_clip()
        self.screen.set_clip(
            pygame.Rect(
                table.x + S(8),
                top,
                table.width - S(16),
                bottom - top,
            )
        )

        for index, item in enumerate(shown):
            y = top + index * row_h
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
                self.f_small,
                RESULT_EN.get(result, result),
                color,
                (table.x + S(16), y),
            )
            self._text(
                self.f_small,
                str(item.get("difficulty", "-")),
                config.TEXT_COLOR,
                (table.x + table.width // 3, y),
            )
            self._text(
                self.f_small,
                str(item.get("status", "-")),
                config.TEXT_COLOR,
                (table.x + 2 * table.width // 3, y),
            )

        self.screen.set_clip(old_clip)

    def _draw_comparison_table(self, manager, rect):
        self._card(
            rect,
            fill=config.CARD_INNER_COLOR,
            radius=S(10),
            shadow=False,
        )

        self._text(
            self.f_bold,
            "Difficulty Comparison",
            config.TEXT_COLOR,
            (rect.x + S(12), rect.y + S(7)),
        )

        comparison = manager.get_difficulty_comparison()

        # ستون‌ها به‌صورت مساوی تقسیم شده‌اند تا عنوان‌ها به هم نچسبند.
        columns = [
            ("LEVEL", 0.02),
            ("GAMES", 0.19),
            ("W/L/D", 0.35),
            ("WIN%", 0.53),
            ("AVG SEC", 0.69),
            ("NODES", 0.87),
        ]

        header_y = rect.y + S(37)
        for label, fraction in columns:
            self._text(
                self.f_small,
                label,
                config.TEXT_MUTED_COLOR,
                (rect.x + int(rect.width * fraction), header_y),
            )

        pygame.draw.line(
            self.screen,
            config.BORDER_COLOR,
            (rect.x + S(8), rect.y + S(59)),
            (rect.right - S(8), rect.y + S(59)),
            max(1, S(1)),
        )

        for index, level in enumerate(("Easy", "Medium", "Hard")):
            stats = comparison[level]
            y = rect.y + S(68) + index * S(30)

            values = [
                (level, 0.02),
                (str(stats["games"]), 0.19),
                (
                    f'{stats["wins"]}/{stats["losses"]}/{stats["draws"]}',
                    0.35,
                ),
                (_format_value(stats["win_rate"], 1), 0.53),
                (_format_value(stats["avg_seconds"], 2), 0.69),
                (_format_value(stats["avg_nodes"], 0), 0.87),
            ]

            for value, fraction in values:
                self._text(
                    self.f_small,
                    value,
                    LEVEL_COLORS[level] if fraction == 0.02 else config.TEXT_COLOR,
                    (rect.x + int(rect.width * fraction), y),
                )

    def _draw_performance_tab(self, manager, panel):
        data = manager.get_chart_data()

        left = panel.x + S(28)
        gap = S(12)
        content_width = panel.width - S(56)
        chart_width = (content_width - gap) // 2
        top = panel.y + S(108)

        time_rect = pygame.Rect(
            left,
            top,
            chart_width,
            S(160),
        )
        nodes_rect = pygame.Rect(
            left + chart_width + gap,
            top,
            chart_width,
            S(160),
        )

        draw_bar_chart(
            self,
            time_rect,
            "Average AI Thinking Time",
            data["levels"],
            data["avg_seconds"],
            suffix="s",
            decimals=2,
        )
        draw_bar_chart(
            self,
            nodes_rect,
            "Average Evaluated Nodes",
            data["levels"],
            data["avg_nodes"],
            decimals=0,
        )

        line_y = top + S(172)
        line_rect = pygame.Rect(
            left,
            line_y,
            content_width,
            S(190),
        )
        draw_line_chart(self, line_rect, data["last_game"])

        table_y = line_y + S(200)
        table_rect = pygame.Rect(
            left,
            table_y,
            content_width,
            max(S(120), panel.bottom - table_y - S(18)),
        )
        self._draw_comparison_table(manager, table_rect)

        has_chart_data = (
            any(value is not None for value in data["avg_seconds"])
            or any(value is not None for value in data["avg_nodes"])
            or bool(data["last_game"])
        )

        if not has_chart_data:
            self._text(
                self.f_small,
                "No AI performance data recorded yet",
                config.TEXT_MUTED_COLOR,
                (panel.centerx, panel.bottom - S(10)),
                center=True,
            )
            