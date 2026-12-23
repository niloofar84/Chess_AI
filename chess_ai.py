import random
import time

import chess
import chess.polyglot

from config import AI_DEPTH, PIECE_VALUES


class ChessAI:
    """Minimax/Alpha-Beta به همراه جست‌وجوی تکمیلی و ارزیابی موقعیتی."""

    MATE_SCORE = 100000
    MATE_THRESHOLD = 90000
    INF = 1000000
    QUIESCENCE_DEPTH = 3

    # زمان حداکثری جست‌وجو
    TIME_LIMIT_SECONDS = 5.0

    # جدول‌های پایه از دید سفید
    PST = {
        chess.PAWN: [
            0, 0, 0, 0, 0, 0, 0, 0,
            50, 50, 50, 50, 50, 50, 50, 50,
            10, 10, 20, 30, 30, 20, 10, 10,
            5, 5, 10, 25, 25, 10, 5, 5,
            0, 0, 0, 20, 20, 0, 0, 0,
            5, -5, -10, 0, 0, -10, -5, 5,
            5, 10, 10, -20, -20, 10, 10, 5,
            0, 0, 0, 0, 0, 0, 0, 0,
        ],
        chess.KNIGHT: [
            -50, -40, -30, -30, -30, -30, -40, -50,
            -40, -20, 0, 0, 0, 0, -20, -40,
            -30, 0, 10, 15, 15, 10, 0, -30,
            -30, 5, 15, 20, 20, 15, 5, -30,
            -30, 0, 15, 20, 20, 15, 0, -30,
            -30, 5, 10, 15, 15, 10, 5, -30,
            -40, -20, 0, 5, 5, 0, -20, -40,
            -50, -40, -30, -30, -30, -30, -40, -50,
        ],
        chess.BISHOP: [
            -20, -10, -10, -10, -10, -10, -10, -20,
            -10, 0, 0, 0, 0, 0, 0, -10,
            -10, 0, 5, 10, 10, 5, 0, -10,
            -10, 5, 5, 10, 10, 5, 5, -10,
            -10, 0, 10, 10, 10, 10, 0, -10,
            -10, 10, 10, 10, 10, 10, 10, -10,
            -10, 5, 0, 0, 0, 0, 5, -10,
            -20, -10, -10, -10, -10, -10, -10, -20,
        ],
        chess.ROOK: [
            0, 0, 0, 0, 0, 0, 0, 0,
            5, 10, 10, 10, 10, 10, 10, 5,
            -5, 0, 0, 0, 0, 0, 0, -5,
            -5, 0, 0, 0, 0, 0, 0, -5,
            -5, 0, 0, 0, 0, 0, 0, -5,
            -5, 0, 0, 0, 0, 0, 0, -5,
            -5, 0, 0, 0, 0, 0, 0, -5,
            0, 0, 0, 5, 5, 0, 0, 0,
        ],
        chess.QUEEN: [
            -20, -10, -10, -5, -5, -10, -10, -20,
            -10, 0, 0, 0, 0, 0, 0, -10,
            -10, 0, 5, 5, 5, 5, 0, -10,
            -5, 0, 5, 5, 5, 5, 0, -5,
            0, 0, 5, 5, 5, 5, 0, -5,
            -10, 5, 5, 5, 5, 5, 0, -10,
            -10, 0, 5, 0, 0, 0, 0, -10,
            -20, -10, -10, -5, -5, -10, -10, -20,
        ],
        chess.KING: [
            -30, -40, -40, -50, -50, -40, -40, -30,
            -30, -40, -40, -50, -50, -40, -40, -30,
            -30, -40, -40, -50, -50, -40, -40, -30,
            -30, -40, -40, -50, -50, -40, -40, -30,
            -20, -30, -30, -40, -40, -30, -30, -20,
            -10, -20, -20, -20, -20, -20, -20, -10,
            20, 20, 0, 0, 0, 0, 20, 20,
            20, 30, 10, 0, 0, 10, 30, 20,
        ],
    }

    KING_ENDGAME_PST = [
        -50, -40, -30, -20, -20, -30, -40, -50,
        -30, -20, -10, 0, 0, -10, -20, -30,
        -30, -10, 20, 30, 30, 20, -10, -30,
        -30, -10, 30, 40, 40, 30, -10, -30,
        -30, -10, 30, 40, 40, 30, -10, -30,
        -30, -10, 20, 30, 30, 20, -10, -30,
        -30, -30, 0, 0, 0, 0, -30, -30,
        -50, -30, -30, -30, -30, -30, -30, -50,
    ]

    CENTER_SQUARES = (
        chess.D4, chess.E4, chess.D5, chess.E5,
        chess.C4, chess.F4, chess.C5, chess.F5,
    )

    def __init__(self, depth=AI_DEPTH):
        self.depth = max(1, min(3, int(depth)))

        self.nodes_evaluated = 0
        self.cutoffs = 0
        self.search_time = 0.0

        # فقط عمقی که تمام حرکت‌های ریشه در آن بررسی شده‌اند.
        self.completed_depth = 0
        self.best_score = None

        # وضعیت آخرین جست‌وجو (برای ثبت دقیق در آمار و تست‌ها):
        # timed_out: مهلت زمانی در میانه‌ی جست‌وجو تمام شده است.
        # partial_depth: عمقی که ناقص ماند ولی حرکتِ بهتر پیدا‌شده در آن
        #   پذیرفته شد (0 = هیچ نتیجه‌ی ناقصی پذیرفته نشد). این مقدار
        #   هرگز به‌عنوان completed_depth ثبت نمی‌شود.
        self.timed_out = False
        self.partial_depth = 0

        self.transposition_table = {}
        self.evaluation_cache = {}

        self._deadline = float("inf")
        self._aborted = False

        self._piece_values = {
            chess.PAWN: int(PIECE_VALUES.get("pawn", 100)),
            chess.KNIGHT: int(PIECE_VALUES.get("knight", 320)),
            chess.BISHOP: int(PIECE_VALUES.get("bishop", 330)),
            chess.ROOK: int(PIECE_VALUES.get("rook", 500)),
            chess.QUEEN: int(PIECE_VALUES.get("queen", 900)),
            chess.KING: 20000,
        }

    # ----------------------------------
    # وضعیت بازی و امتیاز مات
    # ----------------------------------

    def _terminal_score(self, board, ply):
        # بررسی سبک و سریع (به‌جای board.outcome(claim_draw=True) که در هر
        # گره بسیار کند بود). مات/پات بدون حرکت در خود جست‌وجو تشخیص داده می‌شود.
        if board.halfmove_clock >= 100:
            if board.is_checkmate():
                score = self.MATE_SCORE - ply
                return -score if board.turn == chess.WHITE else score

            return 0

        if board.is_insufficient_material() or board.is_repetition(3):
            return 0

        return None

    def _no_moves_score(self, board, ply):
        if board.is_check():
            score = self.MATE_SCORE - ply
            return -score if board.turn == chess.WHITE else score

        return 0

    @staticmethod
    def _is_draw(board):
        return (
            board.halfmove_clock >= 100
            or board.is_insufficient_material()
            or board.is_repetition(3)
        )

    def evaluate_board(self, board, depth=0):
        terminal = self._terminal_score(board, max(0, depth))

        if terminal is not None:
            return terminal

        return self._evaluate_position(board)

    # ----------------------------------
    # ارزیابی موقعیتی
    # ----------------------------------

    def _phase(self, board):
        phase = 0

        weights = {
            chess.KNIGHT: 1,
            chess.BISHOP: 1,
            chess.ROOK: 2,
            chess.QUEEN: 4,
        }

        for piece_type, weight in weights.items():
            phase += len(board.pieces(piece_type, chess.WHITE)) * weight
            phase += len(board.pieces(piece_type, chess.BLACK)) * weight

        return min(24, phase)

    def _pawn_structure(self, board, color):
        pawns = list(board.pieces(chess.PAWN, color))
        files = [0] * 8

        for sq in pawns:
            files[chess.square_file(sq)] += 1

        score = 0

        for file_index, count in enumerate(files):
            if count > 1:
                score -= 13 * (count - 1)

            if count and not (
                (file_index > 0 and files[file_index - 1])
                or (file_index < 7 and files[file_index + 1])
            ):
                score -= 11 * count

        enemy_pawns = list(board.pieces(chess.PAWN, not color))

        for sq in pawns:
            file_index = chess.square_file(sq)
            rank = chess.square_rank(sq)
            blocked = False

            for enemy_sq in enemy_pawns:
                ef = chess.square_file(enemy_sq)
                er = chess.square_rank(enemy_sq)

                if abs(ef - file_index) <= 1:
                    if color == chess.WHITE and er > rank:
                        blocked = True
                    elif color == chess.BLACK and er < rank:
                        blocked = True

            if not blocked:
                advance = rank if color == chess.WHITE else 7 - rank
                score += 8 + advance * 7

        return score

    def _king_safety(self, board, color, endgame):
        king_sq = board.king(color)

        if king_sq is None:
            return 0

        enemy = not color
        score = 0

        kf = chess.square_file(king_sq)
        kr = chess.square_rank(king_sq)

        if endgame:
            distance = abs(3.5 - kf) + abs(3.5 - kr)
            return int(22 - distance * 5)

        forward = 1 if color == chess.WHITE else -1
        shield_rank = kr + forward

        if 0 <= shield_rank < 8:
            for file_index in (kf - 1, kf, kf + 1):
                if 0 <= file_index < 8:
                    shield_sq = chess.square(file_index, shield_rank)

                    if (
                        board.piece_type_at(shield_sq) == chess.PAWN
                        and board.color_at(shield_sq) == color
                    ):
                        score += 9
                    else:
                        score -= 5

        friendly_pawn_files = {
            chess.square_file(sq)
            for sq in board.pieces(chess.PAWN, color)
        }

        enemy_pawn_files = {
            chess.square_file(sq)
            for sq in board.pieces(chess.PAWN, enemy)
        }

        for file_index in (kf - 1, kf, kf + 1):
            if not 0 <= file_index < 8:
                continue

            if file_index not in friendly_pawn_files:
                score -= (
                    9 if file_index not in enemy_pawn_files else 4
                )

        zone = chess.SquareSet(chess.BB_KING_ATTACKS[king_sq])

        for sq in zone:
            score -= min(2, len(board.attackers(enemy, sq))) * 4

        return score

    def _mobility(self, board, color):
        count = 0

        pieces = (
            board.pieces(chess.KNIGHT, color)
            | board.pieces(chess.BISHOP, color)
            | board.pieces(chess.ROOK, color)
            | board.pieces(chess.QUEEN, color)
        )

        for sq in pieces:
            count += len(board.attacks(sq))

            if count >= 40:
                return 80

        return count * 2

    def _center_control(self, board, color):
        score = 0

        for sq in self.CENTER_SQUARES:
            score += len(board.attackers(color, sq)) * 4

            piece = board.piece_at(sq)

            if piece and piece.color == color:
                score += 8

        return score

    def _evaluate_position_uncached(self, board):
        score = 0
        phase = self._phase(board)
        endgame = phase <= 8

        for square, piece in board.piece_map().items():
            value = self._piece_values[piece.piece_type]

            index = (
                chess.square_mirror(square)
                if piece.color == chess.WHITE
                else square
            )

            if piece.piece_type == chess.KING and endgame:
                pst = self.KING_ENDGAME_PST[index]
            else:
                pst = self.PST[piece.piece_type][index]

            value += pst

            score += value if piece.color == chess.WHITE else -value

        for color, sign in (
            (chess.WHITE, 1),
            (chess.BLACK, -1),
        ):
            score += sign * self._pawn_structure(board, color)
            score += sign * self._king_safety(board, color, endgame)
            score += sign * self._mobility(board, color)
            score += sign * self._center_control(board, color)

            if len(board.pieces(chess.BISHOP, color)) >= 2:
                score += sign * 28

        return int(score)

    def _evaluate_position(self, board):
        """
        نتیجه ارزیابی موقعیت را در حافظه موقت نگه می‌دارد.
        این حافظه فقط در طول یک جست‌وجو استفاده می‌شود.
        """

        key = chess.polyglot.zobrist_hash(board)

        cached = self.evaluation_cache.get(key)

        if cached is not None:
            return cached

        score = self._evaluate_position_uncached(board)

        if len(self.evaluation_cache) >= 50000:
            self.evaluation_cache.clear()

        self.evaluation_cache[key] = score

        return score

    # ----------------------------------
    # اولویت‌بندی حرکت‌ها
    # ----------------------------------

    def order_moves(self, board, moves=None, tt_move=None):
        """
        حرکت‌های مهم‌تر ابتدا بررسی می‌شوند.
        برای جلوگیری از محاسبات اضافه، بررسی کیش برای تمام
        حرکت‌های عادی انجام نمی‌شود.
        """

        if moves is None:
            moves = list(board.legal_moves)

        scored_moves = []

        for move in moves:
            if tt_move is not None and move == tt_move:
                score = 2_000_000

            elif board.is_capture(move):
                victim = board.piece_type_at(move.to_square)

                if victim is None:
                    victim = chess.PAWN

                attacker = board.piece_type_at(move.from_square)

                victim_value = self._piece_values[victim]
                attacker_value = self._piece_values[attacker]

                score = (
                    1_000_000
                    + victim_value * 10
                    - attacker_value
                )

            elif move.promotion:
                score = (
                    400_000
                    + self._piece_values[move.promotion]
                )

            else:
                score = 0

            scored_moves.append((score, move))

        scored_moves.sort(key=lambda item: item[0], reverse=True)

        return [move for _, move in scored_moves]

    # ----------------------------------
    # جدول انتقال
    # ----------------------------------

    @staticmethod
    def _tt_key(board):
        return (
            chess.polyglot.zobrist_hash(board),
            min(board.halfmove_clock, 100),
        )

    def _score_to_tt(self, score, ply):
        if score > self.MATE_THRESHOLD:
            return score + ply

        if score < -self.MATE_THRESHOLD:
            return score - ply

        return score

    def _score_from_tt(self, score, ply):
        if score > self.MATE_THRESHOLD:
            return score - ply

        if score < -self.MATE_THRESHOLD:
            return score + ply

        return score

    def _time_check(self):
        """بررسی مهلت جست‌وجو در هر گره برای توقف به‌موقع."""
        if time.perf_counter() >= self._deadline:
            self._aborted = True
            return True

        return False

    # ----------------------------------
    # Quiescence Search
    # ----------------------------------

    def _quiescence(
        self,
        board,
        alpha,
        beta,
        qdepth,
        ply,
        check_extensions=0,
    ):
        """جست‌وجوی آرام؛ در وضعیت کیش هرگز ارزیابی ایستا انجام نمی‌دهد."""
        self.nodes_evaluated += 1

        if self._time_check():
            # مقدار بازگشتی پس از علامت‌گذاری abort مصرف نمی‌شود.
            return 0

        terminal = self._terminal_score(board, ply)
        if terminal is not None:
            return terminal

        in_check = board.is_check()
        maximizing = board.turn == chess.WHITE

        # در حالت عادی، پس از پایان عمق آرام‌سازی می‌توان ایستا ارزیابی کرد.
        # اما در کیش باید تمام پاسخ‌های قانونی بررسی شوند، حتی اگر qdepth منفی شود.
        if not in_check and qdepth <= 0:
            return self._evaluate_position(board)

        if in_check:
            moves = list(board.legal_moves)

            if not moves:
                return self._no_moves_score(board, ply)

            best = -self.INF if maximizing else self.INF

        else:
            stand_pat = self._evaluate_position(board)

            if maximizing:
                if stand_pat >= beta:
                    return stand_pat

                alpha = max(alpha, stand_pat)

            else:
                if stand_pat <= alpha:
                    return stand_pat

                beta = min(beta, stand_pat)

            # گرفتن‌ها و ارتقاهای پیاده (حتی ارتقای بدون گرفتن) تاکتیکی‌اند.
            moves = [
                move for move in board.legal_moves
                if board.is_capture(move) or move.promotion
            ]

            if not moves:
                return stand_pat

            best = stand_pat

        ordered_moves = self.order_moves(board, moves)

        for move in ordered_moves:
            board.push(move)

            try:
                value = self._quiescence(
                    board,
                    alpha,
                    beta,
                    qdepth - 1,
                    ply + 1,
                    check_extensions + 1 if in_check else check_extensions,
                )
            finally:
                board.pop()

            if self._aborted:
                return best

            if maximizing:
                if value > best:
                    best = value

                alpha = max(alpha, best)

            else:
                if value < best:
                    best = value

                beta = min(beta, best)

            if beta <= alpha:
                self.cutoffs += 1
                break

        return best

    # ----------------------------------
    # Alpha-Beta با جدول انتقال
    # ----------------------------------

    def _alphabeta(self, board, depth, alpha, beta, ply):
        self.nodes_evaluated += 1

        if self._time_check():
            return 0

        terminal = self._terminal_score(board, ply)

        if terminal is not None:
            return terminal

        if depth <= 0:
            return self._quiescence(
                board,
                alpha,
                beta,
                self.QUIESCENCE_DEPTH,
                ply,
            )

        moves = list(board.legal_moves)

        if not moves:
            return self._no_moves_score(board, ply)

        original_alpha = alpha
        original_beta = beta

        key = self._tt_key(board)

        # موقعیت‌های تکراری به تاریخچه‌ی بازی وابسته‌اند؛ برای آن‌ها از TT
        # استفاده نمی‌کنیم تا نتیجه‌ی وابسته به تکرار به موقعیت دیگری نشت نکند.
        repetition_sensitive = board.is_repetition(2)

        entry = (
            None
            if repetition_sensitive
            else self.transposition_table.get(key)
        )

        tt_move = None

        if entry is not None:
            tt_depth, tt_score, tt_flag, tt_move = entry

            tt_score = self._score_from_tt(tt_score, ply)

            if tt_depth >= depth:
                if tt_flag == "exact":
                    return tt_score

                if tt_flag == "lower":
                    alpha = max(alpha, tt_score)

                elif tt_flag == "upper":
                    beta = min(beta, tt_score)

                if alpha >= beta:
                    self.cutoffs += 1
                    return tt_score

        maximizing = board.turn == chess.WHITE

        best_score = -self.INF if maximizing else self.INF
        best_move = None

        ordered_moves = self.order_moves(board, moves, tt_move)

        for move in ordered_moves:
            board.push(move)

            try:
                score = self._alphabeta(
                    board,
                    depth - 1,
                    alpha,
                    beta,
                    ply + 1,
                )
            finally:
                board.pop()

            # نتیجه‌ی گره‌ای که جست‌وجوی آن قطع شده، معتبر نیست و نباید
            # در جدول انتقال ذخیره شود.
            if self._aborted:
                return 0

            if maximizing:
                if score > best_score:
                    best_score = score
                    best_move = move

                alpha = max(alpha, best_score)

            else:
                if score < best_score:
                    best_score = score
                    best_move = move

                beta = min(beta, best_score)

            if beta <= alpha:
                self.cutoffs += 1
                break

        if best_score <= original_alpha:
            flag = "upper"

        elif best_score >= original_beta:
            flag = "lower"

        else:
            flag = "exact"

        if not repetition_sensitive:
            if len(self.transposition_table) >= 180000:
                self.transposition_table.clear()

            self.transposition_table[key] = (
                depth,
                self._score_to_tt(best_score, ply),
                flag,
                best_move,
            )

        return best_score

    # ----------------------------------
    # رابط سازگاری Minimax قبلی
    # ----------------------------------

    def minimax(self, board, depth, alpha, beta, maximizing):
        """رابط سازگار با امضای قدیمی Minimax.

        پارامتر maximizing برای سازگاری فراخوانی‌های قدیمی حفظ شده است.
        چون امتیازها از دید سفید هستند، سمت بیشینه‌ساز/کمینه‌ساز از
        board.turn تعیین می‌شود تا با وضعیت واقعی صفحه ناسازگار نشود.
        """

        previous_deadline = self._deadline
        self._deadline = float("inf")
        self._aborted = False

        try:
            return self._alphabeta(
                board,
                max(0, int(depth)),
                alpha,
                beta,
                0,
            )
        finally:
            self._deadline = previous_deadline

    # ----------------------------------
    # انتخاب حرکت با Iterative Deepening
    # ----------------------------------

    def get_best_move(self, board):
        """بهترین حرکت قانونی را با تعمیق تکرارشونده برمی‌گرداند.

        completed_depth فقط عمقی است که تمام حرکت‌های ریشه در آن بررسی شده.
        اگر زمان در میانه‌ی یک عمق تمام شود:
        - حرکتِ بهترِ آخرین عمقِ کامل (یا fallback قانونی) حفظ می‌شود.
        - چون حرکتِ بهترِ عمق قبل همیشه اول بررسی می‌شود، هر حرکتِ بهتری
          که پیش از قطع شدن در عمق جدید کامل بررسی شده باشد پذیرفته می‌شود
          (partial_depth)، اما به‌عنوان عمق کامل ثبت نمی‌شود.
        """

        started = time.perf_counter()

        self.nodes_evaluated = 0
        self.cutoffs = 0
        self.search_time = 0.0
        self.completed_depth = 0
        self.best_score = None
        self.timed_out = False
        self.partial_depth = 0
        self._aborted = False

        self.transposition_table.clear()
        self.evaluation_cache.clear()

        self._deadline = started + self.TIME_LIMIT_SECONDS

        if board.is_game_over(claim_draw=True):
            self.search_time = time.perf_counter() - started
            return None

        legal_moves = list(board.legal_moves)

        if not legal_moves:
            self.search_time = time.perf_counter() - started
            return None

        # fallback همیشه از فهرست حرکت‌های قانونی همین موقعیت انتخاب می‌شود.
        best_move = self.order_moves(board, legal_moves)[0]

        if len(legal_moves) == 1:
            self.search_time = time.perf_counter() - started
            return best_move

        maximizing = board.turn == chess.WHITE
        completed_scores = {}

        # پنجره‌ی ریشه فقط وقتی باریک می‌شود که امتیاز حرکت‌های غیربرتر
        # مصرف نشود. در سطح Easy امتیاز دقیق همه‌ی حرکت‌ها برای انتخاب
        # تنوع لازم است؛ با پنجره‌ی باریک این امتیازها فقط کران‌اند و
        # حرکت‌های بد هم «هم‌ارز» به نظر می‌رسند.
        narrow = self.depth > 1

        for current_depth in range(1, self.depth + 1):
            if self._time_check():
                break

            alpha = -self.INF
            beta = self.INF

            iteration_best_score = (
                -self.INF if maximizing else self.INF
            )

            iteration_best_move = best_move
            iteration_scores = {}

            root_moves = self.order_moves(
                board,
                legal_moves,
                best_move,
            )

            for move in root_moves:
                board.push(move)

                try:
                    score = self._alphabeta(
                        board,
                        current_depth - 1,
                        alpha,
                        beta,
                        1,
                    )
                finally:
                    board.pop()

                if self._aborted:
                    break

                iteration_scores[move] = score

                if maximizing:
                    if score > iteration_best_score:
                        iteration_best_score = score
                        iteration_best_move = move

                    if narrow:
                        alpha = max(alpha, iteration_best_score)

                else:
                    if score < iteration_best_score:
                        iteration_best_score = score
                        iteration_best_move = move

                    if narrow:
                        beta = min(beta, iteration_best_score)

            if self._aborted:
                # حرکتِ ریشه‌ی اول همان بهترین حرکتِ عمق قبل است و کامل
                # بررسی شده؛ پس iteration_best_move هیچ‌وقت بدتر از آن نیست.
                # این نتیجه پذیرفته می‌شود ولی عمق کامل محسوب نمی‌شود.
                if iteration_scores:
                    best_move = iteration_best_move
                    self.partial_depth = current_depth
                break

            # فقط پس از بررسی کامل تمام حرکت‌های ریشه، عمق ثبت می‌شود.
            if len(iteration_scores) != len(root_moves):
                break

            best_move = iteration_best_move
            completed_scores = iteration_scores
            self.completed_depth = current_depth
            self.best_score = iteration_best_score

        # تنوع محدود حرکات فقط برای سطح آسان و فقط بر پایه‌ی عمق کامل.
        if self.depth == 1 and self.completed_depth == 1 and completed_scores:
            if maximizing:
                target = max(completed_scores.values())

                candidates = [
                    move
                    for move, score in completed_scores.items()
                    if target - score <= 18
                ]

            else:
                target = min(completed_scores.values())

                candidates = [
                    move
                    for move, score in completed_scores.items()
                    if score - target <= 18
                ]

            if len(candidates) > 1:
                # سه حرکت برتر بر اساس امتیاز
                candidates.sort(
                    key=lambda move: completed_scores[move],
                    reverse=maximizing,
                )
                best_move = random.choice(candidates[:3])

        # اطمینان نهایی از معتبر بودن حرکت برگشتی، حتی در شرایط abort.
        if best_move not in board.legal_moves:
            best_move = legal_moves[0]

        self.timed_out = self._aborted
        self.search_time = time.perf_counter() - started

        return best_move