#!/usr/bin/env python3
"""
ChessBoard.py  –  Chess board logic (Python 3 port)
Original by John Eriksson - http://arainyday.se  (GPL)
Python 3 migration: replaced has_key() with 'in', print statements, integer division.
"""

from copy import deepcopy


class ChessBoard:
    # Color values
    WHITE   = 0
    BLACK   = 1
    NOCOLOR = -1

    # Promotion values
    QUEEN  = 1
    ROOK   = 2
    KNIGHT = 3
    BISHOP = 4

    # Reason values
    INVALID_MOVE          = 1
    INVALID_COLOR         = 2
    INVALID_FROM_LOCATION = 3
    INVALID_TO_LOCATION   = 4
    MUST_SET_PROMOTION    = 5
    GAME_IS_OVER          = 6
    AMBIGUOUS_MOVE        = 7

    # Result values
    NO_RESULT             = 0
    WHITE_WIN             = 1
    BLACK_WIN             = 2
    STALEMATE             = 3
    FIFTY_MOVES_RULE      = 4
    THREE_REPETITION_RULE = 5

    # Special moves
    NORMAL_MOVE       = 0
    EP_MOVE           = 1
    EP_CAPTURE_MOVE   = 2
    PROMOTION_MOVE    = 3
    KING_CASTLE_MOVE  = 4
    QUEEN_CASTLE_MOVE = 5

    # Text move output type
    AN  = 0   # g4-e3
    SAN = 1   # Bxe3
    LAN = 2   # Bg4xe3

    def __init__(self):
        self._game_result = 0
        self._reason      = 0
        self._turn        = self.WHITE
        self._white_king_castle  = True
        self._white_queen_castle = True
        self._black_king_castle  = True
        self._black_queen_castle = True
        self._board  = None
        self._ep     = [0, 0]
        self._fifty  = 0
        self._black_king_location = (0, 0)
        self._white_king_location = (0, 0)
        self._three_rep_stack  = []
        self._state_stack      = []
        self._state_stack_pointer = 0
        self._cur_move = [None, None, None, False, None, None, 0]
        self._moves    = []
        self._promotion_value = 0
        self.resetBoard()

    # ── Internal helpers ──────────────────────────────────────────────────────

    def state2str(self):
        b = ""
        for l in self._board:
            b += "%s%s%s%s%s%s%s%s" % (l[0], l[1], l[2], l[3], l[4], l[5], l[6], l[7])
        d = (b, self._turn,
             self._white_king_castle, self._white_queen_castle,
             self._black_king_castle, self._black_queen_castle,
             self._ep[0], self._ep[1], self._game_result, self._fifty)
        return "%s%d%d%d%d%d%d%d%d:%d" % d

    def loadCurState(self):
        s   = self._state_stack[self._state_stack_pointer - 1]
        b   = s[:64]
        v   = s[64:72]
        f   = int(s[73:])
        idx = 0
        for r in range(8):
            for c in range(8):
                self._board[r][c] = b[idx]
                idx += 1
        self._turn               = int(v[0])
        self._white_king_castle  = int(v[1])
        self._white_queen_castle = int(v[2])
        self._black_king_castle  = int(v[3])
        self._black_queen_castle = int(v[4])
        self._ep[0]              = int(v[5])
        self._ep[1]              = int(v[6])
        self._game_result        = int(v[7])
        self._fifty              = f

    def pushState(self):
        if self._state_stack_pointer != len(self._state_stack):
            self._state_stack    = self._state_stack[:self._state_stack_pointer]
            self._three_rep_stack = self._three_rep_stack[:self._state_stack_pointer]
            self._moves          = self._moves[:self._state_stack_pointer - 1]
        three_state = [
            self._white_king_castle, self._white_queen_castle,
            self._black_king_castle, self._black_queen_castle,
            deepcopy(self._board), deepcopy(self._ep)
        ]
        self._three_rep_stack.append(three_state)
        self._state_stack.append(self.state2str())
        self._state_stack_pointer = len(self._state_stack)

    def pushMove(self):
        self._moves.append(deepcopy(self._cur_move))

    def threeRepetitions(self):
        ts = self._three_rep_stack[:self._state_stack_pointer]
        if not ts:
            return False
        last = ts[-1]
        return ts.count(last) == 3

    def updateKingLocations(self):
        for y in range(8):
            for x in range(8):
                if self._board[y][x] == "K":
                    self._white_king_location = (x, y)
                if self._board[y][x] == "k":
                    self._black_king_location = (x, y)

    def setEP(self, epPos):
        self._ep[0], self._ep[1] = epPos

    def clearEP(self):
        self._ep[0] = self._ep[1] = 0

    def endGame(self, reason):
        self._game_result = reason

    def checkKingGuard(self, fromPos, moves, specialMoves=None):
        if specialMoves is None:
            specialMoves = {}
        result = []
        kx, ky = self._white_king_location if self._turn == self.WHITE else self._black_king_location
        fx, fy = fromPos
        fp = self._board[fy][fx]
        self._board[fy][fx] = "."
        if not self.isThreatened(kx, ky):
            self._board[fy][fx] = fp
            return moves
        for m in moves:
            tx, ty = m
            sp = None
            fp = self._board[fy][fx]
            tp = self._board[ty][tx]
            self._board[fy][fx] = "."
            self._board[ty][tx] = fp
            if m in specialMoves and specialMoves[m] == self.EP_CAPTURE_MOVE:
                sp = self._board[self._ep[1]][self._ep[0]]
                self._board[self._ep[1]][self._ep[0]] = "."
            if not self.isThreatened(kx, ky):
                result.append(m)
            if sp:
                self._board[self._ep[1]][self._ep[0]] = sp
            self._board[fy][fx] = fp
            self._board[ty][tx] = tp
        return result

    def isFree(self, x, y):
        return self._board[y][x] == '.'

    def getColor(self, x, y):
        if self._board[y][x] == '.':
            return self.NOCOLOR
        elif self._board[y][x].isupper():
            return self.WHITE
        else:
            return self.BLACK

    def isThreatened(self, lx, ly, player=None):
        if player is None:
            player = self._turn
        if player == self.WHITE:
            if lx < 7 and ly > 0 and self._board[ly - 1][lx + 1] == 'p':
                return True
            if lx > 0 and ly > 0 and self._board[ly - 1][lx - 1] == 'p':
                return True
        else:
            if lx < 7 and ly < 7 and self._board[ly + 1][lx + 1] == 'P':
                return True
            if lx > 0 and ly < 7 and self._board[ly + 1][lx - 1] == 'P':
                return True
        m = [(lx+1,ly+2),(lx+2,ly+1),(lx+2,ly-1),(lx+1,ly-2),
             (lx-1,ly+2),(lx-2,ly+1),(lx-1,ly-2),(lx-2,ly-1)]
        for p in m:
            if 0 <= p[0] <= 7 and 0 <= p[1] <= 7:
                if self._board[p[1]][p[0]] == "n" and player == self.WHITE:
                    return True
                if self._board[p[1]][p[0]] == "N" and player == self.BLACK:
                    return True
        dirs = [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)]
        for dx, dy in dirs:
            x, y, steps = lx, ly, 0
            while True:
                steps += 1
                x += dx; y += dy
                if not (0 <= x <= 7 and 0 <= y <= 7):
                    break
                if self.isFree(x, y):
                    continue
                if self.getColor(x, y) == player:
                    break
                p = self._board[y][x].upper()
                if p == 'K' and steps == 1:
                    return True
                if p == 'Q':
                    return True
                if p == 'R' and abs(dx) != abs(dy):
                    return True
                if p == 'B' and abs(dx) == abs(dy):
                    return True
                break
        return False

    def hasAnyValidMoves(self, player=None):
        if player is None:
            player = self._turn
        for y in range(8):
            for x in range(8):
                if self.getColor(x, y) == player:
                    if self.getValidMoves((x, y)):
                        return True
        return False

    def traceValidMoves(self, fromPos, dirs, maxSteps=8):
        moves = []
        for dx, dy in dirs:
            x, y = fromPos
            steps = 0
            while True:
                x += dx; y += dy
                if not (0 <= x <= 7 and 0 <= y <= 7):
                    break
                if self.isFree(x, y):
                    moves.append((x, y))
                elif self.getColor(x, y) != self._turn:
                    moves.append((x, y))
                    break
                else:
                    break
                steps += 1
                if steps == maxSteps:
                    break
        return moves

    def getValidQueenMoves(self, fromPos):
        moves = self.traceValidMoves(fromPos, [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)])
        return self.checkKingGuard(fromPos, moves)

    def getValidRookMoves(self, fromPos):
        moves = self.traceValidMoves(fromPos, [(1,0),(-1,0),(0,1),(0,-1)])
        return self.checkKingGuard(fromPos, moves)

    def getValidBishopMoves(self, fromPos):
        moves = self.traceValidMoves(fromPos, [(1,1),(-1,1),(1,-1),(-1,-1)])
        return self.checkKingGuard(fromPos, moves)

    def getValidPawnMoves(self, fromPos):
        moves = []
        specialMoves = {}
        fx, fy = fromPos
        if self._turn == self.WHITE:
            movedir = -1; startrow = 6; ocol = self.BLACK; eprow = 3
        else:
            movedir = 1; startrow = 1; ocol = self.WHITE; eprow = 4
        if self.isFree(fx, fy + movedir):
            moves.append((fx, fy + movedir))
            if fy == startrow and self.isFree(fx, fy + movedir * 2):
                moves.append((fx, fy + movedir * 2))
                specialMoves[(fx, fy + movedir * 2)] = self.EP_MOVE
        if fx < 7 and self.getColor(fx + 1, fy + movedir) == ocol:
            moves.append((fx + 1, fy + movedir))
        if fx > 0 and self.getColor(fx - 1, fy + movedir) == ocol:
            moves.append((fx - 1, fy + movedir))
        if fy == eprow and self._ep[1] != 0:
            if self._ep[0] == fx + 1:
                moves.append((fx + 1, fy + movedir))
                specialMoves[(fx + 1, fy + movedir)] = self.EP_CAPTURE_MOVE
            if self._ep[0] == fx - 1:
                moves.append((fx - 1, fy + movedir))
                specialMoves[(fx - 1, fy + movedir)] = self.EP_CAPTURE_MOVE
        moves = self.checkKingGuard(fromPos, moves, specialMoves)
        return (moves, specialMoves)

    def getValidKnightMoves(self, fromPos):
        fx, fy = fromPos
        m = [(fx+1,fy+2),(fx+2,fy+1),(fx+2,fy-1),(fx+1,fy-2),
             (fx-1,fy+2),(fx-2,fy+1),(fx-1,fy-2),(fx-2,fy-1)]
        moves = [p for p in m if 0 <= p[0] <= 7 and 0 <= p[1] <= 7 and self.getColor(p[0], p[1]) != self._turn]
        return self.checkKingGuard(fromPos, moves)

    def getValidKingMoves(self, fromPos):
        moves = []
        specialMoves = {}
        if self._turn == self.WHITE:
            c_row = 7; c_king = self._white_king_castle; c_queen = self._white_queen_castle; k = "K"
        else:
            c_row = 0; c_king = self._black_king_castle; c_queen = self._black_queen_castle; k = "k"
        t_moves = self.traceValidMoves(fromPos, [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)], 1)
        self._board[fromPos[1]][fromPos[0]] = '.'
        for m in t_moves:
            if not self.isThreatened(m[0], m[1]):
                moves.append(m)
        if c_king and self.isFree(5, c_row) and self.isFree(6, c_row) and self._board[c_row][7].upper() == 'R':
            if not self.isThreatened(4, c_row) and not self.isThreatened(5, c_row) and not self.isThreatened(6, c_row):
                moves.append((6, c_row))
                specialMoves[(6, c_row)] = self.KING_CASTLE_MOVE
        if c_queen and self.isFree(3, c_row) and self.isFree(2, c_row) and self.isFree(1, c_row) and self._board[c_row][0].upper() == 'R':
            if not self.isThreatened(4, c_row) and not self.isThreatened(3, c_row) and not self.isThreatened(2, c_row):
                moves.append((2, c_row))
                specialMoves[(2, c_row)] = self.QUEEN_CASTLE_MOVE
        self._board[fromPos[1]][fromPos[0]] = k
        return (moves, specialMoves)

    def movePawn(self, fromPos, toPos):
        moves, specialMoves = self.getValidPawnMoves(fromPos)
        if toPos not in moves:
            return False
        t = specialMoves.get(toPos, 0)
        if t == self.EP_CAPTURE_MOVE:
            self._board[self._ep[1]][self._ep[0]] = '.'
            self._cur_move[3] = True
            self._cur_move[6] = self.EP_CAPTURE_MOVE
        pv = self._promotion_value
        if self._turn == self.WHITE and toPos[1] == 0:
            if pv == 0:
                self._reason = self.MUST_SET_PROMOTION
                return False
            p = ['Q', 'R', 'N', 'B'][pv - 1]
            self._cur_move[4] = p
            self._cur_move[6] = self.PROMOTION_MOVE
        elif self._turn == self.BLACK and toPos[1] == 7:
            if pv == 0:
                self._reason = self.MUST_SET_PROMOTION
                return False
            p = ['q', 'r', 'n', 'b'][pv - 1]
            self._cur_move[4] = p
            self._cur_move[6] = self.PROMOTION_MOVE
        else:
            p = self._board[fromPos[1]][fromPos[0]]
            if t == self.EP_MOVE:
                self.setEP(toPos)
                self._cur_move[6] = self.EP_MOVE
            else:
                self.clearEP()
        if self._board[toPos[1]][toPos[0]] != '.':
            self._cur_move[3] = True
        self._board[toPos[1]][toPos[0]] = p
        self._board[fromPos[1]][fromPos[0]] = "."
        self._fifty = 0
        return True

    def moveKnight(self, fromPos, toPos):
        if toPos not in self.getValidKnightMoves(fromPos):
            return False
        self.clearEP()
        if self._board[toPos[1]][toPos[0]] == ".":
            self._fifty += 1
        else:
            self._fifty = 0
            self._cur_move[3] = True
        self._board[toPos[1]][toPos[0]] = self._board[fromPos[1]][fromPos[0]]
        self._board[fromPos[1]][fromPos[0]] = "."
        return True

    def moveKing(self, fromPos, toPos):
        if self._turn == self.WHITE:
            c_row = 7; k = "K"; r = "R"
        else:
            c_row = 0; k = "k"; r = "r"
        moves, specialMoves = self.getValidKingMoves(fromPos)
        t = specialMoves.get(toPos, 0)
        if toPos not in moves:
            return False
        self.clearEP()
        if self._turn == self.WHITE:
            self._white_king_castle = self._white_queen_castle = False
        else:
            self._black_king_castle = self._black_queen_castle = False
        if t == self.KING_CASTLE_MOVE:
            self._fifty += 1
            self._board[c_row][4] = "."; self._board[c_row][6] = k
            self._board[c_row][7] = "."; self._board[c_row][5] = r
            self._cur_move[6] = self.KING_CASTLE_MOVE
        elif t == self.QUEEN_CASTLE_MOVE:
            self._fifty += 1
            self._board[c_row][4] = "."; self._board[c_row][2] = k
            self._board[c_row][0] = "."; self._board[c_row][3] = r
            self._cur_move[6] = self.QUEEN_CASTLE_MOVE
        else:
            if self._board[toPos[1]][toPos[0]] == ".":
                self._fifty += 1
            else:
                self._fifty = 0
                self._cur_move[3] = True
            self._board[toPos[1]][toPos[0]] = self._board[fromPos[1]][fromPos[0]]
            self._board[fromPos[1]][fromPos[0]] = "."
        self.updateKingLocations()
        return True

    def moveQueen(self, fromPos, toPos):
        if toPos not in self.getValidQueenMoves(fromPos):
            return False
        self.clearEP()
        if self._board[toPos[1]][toPos[0]] == ".":
            self._fifty += 1
        else:
            self._fifty = 0; self._cur_move[3] = True
        self._board[toPos[1]][toPos[0]] = self._board[fromPos[1]][fromPos[0]]
        self._board[fromPos[1]][fromPos[0]] = "."
        return True

    def moveBishop(self, fromPos, toPos):
        if toPos not in self.getValidBishopMoves(fromPos):
            return False
        self.clearEP()
        if self._board[toPos[1]][toPos[0]] == ".":
            self._fifty += 1
        else:
            self._fifty = 0; self._cur_move[3] = True
        self._board[toPos[1]][toPos[0]] = self._board[fromPos[1]][fromPos[0]]
        self._board[fromPos[1]][fromPos[0]] = "."
        return True

    def moveRook(self, fromPos, toPos):
        if toPos not in self.getValidRookMoves(fromPos):
            return False
        fx, fy = fromPos
        if self._turn == self.WHITE:
            if fx == 0: self._white_queen_castle = False
            if fx == 7: self._white_king_castle  = False
        else:
            if fx == 0: self._black_queen_castle = False
            if fx == 7: self._black_king_castle  = False
        self.clearEP()
        if self._board[toPos[1]][toPos[0]] == ".":
            self._fifty += 1
        else:
            self._fifty = 0; self._cur_move[3] = True
        self._board[toPos[1]][toPos[0]] = self._board[fromPos[1]][fromPos[0]]
        self._board[fromPos[1]][fromPos[0]] = "."
        return True

    def _parseTextMove(self, txt):
        txt = txt.strip()
        promotion = None
        dest_x = dest_y = 0
        h_piece = "P"; h_rank = -1; h_file = -1
        if txt == "O-O":
            return (None, 4, 7, 6, 7, None) if self._turn == 0 else (None, 4, 0, 6, 0, None)
        if txt == "O-O-O":
            return (None, 4, 7, 2, 7, None) if self._turn == 0 else (None, 4, 0, 2, 0, None)
        files = {"a":0,"b":1,"c":2,"d":3,"e":4,"f":5,"g":6,"h":7}
        ranks = {"8":0,"7":1,"6":2,"5":3,"4":4,"3":5,"2":6,"1":7}
        t = [ch for ch in txt if ch in "KQRNBabcdefgh12345678"]
        if len(t) < 2:
            return None
        if t[-1] in ('Q','R','N','B'):
            promotion = {'Q':1,'R':2,'N':3,'B':4}[t.pop()]
        if len(t) < 2:
            return None
        if t[-2] not in files or t[-1] not in ranks:
            return None
        dest_x = files[t[-2]]; dest_y = ranks[t[-1]]
        t = t[:-2]
        for h in t:
            if h in ('K','Q','R','N','B','P'):
                h_piece = h
            elif h in ('a','b','c','d','e','f','g','h'):
                h_file = files[h]
            elif h in ('1','2','3','4','5','6','7','8'):
                h_rank = ranks[h]
        if h_rank > -1 and h_file > -1:
            h_piece = None
        return (h_piece, h_file, h_rank, dest_x, dest_y, promotion)

    def _formatTextMove(self, move, fmt):
        piece, fpos, tpos, take, promo, check, special = move
        fpos = tuple(fpos); tpos = tuple(tpos)
        files = "abcdefgh"; ranks = "87654321"
        if fmt == self.AN:
            return "%s%s%s%s" % (files[fpos[0]], ranks[fpos[1]], files[tpos[0]], ranks[tpos[1]])
        elif fmt == self.LAN:
            if special == self.KING_CASTLE_MOVE:  return "O-O"
            if special == self.QUEEN_CASTLE_MOVE: return "O-O-O"
            tc = "x" if take else "-"
            pt = ("=%s" % promo) if promo else ""
            p  = "" if piece == "P" else piece
            ck = check if check else ""
            return "%s%s%s%s%s%s%s%s" % (p, files[fpos[0]], ranks[fpos[1]], tc, files[tpos[0]], ranks[tpos[1]], pt, ck)
        elif fmt == self.SAN:
            if special == self.KING_CASTLE_MOVE:  return "O-O"
            if special == self.QUEEN_CASTLE_MOVE: return "O-O-O"
            tc = "x" if take else ""
            pt = ("=%s" % promo.upper()) if promo else ""
            p  = self._board[fpos[1]][fpos[0]] if self._turn == self.BLACK else piece
            if piece == "P": piece = ""
            ck = check if check else ""
            fx, fy = fpos
            hint_f = hint_r = ""
            for y in range(8):
                for x in range(8):
                    if self._board[y][x] == p:
                        if x == fx and y == fy: continue
                        if tpos in self.getValidMoves((x, y)):
                            hint_r = ranks[fy] if fx == x else ""
                            hint_f = files[fx] if fx != x else hint_f
            if piece == "" and take:
                hint_f = files[fx]
            return "%s%s%s%s%s%s%s%s" % (piece, hint_f, hint_r, tc, files[tpos[0]], ranks[tpos[1]], pt, ck)
        return ""

    # ── PUBLIC METHODS ─────────────────────────────────────────────────────────

    def resetBoard(self):
        self._board = [
            ['r','n','b','q','k','b','n','r'],
            ['p']*8,
            ['.']*8, ['.']*8, ['.']*8, ['.']*8,
            ['P']*8,
            ['R','N','B','Q','K','B','N','R']
        ]
        self._turn = self.WHITE
        self._white_king_castle = self._white_queen_castle = True
        self._black_king_castle = self._black_queen_castle = True
        self._ep = [0, 0]; self._fifty = 0
        self._three_rep_stack = []; self._state_stack = []
        self._moves = []; self._reason = 0; self._game_result = 0
        self._state_stack_pointer = 0
        self.pushState()
        self.updateKingLocations()

    def setFEN(self, fen):
        self._three_rep_stack = []; self._state_stack = []
        self._moves = []; self._reason = 0; self._game_result = 0
        fparts = fen.split()
        newstate = ""
        for c in fparts[0]:
            if c in "kqrnbpKQRNBP": newstate += c
            elif c in "12345678":   newstate += '.' * int(c)
        newstate += str("wb".index(fparts[1]))
        for p in "KQkq":
            newstate += "1" if p in fparts[2] else "0"
        if len(fparts[3]) == 2:
            newstate += str("abcdefgh".index(fparts[3][0].lower()))
            newstate += str("87654321".index(fparts[3][1]))
        else:
            newstate += "00"
        newstate += "0"
        newstate += ":%s" % fparts[4]
        self._state_stack.append(newstate)
        self._state_stack_pointer = 1
        self.loadCurState()
        three_state = [self._white_king_castle, self._white_queen_castle,
                       self._black_king_castle, self._black_queen_castle,
                       deepcopy(self._board), deepcopy(self._ep)]
        self._three_rep_stack.append(three_state)
        self.updateKingLocations()

    def getFEN(self):
        s = self._state_stack[self._state_stack_pointer - 1]
        b = s[:64]; v = s[64:72]; fifty = s[73:]
        rows = []
        for i in range(8):
            row = b[i*8:(i+1)*8]
            cnt = 0; res = ""
            for c in row:
                if c == ".": cnt += 1
                else:
                    if cnt: res += str(cnt); cnt = 0
                    res += c
            if cnt: res += str(cnt)
            rows.append(res)
        board = "/".join(rows)
        turn = ["w","b"][int(v[0])]
        kq = ("K" if int(v[1]) else "") + ("Q" if int(v[2]) else "") + \
             ("k" if int(v[3]) else "") + ("q" if int(v[4]) else "") or "-"
        x = int(v[5]); y = int(v[6])
        ep = "-"
        if not (x == 0 and y == 0):
            if turn == "b" and (self._board[y][x-1] == 'p' or self._board[y][x+1] == 'p'):
                ep = "%s%s" % ("abcdefgh"[x], "87654321"[y+1])
            elif turn == "w" and (self._board[y][x-1] == 'P' or self._board[y][x+1] == 'P'):
                ep = "%s%s" % ("abcdefgh"[x], "87654321"[y-1])
        move = (self._state_stack_pointer + 1) // 2
        return "%s %s %s %s %s %d" % (board, turn, kq, ep, fifty, move)

    def getMoveCount(self):
        return len(self._state_stack) - 1

    def getCurrentMove(self):
        return self._state_stack_pointer - 1

    def gotoMove(self, move):
        move += 1
        if not (1 <= move <= len(self._state_stack)):
            return False
        self._state_stack_pointer = move
        self.loadCurState()

    def gotoFirst(self):
        self._state_stack_pointer = 1
        self.loadCurState()

    def gotoLast(self):
        self._state_stack_pointer = len(self._state_stack)
        self.loadCurState()

    def undo(self):
        if self._state_stack_pointer <= 1:
            return False
        self._state_stack_pointer -= 1
        self.loadCurState()
        return True

    def redo(self):
        if self._state_stack_pointer == len(self._state_stack):
            return False
        self._state_stack_pointer += 1
        self.loadCurState()
        return True

    def setPromotion(self, promotion):
        self._promotion_value = promotion

    def getPromotion(self):
        return self._promotion_value

    def isCheck(self):
        kx, ky = self._white_king_location if self._turn == self.WHITE else self._black_king_location
        return self.isThreatened(kx, ky, self._turn)

    def isGameOver(self):
        return bool(self._game_result)

    def getGameResult(self):
        return self._game_result

    def getBoard(self):
        return deepcopy(self._board)

    def getTurn(self):
        return self._turn

    def getReason(self):
        return self._reason

    def getValidMoves(self, location):
        if self._game_result:
            return []
        x, y = location
        if not (0 <= x <= 7 and 0 <= y <= 7):
            return []
        self.updateKingLocations()
        if self.getColor(x, y) != self._turn:
            return []
        p = self._board[y][x].upper()
        if   p == 'P': m, s = self.getValidPawnMoves(location); return m
        elif p == 'R': return self.getValidRookMoves(location)
        elif p == 'B': return self.getValidBishopMoves(location)
        elif p == 'Q': return self.getValidQueenMoves(location)
        elif p == 'K': m, s = self.getValidKingMoves(location); return m
        elif p == 'N': return self.getValidKnightMoves(location)
        return []

    def addMove(self, fromPos, toPos):
        self._reason = 0
        self._cur_move = [None, None, None, False, None, None, self.NORMAL_MOVE]
        if self._game_result:
            self._reason = self.GAME_IS_OVER
            return False
        self.updateKingLocations()
        fx, fy = fromPos; tx, ty = toPos
        self._cur_move[1] = fromPos; self._cur_move[2] = toPos
        if not (0 <= fx <= 7 and 0 <= fy <= 7):
            self._reason = self.INVALID_FROM_LOCATION; return False
        if not (0 <= tx <= 7 and 0 <= ty <= 7):
            self._reason = self.INVALID_TO_LOCATION;   return False
        if fx == tx and fy == ty:
            self._reason = self.INVALID_TO_LOCATION;   return False
        if self.isFree(fx, fy):
            self._reason = self.INVALID_FROM_LOCATION; return False
        if self.getColor(fx, fy) != self._turn:
            self._reason = self.INVALID_COLOR;         return False
        p = self._board[fy][fx].upper()
        self._cur_move[0] = p
        handlers = {'P': self.movePawn, 'R': self.moveRook, 'B': self.moveBishop,
                    'Q': self.moveQueen, 'K': self.moveKing, 'N': self.moveKnight}
        if p not in handlers or not handlers[p]((fx,fy),(tx,ty)):
            if not self._reason: self._reason = self.INVALID_MOVE
            return False
        self._turn = self.BLACK if self._turn == self.WHITE else self.WHITE
        if self.isCheck():
            self._cur_move[5] = "+"
            if not self.hasAnyValidMoves():
                self._cur_move[5] = "#"
                self.endGame(self.BLACK_WIN if self._turn == self.WHITE else self.WHITE_WIN)
        else:
            if not self.hasAnyValidMoves():
                self.endGame(self.STALEMATE)
            elif self._fifty == 100:
                self.endGame(self.FIFTY_MOVES_RULE)
            elif self.threeRepetitions():
                self.endGame(self.THREE_REPETITION_RULE)
        self.pushState(); self.pushMove()
        return True

    def addTextMove(self, txt):
        res = self._parseTextMove(txt)
        if not res:
            self._reason = self.INVALID_MOVE
            return False
        piece, fx, fy, tx, ty, promo = res
        if promo:
            self.setPromotion(promo)
        if not piece:
            return self.addMove((fx, fy), (tx, ty))
        if self._turn == self.BLACK:
            piece = piece.lower()
        move_from = move_to = None
        found_move = False
        for y in range(8):
            for x in range(8):
                if self._board[y][x] == piece:
                    if fx > -1 and fx != x: continue
                    if fy > -1 and fy != y: continue
                    for m in self.getValidMoves((x, y)):
                        if m[0] == tx and m[1] == ty:
                            if found_move:
                                self._reason = self.AMBIGUOUS_MOVE
                                return False
                            found_move = True
                            move_from = (x, y); move_to = (tx, ty)
        if found_move:
            return self.addMove(move_from, move_to)
        self._reason = self.INVALID_MOVE
        return False

    def getLastMoveType(self):
        if self._state_stack_pointer <= 1:
            return -1
        self.undo()
        res = self._moves[self._state_stack_pointer - 1][6]
        self.redo()
        return res

    def getLastMove(self):
        if self._state_stack_pointer <= 1:
            return None
        self.undo()
        move = self._moves[self._state_stack_pointer - 1]
        res  = (move[1], move[2])
        self.redo()
        return res

    def getAllTextMoves(self, fmt=1):
        if self._state_stack_pointer <= 1:
            return None
        res   = []
        point = self._state_stack_pointer
        self.gotoFirst()
        while True:
            move = self._moves[self._state_stack_pointer - 1]
            res.append(self._formatTextMove(move, fmt))
            if self._state_stack_pointer >= len(self._state_stack) - 1:
                break
            self.redo()
        self._state_stack_pointer = point
        self.loadCurState()
        return res

    def getLastTextMove(self, fmt=1):
        if self._state_stack_pointer <= 1:
            return None
        self.undo()
        move = self._moves[self._state_stack_pointer - 1]
        res  = self._formatTextMove(move, fmt)
        self.redo()
        return res

    def printBoard(self):
        print(" +----------------+")
        rank = 8
        for l in self._board:
            print("%d | %s %s %s %s %s %s %s %s |" % (rank, *l))
            rank -= 1
        print(" +----------------+")
        print("   A B C D E F G H")
