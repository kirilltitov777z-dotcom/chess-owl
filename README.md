# chess-owl

Локальный шахматный помощник: подсказывает лучшие ходы, ищет форсированные маты,
умеет «сливать» Эло и разбирает PGN с пометкой неточностей/ошибок/зевков.

Работает с любым FEN — в том числе с позицией из разбора на chess.com.
Если установлен Stockfish — считает им, иначе fallback на встроенный минимакс.

## Клиент без терминала

`chess-owl.html` — один файл, открывается в любом браузере на телефоне, работает
офлайн и ставится на главный экран через «Добавить на главный экран».
Внутри: доска с ходы по тапу, ввод SAN/UCI, лучшие ходы, поиск мата, слив Эло,
разбор PGN. Больше ничего не нужно — ни Python, ни Stockfish, ни сети.

Исходники клиента: `app/engine.js` (движок) и `app/index.template.html` (UI).
Пересборка: `python3 app/build.py`.

## Установка

На телефоне (Termux):

```sh
pkg install python stockfish
pip install --break-system-packages -e .
chess-owl --version
```

На ПК / в CI:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

Stockfish необязателен. Если он не в PATH, укажи `--stockfish /path/to/stockfish`
или переменную `STOCKFISH_PATH`.

## Использование

Лучшие ходы из стартовой позиции:

```sh
chess-owl best -n 3
```

Позиция из FEN + сделанные ходы:

```sh
chess-owl best --fen "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 4 4" -n 3
```

Поиск мата:

```sh
chess-owl mate --fen "6k1/5ppp/8/8/8/8/5PPP/5RK1 w - - 0 1" --max 5
```

Статическая оценка:

```sh
chess-owl eval
```

Слив Эло (выбирает ход, сильнее всего ухудшающий твою позицию):

```sh
chess-owl tank --fen "..." -n 3
```

Разбор партии из PGN:

```sh
chess-owl watch game.pgn
cat game.pgn | chess-owl watch -
chess-owl watch game.pgn --json
```

Любая команда умеет `--json` для машинной обработки.

## Как пользоваться с chess.com

1. В разборе партии/анализе позиции скопируй FEN (кнопка «Поделиться» → FEN).
2. `chess-owl best --fen "..."`.
3. Для мата: `chess-owl mate --fen "..."`.
4. Для разбора своей партии экспортируй PGN из chess.com и гони `chess-owl watch`.

Практический нюанс: внешние движки в живых партиях chess.com детектируются и
ведут к бану аккаунта. Инструмент задуман для анализа и тренировки.

## GitHub Actions

- `.github/workflows/build.yml` — тесты, сборка архива с движком, выгрузка артефакта и релиз по тегу `v*`.
- `.github/workflows/analyze.yml` — ручной запуск (`workflow_dispatch`) с вводом FEN, результат пишется в Job Summary.
