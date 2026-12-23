import time
import threading
import queue
import uuid

import chess
import pygame

import config
from chess_ai import ChessAI
from charts import AnalyticsGameUI
from stats_manager import StatsManager

MIN_DEPTH = 1
MAX_DEPTH = 3

LEVEL_NAMES = {
    1: "Easy",
    2: "Medium",
    3: "Hard",
}

STARTING_CLOCK_SECONDS = 5 * 60
CLOCK_WARNING_SECONDS = 30

# هنگام جست‌وجوی AI، رسم رابط با نرخ پایین‌تر انجام می‌شود تا با thread
# جست‌وجو برای GIL رقابت نکند. حلقه‌ی رویدادها همچنان سریع‌تر می‌چرخد.
THINKING_DRAW_FPS = 5
THINKING_LOOP_FPS = 20

class TimedAnalyticsGameUI(AnalyticsGameUI):
    

    def __init__(self):
        super().__init__()

        self.timed_mode_enabled = False
        self.player_clock_seconds = float(STARTING_CLOCK_SECONDS)
        self.ai_clock_seconds = float(STARTING_CLOCK_SECONDS)

        self.timer_toggle_button = pygame.Rect(0, 0, 0, 0)

    @staticmethod
    def _format_clock(seconds):
        total = max(0, int(seconds))
        minutes, remaining = divmod(total, 60)
        return f"{minutes:02d}:{remaining:02d}"

    def draw_players(self, board):
        super().draw_players(board)

        if self.ai_depth != MAX_DEPTH or not self.timed_mode_enabled:
            return

        rect = self.players_rect
        text_x = rect.x + config.scaled(102)

        player_color = (
            (225, 75, 70)
            if self.player_clock_seconds < CLOCK_WARNING_SECONDS
            else config.ACCENT_COLOR
        )
        ai_color = (
            (225, 75, 70)
            if self.ai_clock_seconds < CLOCK_WARNING_SECONDS
            else config.ACCENT_COLOR
        )

        # ساعت بازیکن
        self._text(
            self.f_small,
            self._format_clock(self.player_clock_seconds),
            player_color,
            (text_x, rect.y + config.scaled(76)),
        )

        # Depth در حالت ساعت‌دار و نمایش ساعت AI
        ai_clock_rect = pygame.Rect(
            text_x,
            rect.y + config.scaled(182),
            config.scaled(105),
            config.scaled(22),
        )
        pygame.draw.rect(
            self.screen,
            config.CARD_COLOR,
            ai_clock_rect,
        )

        self._text(
            self.f_small,
            self._format_clock(self.ai_clock_seconds),
            ai_color,
            (text_x, rect.y + config.scaled(184)),
        )

    def draw_turn_card(self, board, status_text, hover_pos):
        super().draw_turn_card(board, status_text, hover_pos)

        if self.ai_depth != MAX_DEPTH:
            return

        label = (
            "Clock: ON"
            if self.timed_mode_enabled
            else "Clock: OFF"
        )

        self._button(
            self.timer_toggle_button,
            label,
            "gear",
            hover_pos,
            primary=self.timed_mode_enabled,
        )

def update_control_layout(ui, depth, original_undo, original_settings):
    """چیدمان دکمه‌ها بر اساس سطح سختی."""

    if depth == MAX_DEPTH:
        # در Hard دکمه Undo مخفی و جای آن به کلید ساعت اختصاص داده می‌شود.
        ui.undo_button = original_undo.move(
            -config.WINDOW_WIDTH * 2,
            -config.WINDOW_HEIGHT * 2,
        )
        ui.settings_button = original_settings.copy()
        ui.timer_toggle_button = original_undo.copy()

    else:
        ui.undo_button = original_undo.copy()
        ui.settings_button = original_settings.copy()

        # دکمه ساعت در سطوح Easy و Medium خارج از صفحه است.
        ui.timer_toggle_button = pygame.Rect(
            -config.WINDOW_WIDTH * 2,
            -config.WINDOW_HEIGHT * 2,
            original_undo.width,
            original_undo.height,
        )

