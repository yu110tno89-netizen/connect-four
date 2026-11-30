"""四目並べ（Connect Four）・2人対戦ASCII版。標準ライブラリのみ。

OとXが交互に列を指定し、下から駒が積み上がる。
縦・横・斜めのいずれかに同じ駒を4つ並べると勝ち。

【改造の入口 ★★～★★★★★】
★★：盤面サイズ変更、記号・表示変更、勝利演出。
★★★：CPUのランダム着手を追加。勝ち筋探索を追加。
★★★★：CPUが相手の3連を防ぐ、次の1手で勝つ手を選ぶ。
★★★★★：先読み探索（minimax）、評価関数の実装。

学習対象となる関数: drop_piece(), check_win(), legal_columns()。
上級者はGameを継承してCPU対戦を作ることも可能です。
"""
from __future__ import annotations

import os
import random

COLS, ROWS, GOAL = 7, 6, 4
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))

# 駒の表示用。O は赤、X は黄色で表示する（\033[...m は文字の色を変える命令）
COLORS = {'O': '\033[91mO\033[0m', 'X': '\033[93mX\033[0m'}
# 勝った4つの駒は緑色の * で表示する
WIN_MARK = '\033[92m*\033[0m'
# 最後に置いた駒は、背景に色をつけて光っているように表示する（1は太字、30は黒い文字、101と103は赤と黄色の背景）
LAST_COLORS = {'O': '\033[1;30;101mO\033[0m', 'X': '\033[1;30;103mX\033[0m'}

# 選べる盤面の大きさ（番号: (横, 縦, 名前)）
SIZES = {'1': (7, 6, '標準'), '2': (9, 7, '大きい'), '3': (5, 5, '小さい')}


