import re
import socket
import threading


HOST = '127.0.0.1'
PORT = 12345

clients = [] # список подключенных клиентов
clients_lock = threading.Lock() # сразу приготовили lock для того, чтобы изменять список АКТИВНЫХ клиентов
games = {}  # словарь для хранения игр: {player_name: {"opponent": opponent_name, "board": [...], "turn": "X"}}
start_player = None
WIN_COMBO = [
    ('A1', 'A2', 'A3'),
    ('B1', 'B2', 'B3'),
    ('C1', 'C2', 'C3'),
    ('A1', 'B1', 'C1'),
    ('A2', 'B2', 'C2'),
    ('A3', 'B3', 'C3'),
    ('A1', 'B2', 'C3'),
    ('A3', 'B2', 'C1'),
]



# функция для отправки сообщения клиенту
def send_message(client, message):
    try:
        client.sendall(message.encode('utf-8'))
    except (ConnectionResetError, BrokenPipeError):
        print(f"[ОШИБКА] Не удалось отправить сообщение клиенту {client}")

def format_board_to_msg(board):
    parts = []
    for pos, val in board.items():
        if val and val != ' ':
            parts.append(f"{pos}:{val}")
    return ",".join(parts)

def win_check(board, symbol):
    for combo in WIN_COMBO:
        if all(board[pos] == symbol for pos in combo):
            return True
    return False

def create_board():
    board = {}
    pos = ['A1', 'A2', 'A3',
            'B1', 'B2', 'B3',
            'C1', 'C2', 'C3']
    for p in pos:
        board[p] = ' '
    return board

def pair_players(conn, addr):
    global start_player
    name = f"Игрок{addr[1]}"
    
    with clients_lock:
        if start_player is None:
            start_player = (conn, addr, name)
            send_message(conn, "WAITING")
            return None
        else:
            other_conn, other_addr, other_name = start_player
            start_player = None
    
    board = create_board()
    game = {
        'board': board,
        'turn': 'X',
        'players': {}
    }
    game['players'][conn] = {'name': name, 'symbol': 'O'}
    game['players'][other_conn] = {'name': other_name, 'symbol': 'X'}

    games[conn] = game
    games[other_conn] = game
    
    send_message(conn, f"OPPONENT {other_name}")
    send_message(other_conn, f"OPPONENT {name}")

    
    board_msg = format_board_to_msg(board)
    send_message(conn, f"BOARD {board_msg}")
    send_message(other_conn, f"BOARD {board_msg}")
    send_message(conn, f"TURN {game['turn']}")
    send_message(other_conn, f"TURN {game['turn']}")

    print(f"[СОЗДАНА ИГРА] {name} - O vs {other_name} - X")
    return game

def handle_move(conn, data):
    parts = data.split()
    if len(parts) < 2:
        send_message(conn, "ERROR введи нормально жи ес да")
        return
    pos = parts[1].upper()

    if conn not in games:
        send_message(conn, "ERROR игра не началась, жди оппа")
        return
    
    game = games[conn]
    player_info = game['players'][conn]
    symbol = player_info['symbol']

    if game['turn'] != symbol:
        send_message(conn, "ERROR ты куда погнал, не твой ход да")
        return
    
    if pos not in game['board']:
        send_message(conn, "ERROR ле ты чо, клетку нормально введи да")
        return
    
    if game['board'][pos] != ' ':
        send_message(conn, "ERROR ЗАНЯТО ТУТ НЕ ВИДИШЬ ЧТО ЛИ")
        return
    
    game['board'][pos] = symbol

    board_msg = format_board_to_msg(game['board'])

    if win_check(game['board'], symbol):
        for all_conn in list(game['players'].keys()):
            send_message(all_conn, f"BOARD {board_msg}")
            send_message(all_conn, f"WIN {symbol}")
        for all_conn in list(game['players'].keys()):
            if all_conn in games:
                del games[all_conn]
        print(f"[ИГРА ОКОНЧЕНА] да ну насмерть, выиграл: {symbol}")
        return

    if all(val != ' ' for val in game['board'].values()):
        for all_conn in list(game['players'].keys()):
            send_message(all_conn, f"BOARD {board_msg}")
            send_message(all_conn, "DRAW")
        for all_conn in list(game['players'].keys()):
            if all_conn in games:
                del games[all_conn]
        print(f"[ИГРА ОКОНЧЕНА] НИЧЬЯ ПРИКИНЬ!!!!!!!!!")
        return
    
    if game['turn'] == 'X':
        game['turn'] = 'O'
    else:
        game['turn'] = 'X'
    
    for all_conn in list(game['players'].keys()):
        send_message(all_conn, f"BOARD {board_msg}")
        send_message(all_conn, f"TURN {game['turn']}")

