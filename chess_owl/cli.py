"""CLI: chess-owl <команда> [опции]."""
from __future__ import annotations

import argparse
import json
import sys

import chess

from . import __version__
from .analyzer import board_from, best_moves, find_mate, format_report, static_eval
from .engine import Engine
from .tank import format_tank, tank_move, worst_moves
from .watcher import format_report as watch_report
from .watcher import watch_pgn


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="chess-owl",
        description="Анализ шахмат: лучшие ходы, маты, слив Эло, разбор партии",
    )
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--depth", type=int, default=18, help="глубина Stockfish (по умолчанию 18)")
    p.add_argument("--stockfish", help="путь к бинарнику Stockfish")
    p.add_argument("--json", action="store_true", help="вывод в JSON")

    sub = p.add_subparsers(dest="cmd", required=True)

    fen = argparse.ArgumentParser(add_help=False)
    fen.add_argument("--fen", help="FEN позиции (по умолчанию начальная)")
    fen.add_argument("--moves", help="ходы через пробел после FEN, UCI или SAN")

    b = sub.add_parser("best", parents=[fen], help="показать лучшие ходы")
    b.add_argument("-n", type=int, default=3, help="сколько ходов показать")

    m = sub.add_parser("mate", parents=[fen], help="найти форсированный мат")
    m.add_argument("--max", dest="max_mate", type=int, default=5, help="мат за N ходов максимум")

    e = sub.add_parser("eval", parents=[fen], help="статическая оценка позиции")

    t = sub.add_parser("tank", parents=[fen], help="слуть Эло: худший ход")
    t.add_argument("-n", type=int, default=1)

    w = sub.add_parser("watch", help="разобрать PGN и отметить ошибки")
    w.add_argument("pgn", help="путь к .pgn или сам текст PGN")
    w.add_argument("--watch-depth", type=int, default=10)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    engine = Engine(path=args.stockfish, depth=args.depth)

    if args.cmd == "watch":
        notes, meta = watch_pgn(args.pgn, engine, depth=args.watch_depth)
        if args.json:
            print(json.dumps({"meta": meta, "moves": [n.as_dict() for n in notes]}, ensure_ascii=False, indent=2))
        else:
            print(watch_report(notes, meta))
        return 0

    board = board_from(args.fen, args.moves)

    if args.cmd == "best":
        results = best_moves(board, engine, n=args.n)
        if args.json:
            print(json.dumps([r.as_dict() for r in results], ensure_ascii=False, indent=2))
        else:
            print(format_report(board, results, engine, top=args.n))
    elif args.cmd == "mate":
        res = find_mate(board, engine, max_mate=args.max_mate)
        if res is None:
            print(f"Форсированного мата за {args.max_mate} не найдено.")
        elif args.json:
            print(json.dumps(res.as_dict(), ensure_ascii=False, indent=2))
        else:
            print(f"Мат: {' '.join(res.pv)} — {res.label}")
    elif args.cmd == "eval":
        val = static_eval(board)
        print(json.dumps({"cp": val, "label": f"{val / 100:+.2f}"}) if args.json else f"{val / 100:+.2f}")
    elif args.cmd == "tank":
        moves = worst_moves(board, engine, n=args.n) if args.n > 1 else [tank_move(board, engine)]
        if args.json:
            print(json.dumps(
                [{"san": t.san, "uci": t.move.uci(), "score": t.own_score / 100, "drop": t.drop / 100} for t in moves],
                ensure_ascii=False, indent=2,
            ))
        else:
            print(format_tank(board, moves))
    return 0


if __name__ == "__main__":
    sys.exit(main())