class ConnectFour:
    def __init__(self, cols=COLS, rows=ROWS, goal=GOAL):
        self.cols = cols  # 盤面の横の数
        self.rows = rows  # 盤面の縦の数
        self.goal = goal  # いくつ並べたら勝ちか
        # 勝敗の記録。reset() では消さないので、再戦しても残る
        self.score = {'O': 0, 'X': 0, 'DRAW': 0}
        self.reset()

    def reset(self):
        self.board = [['.' for _ in range(self.cols)] for _ in range(self.rows)]
        self.turn = 'O'
        self.winner = None
        self.moves = 0
        self.last_col = None  # 最後に置いた列（まだ置いていないときは None）
        self.win_cells = []   # 勝ったときに並んだ駒の座標
        self.history = []     # 一手戻すための、置いた座標の記録

    def legal_columns(self):
        return [x for x in range(self.cols) if self.board[0][x] == '.']

    def drop_piece(self, col):
        """0始まり列番号に駒を入れる。置いた座標を返し、置けなければNone。"""
        if self.winner is not None or col not in self.legal_columns():
            return None
        for row in range(self.rows - 1, -1, -1):
            if self.board[row][col] == '.':
                self.board[row][col] = self.turn
                placed = (col, row)
                self.history.append(placed)
                self.last_col = col
                self.moves += 1
                if self.check_win(col, row):
                    self.winner = self.turn
                    self.score[self.turn] += 1
                elif not self.legal_columns():
                    self.winner = 'DRAW'
                    self.score['DRAW'] += 1
                else:
                    self.turn = 'X' if self.turn == 'O' else 'O'
                return placed
        return None

    def is_winning_move(self, col, piece):
        """col の列に piece を置いたら勝てるかを調べる。盤面は元に戻す。"""
        if col not in self.legal_columns():
            return False
        for row in range(self.rows - 1, -1, -1):
            if self.board[row][col] == '.':
                saved = self.win_cells
                self.board[row][col] = piece  # ためしに置いてみる
                win = self.check_win(col, row)
                self.board[row][col] = '.'    # 元に戻す
                self.win_cells = saved
                return win
        return False

    def is_dangerous_move(self, col, piece):
        """col に piece を置くと、そのすぐ上に相手が置いて勝ててしまうかを調べる。"""
        enemy = 'O' if piece == 'X' else 'X'
        for row in range(self.rows - 1, -1, -1):
            if self.board[row][col] == '.':
                self.board[row][col] = piece  # ためしに置いてみる
                danger = self.is_winning_move(col, enemy)
                self.board[row][col] = '.'    # 元に戻す
                return danger
        return False

    def undo(self, steps=1):
        """置いた駒を steps 手ぶん取り消す。戻せたら True。"""
        if len(self.history) < steps:
            return False
        # 勝負がついたあとに戻すときは、勝敗の記録も取り消して、勝負がつく前の状態にする
        if self.winner is not None:
            self.score[self.winner] -= 1
            self.winner = None
            self.win_cells = []
        for _ in range(steps):
            col, row = self.history.pop()
            self.turn = self.board[row][col]  # 取り消した駒の人の番に戻す
            self.board[row][col] = '.'
            self.moves -= 1
        self.last_col = self.history[-1][0] if self.history else None
        return True

    def check_win(self, x, y):
        """直前に置いた座標から、縦横斜めの連続数を数える。"""
        piece = self.board[y][x]
        for dx, dy in DIRECTIONS:
            cells = [(x, y)]  # 並んでいる駒の座標を集める
            for sign in (-1, 1):
                nx, ny = x + dx * sign, y + dy * sign
                while 0 <= nx < self.cols and 0 <= ny < self.rows and self.board[ny][nx] == piece:
                    cells.append((nx, ny))
                    nx += dx * sign
                    ny += dy * sign
            if len(cells) >= self.goal:
                self.win_cells = cells
                return True
        return False

    def cell(self, x, y):
        """盤面の1マスを、色をつけた文字にして返す。"""
        if (x, y) in self.win_cells:
            return WIN_MARK
        piece = self.board[y][x]
        # 最後に置いた駒（history の一番うしろ）は光らせる。一手戻したときも自動で前の駒に移る
        if self.history and self.history[-1] == (x, y):
            return LAST_COLORS[piece]
        return COLORS.get(piece, piece)

    def render(self):
        lines = [f'=== CONNECT FOUR / {self.goal}つ並べたら勝ち ===', ' ' + ' '.join(str(i + 1) for i in range(self.cols))]
        for y in range(self.rows):
            lines.append('|' + ' '.join(self.cell(x, y) for x in range(self.cols)) + '|')
        lines += ['+' + '-' * (self.cols * 2 - 1) + '+']
        if self.last_col is not None:
            # | が1文字、1列ごとに2文字なので、この数だけ空白を入れると列の真下に ^ がくる
            lines.append(' ' * (1 + self.last_col * 2) + '^')
        lines.append(f'これまでの手数: {self.moves}')
        lines.append(f"成績  {COLORS['O']}: {self.score['O']}勝  {COLORS['X']}: {self.score['X']}勝  引き分け: {self.score['DRAW']}")
        if self.winner == 'DRAW':
            lines.append('引き分け！ U:一手戻す / R:再戦 / S:ルールを選び直す / Q:終了')
        elif self.winner:
            lines.append(f'{COLORS[self.winner]} の勝利！ * が並んだ駒です。 U:一手戻す / R:再戦 / S:ルールを選び直す / Q:終了')
        else:
            lines.append(f'{COLORS[self.turn]} の番です。列番号 1～{self.cols} / U:一手戻す / R:再開 / S:ルールを選び直す / Q:終了')
        return '\n'.join(lines)


def choose_size():
    """ゲームの最初に盤面の大きさを選んでもらう。戻り値：(横, 縦)。"""
    print('=== 盤面の大きさを選んでください ===')
    for key, (cols, rows, name) in SIZES.items():
        print(f'{key}: {name}（横{cols} × 縦{rows}）')
    while True:
        choice = input('番号 > ').strip()
        if choice in SIZES:
            cols, rows, _ = SIZES[choice]
            return cols, rows
        print('1～3の番号を入力してください。')


def choose_goal():
    """いくつ並べたら勝ちにするかを選んでもらう。戻り値：数。"""
    print('=== ルールを選んでください ===')
    print('1: 4つ並べたら勝ち（ふつうの四目並べ）')
    print('2: 5つ並べたら勝ち（むずかしい）')
    while True:
        choice = input('番号 > ').strip()
        if choice == '1':
            return 4
        if choice == '2':
            return 5
        print('1か2を入力してください。')