def handle_chat(conn, data):
    if conn not in games:
        send_message(conn, "ERROR у тебя оппа еще нет погоди ты да")
        return
    
    parts = data.split(' ', 1)
    if len(parts) < 2:
        send_message(conn, "ERROR введи сообщение да")
        return
    
    message = parts[1]
    game = games[conn]
    player_info = game['players'][conn]
    player_name = player_info['name']
    
    for all_conn in list(game['players'].keys()):
        send_message(all_conn, f"CHAT {player_name}: {message}")


def handle_status(conn):
    if conn not in games:
        send_message(conn, "ERROR Нет игры")
        return
    game = games[conn]
    board_msg = format_board_to_msg(game['board'])
    send_message(conn, f"BOARD {board_msg}")
    send_message(conn, f"TURN {game['turn']}")

def clean_player(conn):
    if conn in games:
        game = games[conn]
        opp_conn = None
        for player_conn in game['players'].keys():
            if player_conn is not conn:
                opp_conn = player_conn
                break
        if opp_conn:
            try:
                send_message(opp_conn, "CHAT сервер написал: твой опп слился и оффнулся")
            except:
                print(f"ошибка, отправь сообщение не удлось")
            if opp_conn in games:
                del games[opp_conn]
        
        if conn in games:
            del games[conn]

def handle_client(conn, addr):
    print(f"[НОВОЕ ПОДКЛЮЧЕНИЕ] {addr}")
    with clients_lock:
        clients.append(conn)  # добавляем клиента в общий список

    player_name = f"Player{addr[1]}"

    try:
        pair_players(conn, addr)
        # TODO: Назначение соперника, создание новой игры
        # send_message(conn, "OPPONENT ...") - отправляем имя соперника

        while True:
            data = conn.recv(1024).decode('utf-8').strip()

            # если клиент отключился, то на сервер придет b""
            if not data:
                print(f"[ОТКЛЮЧЕНИЕ] Клиент {addr} закрыл соединение")
                break

            # TODO: Обработка команд от клиента
            # 1) MOVE <клетка> - обновление доски, проверка хода, отправка BOARD/TURN/WIN/DRAW
            # 2) CHAT <сообщение> - отправка сообщения сопернику
            # 3) STATUS - отправка текущей доски и информации о ходе

            if data.startswith("MOVE"):
                handle_move(conn, data)
            elif data.startswith("CHAT"):
                handle_chat(conn, data)
            elif data.startswith("STATUS"):
                handle_status(conn)
            elif data.lower() == "exit":
                print(f"[ОТКЛЮЧЕНИЕ] Клиент {addr} вышел из игры")
                clean_player(conn)
                break
            else:
                send_message(conn, "НЕИЗВЕСТНАЯ КОМАНДА")
    except ConnectionResetError:
        print(f"[ОТКЛЮЧЕНИЕ] Клиент {addr} отключился некорректно")
    finally:
        with clients_lock:
            if conn in clients:
                clients.remove(conn)
        clean_player(conn)# TODO: при выходе игрока - уведомить соперника и удалить игру из games
        conn.close()

def start_server():
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    with server_socket:
        server_socket.bind((HOST, PORT))
        server_socket.listen()
        print(f"[SERVER RUNNING] {HOST}:{PORT}")
        while True:
            conn, addr = server_socket.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr))
            thread.start()

if __name__ == "__main__":
    start_server()
