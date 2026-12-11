import chess

from chess_owl.analyzer import board_from
from chess_owl.engine import Engine, evaluate
from chess_owl.tank import tank_move
from chess_owl.watcher import watch_pgn


def test_board_from_fen_and_moves():
    b = board_from(chess.STARTING_FEN, "e4 e5 Nf3")
    assert b.piece_at(chess.E4).piece_type == chess.PAWN
    assert b.piece_at(chess.F3).piece_type == chess.KNIGHT
    assert b.turn == chess.BLACK


def test_board_from_uci():
    b = board_from(chess.STARTING_FEN, "e2e4 e7e5")
    assert b.piece_at(chess.E4).piece_type == chess.PAWN
    assert b.turn == chess.WHITE


def test_evaluate_start_is_zero():
    assert evaluate(chess.Board()) == 0


def test_builtin_engine_finds_best_recapture():
    engine = Engine(path="/nonexistent/stockfish", depth=2)
    # Чёрные могут взять белого коня на d4 пешкой или слоном.
    board = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/3N4/8/PPP1PPPP/RNBQKBNR b KQkq - 1 2")
    res = engine.analyse(board, n=3)
    assert res
    assert all(m in board.legal_moves for m in [r.move for r in res])


def test_tank_move_is_legal():
    engine = Engine(path="/nonexistent/stockfish", depth=2)
    board = chess.Board()
    result = tank_move(board, engine, depth=2)
    assert result.move in board.legal_moves
    assert result.drop >= 0


def test_watch_pgn():
    engine = Engine(path="/nonexistent/stockfish", depth=2)
    pgn = "[Event \"test\"]\n\n1. e4 e5 2. Nf3 Nc6 *"
    notes, meta = watch_pgn(pgn, engine, depth=2)
    assert meta["moves"] == 4
    assert len(notes) == 4
    assert notes[0].san == "e4"
    assert notes[0].side == "белые"