def choose_mode():
    """2人対戦かCPU対戦かを選んでもらう。戻り値：CPUの駒（2人対戦ならNone）。"""
    print('=== 対戦モードを選んでください ===')
    print('1: 2人対戦')
    print('2: CPU対戦')
    while True:
        choice = input('番号 > ').strip()
        if choice == '1':
            return None
        if choice == '2':
            break
        print('1か2を入力してください。')
    # CPU対戦のときは、先攻か後攻かを選ぶ。先攻が O になる
    print('=== 先攻・後攻を選んでください ===')
    print('1: 先攻（あなたが O、CPUが X）')
    print('2: 後攻（CPUが O、あなたが X）')
    while True:
        choice = input('番号 > ').strip()
        if choice == '1':
            return 'X'
        if choice == '2':
            return 'O'
        print('1か2を入力してください。')


def choose_level():
    """CPUの強さを選んでもらう。戻り値：1～3の数。"""
    print('=== CPUの強さを選んでください ===')
    print('1: 弱い（ランダムに置く）')
    print('2: 普通（勝てる手を選ぶ・相手の勝ちをふさぐ）')
    print('3: 強い（普通に加えて、相手が勝てる場所を作らない）')
    while True:
        choice = input('番号 > ').strip()
        if choice in ('1', '2', '3'):
            return int(choice)
        print('1～3の番号を入力してください。')


def cpu_choose(game, cpu_piece, level=2):
    """CPUが置く列を決める。level は強さ（1:弱い 2:普通 3:強い）。戻り値：列番号（0始まり）。"""
    columns = game.legal_columns()
    if level == 1:
        return random.choice(columns)
    # 1. 置けば勝てる列があれば、そこに置く
    for col in columns:
        if game.is_winning_move(col, cpu_piece):
            return col
    # 2. 相手が次に置けば勝ってしまう列があれば、先に置いてふさぐ
    enemy = 'O' if cpu_piece == 'X' else 'X'
    for col in columns:
        if game.is_winning_move(col, enemy):
            return col
    # 強いときは、置いたすぐ上で相手が勝ててしまう列をよける（全部危ないときはよけない）
    if level == 3:
        safe = [col for col in columns if not game.is_dangerous_move(col, cpu_piece)]
        if safe:
            columns = safe
    # 3. それ以外は、真ん中に近い列を選ぶ（真ん中は縦・横・斜めに並べやすく有利）
    center = (game.cols - 1) / 2
    best = min(abs(col - center) for col in columns)
    near = [col for col in columns if abs(col - center) == best]
    return random.choice(near)


def setup():
    """盤面の大きさ・ルール・対戦モードなどを選んで、新しいゲームを作る。"""
    cols, rows = choose_size()
    goal = choose_goal()
    cpu_piece = choose_mode()
    level = choose_level() if cpu_piece else 0
    return ConnectFour(cols, rows, goal), cpu_piece, level


def main():
    os.system('')  # Windowsのターミナルで色を使えるようにする
    game, cpu_piece, level = setup()
    while True:
        # CPUの番なら、CPUが自動で置く
        if cpu_piece == game.turn and game.winner is None:
            col = cpu_choose(game, cpu_piece, level)
            game.drop_piece(col)
            print(f'\nCPU（{COLORS[cpu_piece]}）は {col + 1} 列に置きました。')
        print('\n' + game.render())
        command = input('> ').strip().lower()
        if command == 'q':
            break
        if command == 'r':
            game.reset()
            continue
        if command == 's':
            # 終了しなくても、盤面の大きさやルール（四目・五目）から選び直せる
            print()
            game, cpu_piece, level = setup()
            continue
        if command == 'u':
            # CPU対戦では、最後がCPUの手ならCPUの手と自分の手の2手ぶん戻す。
            # 自分の手で勝負がついたときは、自分の手だけ戻して打ち直せるようにする
            steps = 1
            if cpu_piece and game.history:
                col, row = game.history[-1]
                if game.board[row][col] == cpu_piece:
                    steps = 2
            if not game.undo(steps):
                print('これ以上戻せません。')
            continue
        if game.winner is not None:
            print('Uで一手戻す、Rで再戦、Sでルールを選び直す、Qで終了のどれかを入力してください。')
            continue
        try:
            col = int(command) - 1
        except ValueError:
            print('列番号を入力してください。')
            continue
        if game.drop_piece(col) is None:
            print('そこには置けません。別の列を選んでください。')
    print('終了しました。')


if __name__ == '__main__':
    main()
