"""Следим за партией: разбор PGN, оценка каждого хода, пометки ошибок."""
from __future__ import annotations

from dataclasses import dataclass

import chess
import chess.pgn

from .engine import Engine

THRESHOLDS = [
    (0.30, "неточность"),
    (1.00, "ошибка"),
    (2.50, "зевок"),
]


@dataclass
class MoveNote:
    ply: int
    san: str
    side: str
    fen_before: str
    fen_after: str
    score_before: int
    score_after: int
    loss: int
    tag: str

    def as_dict(self) -> dict:
        return {
            "ply": self.ply,
            "san": self.san,
            "side": self.side,
            "fen_before": self.fen_before,
            "fen_after": self.fen_after,
            "score_before": self.score_before / 100,
            "score_after": self.score_after / 100,
            "loss": self.loss / 100,
            "tag": self.tag,
        }


def _tag(loss: int) -> str:
    cp = abs(loss)
    for limit, name in THRESHOLDS:
        if cp < limit * 100:
            return name
    return "зевок"


def watch_pgn(pgn_text: str, engine: Engine, depth: int = 10) -> tuple[list[MoveNote], dict]:
    game = chess.pgn.read_game(open_pgn_like(pgn_text))
    if game is None:
        raise ValueError("Не удалось прочитать PGN")

    board = game.board()
    notes: list[MoveNote] = []
    for ply, move in enumerate(game.mainline_moves(), 1):
        san = board.san(move)
        fen_before = board.fen()
        before = engine.analyse(board, n=1, depth=depth)[0].score
        board.push(move)
        fen_after = board.fen()
        after = engine.analyse(board, n=1, depth=depth)[0].score
        side = "белые" if board.turn == chess.BLACK else "чёрные"
        # Потеря ходившего = оценка до минус оценка после (с его точки зрения)
        loss = before - after
        notes.append(
            MoveNote(
                ply=ply,
                san=san,
                side=side,
                fen_before=fen_before,
                fen_after=fen_after,
                score_before=before,
                score_after=after,
                loss=loss,
                tag=_tag(loss),
            )
        )
    meta = {
        "white": game.headers.get("White", "?"),
        "black": game.headers.get("Black", "?"),
        "result": game.headers.get("Result", "*"),
        "event": game.headers.get("Event", "?"),
        "moves": len(notes),
    }
    return notes, meta


def open_pgn_like(text: str):
    """PGN может быть строкой или путем к файлу."""
    import io

    if "\n" in text or "[Event" in text or "1." in text:
        return io.StringIO(text)
    return open(text, encoding="utf-8")


def format_report(notes: list[MoveNote], meta: dict) -> str:
    out = [
        f"Партия: {meta['white']} — {meta['black']} ({meta['result']})",
        f"Ходов: {meta['moves']}",
        "",
    ]
    interesting = [n for n in notes if n.tag != "неточность" or n.loss > 30]
    for n in interesting:
        out.append(
            f"{n.ply:>3}. {n.san:<8} {n.tag:<12} потеря {n.loss / 100:+.2f} "
            f"({n.score_before / 100:+.2f} -> {n.score_after / 100:+.2f})"
        )
    if not interesting:
        out.append("Чистая партия, грубых ошибок нет.")
    return "\n".join(out)
