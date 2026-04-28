import tkinter as tk
from tkinter import simpledialog, messagebox
import copy
import random
import time
import json

# ----------------------------
# Clases de lógica del ajedrez
# ----------------------------

class Piece:
    PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 'P', 'N', 'B', 'R', 'Q', 'K'
    WHITE, BLACK = 'w', 'b'

    def __init__(self, kind, color):
        self.kind = kind
        self.color = color
        self.moved = False

    def __repr__(self):
        return f"{self.color}{self.kind}"

class Move:
    def __init__(self, start, end, piece, captured=None, promotion=None, en_passant=False, castling=False):
        self.start = start
        self.end = end
        self.piece = piece
        self.captured = captured
        self.promotion = promotion
        self.en_passant = en_passant
        self.castling = castling

class Board:
    def __init__(self):
        self.grid = [[None]*8 for _ in range(8)]
        self.turn = Piece.WHITE
        self.halfmove_clock = 0
        self.fullmove_number = 1
        self.history = []
        self.setup()

    def setup(self):
        # Setup pawns
        for i in range(8):
            self.grid[1][i] = Piece(Piece.PAWN, Piece.BLACK)
            self.grid[6][i] = Piece(Piece.PAWN, Piece.WHITE)
        # Setup other pieces
        placement = [Piece.ROOK, Piece.KNIGHT, Piece.BISHOP, Piece.QUEEN, Piece.KING, Piece.BISHOP, Piece.KNIGHT, Piece.ROOK]
        for i, p in enumerate(placement):
            self.grid[0][i] = Piece(p, Piece.BLACK)
            self.grid[7][i] = Piece(p, Piece.WHITE)

    def in_bounds(self, x, y):
        return 0 <= x < 8 and 0 <= y < 8

    def copy(self):
        new_board = Board.__new__(Board)
        new_board.grid = [[self.grid[r][c] if self.grid[r][c] is None else copy.deepcopy(self.grid[r][c]) for c in range(8)] for r in range(8)]
        new_board.turn = self.turn
        new_board.halfmove_clock = self.halfmove_clock
        new_board.fullmove_number = self.fullmove_number
        new_board.history = copy.deepcopy(self.history)
        return new_board

    def is_attacked(self, square, color):
        x, y = square
        for r in range(8):
            for c in range(8):
                p = self.grid[r][c]
                if p and p.color != color:
                    moves = Engine.legal_moves_for_piece(self, (r,c), validate_check=False)
                    if square in [m.end for m in moves]:
                        return True
        return False

    def find_king(self, color):
        for r in range(8):
            for c in range(8):
                p = self.grid[r][c]
                if p and p.color == color and p.kind == Piece.KING:
                    return (r,c)
        return None

