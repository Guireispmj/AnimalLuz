from flask_socketio import SocketIO, emit
from flask import session

socketio = SocketIO()

def init_app(app):
    socketio.init_app(app)

@socketio.on('connect', namespace='/veterinario')
def connect_veterinario():
    print(f'Veterinário conectado: Session ID = {session.sid}')
    # Aqui você pode armazenar os IDs de sessão dos veterinários online
    # Talvez em um dicionário onde a chave seja o ID do usuário (se disponível na sessão)
    # e o valor seja o ID da sessão do SocketIO.

@socketio.on('disconnect', namespace='/veterinario')
def disconnect_veterinario():
    print(f'Veterinário desconectado: Session ID = {session.sid}')
    # Aqui você removeria o ID de sessão dos veterinários online

@socketio.on('encaminhar_animal', namespace='/editor')
def handle_encaminhar_animal(data):
    prontuario = data.get('prontuario')
    nome_animal = data.get('nome_animal')
    print(f'Animal {nome_animal} (Prontuário: {prontuario}) encaminhado pelo editor: Session ID = {session.sid}')
    # Lógica para marcar o animal como encaminhado no banco de dados (se necessário)

    # Emitir um evento para todos os veterinários conectados
    emit('novo_encaminhamento', {'prontuario': prontuario, 'nome_animal': nome_animal}, namespace='/veterinario', broadcast=True)

if __name__ == '__main__':
    from flask import Flask
    app = Flask(__name__)
    app.secret_key = 'sua_chave_secreta'  # Substitua por uma chave secreta forte
    init_app(app)
    socketio.run(app, debug=True)