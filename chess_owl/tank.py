"""Режим слива Эло: выбираем ход, который ухудшает позицию сильнее всего."""
from __future__ import annotations

from dataclasses import dataclass

import chess

from .engine import Analysis, Engine, INF


@dataclass
class TankMove:
    move: chess.Move
    san: str
    own_score: int      # оценка после хода для нас
    drop: int           # на сколько центрпаунов хуже лучшего хода


def _score_after(board: chess.Board, move: chess.Move, engine: Engine, depth: int) -> int:
    board.push(move)
    try:
        return -engine.analyse(board, n=1, depth=depth)[0].score
    finally:
        board.pop()


def tank_move(board: chess.Board, engine: Engine, depth: int = 6) -> TankMove:
    """Вернуть самый плохой легальный ход с оценкой просадки."""
    scored = []
    for move in list(board.legal_moves):
        san = board.san(move)
        score = _score_after(board, move, engine, depth)
        scored.append((score, move, san))
    if not scored:
        raise ValueError("Нет легальных ходов (мат/пат)")
    scored.sort(key=lambda item: item[0])
    best_score = max(item[0] for item in scored)
    worst_score, worst_move, worst_san = scored[0]
    return TankMove(
        move=worst_move,
        san=worst_san,
        own_score=worst_score,
        drop=best_score - worst_score,
    )


def worst_moves(board: chess.Board, engine: Engine, n: int = 3, depth: int = 6) -> list[TankMove]:
    scored = []
    for move in list(board.legal_moves):
        san = board.san(move)
        score = _score_after(board, move, engine, depth)
        scored.append((score, move, san))
    scored.sort(key=lambda item: item[0])
    best_score = max(item[0] for item in scored) if scored else 0
    return [
        TankMove(move=m, san=s, own_score=sc, drop=best_score - sc)
        for sc, m, s in scored[:n]
    ]


def format_tank(board: chess.Board, moves: list[TankMove]) -> str:
    side = "белые" if board.turn == chess.WHITE else "чёрные"
    out = [f"Слив Эло — ход {side}. Худшие варианты:", ""]
    for i, t in enumerate(moves, 1):
        out.append(
            f"{i}. {t.san:<8} оценка {t.own_score / 100:+.2f} "
            f"просадка -{t.drop / 100:.2f} ({t.move.uci()})"
        )
    return "\n".join(out)