class Engine:
    @staticmethod
    def legal_moves(board):
        moves = []
        for r in range(8):
            for c in range(8):
                piece = board.grid[r][c]
                if piece and piece.color == board.turn:
                    moves.extend(Engine.legal_moves_for_piece(board, (r,c)))
        return moves

    @staticmethod
    def legal_moves_for_piece(board, pos, validate_check=True):
        r, c = pos
        piece = board.grid[r][c]
        moves = []
        if not piece:
            return moves
        directions = []
        if piece.kind == Piece.PAWN:
            dir = -1 if piece.color == Piece.WHITE else 1
            # forward
            if board.in_bounds(r+dir, c) and not board.grid[r+dir][c]:
                moves.append(Move((r,c),(r+dir,c),piece))
                if not piece.moved and not board.grid[r+2*dir][c]:
                    moves.append(Move((r,c),(r+2*dir,c),piece))
            # captures
            for dc in [-1,1]:
                if board.in_bounds(r+dir, c+dc):
                    target = board.grid[r+dir][c+dc]
                    if target and target.color != piece.color:
                        moves.append(Move((r,c),(r+dir,c+dc),piece,captured=target))
                    # en passant
                    if board.history:
                        last = board.history[-1]
                        if last.piece.kind == Piece.PAWN and abs(last.start[0]-last.end[0])==2 and last.end==(r,c+dc):
                            moves.append(Move((r,c),(r+dir,c+dc),piece,captured=last.piece,en_passant=True))
            # promotion
            final_rank = 0 if piece.color == Piece.WHITE else 7
            promo_moves = []
            for m in moves:
                if m.end[0]==final_rank:
                    for k in [Piece.QUEEN, Piece.ROOK, Piece.BISHOP, Piece.KNIGHT]:
                        promo_moves.append(Move(m.start,m.end,m.piece,captured=m.captured,promotion=k,en_passant=m.en_passant))
            if promo_moves:
                moves = promo_moves
        elif piece.kind == Piece.KNIGHT:
            for dr, dc in [(-2,-1),(-2,1),(-1,-2),(-1,2),(1,-2),(1,2),(2,-1),(2,1)]:
                nr, nc = r+dr, c+dc
                if board.in_bounds(nr,nc):
                    target = board.grid[nr][nc]
                    if not target or target.color != piece.color:
                        moves.append(Move((r,c),(nr,nc),piece,captured=target))
        elif piece.kind == Piece.BISHOP:
            directions = [(-1,-1),(-1,1),(1,-1),(1,1)]
        elif piece.kind == Piece.ROOK:
            directions = [(-1,0),(1,0),(0,-1),(0,1)]
        elif piece.kind == Piece.QUEEN:
            directions = [(-1,-1),(-1,1),(1,-1),(1,1),(-1,0),(1,0),(0,-1),(0,1)]
        elif piece.kind == Piece.KING:
            for dr in [-1,0,1]:
                for dc in [-1,0,1]:
                    if dr==0 and dc==0: continue
                    nr, nc = r+dr, c+dc
                    if board.in_bounds(nr,nc):
                        target = board.grid[nr][nc]
                        if not target or target.color != piece.color:
                            moves.append(Move((r,c),(nr,nc),piece,captured=target))
            # castling
            if not piece.moved:
                for side in ['king','queen']:
                    if Engine.can_castle(board, piece.color, side):
                        if side=='king':
                            moves.append(Move((r,c),(r,c+2),piece,castling=True))
                        else:
                            moves.append(Move((r,c),(r,c-2),piece,castling=True))
        # sliding pieces
        for dr, dc in directions:
            nr, nc = r+dr, c+dc
            while board.in_bounds(nr,nc):
                target = board.grid[nr][nc]
                if not target:
                    moves.append(Move((r,c),(nr,nc),piece))
                elif target.color != piece.color:
                    moves.append(Move((r,c),(nr,nc),piece,captured=target))
                    break
                else:
                    break
                nr += dr
                nc += dc
        # filter illegal moves
        if validate_check:
            legal = []
            for m in moves:
                temp = board.copy()
                Engine.make_move(temp,m)
                if not Engine.is_in_check(temp,piece.color):
                    legal.append(m)
            moves = legal
        return moves

    @staticmethod
    def make_move(board, move):
        sr, sc = move.start
        er, ec = move.end
        piece = board.grid[sr][sc]
        board.grid[er][ec] = piece
        board.grid[sr][sc] = None
        if move.promotion:
            board.grid[er][ec] = Piece(move.promotion,piece.color)
        piece.moved = True
        if move.en_passant:
            board.grid[sr][ec] = None
        if move.castling:
            if ec>sc:
                rook = board.grid[sr][7]
                board.grid[sr][5]=rook
                board.grid[sr][7]=None
                rook.moved=True
            else:
                rook = board.grid[sr][0]
                board.grid[sr][3]=rook
                board.grid[sr][0]=None
                rook.moved=True
        board.turn = Piece.BLACK if board.turn==Piece.WHITE else Piece.WHITE
        board.history.append(move)
        board.halfmove_clock = board.halfmove_clock+1 if not move.piece.kind==Piece.PAWN and not move.captured else 0
        if board.turn==Piece.WHITE:
            board.fullmove_number +=1

    @staticmethod
    def is_in_check(board, color):
        king_pos = board.find_king(color)
        return board.is_attacked(king_pos,color)

    @staticmethod
    def game_status(board):
        moves = Engine.legal_moves(board)
        if not moves:
            if Engine.is_in_check(board,board.turn):
                return 'checkmate'
            else:
                return 'stalemate'
        # 50 moves or triple repetition
        if board.halfmove_clock>=100:
            return '50-move rule'
        reps = sum(1 for h in board.history if h==board.history[-1])
        if reps>=3:
            return 'threefold repetition'
        return 'ongoing'

