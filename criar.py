import sqlite3
from werkzeug.security import generate_password_hash

def inserir_usuario_admin():
    """
    Insere um usuário administrador no banco de dados, se ele ainda não existir.
    Assume que o banco de dados e as tabelas já foram criados.
    """
    # Conecta ao banco de dados
    conexao = sqlite3.connect('banco.db')
    cursor = conexao.cursor()

    # Verifica se o usuário administrador já existe
    cursor.execute("SELECT * FROM usuarios WHERE usuario = ?", ('admin',))
    admin_existe = cursor.fetchone()

    # Se o usuário administrador não existir, insere
    if not admin_existe:
        senha_hash = generate_password_hash('admin')
        cursor.execute("INSERT INTO usuarios (nome, usuario, senha, tipo) VALUES (?, ?, ?, ?)",
                       ('Administrador', 'admin', senha_hash, 'Administrador'))
        conexao.commit()
        print("Usuário administrador 'admin' inserido com senha 'admin'.")
    else:
        print("Usuário administrador 'admin' já existe.")

    conexao.close()

if __name__ == "__main__":
    inserir_usuario_admin()
    print("Execução concluída.")
