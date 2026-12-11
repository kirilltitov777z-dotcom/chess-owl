/* chess-owl — компактный шахматный движок на чистом JS. */
(function (root) {
  'use strict';

  var FILES = 'abcdefgh';
  var VALUES = { p: 100, n: 320, b: 330, r: 500, q: 900, k: 0 };
  var MATE = 100000;

  function sq(f, r) { return r * 8 + f; }
  function fileOf(i) { return i & 7; }
  function rankOf(i) { return i >> 3; }
  function name(i) { return FILES[fileOf(i)] + (rankOf(i) + 1); }
  function parseSq(s) { return sq(FILES.indexOf(s[0]), parseInt(s[1], 10) - 1); }
  function colorOf(p) { return p === p.toUpperCase() ? 'w' : 'b'; }
  function other(c) { return c === 'w' ? 'b' : 'w'; }
  function initialFen() { return 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'; }

  function parseFen(fen) {
    var parts = String(fen).trim().split(/\s+/);
    var board = new Array(64).fill(null);
    var rows = parts[0].split('/');
    if (rows.length !== 8) throw new Error('Плохой FEN: 8 рядов ожидалось');
    for (var r = 0; r < 8; r++) {
      var row = rows[r], f = 0;
      for (var j = 0; j < row.length; j++) {
        var ch = row[j];
        if (/\d/.test(ch)) { f += parseInt(ch, 10); continue; }
        if (!/^[prnbqkPRNBQK]$/.test(ch)) throw new Error('Плохой FEN: ' + ch);
        board[sq(f, 7 - r)] = ch;
        f++;
      }
      if (f !== 8) throw new Error('Плохой FEN: ряд ' + (8 - r));
    }
    return {
      board: board,
      turn: parts[1] === 'b' ? 'b' : 'w',
      castling: parts[2] && parts[2] !== '-' ? parts[2] : '',
      ep: parts[3] && parts[3] !== '-' ? parseSq(parts[3]) : -1,
      halfmove: parseInt(parts[4] || '0', 10) || 0,
      fullmove: parseInt(parts[5] || '1', 10) || 1
    };
  }

  function toFen(st) {
    var rows = [];
    for (var r = 7; r >= 0; r--) {
      var row = '', empty = 0;
      for (var f = 0; f < 8; f++) {
        var p = st.board[sq(f, r)];
        if (!p) { empty++; continue; }
        if (empty) { row += empty; empty = 0; }
        row += p;
      }
      if (empty) row += empty;
      rows.push(row);
    }
    return rows.join('/') + ' ' + st.turn + ' ' + (st.castling || '-') + ' ' +
      (st.ep >= 0 ? name(st.ep) : '-') + ' ' + st.halfmove + ' ' + st.fullmove;
  }

  function clone(st) {
    return {
      board: st.board.slice(), turn: st.turn, castling: st.castling,
      ep: st.ep, halfmove: st.halfmove, fullmove: st.fullmove
    };
  }

  function attacked(st, target, by) {
    var b = st.board, tf = fileOf(target), tr = rankOf(target);
    // пешки
    var pr = tr + (by === 'w' ? -1 : 1);
    for (var df = -1; df <= 1; df += 2) {
      var pf = tf + df;
      if (pf < 0 || pf > 7 || pr < 0 || pr > 7) continue;
      var p = b[sq(pf, pr)];
      if (p && colorOf(p) === by && p.toLowerCase() === 'p') return true;
    }
    // кони
    var ko = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
    for (var i = 0; i < ko.length; i++) {
      var f = tf + ko[i][0], r = tr + ko[i][1];
      if (f < 0 || f > 7 || r < 0 || r > 7) continue;
      var q = b[sq(f, r)];
      if (q && colorOf(q) === by && q.toLowerCase() === 'n') return true;
    }
    // король
    for (var df2 = -1; df2 <= 1; df2++) for (var dr2 = -1; dr2 <= 1; dr2++) {
      if (!df2 && !dr2) continue;
      var f2 = tf + df2, r2 = tr + dr2;
      if (f2 < 0 || f2 > 7 || r2 < 0 || r2 > 7) continue;
      var k = b[sq(f2, r2)];
      if (k && colorOf(k) === by && k.toLowerCase() === 'k') return true;
    }
    // ладьи, слоны, ферзи
    var dirs = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
    for (var d = 0; d < 8; d++) {
      var ff = tf + dirs[d][0], rr = tr + dirs[d][1];
      while (ff >= 0 && ff < 8 && rr >= 0 && rr < 8) {
        var x = b[sq(ff, rr)];
        if (x) {
          if (colorOf(x) === by) {
            var t = x.toLowerCase();
            if (d < 4 && (t === 'r' || t === 'q')) return true;
            if (d >= 4 && (t === 'b' || t === 'q')) return true;
          }
          break;
        }
        ff += dirs[d][0]; rr += dirs[d][1];
      }
    }
    return false;
  }

  function inCheck(st, color) {
    var k = st.board.indexOf(color === 'w' ? 'K' : 'k');
    return k >= 0 && attacked(st, k, other(color));
  }

  function pseudoMoves(st) {
    var moves = [], b = st.board, us = st.turn;
    function add(from, to, promo, flag) {
      moves.push({ from: from, to: to, promo: promo || null, flag: flag || '' });
    }
    for (var i = 0; i < 64; i++) {
      var p = b[i];
      if (!p || colorOf(p) !== us) continue;
      var t = p.toLowerCase(), f = fileOf(i), r = rankOf(i);
      if (t === 'p') {
        var dir = us === 'w' ? 1 : -1, nr = r + dir;
        if (nr >= 0 && nr < 8) {
          var to = sq(f, nr);
          if (!b[to]) {
            if (nr === 0 || nr === 7) { ['q', 'r', 'b', 'n'].forEach(function (x) { add(i, to, x); }); }
            else add(i, to);
            if (r === (us === 'w' ? 1 : 6)) {
              var to2 = sq(f, r + 2 * dir);
              if (!b[to2]) add(i, to2, null, 'double');
            }
          }
          for (var df = -1; df <= 1; df += 2) {
            var nf = f + df;
            if (nf < 0 || nf > 7) continue;
            var cap = sq(nf, nr);
            if (b[cap] && colorOf(b[cap]) !== us) {
              if (nr === 0 || nr === 7) { ['q', 'r', 'b', 'n'].forEach(function (x) { add(i, cap, x); }); }
              else add(i, cap);
            } else if (st.ep === cap) add(i, cap, null, 'ep');
          }
        }
      } else if (t === 'n') {
        [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]].forEach(function (o) {
          var nf = f + o[0], nr2 = r + o[1];
          if (nf < 0 || nf > 7 || nr2 < 0 || nr2 > 7) return;
          var to = sq(nf, nr2);
          if (!b[to] || colorOf(b[to]) !== us) add(i, to);
        });
      } else if (t === 'k') {
        [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]].forEach(function (o) {
          var nf = f + o[0], nr2 = r + o[1];
          if (nf < 0 || nf > 7 || nr2 < 0 || nr2 > 7) return;
          var to = sq(nf, nr2);
          if (!b[to] || colorOf(b[to]) !== us) add(i, to);
        });
        var opp = other(us), back = us === 'w' ? 0 : 56;
        if (i === back + 4 && !inCheck(st, us)) {
          if (st.castling.indexOf(us === 'w' ? 'K' : 'k') >= 0 &&
            !b[back + 5] && !b[back + 6] && b[back + 7] &&
            !attacked(st, back + 5, opp) && !attacked(st, back + 6, opp)) add(i, back + 6, null, 'castle');
          if (st.castling.indexOf(us === 'w' ? 'Q' : 'q') >= 0 &&
            !b[back + 1] && !b[back + 2] && !b[back + 3] && b[back] &&
            !attacked(st, back + 3, opp) && !attacked(st, back + 2, opp)) add(i, back + 2, null, 'castle');
        }
      } else {
        var dirs = t === 'b' ? [[1, 1], [1, -1], [-1, 1], [-1, -1]]
          : t === 'r' ? [[1, 0], [-1, 0], [0, 1], [0, -1]]
            : [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
        dirs.forEach(function (o) {
          var nf = f + o[0], nr2 = r + o[1];
          while (nf >= 0 && nf < 8 && nr2 >= 0 && nr2 < 8) {
            var to = sq(nf, nr2);
            if (b[to]) { if (colorOf(b[to]) !== us) add(i, to); break; }
            add(i, to);
            nf += o[0]; nr2 += o[1];
          }
        });
      }
    }
    return moves;
  }

  function make(st, m) {
    var n = clone(st), b = n.board, p = b[m.from], us = n.turn;
    var captured = b[m.to];
    if (m.flag === 'ep') captured = b[m.to + (us === 'w' ? -8 : 8)];
    b[m.from] = null;
    b[m.to] = m.promo ? (us === 'w' ? m.promo.toUpperCase() : m.promo) : p;
    if (m.flag === 'ep') b[m.to + (us === 'w' ? -8 : 8)] = null;
    if (m.flag === 'castle') {
      if (m.to === 6) { b[5] = b[7]; b[7] = null; }
      else if (m.to === 2) { b[3] = b[0]; b[0] = null; }
      else if (m.to === 62) { b[61] = b[63]; b[63] = null; }
      else if (m.to === 58) { b[59] = b[56]; b[56] = null; }
    }
    var t = p.toLowerCase();
    if (t === 'k') n.castling = us === 'w' ? n.castling.replace(/[KQ]/g, '') : n.castling.replace(/[kq]/g, '');
    if (m.from === 0 || m.to === 0) n.castling = n.castling.replace('Q', '');
    if (m.from === 7 || m.to === 7) n.castling = n.castling.replace('K', '');
    if (m.from === 56 || m.to === 56) n.castling = n.castling.replace('q', '');
    if (m.from === 63 || m.to === 63) n.castling = n.castling.replace('k', '');
    n.ep = (t === 'p' && Math.abs(m.to - m.from) === 16) ? (m.from + m.to) / 2 : -1;
    n.halfmove = (t === 'p' || captured) ? 0 : n.halfmove + 1;
    n.turn = other(us);
    if (n.turn === 'w') n.fullmove++;
    return n;
  }

  function legalMoves(st) {
    var out = [], us = st.turn, kingChar = us === 'w' ? 'K' : 'k';
    var moves = pseudoMoves(st);
    for (var i = 0; i < moves.length; i++) {
      var n = make(st, moves[i]);
      var k = n.board.indexOf(kingChar);
      if (k >= 0 && !attacked(n, k, n.turn)) out.push(moves[i]);
    }
    return out;
  }

  function sameMove(a, b) {
    return a.from === b.from && a.to === b.to && a.promo === b.promo && a.flag === b.flag;
  }

  function san(st, m) {
    if (m.flag === 'castle') return (m.to === 6 || m.to === 62) ? 'O-O' : 'O-O-O';
    var p = st.board[m.from], t = p.toLowerCase(), s = '';
    if (t === 'p') {
      if (fileOf(m.from) !== fileOf(m.to)) s += FILES[fileOf(m.from)] + 'x';
      s += name(m.to);
      if (m.promo) s += '=' + m.promo.toUpperCase();
    } else {
      s += t.toUpperCase();
      var same = legalMoves(st).filter(function (x) {
        return !sameMove(x, m) && st.board[x.from] === p && x.to === m.to;
      });
      if (same.length) {
        var fs = {}, rs = {};
        same.forEach(function (x) { fs[fileOf(x.from)] = 1; rs[rankOf(x.from)] = 1; });
        if (Object.keys(fs).length === 1) s += FILES[fileOf(m.from)];
        else if (Object.keys(rs).length === 1) s += String(rankOf(m.from) + 1);
        else s += name(m.from);
      }
      if (st.board[m.to]) s += 'x';
      s += name(m.to);
    }
    var n = make(st, m);
    if (inCheck(n, n.turn)) s += legalMoves(n).length ? '+' : '#';
    return s;
  }

  function evaluate(st) {
    var s = 0;
    for (var i = 0; i < 64; i++) {
      var p = st.board[i];
      if (!p) continue;
      var t = p.toLowerCase(), f = fileOf(i), r = rankOf(i);
      var adv = colorOf(p) === 'w' ? r : 7 - r;
      var center = (3.5 - Math.abs(f - 3.5)) + (3.5 - Math.abs(r - 3.5));
      var v = VALUES[t];
      if (t === 'p') v += adv * 6 + center * 2;
      else if (t === 'n' || t === 'b') v += center * 6;
      else if (t === 'r') v += adv * 2;
      else if (t === 'q') v += center * 2;
      s += colorOf(p) === 'w' ? v : -v;
    }
    return st.turn === 'w' ? s : -s;
  }

  function negamax(st, depth, alpha, beta) {
    var moves = legalMoves(st);
    if (!moves.length) return inCheck(st, st.turn) ? -MATE + (10 - depth) : 0;
    if (depth <= 0) return evaluate(st);
    var best = -Infinity;
    moves.sort(function (a, b) {
      var ca = st.board[a.to] ? 1 : 0, cb = st.board[b.to] ? 1 : 0;
      return cb - ca;
    });
    for (var i = 0; i < moves.length; i++) {
      var score = -negamax(make(st, moves[i]), depth - 1, -beta, -alpha);
      if (score > best) best = score;
      if (best > alpha) alpha = best;
      if (alpha >= beta) break;
    }
    return best;
  }

  function analyze(st, n, depth) {
    n = n || 3; depth = depth || 2;
    var moves = legalMoves(st), out = [];
    for (var i = 0; i < moves.length; i++) {
      var m = moves[i], after = make(st, m);
      var score = -negamax(after, depth - 1, -Infinity, Infinity);
      out.push({
        move: m, san: san(st, m), score: score,
        label: score >= MATE - 100 ? 'мат' : (score / 100).toFixed(2),
        pv: [san(st, m)], uci: name(m.from) + name(m.to) + (m.promo || '')
      });
    }
    out.sort(function (a, b) { return b.score - a.score; });
    return out.slice(0, n);
  }

  function tank(st, n, depth) {
    n = n || 1; depth = depth || 2;
    var moves = legalMoves(st), out = [];
    for (var i = 0; i < moves.length; i++) {
      var m = moves[i];
      var score = -negamax(make(st, m), depth - 1, -Infinity, Infinity);
      out.push({ move: m, san: san(st, m), score: score, uci: name(m.from) + name(m.to) + (m.promo || '') });
    }
    out.sort(function (a, b) { return a.score - b.score; });
    var best = out.length ? out[out.length - 1].score : 0;
    return out.slice(0, n).map(function (x) { x.drop = best - x.score; return x; });
  }

  function mateSearch(st, plies) {
    var attacker = st.turn, nodes = 0, LIMIT = 150000;
    function attack(s, left) {
      if (++nodes > LIMIT) return null;
      var moves = legalMoves(s);
      for (var i = 0; i < moves.length; i++) {
        var m = moves[i], ns = make(s, m), reply = legalMoves(ns);
        if (!reply.length && inCheck(ns, ns.turn)) return [san(s, m)];
        if (left > 1) {
          var line = defend(ns, left - 1);
          if (line) return [san(s, m)].concat(line);
        }
      }
      return null;
    }
    function defend(s, left) {
      if (++nodes > LIMIT) return null;
      var moves = legalMoves(s), best = null;
      for (var i = 0; i < moves.length; i++) {
        var m = moves[i], ns = make(s, m);
        var line = attack(ns, left - 1);
        if (!line) return null;
        var candidate = [san(s, m)].concat(line);
        if (!best || candidate.length > best.length) best = candidate;
      }
      return best;
    }
    var res = attack(st, plies);
    return res ? { side: attacker, line: res, plies: res.length } : null;
  }

  function findMove(st, token) {
    var t = token.replace(/^[\d]+\.{1,3}/, '').replace(/[0-9]+\.\.\./g, '')
      .replace(/[+#!?]/g, '').replace(/^0-0-0$/, 'O-O-O').replace(/^0-0$/, 'O-O').trim();
    if (!t) return null;
    var moves = legalMoves(st);
    for (var i = 0; i < moves.length; i++) {
      if (san(st, moves[i]).replace(/[+#]/g, '') === t) return moves[i];
      if (name(moves[i].from) + name(moves[i].to) + (moves[i].promo || '') === t.toLowerCase()) return moves[i];
    }
    return null;
  }

  function watch(pgn, depth) {
    depth = depth || 2;
    var st = parseFen(initialFen());
    var clean = pgn.replace(/\[[^\]]*\]/g, ' ')
      .replace(/\([^)]*\)/g, ' ')
      .replace(/\{[^}]*\}/g, ' ')
      .replace(/;.*$/gm, ' ')
      .replace(/^[\d]+\.{1,3}/gm, ' ')
      .replace(/(1-0|0-1|1\/2-1\/2|\*)/g, ' ')
      .replace(/\s+/g, ' ').trim();
    var tokens = clean.split(' '), notes = [];
    for (var i = 0; i < tokens.length; i++) {
      var m = findMove(st, tokens[i]);
      if (!m) continue;
      var mover = st.turn, before = evaluate(st), s0 = san(st, m);
      var ns = make(st, m);
      var after = -evaluate(ns);
      var loss = before - after;
      notes.push({
        ply: notes.length + 1, san: s0, side: mover === 'w' ? 'белые' : 'чёрные',
        before: before / 100, after: after / 100, loss: loss / 100,
        tag: loss >= 250 ? 'зевок' : loss >= 100 ? 'ошибка' : loss >= 30 ? 'неточность' : 'норма',
        fen: toFen(ns)
      });
      st = ns;
    }
    return { notes: notes, fen: toFen(st) };
  }

  var api = {
    initialFen: initialFen, parseFen: parseFen, toFen: toFen, clone: clone,
    make: make, legalMoves: legalMoves, san: san, inCheck: inCheck,
    attacked: attacked, evaluate: evaluate, analyze: analyze, tank: tank,
    mateSearch: mateSearch, findMove: findMove, watch: watch, name: name,
    fileOf: fileOf, rankOf: rankOf, FILES: FILES
  };
  root.Owl = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
