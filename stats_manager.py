from __future__ import annotations

import copy
import json
import math
import os
import uuid
from datetime import datetime
from pathlib import Path


DEFAULT_PATH = Path(__file__).resolve().parent / "game_stats.json"


class StatsManager:
    """مدیریت سابقه بازی‌ها و معیارهای عملکرد هوش مصنوعی."""

    RESULTS = {"برد", "باخت", "مساوی"}

    LEVELS = {
        "easy": "Easy",
        "medium": "Medium",
        "hard": "Hard",
        "1": "Easy",
        "2": "Medium",
        "3": "Hard",
    }

    def __init__(self, path=None):
        self.path = Path(path) if path else DEFAULT_PATH
        self.data = self._empty()
        self._load()

    @staticmethod
    def _empty():
        return {
            "version": 2,
            "wins": 0,
            "losses": 0,
            "draws": 0,
            "history": [],
        }

    @classmethod
    def _normalize_difficulty(cls, value):
        key = str(value).strip().lower()
        return cls.LEVELS.get(key, str(value or "-"))

    @staticmethod
    def _valid_number(value, minimum=0.0):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None

        if not math.isfinite(number) or number < minimum:
            return None

        return number

    @classmethod
    def _clean_metrics(cls, metrics):
        """پاک‌سازی معیارهای AI و سازگاری با رکوردهای قدیمی."""
        if not isinstance(metrics, list):
            return []

        cleaned = []

        for item in metrics:
            if not isinstance(item, dict):
                continue

            seconds = cls._valid_number(item.get("seconds"))
            nodes = cls._valid_number(item.get("nodes"))
            depth = cls._valid_number(item.get("depth"), minimum=1)

            if seconds is None or nodes is None or depth is None:
                continue

            move_number = cls._valid_number(
                item.get("move_number"),
                minimum=1,
            )
            ply = cls._valid_number(
                item.get("ply"),
                minimum=1,
            )

            cleaned.append({
                "move_number": (
                    int(move_number) if move_number is not None else 0
                ),
                "ply": int(ply) if ply is not None else 0,
                "depth": int(depth),
                "seconds": seconds,
                "nodes": int(nodes),
            })

        return cleaned

    def _clean_history_item(self, item):
        if not isinstance(item, dict):
            return None

        result = item.get("result")
        if not isinstance(result, str) or result not in self.RESULTS:
            return None

        game_id = item.get("game_id")
        if not isinstance(game_id, str) or not game_id.strip():
            game_id = str(uuid.uuid4())

        return {
            "game_id": game_id,
            "result": result,
            "difficulty": self._normalize_difficulty(
                item.get("difficulty", "-")
            ),
            "status": str(item.get("status", "-")),
            "date": str(item.get("date", "-")),
            "ai_metrics": self._clean_metrics(
                item.get("ai_metrics", [])
            ),
        }

    def _load(self):
        try:
            with self.path.open("r", encoding="utf-8") as file:
                raw = json.load(file)

            if not isinstance(raw, dict):
                raise ValueError("ساختار فایل آمار نامعتبر است")

            history = raw.get("history", [])
            if not isinstance(history, list):
                history = []

            cleaned = []
            seen_ids = set()

            for item in history:
                entry = self._clean_history_item(item)
                if entry is None:
                    continue

                if entry["game_id"] in seen_ids:
                    continue

                seen_ids.add(entry["game_id"])
                cleaned.append(entry)

            self.data = {
                "version": 2,
                "wins": sum(
                    item["result"] == "برد" for item in cleaned
                ),
                "losses": sum(
                    item["result"] == "باخت" for item in cleaned
                ),
                "draws": sum(
                    item["result"] == "مساوی" for item in cleaned
                ),
                "history": cleaned,
            }

        except FileNotFoundError:
            self.data = self._empty()
            self._try_save()

        except (
            OSError,
            ValueError,
            TypeError,
            json.JSONDecodeError,
        ):
            self._backup_corrupt_file()
            self.data = self._empty()
            self._try_save()

    def _backup_corrupt_file(self):
        if not self.path.exists():
            return

        backup = self.path.with_suffix(".json.bak")

        try:
            if backup.exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup = self.path.with_name(
                    f"{self.path.stem}_{timestamp}.json.bak"
                )

            self.path.replace(backup)

        except OSError:
            pass

    def _try_save(self):
        try:
            self._save_data(self.data)
        except OSError:
            pass

    def _save_data(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(
            self.path.suffix + ".tmp"
        )

        try:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(
                    data,
                    file,
                    ensure_ascii=False,
                    indent=2,
                )
                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary, self.path)

        except OSError:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def _save(self):
        self._save_data(self.data)

    def record_game(
        self,
        result,
        difficulty,
        status,
        ai_metrics=None,
        game_id=None,
    ):
        """ثبت یک بازی کامل؛ شناسه تکراری دوباره ذخیره نمی‌شود."""
        if not isinstance(result, str) or result not in self.RESULTS:
            raise ValueError("نتیجه باید برد، باخت یا مساوی باشد")

        unique_id = str(game_id or uuid.uuid4())

        for old_item in self.data["history"]:
            if old_item.get("game_id") == unique_id:
                return copy.deepcopy(old_item)

        entry = {
            "game_id": unique_id,
            "result": result,
            "difficulty": self._normalize_difficulty(difficulty),
            "status": str(status),
            "date": datetime.now().astimezone().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "ai_metrics": self._clean_metrics(ai_metrics or []),
        }

        new_data = {
            "version": 2,
            "wins": self.data["wins"],
            "losses": self.data["losses"],
            "draws": self.data["draws"],
            "history": list(self.data["history"]) + [entry],
        }

        counter_key = {
            "برد": "wins",
            "باخت": "losses",
            "مساوی": "draws",
        }[result]

        new_data[counter_key] += 1

        self._save_data(new_data)
        self.data = new_data

        return copy.deepcopy(entry)

    def clear_history(self):
        """
        پاک‌کردن تمام سابقه بازی‌ها و آمار عملکرد.
        ابتدا فایل خالی ذخیره می‌شود تا در صورت خطا،
        اطلاعات قبلی حافظه از بین نرود.
        """
        empty_data = self._empty()
        self._save_data(empty_data)
        self.data = empty_data

    def get_summary(self):
        wins = self.data["wins"]
        losses = self.data["losses"]
        draws = self.data["draws"]
        total = wins + losses + draws

        return {
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "win_rate": (
                wins / total * 100.0 if total else 0.0
            ),
            "total": total,
        }

    def get_history(self):
        return copy.deepcopy(self.data["history"])

    def get_difficulty_comparison(self):
        """آمار بازی‌ها و میانگین معیارها برای هر سطح سختی."""
        result = {
            "Easy": self._empty_level_stats(),
            "Medium": self._empty_level_stats(),
            "Hard": self._empty_level_stats(),
        }

        for game in self.data["history"]:
            level = self._normalize_difficulty(
                game.get("difficulty", "-")
            )

            if level not in result:
                continue

            stats = result[level]
            stats["games"] += 1

            game_result = game.get("result")
            if game_result == "برد":
                stats["wins"] += 1
            elif game_result == "باخت":
                stats["losses"] += 1
            elif game_result == "مساوی":
                stats["draws"] += 1

            for metric in game.get("ai_metrics", []):
                seconds = self._valid_number(
                    metric.get("seconds")
                )
                nodes = self._valid_number(
                    metric.get("nodes")
                )

                if seconds is not None:
                    stats["_seconds"].append(seconds)

                if nodes is not None:
                    stats["_nodes"].append(nodes)

        for stats in result.values():
            games = stats["games"]

            stats["win_rate"] = (
                stats["wins"] / games * 100.0
                if games else None
            )

            stats["avg_seconds"] = (
                sum(stats["_seconds"]) / len(stats["_seconds"])
                if stats["_seconds"] else None
            )

            stats["avg_nodes"] = (
                sum(stats["_nodes"]) / len(stats["_nodes"])
                if stats["_nodes"] else None
            )

            stats["measured_moves"] = len(stats["_seconds"])
            del stats["_seconds"]
            del stats["_nodes"]

        return result

    @staticmethod
    def _empty_level_stats():
        return {
            "games": 0,
            "wins": 0,
            "losses": 0,
            "draws": 0,
            "win_rate": None,
            "avg_seconds": None,
            "avg_nodes": None,
            "measured_moves": 0,
            "_seconds": [],
            "_nodes": [],
        }

    def get_last_game_metrics(self):
        """معیارهای آخرین بازی ثبت‌شده برای نمودار حرکت‌ها."""
        if not self.data["history"]:
            return []

        metrics = self.data["history"][-1].get("ai_metrics", [])
        return copy.deepcopy(metrics)

    def get_chart_data(self):
        """داده آماده رسم نمودارها."""
        comparison = self.get_difficulty_comparison()

        return {
            "levels": ["Easy", "Medium", "Hard"],
            "avg_seconds": [
                comparison[level]["avg_seconds"]
                for level in ("Easy", "Medium", "Hard")
            ],
            "avg_nodes": [
                comparison[level]["avg_nodes"]
                for level in ("Easy", "Medium", "Hard")
            ],
            "last_game": self.get_last_game_metrics(),
            "comparison": comparison,
        }