"""Анализ позиции: лучшие ходы, маты, оценка."""
from __future__ import annotations

import chess
from .engine import Analysis, Engine, evaluate

START_FEN = chess.STARTING_FEN


def board_from(fen: str | None = None, pgn_moves: str | None = None) -> chess.Board:
    """Собрать доску из FEN и/или строки ходов (UCI или SAN через пробел)."""
    board = chess.Board(fen) if fen else chess.Board()
    if pgn_moves:
        for token in pgn_moves.replace(",", " ").split():
            mv = None
            try:
                mv = chess.Move.from_uci(token)
            except Exception:
                try:
                    mv = board.parse_san(token)
                except Exception:
                    mv = None
            if mv is None or mv not in board.legal_moves:
                raise ValueError(f"Нелегальный ход: {token!r}")
            board.push(mv)
    return board


def best_moves(board: chess.Board, engine: Engine, n: int = 3) -> list[Analysis]:
    return engine.analyse(board, n=n)


def find_mate(board: chess.Board, engine: Engine, max_mate: int = 5) -> Analysis | None:
    return engine.mate_in(board, max_mate=max_mate)


def static_eval(board: chess.Board) -> int:
    return evaluate(board)


def format_report(board: chess.Board, results: list[Analysis], engine: Engine, top: int = 5) -> str:
    side = "белые" if board.turn == chess.WHITE else "чёрные"
    lines = [
        f"Позиция: {board.fen()}",
        f"Ход: {side} | Движок: {engine.name}",
        "",
    ]
    for i, r in enumerate(results[:top], 1):
        pv = " ".join(r.pv)
        lines.append(f"{i}. {r.san:<8} {r.label:<14} линия: {pv}")
    return "\n".join(lines)
