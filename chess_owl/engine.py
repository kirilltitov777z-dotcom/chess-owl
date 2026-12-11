"""Доступ к движку. Старфуш если есть, иначе встроенный минимакс."""
from __future__ import annotations

import os
import re
import select
import shutil
import subprocess
import time
from dataclasses import dataclass, field

import chess

MATE = 100000
INF = 1000000

PIECE_VALUE = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 335,
    chess.ROOK: 500,
    chess.QUEEN: 950,
    chess.KING: 0,
}

# Простые таблицы позиций (белые, индекс 0 = a1).
PST_PAWN = [
    0, 0, 0, 0, 0, 0, 0, 0,
    5, 10, 10, -20, -20, 10, 10, 5,
    5, -5, -10, 0, 0, -10, -5, 5,
    0, 0, 0, 20, 20, 0, 0, 0,
    5, 5, 10, 25, 25, 10, 5, 5,
    10, 10, 20, 30, 30, 20, 10, 10,
    50, 50, 50, 50, 50, 50, 50, 50,
    0, 0, 0, 0, 0, 0, 0, 0,
]
PST_KNIGHT = [
    -50, -40, -30, -30, -30, -30, -40, -50,
    -40, -20, 0, 5, 5, 0, -20, -40,
    -30, 5, 10, 15, 15, 10, 5, -30,
    -30, 0, 15, 20, 20, 15, 0, -30,
    -30, 5, 15, 20, 20, 15, 5, -30,
    -30, 0, 10, 15, 15, 10, 0, -30,
    -40, -20, 0, 0, 0, 0, -20, -40,
    -50, -40, -30, -30, -30, -30, -40, -50,
]
PST_BISHOP = [
    -20, -10, -10, -10, -10, -10, -10, -20,
    -10, 5, 0, 0, 0, 0, 5, -10,
    -10, 10, 10, 10, 10, 10, 10, -10,
    -10, 0, 10, 10, 10, 10, 0, -10,
    -10, 5, 5, 10, 10, 5, 5, -10,
    -10, 0, 5, 10, 10, 5, 0, -10,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -20, -10, -10, -10, -10, -10, -10, -20,
]
PST_ROOK = [
    0, 0, 0, 5, 5, 0, 0, 0,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    -5, 0, 0, 0, 0, 0, 0, -5,
    5, 10, 10, 10, 10, 10, 10, 5,
    0, 0, 0, 0, 0, 0, 0, 0,
]
PST_QUEEN = [
    -20, -10, -10, -5, -5, -10, -10, -20,
    -10, 0, 5, 0, 0, 0, 0, -10,
    -10, 5, 5, 5, 5, 5, 0, -10,
    0, 0, 5, 5, 5, 5, 0, -5,
    -5, 0, 5, 5, 5, 5, 0, -5,
    -10, 0, 5, 5, 5, 5, 0, -10,
    -10, 0, 0, 0, 0, 0, 0, -10,
    -20, -10, -10, -5, -5, -10, -10, -20,
]
PST_KING = [
    20, 30, 10, 0, 0, 10, 30, 20,
    20, 20, 0, 0, 0, 0, 20, 20,
    -10, -20, -20, -20, -20, -20, -20, -10,
    -20, -30, -30, -40, -40, -30, -30, -20,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
    -30, -40, -40, -50, -50, -40, -40, -30,
]
PST = {
    chess.PAWN: PST_PAWN,
    chess.KNIGHT: PST_KNIGHT,
    chess.BISHOP: PST_BISHOP,
    chess.ROOK: PST_ROOK,
    chess.QUEEN: PST_QUEEN,
    chess.KING: PST_KING,
}


@dataclass
class Analysis:
    move: chess.Move | None
    san: str
    kind: str = "cp"          # "cp" или "mate"
    score: int = 0            # центрпауны или число ходов до мата
    pv: list[str] = field(default_factory=list)
    pv_uci: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        if self.kind == "mate":
            return f"мат за {abs(self.score)}"
        return f"{self.score / 100:.2f}"

    def as_dict(self) -> dict:
        return {
            "san": self.san,
            "kind": self.kind,
            "score": self.score,
            "label": self.label,
            "pv": self.pv,
            "pv_uci": self.pv_uci,
        }


def find_stockfish() -> str | None:
    p = os.environ.get("STOCKFISH_PATH")
    if p and os.path.isfile(p) and os.access(p, os.X_OK):
        return p
    return shutil.which("stockfish")


