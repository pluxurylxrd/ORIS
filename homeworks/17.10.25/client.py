import socket
import threading
import sys

# у нас будет два потока:
# первый поток (наш основной поток) - ввода команд пользователем
# второй поток (мы его создали дополнительно) - прием сообщений от сервера и отображение доски, чата и результатов игры

HOST = '127.0.0.1'
PORT = 12345

local_board = {}
pos = ['A1', 'A2', 'A3',
        'B1', 'B2', 'B3',
        'C1', 'C2', 'C3']
for p in pos:
    local_board[p] = ' '

local_turn = None
opp_name = None
my_symbol = None

board_lock = threading.Lock()


def board_display():
    with board_lock:
        print('\n╔═══════════════════╗')
        print('║  КРЕСТИКИ-НОЛИКИ  ║')
        print('╠═══════════════════╣')
        print('║     1   2   3     ║')
        print('║   ┌───┬───┬───┐   ║')
        print(f"║ A │ {local_board['A1'] or ' '} │ {local_board['A2'] or ' '} │ {local_board['A3'] or ' '} │   ║")
        print('║   ├───┼───┼───┤   ║')
        print(f"║ B │ {local_board['B1'] or ' '} │ {local_board['B2'] or ' '} │ {local_board['B3'] or ' '} │   ║")
        print('║   ├───┼───┼───┤   ║')
        print(f"║ C │ {local_board['C1'] or ' '} │ {local_board['C2'] or ' '} │ {local_board['C3'] or ' '} │   ║")
        print('║   └───┴───┴───┘   ║')
        turn_line = f"Щас ходит: {local_turn}"
        if my_symbol:
            if local_turn == my_symbol:
                turn_line += " (ты ходишь есчо!!)"
            else:
                turn_line += " (погоди, ты не ходишь)"
        print('║                   ║')
        print(f"║ {turn_line} ║")
        opp_line = f"Соперник: {opp_name or '—'}"
        print(f"║ {opp_line} ║")
        print('╚═══════════════════╝\n')


def handle_server_msg(msg):
    global local_board, local_turn, opp_name, my_symbol

    if msg.startswith('BOARD'):
        parts = msg.split(' ', 1)
        cells = []
        if len(parts) > 1:
            cells = parts[1].split(',') if parts[1] else []
        with board_lock:
            local_board = {pos: ' ' for pos in local_board}
            for cell in cells:
                if not cell:
                    continue
                if ':' in cell:
                    pos, val = cell.split(':', 1)
                    pos = pos.strip()
                    val = val.strip()
                    if pos in local_board:
                        local_board[pos] = val
        board_display()
    
    elif msg.startswith('TURN'):
        _, turn = msg.split(' ', 1)
        local_turn = turn.strip()
        board_display()
    
    elif msg.startswith('CHAT'):
        _, text = msg.split(' ', 1)
        print(f"[ЧАТ] {text}")
    
    elif msg.startswith('OPPONENT'):
        _, opp_name = msg.split(' ', 1)
        opp_name = opp_name.strip()
        print(f"[ИНФО] вот докс твоего оппа: {opp_name}")
    
    elif msg.startswith('WIN'):
        _, winner = msg.split(' ', 1)
        print(f"[ИНФО] затащил каточку: {winner}")
    
    elif msg.startswith('DRAW'):
        print(f"[ИНФО] АЛЕ БОТИКИ У ВАС НИЧЬЯ АХАХАХАХАХАХАХ")
    
    elif msg.startswith('WAITING'):
        print(f"[ИНФО] ждем твоего оппа")
    
    elif msg.startswith('ERROR'):
        _, error = msg.split(' ', 1)
        print(f"[ОШИБКА] {error}")
    
    

    else:
        print(f"[СЕРВЕР] {msg}")

# функция для приёма сообщений от сервера
def receive_messages(sock):
    try:
        while True:
            data = sock.recv(1024)
            if not data:
                print("[ОТКЛЮЧЕНИЕ] Сервер закрыл соединение")
                break
            text = data.decode('utf-8')
            handle_server_msg(text)
    except ConnectionResetError:
        print("[ОТКЛЮЧЕНИЕ] Соединение разорвано сервером")
    finally:
        print("[ИНФО] receive_messages завершен")
        try:
            sock.close()
        except:
            pass
        sys.exit(0)

# основная функция клиента
def start_client():
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    with client_socket:
        client_socket.connect((HOST, PORT))
        print("[ПОДКЛЮЧЕНИЕ] Подключено к серверу")

        # поток для приёма сообщений от сервера
        threading.Thread(target=receive_messages, args=(client_socket,), daemon=True).start()

        # основной поток для ввода команд пользователем
        while True:
            command = input("Введите команду (MOVE, CHAT, STATUS, exit): ").strip()
            if command.lower() == "exit":
                client_socket.sendall("exit".encode('utf-8'))
                print("[ВЫХОД] Вы отключились от сервера")
                break
                
            if command.startswith("CHAT") and len(command.split()) < 2:
                print("[ОШИБКА] Для команды CHAT нужно ввести сообщение")
                continue

            # TODO: Можно добавить валидацию команд (но вы сами понимаете, что не факт, что оно вам нужно будет)
            # MOVE <клетка>, CHAT <сообщение>, STATUS
            client_socket.sendall(command.encode('utf-8'))

if __name__ == "__main__":
    start_client()