class AI:
    PIECE_VALUES = {Piece.PAWN:100, Piece.KNIGHT:320, Piece.BISHOP:330, Piece.ROOK:500, Piece.QUEEN:900, Piece.KING:20000}
    PIECE_SQUARE_TABLES = {
        Piece.PAWN:[[0]*8 for _ in range(8)],
        Piece.KNIGHT:[[0]*8 for _ in range(8)],
        Piece.BISHOP:[[0]*8 for _ in range(8)],
        Piece.ROOK:[[0]*8 for _ in range(8)],
        Piece.QUEEN:[[0]*8 for _ in range(8)],
        Piece.KING:[[0]*8 for _ in range(8)],
    }

    def __init__(self,level=1500):
        self.level = level

    def evaluate(self,board):
        score=0
        for r in range(8):
            for c in range(8):
                p = board.grid[r][c]
                if p:
                    val = AI.PIECE_VALUES[p.kind]
                    pst = AI.PIECE_SQUARE_TABLES[p.kind][r][c]
                    if p.color==Piece.WHITE:
                        score+=val+pst
                    else:
                        score-=val+pst
        return score

    def choose_move(self,board):
        depth = max(1,min(4,(self.level-400)//400+1))
        moves = Engine.legal_moves(board)
        if not moves:
            return None
        best_score=-float('inf')
        best_move=None
        for m in moves:
            temp=board.copy()
            Engine.make_move(temp,m)
            score=-self.minimax(temp,depth-1,-float('inf'),float('inf'),False)
            # simulate mistakes at low ELO
            if self.level<1200 and random.random()<0.3:
                score+=random.randint(-50,50)
            if score>best_score:
                best_score=score
                best_move=m
        return best_move

    def minimax(self,board,depth,alpha,beta,maximizing):
        status = Engine.game_status(board)
        if depth==0 or status!='ongoing':
            eval = self.evaluate(board)
            return eval if maximizing else -eval
        moves = Engine.legal_moves(board)
        if maximizing:
            max_eval=-float('inf')
            for m in moves:
                temp=board.copy()
                Engine.make_move(temp,m)
                eval=-self.minimax(temp,depth-1,-beta,-alpha,False)
                max_eval=max(max_eval,eval)
                alpha=max(alpha,eval)
                if beta<=alpha:
                    break
            return max_eval
        else:
            min_eval=float('inf')
            for m in moves:
                temp=board.copy()
                Engine.make_move(temp,m)
                eval=-self.minimax(temp,depth-1,-beta,-alpha,True)
                min_eval=min(min_eval,eval)
                beta=min(beta,eval)
                if beta<=alpha:
                    break
            return min_eval

# ----------------------------
# Interfaz gráfica con Tkinter
# ----------------------------

class UI:
    COLORS = ['#EEEED2','#769656']
    PIECE_SYMBOLS = {
        'wP':'♙','wN':'♘','wB':'♗','wR':'♖','wQ':'♕','wK':'♔',
        'bP':'♟','bN':'♞','bB':'♝','bR':'♜','bQ':'♛','bK':'♚'
    }

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Ajedrez Profesional Python")
        self.board = Board()
        self.ai = AI(level=1500)
        self.selected = None
        self.legal_moves = []
        self.mode = 'AI' # 'AI' o 'LOCAL'
        self.create_widgets()
        self.draw_board()
        self.root.after(100,self.update)
        self.root.mainloop()

    def create_widgets(self):
        self.canvas = tk.Canvas(self.root,width=640,height=640)
        self.canvas.grid(row=0,column=0)
        self.canvas.bind("<Button-1>",self.click)
        self.panel = tk.Frame(self.root)
        self.panel.grid(row=0,column=1,sticky='n')
        self.status_label = tk.Label(self.panel,text="ELO: 1500")
        self.status_label.pack()
        self.level_label = tk.Label(self.panel,text="Nivel: 1500")
        self.level_label.pack()
        self.history_text = tk.Text(self.panel,width=30,height=20)
        self.history_text.pack()
        self.undo_btn = tk.Button(self.panel,text="Deshacer",command=self.undo)
        self.undo_btn.pack()
        self.redo_btn = tk.Button(self.panel,text="Rehacer",command=self.redo)
        self.redo_btn.pack()
        self.reset_btn = tk.Button(self.panel,text="Reiniciar",command=self.reset)
        self.reset_btn.pack()

    def draw_board(self):
        self.canvas.delete("all")
        for r in range(8):
            for c in range(8):
                x0, y0 = c*80, r*80
                x1, y1 = x0+80, y0+80
                color = UI.COLORS[(r+c)%2]
                self.canvas.create_rectangle(x0,y0,x1,y1,fill=color,outline="")
                piece = self.board.grid[r][c]
                if piece:
                    symbol = UI.PIECE_SYMBOLS[piece.color+piece.kind]
                    self.canvas.create_text(x0+40,y0+40,text=symbol,font=('Arial',36))
        if self.selected:
            sr, sc = self.selected
            self.canvas.create_rectangle(sc*80,sr*80,(sc+1)*80,(sr+1)*80,outline='blue',width=3)
            for m in self.legal_moves:
                er, ec = m.end
                self.canvas.create_oval(ec*80+30,er*80+30,ec*80+50,er*80+50,fill='blue')

    def click(self,event):
        c,r = event.x//80,event.y//80
        piece = self.board.grid[r][c]
        if self.selected:
            for m in self.legal_moves:
                if m.end==(r,c):
                    Engine.make_move(self.board,m)
                    self.selected=None
                    self.legal_moves=[]
                    self.update_history()
                    self.draw_board()
                    self.check_ai()
                    return
            self.selected=None
            self.legal_moves=[]
        if piece and piece.color==self.board.turn:
            self.selected=(r,c)
            self.legal_moves=Engine.legal_moves_for_piece(self.board,(r,c))
        self.draw_board()

    def check_ai(self):
        if self.mode=='AI' and self.board.turn==Piece.BLACK:
            self.root.update()
            time.sleep(0.5)
            move = self.ai.choose_move(self.board)
            if move:
                Engine.make_move(self.board,move)
                self.update_history()
                self.draw_board()
        status = Engine.game_status(self.board)
        if status!='ongoing':
            messagebox.showinfo("Fin de partida",status)

    def update_history(self):
        self.history_text.delete('1.0',tk.END)
        text=""
        for i,m in enumerate(self.board.history):
            sr, sc = m.start
            er, ec = m.end
            piece=m.piece.kind
            color=m.piece.color
            move_text=f"{piece}{chr(sc+97)}{8-sr}{chr(ec+97)}{8-er} "
            if i%2==0:
                text+=f"{(i//2)+1}. "
            text+=move_text
            if i%2==1:
                text+="\n"
        self.history_text.insert(tk.END,text)

    def undo(self):
        if not self.board.history:
            return
        last = self.board.history.pop()
        # revert move
        self.board = Board()
        for m in self.board.history:
            Engine.make_move(self.board,m)
        self.draw_board()
        self.update_history()

    def redo(self):
        pass

    def reset(self):
        self.board=Board()
        self.draw_board()
        self.update_history()

    def update(self):
        self.draw_board()
        self.root.after(100,self.update)

UI()