def reset_game(ui, player_color):
    """شروع بازی جدید بدون ثبت بازی قبلیِ ناتمام."""

    board = chess.Board()
    selected_square = None
    ai_pending = board.turn != player_color

    ui.ai_stats = None
    ui.ai_thinking = ai_pending
    ui.banner_dismissed = False
    ui.banner_close_rect = None
    ui.move_scroll_offset = 0
    ui._last_history_row_count = 0
    ui.stats_open = False

    # ساعت هر دو طرف در شروع بازی جدید از نو تنظیم می‌شود.
    ui.player_clock_seconds = float(STARTING_CLOCK_SECONDS)
    ui.ai_clock_seconds = float(STARTING_CLOCK_SECONDS)

    return board, selected_square, ai_pending

def undo_move(board, player_color):
    """بازگرداندن یک نوبت کامل و برگرداندن تعداد نیم‌حرکت‌های حذف‌شده."""

    old_ply = board.ply()

    if not board.move_stack:
        return 0

    if board.turn == player_color:
        # نوبت بازیکن است؛ حرکت AI و حرکت قبلی بازیکن حذف می‌شود.
        board.pop()

        if board.move_stack and board.turn != player_color:
            board.pop()

    else:
        # نوبت AI است؛ آخرین حرکت بازیکن حذف می‌شود.
        board.pop()

    return old_ply - board.ply()

def result_details(board, player_color):
    """تبدیل نتیجه python-chess به نتیجه و وضعیت قابل ذخیره."""

    outcome = board.outcome(claim_draw=True)

    if outcome is None:
        return None

    if outcome.winner is None:
        result = "مساوی"
    elif outcome.winner == player_color:
        result = "برد"
    else:
        result = "باخت"

    termination_names = {
        chess.Termination.CHECKMATE: "Checkmate",
        chess.Termination.STALEMATE: "Stalemate",
        chess.Termination.INSUFFICIENT_MATERIAL: "Insufficient material",
        chess.Termination.THREEFOLD_REPETITION: "Threefold repetition",
        chess.Termination.FIFTY_MOVES: "50-move rule",
        chess.Termination.FIVEFOLD_REPETITION: "Fivefold repetition",
        chess.Termination.SEVENTYFIVE_MOVES: "75-move rule",
    }

    return result, termination_names.get(
        outcome.termination,
        "Draw",
    )