def evaluate(board: chess.Board) -> int:
    """Оценка в центрпаунах, с точки зрения стороны, которая ходит."""
    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUE[piece.piece_type]
        idx = sq if piece.color == chess.WHITE else chess.square_mirror(sq)
        val += PST[piece.piece_type][idx]
        score += val if piece.color == chess.WHITE else -val
    return score if board.turn == chess.WHITE else -score


def _negamax(board: chess.Board, depth: int, alpha: int, beta: int) -> int:
    if board.is_checkmate():
        return -MATE + (10 - depth)
    if board.is_stalemate() or board.is_insufficient_material() or board.is_repetition(3):
        return 0
    if depth <= 0:
        return evaluate(board)
    best = -INF
    for move in board.legal_moves:
        board.push(move)
        score = -_negamax(board, depth - 1, -beta, -alpha)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


class Engine:
    def __init__(self, path: str | None = None, depth: int = 18, timeout: int = 60):
        candidate = path or find_stockfish()
        if candidate and not (os.path.isfile(candidate) and os.access(candidate, os.X_OK)):
            candidate = None
        self.path = candidate
        self.depth = depth
        self.timeout = timeout

    @property
    def name(self) -> str:
        if self.path:
            return f"Stockfish ({self.path})"
        return "Встроенный минимакс"

    def analyse(self, board: chess.Board, n: int = 3, depth: int | None = None) -> list[Analysis]:
        depth = depth or self.depth
        if self.path:
            return self._analyse_stockfish(board, n, depth)
        # Встроенный минимакс не тянет глубокий поиск на телефоне.
        return self._analyse_builtin(board, n, min(depth, 3))

    def _analyse_builtin(self, board, n, depth) -> list[Analysis]:
        results = []
        for move in list(board.legal_moves):
            san = board.san(move)
            board.push(move)
            score = -_negamax(board, depth - 1, -INF, INF)
            board.pop()
            results.append(Analysis(move=move, san=san, score=score, pv=[san], pv_uci=[move.uci()]))
        results.sort(key=lambda a: -a.score)
        return results[:n]

    def _analyse_stockfish(self, board, n, depth) -> list[Analysis]:
        proc = subprocess.Popen(
            [self.path, "--nologo", "--no-batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        try:
            proc.stdin.write("setoption name MultiPV value %d\n" % max(n, 1))
            proc.stdin.write("position fen %s\n" % board.fen())
            proc.stdin.write("go depth %d\n" % depth)
            proc.stdin.flush()
            lines = []
            deadline = time.time() + self.timeout
            while time.time() < deadline:
                ready, _, _ = select.select([proc.stdout], [], [], 0.5)
                if not ready:
                    continue
                line = proc.stdout.readline()
                if not line:
                    break
                line = line.strip()
                lines.append(line)
                if line.startswith("bestmove"):
                    break
        finally:
            try:
                proc.stdin.write("quit\n")
                proc.stdin.flush()
            except Exception:
                pass
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

        infos: dict[int, tuple[str, int, list[str]]] = {}
        for line in lines:
            if " score " not in line or " pv " not in line:
                continue
            m = re.search(r"multipv (\d+)", line)
            idx = int(m.group(1)) if m else 1
            sm = re.search(r"score (cp|mate) (-?\d+)", line)
            pm = re.search(r" pv (.+)$", line)
            if not sm or not pm:
                continue
            infos[idx] = (sm.group(1), int(sm.group(2)), pm.group(1).split())

        results = []
        for idx in sorted(infos)[:n]:
            kind, value, uci_pv = infos[idx]
            temp = board.copy()
            sans = []
            for token in uci_pv[:12]:
                try:
                    mv = chess.Move.from_uci(token)
                    if mv not in temp.legal_moves:
                        break
                    sans.append(temp.san(mv))
                    temp.push(mv)
                except Exception:
                    break
            first = chess.Move.from_uci(uci_pv[0]) if uci_pv else None
            results.append(
                Analysis(
                    move=first,
                    san=sans[0] if sans else (uci_pv[0] if uci_pv else "?"),
                    kind=kind,
                    score=value,
                    pv=sans,
                    pv_uci=uci_pv[:12],
                )
            )
        if not results:
            return self._analyse_builtin(board, n, min(depth, 3))
        return results

    def mate_in(self, board: chess.Board, max_mate: int = 5) -> Analysis | None:
        """Ищет форсированный мат. Возвращает линию если найден."""
        depth = max(self.depth, max_mate * 6)
        for res in self.analyse(board, n=1, depth=depth):
            if res.kind == "mate" and res.score > 0 and res.score <= max_mate:
                return res
        return None