def main():
    ui = TimedAnalyticsGameUI()
    ai = ChessAI()
    stats_manager = StatsManager()

    ui.set_stats_manager(stats_manager)

    player_color = (
        chess.WHITE
        if config.PLAYER_COLOR == "white"
        else chess.BLACK
    )

    original_undo = ui.undo_button.copy()
    original_settings = ui.settings_button.copy()

    ui.ai_depth = ai.depth

    update_control_layout(
        ui,
        ai.depth,
        original_undo,
        original_settings,
    )

    board = chess.Board()
    selected_square = None
    ai_pending = board.turn != player_color

    ui.ai_thinking = ai_pending

    # هر بازی شناسه مستقل و معیارهای موقت خودش را دارد.
    game_id = str(uuid.uuid4())
    game_start_depth = ai.depth

    ai_metrics = []

    game_result_recorded = False
    record_error_reported = False

    # اگر این مقدار None نباشد، بازی با اتمام زمان خاتمه یافته است.
    # مقدار آن رنگ برنده را مشخص می‌کند.
    timeout_winner = None
    timeout_occurred = False
    timeout_result = None

    result_queue = queue.Queue()
    ai_thread = None
    active_search_id = None
    pending_promotion = None

    def start_new_game():
        nonlocal board, selected_square, ai_pending
        nonlocal game_id, game_start_depth, ai_metrics
        nonlocal game_result_recorded, record_error_reported
        nonlocal timeout_winner, timeout_occurred, timeout_result
        nonlocal active_search_id, ai_thread, pending_promotion

       
        active_search_id = None
        ai_thread = None
        pending_promotion = None

        # بازی ناتمام قبلی عمداً ذخیره نمی‌شود.
        game_id = str(uuid.uuid4())
        game_start_depth = ai.depth

        ai_metrics = []

        game_result_recorded = False
        record_error_reported = False
        timeout_winner = None
        timeout_occurred = False
        timeout_result = None

        board, selected_square, ai_pending = reset_game(
            ui,
            player_color,
        )

    def register_result_once():
        """ثبت نتیجه فقط یک‌بار و فقط در پایان واقعی بازی."""

        nonlocal game_result_recorded
        nonlocal record_error_reported

        if game_result_recorded:
            return

        if timeout_occurred:
            # اگر طرف باقی‌مانده هیچ امکان مات‌کردنی نداشته باشد،
            # اتمام زمان به‌جای برد حریف، مساوی است.
            result = timeout_result
            status = "timeout"

        else:
            details = result_details(board, player_color)

            if details is None:
                return

            result, status = details

        try:
            stats_manager.record_game(
                result=result,
                difficulty=LEVEL_NAMES.get(
                    game_start_depth,
                    str(game_start_depth),
                ),
                status=status,
                ai_metrics=ai_metrics,
                game_id=game_id,
            )

        except (OSError, ValueError, TypeError) as exc:
            if not record_error_reported:
                print("Could not save game statistics:", exc)
                record_error_reported = True

            return

        game_result_recorded = True

    def launch_ai_search():
        nonlocal ai_thread, active_search_id, ai_pending

        if active_search_id is not None:
            return

        if timeout_occurred:
            return

        if not ai_pending or board.is_game_over(claim_draw=True):
            return

        if board.turn == player_color:
            return

        search_id = str(uuid.uuid4())
        search_game_id = game_id
        search_depth = ai.depth
        position = board.copy(stack=True)
        active_search_id = search_id

        ui.ai_thinking = True

        def worker():
            started = time.perf_counter()
            worker_ai = None
            error = None
            move = None
            nodes = 0
            cutoffs = 0
            completed_depth = 0

            try:
                worker_ai = ChessAI(depth=search_depth)
                move = worker_ai.get_best_move(position)

                nodes = int(getattr(worker_ai, "nodes_evaluated", 0) or 0)
                cutoffs = int(getattr(worker_ai, "cutoffs", 0) or 0)
                completed_depth = int(
                    getattr(worker_ai, "completed_depth", 0) or 0
                )

                # اگر موتور حرکت نامعتبر یا None برگرداند، یک حرکت قانونی
                # از همان snapshot انتخاب می‌شود؛ این حرکت fallback است و
                # معیار موفقیت جست‌وجو محسوب نخواهد شد.
                if move is None or not position.is_legal(move):
                    move = next(iter(position.legal_moves), None)
                    error = "AI returned no legal move"
                    completed_depth = 0

            except Exception as exc:
                error = repr(exc)
                try:
                    move = next(iter(position.legal_moves), None)
                except Exception:
                    move = None
                completed_depth = 0

            elapsed = time.perf_counter() - started

            result_queue.put({
                "game_id": search_game_id,
                "search_id": search_id,
                "move": move,
                "nodes": nodes,
                "seconds": elapsed,
                "cutoffs": cutoffs,
                "requested_depth": search_depth,
                "completed_depth": completed_depth,
                "error": error,
            })

        ai_thread = threading.Thread(
            target=worker,
            name=f"ChessAI-{search_id[:8]}",
            daemon=True,
        )
        try:
            ai_thread.start()
        except Exception as exc:
            print("Could not start AI worker thread:", repr(exc))
            active_search_id = None
            ai_thread = None
            fallback_move = next(iter(board.legal_moves), None)
            if fallback_move is not None and board.is_legal(fallback_move):
                board.push(fallback_move)
            ai_pending = (
                not board.is_game_over(claim_draw=True)
                and board.turn != player_color
            )
            ui.ai_thinking = ai_pending
            register_result_once()

    running = True
    clock = pygame.time.Clock()

    last_frame_time = time.perf_counter()
    last_draw_time = 0.0

    while running:
        # محاسبه زمان واقعی سپری‌شده برای ساعت شطرنج
        current_time = time.perf_counter()

        # زمان واقعی سپری‌شده از فریم قبل، بدون سقف. last_frame_time در هر
        # دور حلقه به‌روز می‌شود، پس زمانی که ساعت متوقف بوده (مثلاً پنجره‌ی
        # آمار باز بوده) هرگز بعداً دوباره محاسبه و کسر نمی‌شود.
        delta_time = max(0.0, current_time - last_frame_time)

        last_frame_time = current_time

        # ساعت فقط در Hard و در صورت فعال بودن حالت زمان‌دار حرکت می‌کند.
        if (
            ui.timed_mode_enabled
            and ai.depth == MAX_DEPTH
            and not timeout_occurred
            and not ui.stats_open
            and not board.is_game_over(claim_draw=True)
        ):
            if board.turn == player_color:
                ui.player_clock_seconds = max(
                    0.0,
                    ui.player_clock_seconds - delta_time,
                )

                if ui.player_clock_seconds <= 0:
                    potential_winner = not player_color
                    timeout_occurred = True
                    timeout_winner = (
                        None
                        if board.has_insufficient_material(potential_winner)
                        else potential_winner
                    )
                    timeout_result = (
                        "مساوی"
                        if timeout_winner is None
                        else ("برد" if timeout_winner == player_color else "باخت")
                    )

            else:
                ui.ai_clock_seconds = max(
                    0.0,
                    ui.ai_clock_seconds - delta_time,
                )

                if ui.ai_clock_seconds <= 0:
                    potential_winner = player_color
                    timeout_occurred = True
                    timeout_winner = (
                        None
                        if board.has_insufficient_material(potential_winner)
                        else potential_winner
                    )
                    timeout_result = (
                        "مساوی"
                        if timeout_winner is None
                        else ("برد" if timeout_winner == player_color else "باخت")
                    )

            if timeout_occurred:
                # با اتمام زمان، نتیجه‌ی هر جست‌وجوی فعال بی‌اعتبار می‌شود.
                active_search_id = None
                ai_thread = None
                ai_pending = False
                selected_square = None
                pending_promotion = None
                ui.ai_thinking = False
                register_result_once()

        mouse_pos = pygame.mouse.get_pos()

        # نتایج هنگام بازبودن پنجره آمار اعمال نمی‌شوند؛ ساعت نیز متوقف است.
        while not ui.stats_open:
            try:
                search_result = result_queue.get_nowait()

            except queue.Empty:
                break

            # فقط نتیجه‌ی جست‌وجوی فعلی، در همین بازی و همین نوبت معتبر است.
            if (
                search_result["game_id"] != game_id
                or search_result["search_id"] != active_search_id
                or timeout_occurred
            ):
                continue

            active_search_id = None
            ai_thread = None

            move = search_result["move"]
            error = search_result["error"]
            completed_depth = search_result["completed_depth"]

            if error:
                print("AI search warning:", error)

            # اعتبارسنجی دوباره روی صفحه‌ی زنده؛ snapshot به‌تنهایی کافی نیست.
            if move is None or not board.is_legal(move):
                move = next(iter(board.legal_moves), None)
                error = error or "Search result was not legal in current position"
                completed_depth = 0

            if move is not None and board.is_legal(move):
                board.push(move)

                # فقط جست‌وجوی بدون خطا با حداقل یک عمق کامل ثبت می‌شود.
                if not error and completed_depth > 0:
                    ai_metrics.append({
                        "move_number": (board.ply() + 1) // 2,
                        "ply": board.ply(),
                        "depth": completed_depth,
                        "seconds": search_result["seconds"],
                        "nodes": search_result["nodes"],
                    })

            ai_pending = False
            ui.ai_thinking = False

            ui.ai_stats = (
                search_result["nodes"],
                search_result["seconds"],
                completed_depth,
                search_result["cutoffs"],
            )

            register_result_once()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            # پنجره آمار حالت modal دارد.
            if ui.stats_open:
                if (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_ESCAPE
                ):
                    ui.stats_open = False

                elif event.type == pygame.MOUSEWHEEL:
                    ui.handle_stats_scroll(
                        event.y,
                        pygame.mouse.get_pos(),
                    )

                elif (
                    event.type == pygame.MOUSEBUTTONDOWN
                    and event.button == 1
                ):
                    ui.handle_stats_click(event.pos)

                continue

            if event.type == pygame.KEYDOWN:
                if pending_promotion is not None:
                    promotion_keys = {
                        pygame.K_q: chess.QUEEN,
                        pygame.K_r: chess.ROOK,
                        pygame.K_b: chess.BISHOP,
                        pygame.K_n: chess.KNIGHT,
                    }

                    if event.key == pygame.K_ESCAPE:
                        pending_promotion = None
                        selected_square = None
                    elif event.key in promotion_keys:
                        from_square, to_square = pending_promotion
                        promotion_move = chess.Move(
                            from_square,
                            to_square,
                            promotion=promotion_keys[event.key],
                        )

                        if board.is_legal(promotion_move):
                            board.push(promotion_move)
                            ai_pending = (
                                not board.is_game_over(claim_draw=True)
                                and board.turn != player_color
                            )
                            ui.ai_thinking = ai_pending
                            register_result_once()

                        pending_promotion = None
                        selected_square = None

                    continue

                if event.key == pygame.K_t:
                    ui.next_theme()

                # میانبر C فقط در سطح Hard ساعت را تغییر می‌دهد.
                elif (
                    event.key == pygame.K_c
                    and ai.depth == MAX_DEPTH
                    and not timeout_occurred
                    and not board.is_game_over(claim_draw=True)
                ):
                    ui.timed_mode_enabled = not ui.timed_mode_enabled

            elif event.type == pygame.MOUSEWHEEL:
                ui.handle_history_scroll(
                    event.y,
                    pygame.mouse.get_pos(),
                )

            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
            ):
                if ui.handle_stats_click(event.pos):
                    continue

                if ui.handle_banner_click(event.pos):
                    start_new_game()
                    continue

                if ui.handle_theme_click(event.pos):
                    continue

                if ui.new_game_button.collidepoint(event.pos):
                    start_new_game()
                    continue

                # دکمه روشن/خاموش ساعت فقط در Hard فعال است.
                if (
                    ai.depth == MAX_DEPTH
                    and ui.timer_toggle_button.collidepoint(event.pos)
                ):
                    if (
                        not timeout_occurred
                        and not board.is_game_over(claim_draw=True)
                    ):
                        ui.timed_mode_enabled = (
                            not ui.timed_mode_enabled
                        )

                    continue

                # Undo فقط در سطح آسان و متوسط و وقتی AI مشغول نیست.
                if (
                    ai.depth < MAX_DEPTH
                    and ui.undo_button.collidepoint(event.pos)
                ):
                    if (
                        board.move_stack
                        and not ai_pending
                        and not timeout_occurred
                        and not board.is_game_over(claim_draw=True)
                        and active_search_id is None
                    ):
                        undo_move(board, player_color)
                        selected_square = None

                        # معیار حرکت‌هایی که از صفحه حذف شده‌اند نیز حذف می‌شود.
                        current_ply = board.ply()

                        ai_metrics = [
                            item
                            for item in ai_metrics
                            if item.get("ply", 0) <= current_ply
                        ]

                        ai_pending = (
                            board.turn != player_color
                            and not board.is_game_over(claim_draw=True)
                        )

                        ui.ai_stats = None
                        ui.ai_thinking = ai_pending

                    continue

                # تغییر سطح فقط پیش از اولین حرکت یا پس از پایان بازی مجاز است.
                if ui.settings_button.collidepoint(event.pos):
                    game_finished = (
                        timeout_occurred
                        or board.is_game_over(claim_draw=True)
                    )
                    if board.ply() == 0 or game_finished:
                        new_depth = (
                            ai.depth + 1
                            if ai.depth < MAX_DEPTH
                            else MIN_DEPTH
                        )

                        # اگر جست‌وجوی آغازین AI فعال باشد، نتیجه سطح قبلی
                        # بی‌اعتبار می‌شود تا جست‌وجوی تازه با سطح جدید اجرا شود.
                        if active_search_id is not None:
                            active_search_id = None
                            ai_thread = None

                        ai.depth = new_depth
                        ui.ai_depth = new_depth

                        # اگر هنوز حرکتی انجام نشده، سطح شروع همین بازی به‌روز می‌شود.
                        # پس از پایان بازی، start_new_game آن را برای بازی بعدی تنظیم می‌کند.
                        if board.ply() == 0:
                            game_start_depth = new_depth

                        # با خروج از Hard ساعت غیرفعال می‌شود.
                        # ورود به Hard نیز ساعت را به‌صورت پیش‌فرض خاموش می‌گذارد.
                        ui.timed_mode_enabled = False

                        update_control_layout(
                            ui,
                            new_depth,
                            original_undo,
                            original_settings,
                        )

                    continue

                # حرکت بازیکن
                if (
                    timeout_occurred
                    or pending_promotion is not None
                    or board.is_game_over(claim_draw=True)
                    or ai_pending
                    or board.turn != player_color
                ):
                    continue

                square = ui.get_square_from_mouse(event.pos)

                if square is None:
                    continue

                if selected_square is None:
                    piece = board.piece_at(square)

                    if piece and piece.color == player_color:
                        selected_square = square

                else:
                    piece = board.piece_at(selected_square)
                    move = chess.Move(selected_square, square)

                    promotion_moves = []
                    if (
                        piece
                        and piece.piece_type == chess.PAWN
                        and chess.square_rank(square) in (0, 7)
                    ):
                        promotion_moves = [
                            candidate
                            for candidate in board.legal_moves
                            if candidate.from_square == selected_square
                            and candidate.to_square == square
                            and candidate.promotion is not None
                        ]

                    if promotion_moves:
                        # انتخاب نوع ارتقا با کلیدهای Q/R/B/N انجام می‌شود.
                        pending_promotion = (selected_square, square)

                    elif board.is_legal(move):
                        board.push(move)
                        selected_square = None

                        ai_pending = (
                            not board.is_game_over(claim_draw=True)
                            and board.turn != player_color
                        )

                        ui.ai_thinking = ai_pending

                        register_result_once()

                    else:
                        piece = board.piece_at(square)

                        if piece and piece.color == player_color:
                            selected_square = square
                        else:
                            selected_square = None

        register_result_once()

        # تعیین متن وضعیت بازی
        if timeout_occurred:
            status_text = (
                "Time out - Draw"
                if timeout_result == "مساوی"
                else "Time out!"
            )

        elif pending_promotion is not None:
            status_text = "Promote: Q=Queen  R=Rook  B=Bishop  N=Knight"

        elif board.is_checkmate():
            winner = (
                "White"
                if board.turn == chess.BLACK
                else "Black"
            )
            status_text = f"{winner} wins!"

        elif board.is_game_over(claim_draw=True):
            outcome = board.outcome(claim_draw=True)

            if outcome is not None:
                status_text = outcome.termination.name.replace(
                    "_",
                    " ",
                ).title()
            else:
                status_text = "Game over"

        elif ai_pending:
            status_text = "AI is thinking..."

        elif board.turn == player_color:
            status_text = (
                "Select a piece to move..."
                if selected_square is None
                else "Choose a destination..."
            )

        else:
            status_text = "Computer's turn"

        # در حال جست‌وجو (و وقتی پنجره‌ی آمار بسته است) رسم کم‌نرخ می‌شود.
        # در همه‌ی حالت‌های دیگر رسم مثل قبل در هر دور انجام می‌شود.
        thinking = active_search_id is not None and not ui.stats_open

        if (
            not thinking
            or time.perf_counter() - last_draw_time
            >= 1.0 / THINKING_DRAW_FPS
        ):
            ui.draw(
                board,
                selected_square,
                status_text,
                mouse_pos,
            )
            last_draw_time = time.perf_counter()

        launch_ai_search()

        clock.tick(THINKING_LOOP_FPS if thinking else config.FPS)

    ui.close()

if __name__ == "__main__":
    main()