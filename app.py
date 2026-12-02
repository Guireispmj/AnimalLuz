from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file, send_from_directory, abort
import sqlite3
import os
import time
from datetime import datetime, timedelta
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import inch
from io import BytesIO
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf import FlaskForm, CSRFProtect
from wtforms import StringField, PasswordField, SelectField, TextAreaField, FloatField, validators
from flask_wtf.csrf import generate_csrf
from dotenv import load_dotenv

load_dotenv()

# --- REGISTRO DE FONTES PARA SUPORTE A CARACTERES ESPECIAIS ---
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

try:
    # Caminho para as fontes DejaVu Sans na pasta static/fonts
    # VOCÊ DEVE COLOCAR DejaVuSans.ttf e DejaVuSans-Bold.ttf DENTRO DE static/fonts/
    base_path = os.path.dirname(os.path.abspath(__file__))
    dejavu_font_path = os.path.join(base_path, 'static', 'fonts', 'DejaVuSans.ttf')
    dejavubd_font_path = os.path.join(base_path, 'static', 'fonts', 'DejaVuSans-Bold.ttf')
    pdfmetrics.registerFont(TTFont('DejaVuSans', dejavu_font_path, 'UTF8'))
    pdfmetrics.registerFont(TTFont('DejaVuSans-Bold', dejavubd_font_path, 'UTF8'))

    pdfmetrics.registerFontFamily('DejaVuSans', normal='DejaVuSans', bold='DejaVuSans-Bold')


except Exception as e:
    print(f"ERRO AO CARREGAR FONTES: {e}")

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates'))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'default_secret_key_change_in_production')
csrf = CSRFProtect(app)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)  # 8 horas

# Removed insecure hash_senha, using werkzeug.security.generate_password_hash

def conectar_banco():
    caminho_banco = os.environ.get("DATABASE_PATH", "banco.db")
    conexao = sqlite3.connect(caminho_banco)
    conexao.row_factory = sqlite3.Row
    return conexao

def criar_tabelas():
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS species (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            ativo INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS unidades_medida (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            nome TEXT NOT NULL,
            permite_decimal INTEGER DEFAULT 1,
            ativo INTEGER DEFAULT 1
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            nome TEXT NOT NULL DEFAULT '',
            nome_completo_pessoa TEXT NOT NULL DEFAULT '',
            senha TEXT NOT NULL,
            tipo TEXT CHECK(tipo IN ('Administrador', 'Veterinario', 'Editor', 'Leitor')) NOT NULL,
            crmv TEXT
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS animais (
            prontuario INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_animal TEXT NOT NULL,
            raca TEXT,
            sexo TEXT,
            especie TEXT,
            species_id INTEGER,
            cor TEXT,
            data_nascimento TEXT,
            nome_tutor TEXT NOT NULL,
            cpf TEXT NOT NULL,
            telefone_tutor TEXT,
            email_tutor TEXT,
            cep TEXT,
            estado TEXT,
            bairro TEXT,
            rua TEXT,
            observacoes TEXT,
            castrado INTEGER DEFAULT 0,
            status TEXT DEFAULT 'ativo',
            FOREIGN KEY (species_id) REFERENCES species(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS procedimentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            data_procedimento TEXT NOT NULL,
            tipo_consulta VARCHAR(30) DEFAULT 'clinica',
            queixa TEXT,
            anamnese TEXT,
            remedios TEXT,
            castracao TEXT CHECK(castracao IN ('Sim', 'NÃ£o', 'Para realizar')),
            vacinas TEXT,
            peso REAL,
            observacoes TEXT,
            veterinario_responsavel INTEGER,
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (veterinario_responsavel) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            usuario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL,
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_geral (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_privado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remetente_id INTEGER NOT NULL,
            destinatario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL,
            FOREIGN KEY (remetente_id) REFERENCES usuarios(id),
            FOREIGN KEY (destinatario_id) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_cleanup_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            last_cleanup_date TEXT
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS estoque_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            descricao TEXT,
            unidade TEXT DEFAULT 'un',
            unidade_base_id INTEGER,
            permite_decimal INTEGER,
            embalagem_nome TEXT,
            embalagem_conteudo REAL,
            embalagem_unidade_id INTEGER,
            fator_conversao REAL,
            quantidade_atual REAL DEFAULT 0,
            quantidade_minima REAL DEFAULT 0,
            atualizado_em TEXT NOT NULL,
            FOREIGN KEY (unidade_base_id) REFERENCES unidades_medida(id),
            FOREIGN KEY (embalagem_unidade_id) REFERENCES unidades_medida(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS estoque_movimentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            tipo TEXT CHECK(tipo IN ('entrada','saida')) NOT NULL,
            quantidade REAL NOT NULL,
            observacao TEXT,
            prontuario_animal INTEGER,
            realizado_por INTEGER,
            criado_em TEXT NOT NULL,
            FOREIGN KEY (item_id) REFERENCES estoque_itens(id),
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (realizado_por) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS aplicacoes_medicamentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            medicamento TEXT NOT NULL,
            dose TEXT,
            unidade TEXT,
            quantidade_utilizada REAL DEFAULT 0,
            data_aplicacao TEXT NOT NULL,
            responsavel_id INTEGER,
            observacoes TEXT,
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (responsavel_id) REFERENCES usuarios(id)
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agenda_eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            tipo_evento TEXT,
            data_evento TEXT NOT NULL,
            hora_evento TEXT,
            prontuario_animal INTEGER,
            responsavel_id INTEGER,
            status TEXT DEFAULT 'Agendado',
            criado_em TEXT NOT NULL,
            nome_tutor TEXT,
            telefone_tutor TEXT,
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (responsavel_id) REFERENCES usuarios(id)
        );
    """)
    
    # Tabela de adoções
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS adocoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            nome_adotante TEXT NOT NULL,
            cpf_adotante TEXT,
            telefone TEXT,
            endereco TEXT,
            data_adocao TEXT NOT NULL,
            responsavel_id INTEGER,
            observacoes TEXT,
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (responsavel_id) REFERENCES usuarios(id)
        );
    """)
    
    # Tabela de anexos/uploads
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            procedimento_id INTEGER,
            animal_id INTEGER,
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            uploaded_by INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (procedimento_id) REFERENCES procedimentos(id),
            FOREIGN KEY (animal_id) REFERENCES animais(prontuario),
            FOREIGN KEY (uploaded_by) REFERENCES usuarios(id)
        );
    """)
    
    # Tabela de logs de auditoria
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name TEXT,
            record_id INTEGER,
            action TEXT NOT NULL,
            old_values TEXT,
            new_values TEXT,
            user_id INTEGER,
            timestamp TEXT NOT NULL
        );
    """)
    
    conexao.commit()
    conexao.close()

def tabela_existe(cursor, nome):
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name = ?", (nome,))
    return cursor.fetchone() is not None

def coluna_existe(cursor, tabela, coluna):
    cursor.execute(f"PRAGMA table_info({tabela})")
    return any(row["name"] == coluna for row in cursor.fetchall())

def seed_species(cursor):
    especies_base = ["Cão", "Gato", "Outro"]
    for nome in especies_base:
        cursor.execute(
            "INSERT OR IGNORE INTO species (nome, ativo, created_at, updated_at) VALUES (?, 1, ?, ?)",
            (nome, datetime.now().isoformat(), datetime.now().isoformat())
        )

def seed_unidades(cursor):
    unidades = [
        ("un", "Unidade", 0),
        ("comp", "Comprimido", 0),
        ("ml", "Mililitro", 1),
        ("gota", "Gota", 0),
        ("g", "Grama", 1),
        ("mg", "Miligrama", 1),
    ]
    for codigo, nome, permite_decimal in unidades:
        cursor.execute(
            """
            INSERT OR IGNORE INTO unidades_medida (codigo, nome, permite_decimal, ativo)
            VALUES (?, ?, ?, 1)
            """,
            (codigo, nome, permite_decimal)
        )

def normalizar_unidade_codigo(valor):
    if not valor:
        return "un"
    texto = valor.strip().lower()
    mapa = {
        "unidade": "un",
        "un": "un",
        "un.": "un",
        "comp": "comp",
        "comprimido": "comp",
        "comprimidos": "comp",
        "ml": "ml",
        "mililitro": "ml",
        "mililitros": "ml",
        "gota": "gota",
        "gotas": "gota",
        "g": "g",
        "grama": "g",
        "gramas": "g",
        "mg": "mg",
        "miligramas": "mg",
        "miligrama": "mg",
    }
    return mapa.get(texto, "un")

def normalizar_cpf(valor):
    if not valor:
        return ""
    return "".join(ch for ch in valor if ch.isdigit())

def migrar_unidades():
    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        if not tabela_existe(cursor, "unidades_medida"):
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS unidades_medida (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    codigo TEXT NOT NULL UNIQUE,
                    nome TEXT NOT NULL,
                    permite_decimal INTEGER DEFAULT 1,
                    ativo INTEGER DEFAULT 1
                );
            """)

        if tabela_existe(cursor, "estoque_itens"):
            novas_colunas = [
                ("unidade_base_id", "INTEGER"),
                ("permite_decimal", "INTEGER"),
                ("embalagem_nome", "TEXT"),
                ("embalagem_conteudo", "REAL"),
                ("embalagem_unidade_id", "INTEGER"),
                ("fator_conversao", "REAL"),
            ]
            for coluna, tipo in novas_colunas:
                if not coluna_existe(cursor, "estoque_itens", coluna):
                    cursor.execute(f"ALTER TABLE estoque_itens ADD COLUMN {coluna} {tipo}")

        seed_unidades(cursor)

        cursor.execute("SELECT id, codigo, permite_decimal FROM unidades_medida")
        unidades_map = {row["codigo"]: (row["id"], row["permite_decimal"]) for row in cursor.fetchall()}

        if tabela_existe(cursor, "estoque_itens"):
            cursor.execute("SELECT id, unidade FROM estoque_itens")
            itens = cursor.fetchall()
            for item in itens:
                codigo = normalizar_unidade_codigo(item["unidade"])
                unidade_id, permite_decimal = unidades_map.get(codigo, unidades_map["un"])
                cursor.execute("""
                    UPDATE estoque_itens
                    SET unidade_base_id = ?, permite_decimal = ?
                    WHERE id = ?
                """, (unidade_id, permite_decimal, item["id"]))

        conexao.commit()
    except sqlite3.Error:
        conexao.rollback()
        raise
    finally:
        conexao.close()

def normalizar_especie_nome(valor):
    if not valor:
        return "Outro"
    texto = valor.strip().lower()
    substituicoes = {
        "ã": "a",
        "á": "a",
        "â": "a",
        "à": "a",
        "ç": "c",
        "õ": "o",
        "ó": "o",
        "ô": "o",
        "é": "e",
        "ê": "e",
        "í": "i",
        "ú": "u",
    }
    for origem, destino in substituicoes.items():
        texto = texto.replace(origem, destino)
    if "canin" in texto or "cao" in texto:
        return "Cão"
    if "gato" in texto:
        return "Gato"
    return "Outro"

def limpar_species_nao_padrao(cursor):
    cursor.execute("DELETE FROM species WHERE nome NOT IN ('Cão', 'Gato', 'Outro')")

def migrar_colunas_animais():
    """Adiciona colunas faltantes na tabela animais"""
    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        # Mapeamento de colunas a adicionar
        colunas = [
            ("idade", "TEXT"),
            ("idade_unidade", "TEXT"),
            ("nome", "TEXT"),
            ("telefone", "TEXT"),
            ("email_tutor", "TEXT"),
            ("triagem_peso", "REAL"),
            ("triagem_queixa", "TEXT"),
            ("triagem_medicamentos", "TEXT"),
            ("triagem_anexo_exames", "TEXT"),
            ("documento_identidade", "TEXT"),
            ("comprovante_residencia", "TEXT"),
        ]
        
        for coluna, tipo in colunas:
            if not coluna_existe(cursor, "animais", coluna):
                cursor.execute(f"ALTER TABLE animais ADD COLUMN {coluna} {tipo}")
        
        # Adicionar coluna nome na tabela usuarios se não existir
        if not coluna_existe(cursor, "usuarios", "nome"):
            cursor.execute("ALTER TABLE usuarios ADD COLUMN nome TEXT DEFAULT ''")
        
        conexao.commit()
    except sqlite3.Error:
        conexao.rollback()
        raise
    finally:
        conexao.close()

def migrar_agenda_eventos():
    """Garante colunas usadas pela agenda moderna."""
    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        if tabela_existe(cursor, "agenda_eventos"):
            colunas = [
                ("hora_fim", "TEXT"),
                ("nome_animal", "TEXT"),
            ]
            for coluna, tipo in colunas:
                if not coluna_existe(cursor, "agenda_eventos", coluna):
                    cursor.execute(f"ALTER TABLE agenda_eventos ADD COLUMN {coluna} {tipo}")
        conexao.commit()
    except sqlite3.Error:
        conexao.rollback()
        raise
    finally:
        conexao.close()

def migrar_especies():
    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        if not tabela_existe(cursor, "species"):
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS species (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE,
                    ativo INTEGER DEFAULT 1,
                    created_at TEXT,
                    updated_at TEXT
                );
            """)

        if tabela_existe(cursor, "animais") and not coluna_existe(cursor, "animais", "species_id"):
            cursor.execute("ALTER TABLE animais ADD COLUMN species_id INTEGER")

        seed_species(cursor)
        seed_unidades(cursor)

        cursor.execute("SELECT id, nome FROM species WHERE nome IN ('Cão', 'Gato', 'Outro')")
        species_ids = {row["nome"]: row["id"] for row in cursor.fetchall()}

        if tabela_existe(cursor, "animais"):
            cursor.execute("SELECT prontuario, especie FROM animais")
            for animal in cursor.fetchall():
                especie_normalizada = normalizar_especie_nome(animal["especie"])
                species_id = species_ids.get(especie_normalizada, species_ids.get("Outro"))
                cursor.execute("""
                    UPDATE animais
                    SET species_id = ?, especie = ?
                    WHERE prontuario = ?
                """, (species_id, especie_normalizada, animal["prontuario"]))

        limpar_species_nao_padrao(cursor)

        conexao.commit()
    except sqlite3.Error:
        conexao.rollback()
        raise
    finally:
        conexao.close()

def obter_id_especie(cursor, nome):
    cursor.execute("SELECT id FROM species WHERE nome = ?", (nome,))
    row = cursor.fetchone()
    return row["id"] if row else None

def obter_nome_especie(cursor, species_id):
    if not species_id:
        return None
    cursor.execute("SELECT nome FROM species WHERE id = ?", (species_id,))
    row = cursor.fetchone()
    return row["nome"] if row else None

def listar_species_ativas(cursor):
    cursor.execute("SELECT id, nome FROM species WHERE ativo = 1 ORDER BY nome")
    return cursor.fetchall()

def listar_unidades_ativas(cursor):
    cursor.execute("SELECT id, codigo, nome, permite_decimal FROM unidades_medida WHERE ativo = 1 ORDER BY nome")
    return cursor.fetchall()

def validar_quantidade(valor, permite_decimal):
    try:
        quantidade = float(valor)
    except (TypeError, ValueError):
        return None
    if quantidade < 0:
        return None
    if not permite_decimal and not float(quantidade).is_integer():
        return None
    return quantidade

def listar_tabelas(cursor):
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    return [row["name"] for row in cursor.fetchall()]

def registrar_reset(cursor, admin_id, admin_nome):
    timestamp = datetime.now().isoformat()
    mensagem = f"Reset do sistema executado por {admin_nome} (ID {admin_id}) em {timestamp}."
    if tabela_existe(cursor, "audit_logs"):
        cursor.execute("""
            INSERT INTO audit_logs (table_name, record_id, action, old_values, new_values, user_id, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, ("system", 0, "RESET", None, mensagem, admin_id, timestamp))
        return

    os.makedirs("logs", exist_ok=True)
    with open(os.path.join("logs", "reset.log"), "a", encoding="utf-8") as arquivo_log:
        arquivo_log.write(mensagem + "\n")

def usuario_tem_permissao(*tipos_permitidos):
    return 'user_id' in session and session.get('usuario_tipo') in tipos_permitidos

def obter_home_usuario():
    return {
        "Administrador": "admin",
        "Veterinario": "veterinario",
        "Editor": "editor",
        "Leitor": "leitor",
    }.get(session.get("usuario_tipo"), "login")

def montar_endereco_animal(animal):
    partes = [
        (animal["rua"] if "rua" in animal.keys() else None),
        (animal["bairro"] if "bairro" in animal.keys() else None),
        (animal["estado"] if "estado" in animal.keys() else None),
    ]
    endereco = ", ".join([parte for parte in partes if parte])
    return endereco or "Não informado"

def obter_documentos_tutor(animal):
    documentos = []
    if animal["documento_identidade"]:
        documentos.append({
            "tipo": "Documento de identidade",
            "arquivo": animal["documento_identidade"],
        })
    if animal["comprovante_residencia"]:
        documentos.append({
            "tipo": "Comprovante de residência",
            "arquivo": animal["comprovante_residencia"],
        })
    if animal["triagem_anexo_exames"]:
        documentos.append({
            "tipo": "Exame anexado na triagem",
            "arquivo": animal["triagem_anexo_exames"],
        })
    return documentos

def obter_contexto_prontuario(prontuario):
    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        cursor.execute("""
            SELECT a.*, s.nome AS especie
            FROM animais a
            LEFT JOIN species s ON a.species_id = s.id
            WHERE a.prontuario = ?
        """, (prontuario,))
        animal = cursor.fetchone()
        if not animal:
            return None

        cursor.execute("""
            SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
            FROM procedimentos p
            LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
            WHERE p.prontuario_animal = ?
            ORDER BY p.data_procedimento DESC, p.id DESC
        """, (prontuario,))
        consultas = cursor.fetchall()

        cursor.execute("""
            SELECT a.*, u.nome_completo_pessoa AS nome_responsavel
            FROM adocoes a
            LEFT JOIN usuarios u ON a.responsavel_id = u.id
            WHERE a.prontuario_animal = ?
            ORDER BY a.data_adocao DESC, a.id DESC
        """, (prontuario,))
        adocoes = cursor.fetchall()

        cursor.execute("""
            SELECT ag.*, u.nome_completo_pessoa AS responsavel_nome
            FROM agenda_eventos ag
            LEFT JOIN usuarios u ON ag.responsavel_id = u.id
            WHERE ag.prontuario_animal = ?
            ORDER BY ag.data_evento DESC, ag.hora_evento DESC, ag.id DESC
        """, (prontuario,))
        agenda = cursor.fetchall()

        cursor.execute("""
            SELECT ap.*, u.nome_completo_pessoa AS nome_responsavel
            FROM aplicacoes_medicamentos ap
            LEFT JOIN usuarios u ON ap.responsavel_id = u.id
            WHERE ap.prontuario_animal = ?
            ORDER BY ap.data_aplicacao DESC, ap.id DESC
        """, (prontuario,))
        aplicacoes = cursor.fetchall()

        cursor.execute("""
            SELECT at.*, u.nome_completo_pessoa AS enviado_por_nome
            FROM attachments at
            LEFT JOIN usuarios u ON at.uploaded_by = u.id
            WHERE at.animal_id = ?
            ORDER BY at.created_at DESC, at.id DESC
        """, (prontuario,))
        anexos = cursor.fetchall()

        return {
            "animal": animal,
            "consultas": consultas,
            "adocoes": adocoes,
            "agenda": agenda,
            "aplicacoes": aplicacoes,
            "anexos": anexos,
            "documentos_tutor": obter_documentos_tutor(animal),
            "endereco_tutor": montar_endereco_animal(animal),
        }
    finally:
        conexao.close()

def normalizar_texto_gui(texto):
    texto = (texto or "").strip().lower()
    substituicoes = {
        "á": "a",
        "à": "a",
        "â": "a",
        "ã": "a",
        "é": "e",
        "ê": "e",
        "í": "i",
        "ó": "o",
        "ô": "o",
        "õ": "o",
        "ú": "u",
        "ç": "c",
    }
    for origem, destino in substituicoes.items():
        texto = texto.replace(origem, destino)
    return " ".join(texto.split())

GUI_FAQ = [
    {
        "palavras": ("cadastro", "cadastrar", "animal novo", "novo animal", "registrar animal"),
        "resposta": "Para cadastrar um animal, entre no painel do Editor, clique em 'Adicionar Animal', preencha os dados do animal, do tutor e envie os documentos do tutor antes de salvar.",
        "sugestoes": ["Como registrar triagem?", "Onde vejo os documentos do tutor?", "Quem pode editar o animal?"],
    },
    {
        "palavras": ("triagem", "triagem pendente", "pre triagem"),
        "resposta": "A triagem é uma pré-consulta temporária feita pelo Editor. Depois de salva, ela fica pendente no prontuário até o Veterinário realizar o atendimento, momento em que a pendência é baixada.",
        "sugestoes": ["Como abrir o prontuário?", "Como registrar um procedimento?", "Como anexar exame?"],
    },
    {
        "palavras": ("adocao", "adotar", "termo de adocao", "adotante"),
        "resposta": "A adoção fica vinculada ao animal. Use o botão 'Adoção' ou abra o prontuário, registre os dados do adotante e depois gere o termo de adoção em PDF para impressão.",
        "sugestoes": ["Quem pode registrar adoção?", "Onde vejo adoções antigas?", "Como editar dados do tutor?"],
    },
    {
        "palavras": ("receita", "remedio", "medicamento", "prescricao"),
        "resposta": "A receita deve ser gerada a partir do atendimento do animal. Registre o procedimento, depois use 'Gerar Receita' para emitir o PDF com animal, tutor e medicações.",
        "sugestoes": ["Como registrar procedimento?", "Como ver receitas antigas?", "Quem pode gerar receita?"],
    },
    {
        "palavras": ("eutanasia", "termo de eutanasia", "eutanasia", "obito"),
        "resposta": "O termo de eutanásia usa os dados do animal e do tutor para gerar um PDF simples para impressão e assinatura física. Não há assinatura online no sistema.",
        "sugestoes": ["Como abrir o termo?", "Quem gera o PDF?", "Onde fica salvo no histórico?"],
    },
    {
        "palavras": ("agenda", "agendar", "consulta", "retorno", "remarcar"),
        "resposta": "A agenda serve para vincular consulta ao prontuário. Informe data, hora, responsável e, se possível, relacione o prontuário do animal para manter o histórico organizado.",
        "sugestoes": ["Quem pode agendar?", "Como abrir o prontuário pela agenda?", "Como marcar concluído?"],
    },
    {
        "palavras": ("documento", "cpf", "anexo", "comprovante", "identidade", "arquivo"),
        "resposta": "Os documentos do tutor ficam no prontuário do animal. Se o arquivo foi enviado no cadastro ou triagem, ele deve aparecer na área de documentos do tutor ou anexos clínicos.",
        "sugestoes": ["Onde vejo o prontuário?", "Como anexar exame?", "Quem pode baixar documentos?"],
    },
    {
        "palavras": ("leitor", "filtro", "pesquisa", "buscar", "pesquisar"),
        "resposta": "O perfil Leitor pode pesquisar por nome, prontuário, tutor, CPF e espécie para consultar histórico, agenda, adoções, receitas e documentos sem editar dados.",
        "sugestoes": ["Como abrir o prontuário?", "O leitor pode editar?", "Como filtrar por espécie?"],
    },
    {
        "palavras": ("prontuario", "historico", "historico do animal", "ficha"),
        "resposta": "O prontuário consolida dados do animal, tutor, triagem, documentos, agenda, aplicações, adoções e histórico de procedimentos em uma única tela.",
        "sugestoes": ["Quem pode abrir o prontuário?", "Como editar o animal?", "Onde vejo os anexos?"],
    },
    {
        "palavras": ("procedimento", "tipos de procedimento", "consulta clinica", "vacinacao", "castracao", "cirurgia", "denuncia"),
        "resposta": "O Veterinário trabalha por procedimento. Ele abre o animal, escolhe o tipo de procedimento, registra os dados clínicos e tudo fica salvo no histórico do prontuário.",
        "sugestoes": ["Como gerar receita depois?", "Como lançar triagem?", "Como ver procedimentos antigos?"],
    },
    {
        "palavras": ("editar", "alterar", "corrigir cadastro", "editar animal", "editar tutor"),
        "resposta": "Administrador, Editor e Veterinário podem abrir o cadastro do animal e corrigir dados principais. O Leitor só consulta e não altera informações.",
        "sugestoes": ["Quem pode remover animal?", "Onde fica o botão editar?", "Como atualizar tutor?"],
    },
    {
        "palavras": ("perfil", "permissao", "permissoes", "acesso", "quem pode"),
        "resposta": "Editor cuida de cadastro, triagem, agenda, anexos e adoção. Veterinário cuida de procedimentos, histórico, receita e termo de eutanásia. Leitor consulta tudo com filtros, mas sem editar.",
        "sugestoes": ["O leitor pode editar?", "Quem gera receita?", "Quem registra adoção?"],
    },
]

def responder_gui(pergunta):
    texto = normalizar_texto_gui(pergunta)
    if not texto:
        return {
            "resposta": "Posso ajudar com cadastro, triagem, agenda, prontuário, procedimentos, adoção, receita, eutanásia, documentos e permissões. Pergunte de forma direta.",
            "sugestoes": [
                "Como cadastro um animal?",
                "Como gerar receita?",
                "Onde vejo os documentos do tutor?",
            ],
        }

    for item in GUI_FAQ:
        if any(palavra in texto for palavra in item["palavras"]):
            return {
                "resposta": item["resposta"],
                "sugestoes": item["sugestoes"],
            }

    return {
        "resposta": "Não achei uma resposta exata. Tente citar cadastro, triagem, agenda, prontuário, procedimento, adoção, receita, eutanásia, documentos ou permissões.",
        "sugestoes": [
            "Como registrar triagem?",
            "Como gerar termo de adoção?",
            "Onde vejo o histórico do animal?",
        ],
    }

@app.context_processor
def inject_home_endpoint():
    return {"home_endpoint": obter_home_usuario()}

criar_tabelas()
migrar_especies()
migrar_unidades()
migrar_colunas_animais()
migrar_agenda_eventos()

def executar_limpeza_chat_diaria(cursor):
    agora = datetime.now()
    horarios_limpeza = {8, 12, 16}
    if agora.hour not in horarios_limpeza:
        return

    marcador = f"{agora.date().isoformat()}-{agora.hour:02d}"
    cursor.execute("SELECT last_cleanup_date FROM chat_cleanup_state WHERE id = 1")
    row = cursor.fetchone()
    if row and row["last_cleanup_date"] == marcador:
        return

    cursor.execute("DELETE FROM chat_geral")
    cursor.execute("DELETE FROM chat_privado")
    cursor.execute("""
        INSERT INTO chat_cleanup_state (id, last_cleanup_date)
        VALUES (1, ?)
        ON CONFLICT(id) DO UPDATE SET last_cleanup_date = excluded.last_cleanup_date
    """, (marcador,))
    cursor.connection.commit()

def buscar_animal_por_prontuario(prontuario):
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("""
        SELECT a.*, s.nome AS especie
        FROM animais a
        LEFT JOIN species s ON a.species_id = s.id
        WHERE a.prontuario = ?
    """, (prontuario,))
    animal = cursor.fetchone()
    conexao.close()
    return animal

def obter_usuario_logado():
    if 'user_id' in session:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("SELECT id, nome_completo_pessoa, tipo, crmv FROM usuarios WHERE id = ?", (session['user_id'],))
        usuario = cursor.fetchone()
        conexao.close()
        return usuario
    return None

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form["usuario"]
        senha = request.form["senha"]

        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("SELECT id, tipo, nome_completo_pessoa, senha FROM usuarios WHERE usuario = ?", (usuario,))
        resultado = cursor.fetchone()
        conexao.close()

        if resultado and check_password_hash(resultado['senha'], senha):
            session['user_id'] = resultado['id']
            session['usuario_tipo'] = resultado['tipo']
            session['usuario_nome'] = resultado['nome_completo_pessoa']
            tipo_usuario = resultado['tipo'].lower()

            if tipo_usuario == "administrador":
                return redirect(url_for("admin"))
            elif tipo_usuario == "veterinario":
                return redirect(url_for("veterinario"))
            elif tipo_usuario == "editor":
                return redirect(url_for("editor"))
            elif tipo_usuario == "leitor":
                return redirect(url_for("leitor"))
            else:
                flash("Login realizado com sucesso!", "success")
                return redirect(url_for("veterinario"))
        else:
            flash("Usuario ou senha incorretos. Tente novamente.", "danger")
            return redirect(url_for("login"))
    
    return render_template("login.html")

@app.route("/admin")
def admin():
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("SELECT id, usuario, nome_completo_pessoa, tipo, crmv FROM usuarios")
    usuarios = cursor.fetchall()
    conexao.close()
    nome_usuario = session.get('usuario_nome', 'Admin')
    return render_template("admin.html", usuarios=usuarios, nome_usuario=nome_usuario)

@app.route("/admin/reset_sistema", methods=["POST"])
def reset_sistema():
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    confirmacao = (request.form.get("reset_confirm") or "").strip().upper()
    if confirmacao != "RESET":
        flash("Confirmação inválida. Digite RESET para continuar.", "danger")
        return redirect(url_for("admin"))

    admin_id = session.get('user_id')
    admin_nome = session.get('usuario_nome', 'Administrador')

    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        cursor.execute("BEGIN")
        cursor.execute("PRAGMA foreign_keys = OFF")
        cursor.execute("SELECT id FROM usuarios WHERE tipo = 'Administrador'")
        admins = [row["id"] for row in cursor.fetchall()]
        if not admins:
            raise sqlite3.Error("Nenhum administrador encontrado. Reset cancelado.")

        tabelas = listar_tabelas(cursor)
        protegidas = {"usuarios", "species", "unidades_medida", "audit_logs", "alembic_version"}
        for tabela in tabelas:
            if tabela in protegidas:
                continue
            cursor.execute(f"DELETE FROM {tabela}")

        cursor.execute("DELETE FROM usuarios WHERE tipo != 'Administrador'")
        seed_species(cursor)
        registrar_reset(cursor, admin_id, admin_nome)
        cursor.execute("PRAGMA foreign_keys = ON")
        conexao.commit()
        flash("Sistema resetado com sucesso. Administradores mantidos.", "success")
    except sqlite3.Error as e:
        conexao.rollback()
        flash(f"Erro ao resetar sistema: {e}", "danger")
    finally:
        conexao.close()

    return redirect(url_for("admin"))

@app.route("/criar_usuario", methods=["POST"])
def criar_usuario():
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    if request.method == "POST":
        nome_completo = request.form["nome"]
        usuario_login = request.form["usuario"]
        senha = generate_password_hash(request.form["senha"])
        tipo = request.form["tipo"]
        crmv = request.form.get("crmv") if tipo == "Veterinario" else None

        conexao = conectar_banco()
        cursor = conexao.cursor()
        try:
            cursor.execute("INSERT INTO usuarios (usuario, nome_completo_pessoa, senha, tipo, crmv) VALUES (?, ?, ?, ?, ?)", (usuario_login, nome_completo, senha, tipo, crmv))
            conexao.commit()
            flash(f"UsuÃ¡rio '{usuario_login}' criado com sucesso!", "success")
        except sqlite3.IntegrityError as e:
            flash(f"Erro: O nome de usuário '{usuario_login}' já¡ existe.", "danger")
        conexao.close()
    return redirect(url_for("admin"))

@app.route("/remover_usuario/<int:user_id>")
def remover_usuario(user_id):
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("DELETE FROM usuarios WHERE id = ?", (user_id,))
    conexao.commit()
    conexao.close()
    flash(f"Usuário com ID {user_id} removido com sucesso!", "success")
    return redirect(url_for("admin"))

@app.route("/editar_senha_form/<int:user_id>", methods=["GET"])
def editar_senha_form(user_id):
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("SELECT id, usuario, nome_completo_pessoa FROM usuarios WHERE id = ?", (user_id,))
    usuario = cursor.fetchone()
    conexao.close()
    if usuario:
        return render_template("alterar_senha_admin.html", usuario=usuario)
    else:
        flash("UsuÃ¡rio não encontrado.", "danger")
    return redirect(url_for("admin"))

@app.route("/alterar_senha", methods=["POST"])
def alterar_senha():
    if 'user_id' not in session or session['usuario_tipo'] != 'Administrador':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    user_id = request.form.get("user_id")
    nova_senha = generate_password_hash(request.form["nova_senha"])
    if user_id:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("UPDATE usuarios SET senha = ? WHERE id = ?", (nova_senha, user_id))
        conexao.commit()
        conexao.close()
        flash(f"Senha do usuário com ID {user_id} alterada com sucesso!", "success")
    else:
        flash("Erro: ID do usuÃ¡rio não fornecido.", "danger")
    return redirect(url_for("admin"))

@app.route("/alterar_minha_senha", methods=["GET", "POST"])
def alterar_minha_senha():
    if 'user_id' not in session:
        flash("Você precisa estar logado para alterar sua senha.", "danger")
        return redirect(url_for('login'))

    usuario_logado = obter_usuario_logado()
    if not usuario_logado:
        flash("Erro ao obter informações do usuário.", "danger")
        return redirect(url_for('perfil'))

    if request.method == "POST":
        senha_atual = request.form["senha_atual"]
        nova_senha = request.form["nova_senha"]
        confirmar_nova_senha = request.form["confirmar_nova_senha"]

        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("SELECT senha FROM usuarios WHERE id = ?", (session['user_id'],))
        resultado = cursor.fetchone()

        if resultado and check_password_hash(resultado['senha'], senha_atual):
            if nova_senha == confirmar_nova_senha:
                if nova_senha != senha_atual:
                    nova_senha_hash = generate_password_hash(nova_senha)
                    cursor.execute("UPDATE usuarios SET senha = ? WHERE id = ?", (nova_senha_hash, session['user_id']))
                    conexao.commit()
                    conexao.close()
                    flash("Senha alterada com sucesso!", "success")
                    return redirect(url_for('perfil'))
                else:
                    flash("A nova senha deve ser diferente da senha atual.", "warning")
            else:
                flash("A nova senha e a confirmação não coincidem.", "danger")
        else:
            flash("Senha atual incorreta.", "danger")
        conexao.close()

    return render_template("alterar_minha_senha.html", usuario=usuario_logado)

@app.route("/perfil")
def perfil():
    if 'user_id' not in session:
        flash("Você precisa estar logado para acessar seu perfil.", "danger")
        return redirect(url_for('login'))
    
    usuario_logado = obter_usuario_logado()
    nome_usuario = session.get('usuario_nome')
    tipo_usuario = session.get('usuario_tipo')
    
    return render_template("perfil.html", nome_usuario=nome_usuario, usuario=usuario_logado, tipo_usuario=tipo_usuario)

@app.route("/remover_animal/<int:prontuario>")
def remover_animal_rota(prontuario):
    if 'user_id' not in session or session['usuario_tipo'] not in ['Administrador', 'Editor']:
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    conexao = conectar_banco()
    if conexao:
        cursor = conexao.cursor()
        try:
            cursor.execute("UPDATE animais SET status = 'arquivado' WHERE prontuario = ?", (prontuario,))
            conexao.commit()
            flash(f"Animal com prontuário {prontuario} foi arquivado. Nenhum dado foi apagado.", "success")
        except sqlite3.Error as e:
            conexao.rollback()
            flash(f"Erro ao arquivar animal: {e}", "danger")
        finally:
            conexao.close()
    else:
        flash("Não foi possivel conectar ao banco de dados.", "danger")
    return redirect(url_for("editor"))

@app.route("/detalhes_animal/<int:prontuario>", methods=['GET'])
def detalhes_animal(prontuario):
    conexao = conectar_banco()
    if conexao:
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT a.*, s.nome AS especie, s.id AS species_id
            FROM animais a
            LEFT JOIN species s ON a.species_id = s.id
            WHERE a.prontuario = ?
        """, (prontuario,))
        animal = cursor.fetchone()
        
        # Busca última consulta do animal
        cursor.execute("""
            SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
            FROM procedimentos p
            LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
            WHERE p.prontuario_animal = ? AND p.queixa != 'Receita emitida'
            ORDER BY p.data_procedimento DESC, p.id DESC
            LIMIT 1
        """, (prontuario,))
        ultima_consulta = cursor.fetchone()
        
        conexao.close()
        if animal:
            animal_dict = dict(animal)
            if ultima_consulta:
                animal_dict['ultima_consulta'] = dict(ultima_consulta)
            else:
                animal_dict['ultima_consulta'] = None
            return jsonify(animal_dict)
        else:
            return jsonify({'error': 'Animal não encontrado'}), 404
    else:
        return jsonify({'error': 'Erro ao conectar ao banco de dados'}), 500

@app.route("/editor", methods=["GET", "POST"])
def editor():
    if 'user_id' not in session or session['usuario_tipo'] not in ['Administrador', 'Editor']:
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))
    query = request.args.get("query", "")
    species_filtro = request.args.get("species_id", "")
    cpf_existe = None
    conexao = conectar_banco()
    if not conexao:
        return render_template("editor.html", animais=[], query=query, cpf_existe=None, nome_usuario="Editor", species=[])

    cursor = conexao.cursor()
    species = listar_species_ativas(cursor)

    # Processar triagem se for submitted
    if request.method == "POST" and request.form.get("triagem"):
        triagem_prontuario = request.form.get("triagem_prontuario")
        triagem_peso = request.form.get("triagem_peso")
        triagem_queixa = request.form.get("triagem_queixa")
        triagem_medicamentos = request.form.get("triagem_medicamentos")

        # Processar anexo de exames
        triagem_anexo_exames = None
        if 'triagem_anexo_exames' in request.files:
            file = request.files['triagem_anexo_exames']
            if file and file.filename:
                documentos_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'documentos')
                ext = os.path.splitext(file.filename)[1]
                filename = f"{triagem_prontuario}_exames_{int(time.time())}{ext}"
                filepath = os.path.join(documentos_dir, filename)
                file.save(filepath)
                triagem_anexo_exames = filename

        if triagem_prontuario:
            try:
                cursor.execute("""
                    UPDATE animais SET
                        triagem_peso = ?,
                        triagem_queixa = ?,
                        triagem_medicamentos = ?,
                        triagem_anexo_exames = ?
                    WHERE prontuario = ?
                """, (triagem_peso, triagem_queixa, triagem_medicamentos, triagem_anexo_exames, triagem_prontuario))
                conexao.commit()
                flash("Triagem salva com sucesso!", "success")
            except sqlite3.Error as e:
                flash(f"Erro ao salvar triagem: {e}", "danger")
        else:
            flash("Selecione um animal para triagem.", "warning")
        conexao.close()
        return redirect(url_for("editor"))

    if request.method == "POST":
        nome_animal = request.form.get("nome_animal")
        raca = request.form.get("raca")
        sexo = request.form.get("sexo")
        species_id = request.form.get("species_id")
        cor = request.form.get("cor")
        idade = request.form.get("idade")
        idade_unidade = request.form.get("idade_unidade")
        nome_tutor = request.form.get("nome_tutor")
        cpf_tutor = normalizar_cpf(request.form.get("cpf_tutor"))
        telefone_tutor = request.form.get("telefone_tutor")
        email_tutor = request.form.get("email_tutor")
        cep = request.form.get("cep")
        estado = request.form.get("estado")
        bairro = request.form.get("bairro")
        rua = request.form.get("rua")
        observacoes = request.form.get("observacoes")

        # Processar uploads de documentos
        documento_identidade = None
        comprovante_residencia = None

        # Pasta para salvar documentos
        documentos_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'documentos')

        # Processar documento de identidade
        if 'documento_identidade' in request.files:
            file = request.files['documento_identidade']
            if file and file.filename:
                # Gera nome único baseado no CPF do tutor e timestamp
                ext = os.path.splitext(file.filename)[1]
                filename = f"{cpf_tutor}_documento_{int(time.time())}{ext}"
                filepath = os.path.join(documentos_dir, filename)
                file.save(filepath)
                documento_identidade = filename

        # Processar comprovante de residência
        if 'comprovante_residencia' in request.files:
            file = request.files['comprovante_residencia']
            if file and file.filename:
                ext = os.path.splitext(file.filename)[1]
                filename = f"{cpf_tutor}_residencia_{int(time.time())}{ext}"
                filepath = os.path.join(documentos_dir, filename)
                file.save(filepath)
                comprovante_residencia = filename

        if not nome_animal or not cpf_tutor:
            flash("Nome do animal e CPF do tutor são obrigatórios.", "danger")
            conexao.close()
            return render_template("editor.html", animais=[], query=query, cpf_existe=None, nome_usuario="Editor", species=species)
        
        # Validar CEP - apenas 35675000 ou 35675-000 sao permitidos
        if cep:
            cep_limpo = cep.replace('-', '').replace('.', '').strip()
            if cep_limpo != '35675000':
                flash("Impossivel Realizar cadastro localidadenao aceita", "danger")
                conexao.close()
                return render_template("editor.html", animais=[], query=query, cpf_existe=None, nome_usuario="Editor", species=species)

        if not species_id:
            species_id = obter_id_especie(cursor, "Outro")
        especie_nome = obter_nome_especie(cursor, species_id) or "Outro"

        try:
            cursor.execute("""
                INSERT INTO animais (nome_animal, raca, sexo, especie, species_id, cor, idade, idade_unidade, nome_tutor, cpf, telefone_tutor, email_tutor, cep, estado, bairro, rua, observacoes, documento_identidade, comprovante_residencia)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (nome_animal, raca, sexo, especie_nome, species_id, cor, idade, idade_unidade, nome_tutor, cpf_tutor, telefone_tutor, email_tutor, cep, estado, bairro, rua, observacoes, documento_identidade, comprovante_residencia))
            conexao.commit()
            flash(f"Animal '{nome_animal}' cadastrado com sucesso!","success")
            conexao.close()
            return redirect(url_for("editor"))
        except sqlite3.Error as e:
            flash(f"Erro ao cadastrar animal: {e}", "danger")

    animais = []
    if query:
        cursor.execute("""
            SELECT a.*, s.nome AS especie
            FROM animais a
            LEFT JOIN species s ON a.species_id = s.id
            WHERE (a.nome_animal LIKE ? OR a.cpf LIKE ? OR a.nome_tutor LIKE ?)
              AND (? = '' OR a.species_id = ?)
            ORDER BY nome_animal
        """, (f"%{query}%", f"%{query}%", f"%{query}%", species_filtro, species_filtro))
    else:
        cursor.execute("""
            SELECT a.*, s.nome AS especie
            FROM animais a
            LEFT JOIN species s ON a.species_id = s.id
            WHERE (? = '' OR a.species_id = ?)
            ORDER BY a.nome_animal
        """, (species_filtro, species_filtro))
    animais = cursor.fetchall()

    nome_usuario = session.get('usuario_nome', 'Editor')
    conexao.close()
    return render_template(
        "editor.html",
        animais=animais,
        query=query,
        cpf_existe=cpf_existe,
        nome_usuario=nome_usuario,
        species=species,
        species_filtro=species_filtro
    )

@app.route("/editar_animal_form/<int:prontuario>", methods=["GET"])
def editar_animal_form(prontuario):
    return redirect(url_for("editar_animal_page", prontuario=prontuario))

@app.route("/editar_animal", methods=["GET", "POST"])
def editar_animal():
    if request.method == "GET":
        prontuario = request.args.get('prontuario')
        if prontuario:
            return redirect(url_for('editar_animal_page', prontuario=prontuario))
        flash("Prontuário não especificado.", "danger")
        return redirect(url_for('editor'))

    prontuario = request.form.get("prontuario")
    if not prontuario:
        flash("Prontuário não especificado.", "danger")
        return redirect(url_for("editor"))
    return redirect(url_for("editar_animal_page", prontuario=prontuario), code=307)

@app.route("/estoque", methods=["GET", "POST"])
def estoque():
    if not usuario_tem_permissao('Administrador', 'Editor'):
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    conexao = conectar_banco()
    cursor = conexao.cursor()
    unidades = listar_unidades_ativas(cursor)

    if request.method == "POST":
        form_tipo = request.form.get("form_tipo")
        try:
            if form_tipo == "novo_item":
                nome_item = request.form.get("nome_item", "").strip()
                descricao = request.form.get("descricao")
                unidade_base_id = request.form.get("unidade_base_id")
                embalagem_nome = (request.form.get("embalagem_nome") or "").strip() or None
                embalagem_conteudo = request.form.get("embalagem_conteudo")
                quantidade_inicial = request.form.get("quantidade_inicial")
                quantidade_minima = request.form.get("quantidade_minima") or 0

                if not nome_item:
                    flash("O nome do item é obrigatório.", "danger")
                else:
                    if not unidade_base_id:
                        flash("Selecione a unidade base.", "danger")
                        return redirect(url_for('estoque'))

                    cursor.execute(
                        "SELECT id, codigo, nome, permite_decimal FROM unidades_medida WHERE id = ?",
                        (unidade_base_id,)
                    )
                    unidade_base = cursor.fetchone()
                    if not unidade_base:
                        flash("Unidade base inválida.", "danger")
                        return redirect(url_for('estoque'))

                    try:
                        quantidade_valor = validar_quantidade(quantidade_inicial or 0, unidade_base["permite_decimal"])
                        quantidade_minima_valor = validar_quantidade(quantidade_minima, unidade_base["permite_decimal"])
                    except ValueError:
                        flash("Informe valores numéricos para quantidade.", "danger")
                        return redirect(url_for('estoque'))
                    if quantidade_valor is None or quantidade_minima_valor is None:
                        flash("Quantidade inválida para a unidade selecionada.", "danger")
                        return redirect(url_for('estoque'))

                    fator_conversao = None
                    if embalagem_nome:
                        embalagem_conteudo_valor = validar_quantidade(embalagem_conteudo, unidade_base["permite_decimal"])
                        if embalagem_conteudo_valor is None or embalagem_conteudo_valor <= 0:
                            flash("Informe o conteúdo da embalagem com valor válido.", "danger")
                            return redirect(url_for('estoque'))
                        fator_conversao = embalagem_conteudo_valor

                    cursor.execute("""
                        INSERT INTO estoque_itens (
                            nome, descricao, unidade, unidade_base_id, permite_decimal,
                            embalagem_nome, embalagem_conteudo, embalagem_unidade_id, fator_conversao,
                            quantidade_atual, quantidade_minima, atualizado_em
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        nome_item, descricao, unidade_base["codigo"], unidade_base["id"], unidade_base["permite_decimal"],
                        embalagem_nome, fator_conversao, unidade_base["id"], fator_conversao,
                        quantidade_valor, quantidade_minima_valor, datetime.now().isoformat()
                    ))
                    conexao.commit()
                    flash(f"Item '{nome_item}' adicionado ao estoque!", "success")

            elif form_tipo == "movimento":
                item_id = request.form.get("item_id")
                tipo_movimento = request.form.get("tipo_movimento")
                modo_lancamento = request.form.get("modo_lancamento") or "base"
                quantidade = request.form.get("quantidade")
                observacao = request.form.get("observacao")
                prontuario_relacionado = request.form.get("prontuario_relacionado") or None

                if not item_id or tipo_movimento not in ['entrada', 'saida']:
                    flash("Preencha todos os campos da movimentação.", "danger")
                    return redirect(url_for('estoque'))

                cursor.execute("""
                    SELECT i.*, u.nome AS unidade_nome, u.codigo AS unidade_codigo, u.permite_decimal
                    FROM estoque_itens i
                    LEFT JOIN unidades_medida u ON i.unidade_base_id = u.id
                    WHERE i.id = ?
                """, (item_id,))
                item = cursor.fetchone()
                if not item:
                    flash("Item não encontrado.", "danger")
                    return redirect(url_for('estoque'))

                quantidade_valor = validar_quantidade(quantidade, item["permite_decimal"] if item["permite_decimal"] is not None else 1)
                if quantidade_valor is None or quantidade_valor <= 0:
                    flash("Quantidade inválida para a unidade do item.", "danger")
                    return redirect(url_for('estoque'))

                quantidade_base = quantidade_valor
                if modo_lancamento == "embalagem":
                    if not item["fator_conversao"] or not item["embalagem_nome"]:
                        flash("Item sem embalagem configurada.", "danger")
                        return redirect(url_for('estoque'))
                    if not float(quantidade_valor).is_integer():
                        flash("Quantidade de embalagens deve ser inteira.", "danger")
                        return redirect(url_for('estoque'))
                    quantidade_base = quantidade_valor * item["fator_conversao"]

                novo_total = item['quantidade_atual'] + quantidade_base if tipo_movimento == 'entrada' else item['quantidade_atual'] - quantidade_base
                if novo_total < 0:
                    flash("Estoque insuficiente para a saída solicitada.", "danger")
                    return redirect(url_for('estoque'))

                cursor.execute(
                    "UPDATE estoque_itens SET quantidade_atual=?, atualizado_em=? WHERE id=?",
                    (novo_total, datetime.now().isoformat(), item_id)
                )
                if modo_lancamento == "embalagem":
                    observacao = observacao or ""
                    observacao = f"{observacao} (embalagem: {int(quantidade_valor)} {item['embalagem_nome']})".strip()
                cursor.execute("""
                    INSERT INTO estoque_movimentos (item_id, tipo, quantidade, observacao, prontuario_animal, realizado_por, criado_em)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (item_id, tipo_movimento, quantidade_base, observacao, prontuario_relacionado, session.get('user_id'), datetime.now().isoformat()))
                conexao.commit()
                flash("Movimentação registrada!", "success")
        except sqlite3.Error as e:
            conexao.rollback()
            flash(f"Erro ao atualizar estoque: {e}", "danger")

        conexao.close()
        return redirect(url_for('estoque'))

    cursor.execute("""
        SELECT i.*, u.nome AS unidade_nome, u.codigo AS unidade_codigo
        FROM estoque_itens i
        LEFT JOIN unidades_medida u ON i.unidade_base_id = u.id
        ORDER BY i.nome
    """)
    itens = cursor.fetchall()
    cursor.execute("""
        SELECT m.*, i.nome AS item_nome, u.nome_completo_pessoa AS responsavel_nome, um.codigo AS unidade_codigo
        FROM estoque_movimentos m
        LEFT JOIN estoque_itens i ON m.item_id = i.id
        LEFT JOIN usuarios u ON m.realizado_por = u.id
        LEFT JOIN unidades_medida um ON i.unidade_base_id = um.id
        ORDER BY m.criado_em DESC
        LIMIT 20
    """)
    movimentos = cursor.fetchall()
    alertas = [item for item in itens if item['quantidade_atual'] <= item['quantidade_minima']]
    conexao.close()

    return render_template(
        "estoque.html",
        itens=itens,
        movimentos=movimentos,
        alertas=alertas,
        nome_usuario=session.get('usuario_nome'),
        unidades=unidades
    )

@app.route("/veterinario", methods=["GET"])
def veterinario():
    if 'user_id' not in session or session['usuario_tipo'] not in ['Administrador', 'Veterinario', 'Editor']:
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    query = request.args.get("query", "")
    species_filtro = request.args.get("species_id", "")
    animais = []
    conexao = conectar_banco()
    cursor = conexao.cursor()
    species = listar_species_ativas(cursor)
    usuario_tipo = session.get('usuario_tipo')
    usuario_id = session.get('user_id')

    if query:
        cursor.execute("""
            SELECT a.*, s.nome AS especie
            FROM animais a
            LEFT JOIN species s ON a.species_id = s.id
            WHERE (
                a.nome_animal LIKE ?
                OR a.cpf LIKE ?
                OR a.nome_tutor LIKE ?
                OR CAST(a.prontuario AS TEXT) LIKE ?
            )
              AND (? = '' OR a.species_id = ?)
              AND COALESCE(a.status, '') NOT IN ('obito', 'arquivado')
            ORDER BY a.nome_animal
        """, (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%", species_filtro, species_filtro))
        animais = cursor.fetchall()
        if len(animais) == 0:
            cursor.execute("""
                SELECT a.*, s.nome AS especie
                FROM animais a
                LEFT JOIN species s ON a.species_id = s.id
                WHERE (
                    a.nome_animal LIKE ?
                    OR a.cpf LIKE ?
                    OR a.nome_tutor LIKE ?
                    OR CAST(a.prontuario AS TEXT) LIKE ?
                )
                  AND (? = '' OR s.nome = ?)
                  AND COALESCE(a.status, '') NOT IN ('obito', 'arquivado')
                ORDER BY a.nome_animal
            """, (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%", species_filtro, species_filtro))
            animais = cursor.fetchall()

    triagens_params = []
    triagens_sql = """
        SELECT a.*, s.nome AS especie
        FROM animais a
        LEFT JOIN species s ON a.species_id = s.id
        WHERE (
            a.triagem_queixa IS NOT NULL
            OR a.triagem_peso IS NOT NULL
            OR a.triagem_medicamentos IS NOT NULL
            OR a.triagem_anexo_exames IS NOT NULL
        )
          AND COALESCE(a.status, '') NOT IN ('obito', 'arquivado')
    """
    if species_filtro:
        triagens_sql += " AND (a.species_id = ? OR s.nome = ?)"
        triagens_params.extend([species_filtro, species_filtro])
    triagens_sql += " ORDER BY a.prontuario DESC"
    cursor.execute(triagens_sql, triagens_params)
    triagens_pendentes = cursor.fetchall()

    hoje = datetime.now().date()
    hoje_str = hoje.isoformat()
    proxima_semana = (hoje + timedelta(days=7)).isoformat()

    # Administradores e Editores veem todos os eventos, Veterinários só veem os seus
    if usuario_tipo == 'Veterinario':
        cursor.execute("""
            SELECT e.*, a.nome_animal, a.nome_tutor, a.status AS animal_status
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            WHERE e.data_evento = ? AND e.responsavel_id = ?
              AND COALESCE(e.status, 'Agendado') NOT IN ('Concluído', 'Cancelado')
            ORDER BY e.hora_evento ASC
        """, (hoje_str, usuario_id))
    else:
        cursor.execute("""
            SELECT e.*, a.nome_animal, a.nome_tutor, a.status AS animal_status
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            WHERE e.data_evento = ?
              AND COALESCE(e.status, 'Agendado') NOT IN ('Concluído', 'Cancelado')
            ORDER BY e.hora_evento ASC
        """, (hoje_str,))
    eventos_hoje = cursor.fetchall()

    if usuario_tipo == 'Veterinario':
        cursor.execute("""
            SELECT e.*, a.nome_animal, a.nome_tutor, a.status AS animal_status
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            WHERE e.data_evento > ? AND e.data_evento <= ? AND e.responsavel_id = ?
              AND COALESCE(e.status, 'Agendado') NOT IN ('Concluído', 'Cancelado')
            ORDER BY e.data_evento ASC, e.hora_evento ASC
        """, (hoje_str, proxima_semana, usuario_id))
    else:
        cursor.execute("""
            SELECT e.*, a.nome_animal, a.nome_tutor, a.status AS animal_status
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            WHERE e.data_evento > ? AND e.data_evento <= ?
              AND COALESCE(e.status, 'Agendado') NOT IN ('Concluído', 'Cancelado')
            ORDER BY e.data_evento ASC, e.hora_evento ASC
        """, (hoje_str, proxima_semana))
    eventos_proximos = cursor.fetchall()

    cursor.execute("""
        SELECT p.*, a.nome_animal, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN animais a ON p.prontuario_animal = a.prontuario
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        ORDER BY p.data_procedimento DESC, p.id DESC
        LIMIT 3
    """)
    historico_consultas = cursor.fetchall()

    # Busca todas as consultas (excluindo receitas)
    cursor.execute("""
        SELECT p.*, a.nome_animal, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN animais a ON p.prontuario_animal = a.prontuario
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.queixa != 'Receita emitida'
        ORDER BY p.data_procedimento DESC, p.id DESC
    """)
    todas_consultas = cursor.fetchall()
    
    # Busca todas as receitas geradas
    cursor.execute("""
        SELECT p.*, a.nome_animal, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN animais a ON p.prontuario_animal = a.prontuario
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.queixa = 'Receita emitida'
        ORDER BY p.data_procedimento DESC, p.id DESC
    """)
    todas_receitas = cursor.fetchall()


    conexao.close()
    nome_usuario = session.get('usuario_nome', 'VeterinÃ¡rio')
    return render_template(
        "veterinario.html",
        animais=animais,
        query=query,
        nome_usuario=nome_usuario,
        triagens_pendentes=triagens_pendentes,
        eventos_hoje=eventos_hoje,
        eventos_proximos=eventos_proximos,
        historico_consultas=historico_consultas,
        todas_consultas=todas_consultas,
        todas_receitas=todas_receitas,
        species=species,
        species_filtro=species_filtro
    )

@app.route("/consultar_animal/<int:prontuario>", methods=["GET", "POST"])
def consultar_animal(prontuario):
    if 'user_id' not in session or session['usuario_tipo'] != 'Veterinario':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    animal = buscar_animal_por_prontuario(prontuario)
    if not animal:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for('veterinario'))

    # Verificar se o animal já está em status de óbito - não permite novos procedimentos
    if animal['status'] == 'obito':
        flash("Este animal está registrado como óbito. Não é permitido realizar novos procedimentos.", "danger")
        return redirect(url_for('detalhes_animal', prontuario=prontuario))

    conexao = conectar_banco()
    cursor = conexao.cursor()
    veterinario_logado = obter_usuario_logado()
    veterinario_id = veterinario_logado['id'] if veterinario_logado else None

    if request.method == "POST":
        data_procedimento = request.form["data_procedimento"]
        tipo_consulta = request.form.get("tipo_consulta", "clinica")
        queixa = request.form["queixa"]
        anamnese = request.form["anamnese"]
        remedios = request.form.get("remedios")
        castracao = request.form.get("castracao")

        if tipo_consulta == "triagem":
            flash("Triagem é uma pré-consulta temporária do Editor e não pode ser registrada como procedimento veterinário.", "warning")
            conexao.close()
            return redirect(url_for('consultar_animal', prontuario=prontuario))
        
        # Novos campos específicos para Castração
        avaliacao_clinica = request.form.get("avaliacao_clinica")
        medicamentos_aplicados = request.form.get("medicamentos_aplicados")
        intercorrencias = request.form.get("intercorrencias")
        status_procedimento = request.form.get("status_procedimento")
        
        # Se o animal já foi castrado, mantém como "Castrado"
        cursor.execute("SELECT COUNT(*) FROM procedimentos WHERE prontuario_animal = ? AND castracao = 'Sim'", (prontuario,))
        if cursor.fetchone()[0] > 0:
            castracao = "Sim"
        elif not castracao:
            castracao = None
        
        # Regras de negócio para tipo de consulta
        if tipo_consulta == "castracao":
            # Se o status do procedimento for "sucesso", marcar animal como castrado
            if status_procedimento == "sucesso":
                cursor.execute("UPDATE animais SET castrado = 1 WHERE prontuario = ?", (prontuario,))
                castracao = "Sim"
            # Adiciona campos específicos à anamnese
            if avaliacao_clinica or medicamentos_aplicados or intercorrencias:
                anamnese_extra = f"Avaliação Clínica: {avaliacao_clinica or 'Não informada'}\n"
                anamnese_extra += f"Medicamentos Aplicados: {medicamentos_aplicados or 'Nenhum'}\n"
                anamnese_extra += f"Intercorrências: {intercorrencias or 'Nenhuma'}\n"
                anamnese_extra += f"Status: {status_procedimento or 'Não informado'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra
        elif tipo_consulta == "eutanasia":
            # Campos para eutanásia (documento legal)
            hora_eutanasia = request.form.get("hora_eutanasia")
            justificativa_clinica = request.form.get("justificativa_clinica")
            metodo_utilizado = request.form.get("metodo_utilizado")
            termo_consentimento = request.form.get("termo_consentimento")
            destinacao_corpo = request.form.get("destinacao_corpo")
            
            # Adiciona campos específicos à anamnese
            if justificativa_clinica or metodo_utilizado or destinacao_corpo:
                anamnese_extra = f"--- EUTANÁSIA ---\n"
                anamnese_extra += f"Data/Hora: {hora_eutanasia or 'Não informada'}\n"
                anamnese_extra += f"Justificativa Clínica: {justificativa_clinica or 'Não informada'}\n"
                anamnese_extra += f"Método/Procedimento: {metodo_utilizado or 'Não informado'}\n"
                anamnese_extra += f"Termo de Consentimento: {'Assinado' if termo_consentimento == 'sim' else 'Não assinado'}\n"
                anamnese_extra += f"Destinação do Corpo: {destinacao_corpo or 'Não informada'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra
        elif tipo_consulta == "obito":
            # Campos para óbito (simples registro de morte)
            hora_obito = request.form.get("hora_obito")
            causa_obito = request.form.get("causa_obito")
            destinacao_corpo_obito = request.form.get("destinacao_corpo_obito")
            
            # Adiciona campos específicos à anamnese
            if causa_obito or destinacao_corpo_obito:
                anamnese_extra = f"--- ÓBITO ---\n"
                anamnese_extra += f"Data/Hora do Óbito: {hora_obito or 'Não informada'}\n"
                anamnese_extra += f"Causa da Morte: {causa_obito or 'Não informada'}\n"
                anamnese_extra += f"Destinação do Corpo: {destinacao_corpo_obito or 'Não informada'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra
            
            # Atualizar animal como Óbito
            cursor.execute("UPDATE animais SET status = 'obito' WHERE prontuario = ?", (prontuario,))
        elif tipo_consulta == "vacinacao":
            # Novos campos para vacinação
            tipo_vacina = request.form.get("tipo_vacina")
            fabricante_lote = request.form.get("fabricante_lote")
            data_revacinacao = request.form.get("data_revacinacao")
            via_aplicacao = request.form.get("via_aplicacao")
            
            # Adiciona campos específicos de vacinação à anamnese
            if tipo_vacina or fabricante_lote or via_aplicacao:
                anamnese_extra = f"--- VACINAÇÃO ---\n"
                anamnese_extra += f"Tipo de Vacina: {tipo_vacina or 'Não informado'}\n"
                anamnese_extra += f"Fabricante/Lote: {fabricante_lote or 'Não informado'}\n"
                anamnese_extra += f"Data de Revacinação: {data_revacinacao or 'Não informada'}\n"
                anamnese_extra += f"Via de Aplicação: {via_aplicacao or 'Não informada'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra
        elif tipo_consulta == "cirurgia":
            # Novos campos para cirurgia
            diagnostico_preoperatorio = request.form.get("diagnostico_preoperatorio")
            descricao_cirurgica = request.form.get("descricao_cirurgica")
            tipo_anestesia = request.form.get("tipo_anestesia")
            risco_cirurgico = request.form.get("risco_cirurgico")
            tipo_cirurgia = request.form.get("tipo_cirurgia")
            
            # Adiciona campos específicos de cirurgia à anamnese
            if diagnostico_preoperatorio or descricao_cirurgica or tipo_anestesia or risco_cirurgico or tipo_cirurgia:
                anamnese_extra = f"--- CIRURGIA ---\n"
                anamnese_extra += f"Diagnóstico Pré-Operatório: {diagnostico_preoperatorio or 'Não informado'}\n"
                anamnese_extra += f"Descrição Cirúrgica: {descricao_cirurgica or 'Não informada'}\n"
                anamnese_extra += f"Tipo de Anestesia: {tipo_anestesia or 'Não informada'}\n"
                anamnese_extra += f"Em Baixo Realizou Exames: {risco_cirurgico or 'Não informado'}\n"
                anamnese_extra += f"Tipo de Cirurgia: {tipo_cirurgia or 'Não informado'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra
        elif tipo_consulta == "consulta_denuncia":
            # Novos campos para consulta sob denúncia
            tipo_denuncia = request.form.get("tipo_denuncia")
            condicao_corporal = request.form.get("condicao_corporal")
            parasitas = request.form.getlist("parasitas")
            sinais_maus_tratos = request.form.get("sinais_maus_tratos")
            parecer_tecnico = request.form.get("parecer_tecnico")
            
            # Adiciona campos específicos de denúncia à anamnese
            if tipo_denuncia or condicao_corporal or sinais_maus_tratos or parecer_tecnico:
                anamnese_extra = f"--- CONSULTA SOB DENÚNCIA ---\n"
                anamnese_extra += f"Tipo de Denúncia: {tipo_denuncia or 'Não informado'}\n"
                anamnese_extra += f"Condição Corporal (1-5): {condicao_corporal or 'Não informada'}\n"
                anamnese_extra += f"Presença de Parasitas: {', '.join(parasitas) if parasitas else 'Não informado'}\n"
                anamnese_extra += f"Sinais de Maus-Tratos: {sinais_maus_tratos or 'Não informado'}\n"
                anamnese_extra += f"Parecer Técnico: {parecer_tecnico or 'Não informado'}\n"
                if anamnese:
                    anamnese = anamnese + "\n\n" + anamnese_extra
                else:
                    anamnese = anamnese_extra

        vacunas = request.form.get("vacinas")
        peso = request.form.get("peso")
        observacoes = request.form.get("observacoes")

        try:
            cursor.execute("""
                INSERT INTO procedimentos (prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese, remedios, castracao, vacinas, peso, observacoes, veterinario_responsavel)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (prontuario, data_procedimento, tipo_consulta, queixa, anamnese, remedios, castracao, vacunas, peso, observacoes, veterinario_id))
            conexao.commit()
            
            # Limpa os campos de triagem do animal após salvar qualquer consulta
            cursor.execute("""
                UPDATE animais SET
                    triagem_peso = NULL,
                    triagem_queixa = NULL,
                    triagem_medicamentos = NULL,
                    triagem_anexo_exames = NULL
                WHERE prontuario = ?
            """, (prontuario,))
            conexao.commit()
            
            # Mensagem de sucesso personalizada por tipo de consulta
            if tipo_consulta == 'eutanasia':
                flash("Eutanásia registrada com sucesso!", "success")
            elif tipo_consulta == 'obito':
                flash("Óbito registrado com sucesso!", "success")
            elif tipo_consulta == 'consulta_denuncia':
                flash("Procedimento de denúncia registrado com sucesso!", "success")
            else:
                flash("Procedimento registrado com sucesso!", "success")
            if request.form.get("redirect_receita") == "1":
                return redirect(url_for('gerar_receita_form', prontuario_animal=prontuario))
            if request.form.get("redirect_login") == "1":
                return redirect(url_for('veterinario'))
            return redirect(url_for('consultar_animal', prontuario=prontuario))
        except sqlite3.Error as e:
            flash(f"Erro ao registrar consulta: {e}", "danger")

    cursor.execute("""
        SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.prontuario_animal = ?
        ORDER BY p.data_procedimento DESC, p.id DESC
    """, (prontuario,))
    consultas = cursor.fetchall()

    # Busca receitas geradas (procedimentos com "Receita emitida")
    cursor.execute("""
        SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.prontuario_animal = ? AND p.queixa = 'Receita emitida'
        ORDER BY p.data_procedimento DESC, p.id DESC
    """, (prontuario,))
    receitas = cursor.fetchall()

    # Verifica se o animal já foi castrado
    cursor.execute("SELECT COUNT(*) FROM procedimentos WHERE prontuario_animal = ? AND castracao = 'Sim'", (prontuario,))
    ja_castrado = cursor.fetchone()[0] > 0
    
    # Busca histórico de adoções
    cursor.execute("""
        SELECT a.*, u.nome_completo_pessoa AS nome_responsavel
        FROM adocoes a
        LEFT JOIN usuarios u ON a.responsavel_id = u.id
        WHERE a.prontuario_animal = ?
        ORDER BY a.data_adocao DESC
    """, (prontuario,))
    adocoes = cursor.fetchall()

    return render_template(
        "consultar_animal.html",
        animal=animal,
        consultas=consultas,
        receitas=receitas,
        data_atual=datetime.now().strftime("%Y-%m-%d"),
        ja_castrado=ja_castrado,
        adocoes=adocoes
    )

@app.route("/animal/<int:prontuario>/editar", methods=["GET", "POST"])
def editar_animal_page(prontuario):
    # Verifica permissão: Administrador, Veterinário ou Editor podem ver detalhes
    # Mas apenas Administrador e Veterinário podem editar
    if not usuario_tem_permissao('Administrador', 'Veterinario', 'Editor'):
        flash("Acesso restrito. Apenas Administradores, Veterinários e Editores podem acessar dados do animal.", "danger")
        abort(403)
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    # Busca dados do animal
    cursor.execute("SELECT * FROM animais WHERE prontuario = ?", (prontuario,))
    animal = cursor.fetchone()
    
    if not animal:
        flash("Animal não encontrado.", "danger")
        conexao.close()
        return redirect(url_for('veterinario'))
    
    # Busca espécies para o dropdown
    cursor.execute("SELECT * FROM species WHERE ativo = 1")
    species = cursor.fetchall()
    
    # Busca última consulta do animal
    cursor.execute("""
        SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.prontuario_animal = ? AND p.queixa != 'Receita emitida'
        ORDER BY p.data_procedimento DESC, p.id DESC
        LIMIT 1
    """, (prontuario,))
    ultima_consulta = cursor.fetchone()
    
    if request.method == "POST":
        # Verifica permissão para editar: Administrador, Veterinário ou Editor podem editar
        if not usuario_tem_permissao('Administrador', 'Veterinario', 'Editor'):
            flash("Acesso restrito. Apenas Administradores, Veterinários e Editores podem editar dados do animal.", "danger")
            conexao.close()
            return redirect(url_for('consultar_animal', prontuario=prontuario))
        
        # Atualiza os dados do animal
        nome_animal = request.form.get("nome_animal")
        species_id = request.form.get("species_id")
        raca = request.form.get("raca")
        sexo = request.form.get("sexo")
        cor = request.form.get("cor")
        idade = request.form.get("idade")
        idade_unidade = request.form.get("idade_unidade")
        nome_tutor = request.form.get("nome_tutor")
        cpf = normalizar_cpf(request.form.get("cpf"))
        telefone_tutor = request.form.get("telefone_tutor")
        email_tutor = request.form.get("email_tutor")
        cep = request.form.get("cep")
        estado = request.form.get("estado")
        bairro = request.form.get("bairro")
        rua = request.form.get("rua")
        observacoes = request.form.get("observacoes")

        if not species_id:
            species_id = obter_id_especie(cursor, "Outro")
        especie_nome = obter_nome_especie(cursor, species_id) or "Outro"

        if cep:
            cep_limpo = cep.replace('-', '').replace('.', '').strip()
            if cep_limpo != '35675000':
                flash("Impossivel Realizar cadastro localidadenao aceita", "danger")
                conexao.close()
                return redirect(url_for('editar_animal_page', prontuario=prontuario))
        
        try:
            cursor.execute("""
                UPDATE animais SET
                    nome_animal = ?,
                    species_id = ?,
                    especie = ?,
                    raca = ?,
                    sexo = ?,
                    cor = ?,
                    idade = ?,
                    idade_unidade = ?,
                    nome_tutor = ?,
                    cpf = ?,
                    telefone_tutor = ?,
                    email_tutor = ?,
                    cep = ?,
                    estado = ?,
                    bairro = ?,
                    rua = ?,
                    observacoes = ?
                WHERE prontuario = ?
            """, (nome_animal, species_id, especie_nome, raca, sexo, cor, idade, idade_unidade, nome_tutor, cpf, telefone_tutor, email_tutor, cep, estado, bairro, rua, observacoes, prontuario))
            conexao.commit()
            # Redireciona para a home correta do usuário
            usuario_tipo = session.get('usuario_tipo')
            if usuario_tipo == 'Veterinario':
                flash("Dados do animal atualizados com sucesso!", "success")
                return redirect(url_for('veterinario'))
            elif usuario_tipo == 'Editor':
                flash("Dados do animal atualizados com sucesso!", "success")
                return redirect(url_for('editor'))
            elif usuario_tipo == 'Administrador':
                flash("Dados do animal atualizados com sucesso!", "success")
                return redirect(url_for('admin'))
            else:
                flash("Dados do animal atualizados com sucesso!", "success")
                return redirect(url_for('veterinario'))
        except sqlite3.Error as e:
            flash(f"Erro ao atualizar dados: {e}", "danger")
    
    # GET request - mostra o formulário de edição
    conexao.close()
    return render_template("editar_animal.html", animal=animal, species=species, ultima_consulta=ultima_consulta)

@app.route("/animal/<int:prontuario>/adocao", methods=["GET", "POST"])
def gerar_adocao(prontuario):
    # Verifica permissão: Editor, Administrador ou Veterinário podem gerar adoção
    if not usuario_tem_permissao('Editor', 'Administrador', 'Veterinario'):
        flash("Acesso restrito. Apenas Editores, Administradores e Veterinários podem gerar adoção.", "danger")
        abort(403)
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    # Busca dados do animal
    cursor.execute("SELECT * FROM animais WHERE prontuario = ?", (prontuario,))
    animal = cursor.fetchone()
    
    if not animal:
        flash("Animal não encontrado.", "danger")
        conexao.close()
        return redirect(url_for('veterinario'))
    
    # Verificar se o animal está em status de óbito - não permite adoção
    if animal['status'] == 'obito':
        flash("Este animal está registrado como óbito. Não é permitido gerar adoção para animais mortos.", "danger")
        conexao.close()
        return redirect(url_for('detalhes_animal', prontuario=prontuario))
    
    # Busca histórico de adoções
    cursor.execute("""
        SELECT a.*, u.nome_completo_pessoa AS nome_responsavel
        FROM adocoes a
        LEFT JOIN usuarios u ON a.responsavel_id = u.id
        WHERE a.prontuario_animal = ?
        ORDER BY a.data_adocao DESC
    """, (prontuario,))
    adocoes = cursor.fetchall()
    
    if request.method == "POST":
        nome_adotante = request.form.get("nome_adotante")
        cpf_adotante = request.form.get("cpf_adotante")
        # Normalizar CPF: salvar apenas números no banco
        if cpf_adotante:
            cpf_adotante = cpf_adotante.replace('.', '').replace('-', '')
        telefone = request.form.get("telefone")
        endereco = request.form.get("endereco")
        data_adocao = request.form.get("data_adocao")
        observacoes = request.form.get("observacoes")
        
        # Busca ID do usuário logado
        usuario_logado = session.get('user_id')
        
        try:
            # Insere adoção
            cursor.execute("""
                INSERT INTO adocoes (prontuario_animal, nome_adotante, cpf_adotante, telefone, endereco, data_adocao, responsavel_id, observacoes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (prontuario, nome_adotante, cpf_adotante, telefone, endereco, data_adocao, usuario_logado, observacoes))
            
            # Atualiza status do animal para adotado
            cursor.execute("UPDATE animais SET status = 'adotado' WHERE prontuario = ?", (prontuario,))
            
            # Atualiza os dados do tutor (tutor anterior -> novo tutor/adotante)
            cursor.execute("""
                UPDATE animais 
                SET nome_tutor = ?, cpf = ?, telefone_tutor = ?, rua = ?
                WHERE prontuario = ?
            """, (nome_adotante, cpf_adotante, telefone, endereco, prontuario))
            
            conexao.commit()
            flash("Adoção registrada com sucesso!", "success")
            return redirect(url_for('editor'))
        except sqlite3.Error as e:
            flash(f"Erro ao registrar adoção: {e}", "danger")
        finally:
            conexao.close()
    
    conexao.close()
    return render_template("gerar_adocao.html", animal=animal, adocoes=adocoes, data_atual=datetime.now().strftime("%Y-%m-%d"))


@app.route("/registrar_aplicacao/<int:prontuario>", methods=["POST"])
def registrar_aplicacao(prontuario):
    if not usuario_tem_permissao('Veterinario'):
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    medicamento = request.form.get("medicamento", "").strip()
    dose = request.form.get("dose")
    unidade = request.form.get("unidade")
    quantidade_utilizada = request.form.get("quantidade_utilizada")
    data_aplicacao = request.form.get("data_aplicacao") or datetime.now().strftime("%Y-%m-%d")
    observacoes = request.form.get("observacoes")
    estoque_item_id = request.form.get("estoque_item_id") or None

    if not medicamento:
        flash("Informe o medicamento aplicado.", "danger")
        return redirect(url_for('consultar_animal', prontuario=prontuario))

    try:
        quantidade_valor = float(quantidade_utilizada) if quantidade_utilizada else 0
    except ValueError:
        flash("Quantidade inválida.", "danger")
        return redirect(url_for('consultar_animal', prontuario=prontuario))

    conexao = conectar_banco()
    cursor = conexao.cursor()
    try:
        unidade_final = unidade
        permite_decimal = 1
        if estoque_item_id:
            cursor.execute("""
                SELECT i.quantidade_atual, u.codigo AS unidade_codigo, u.permite_decimal
                FROM estoque_itens i
                LEFT JOIN unidades_medida u ON i.unidade_base_id = u.id
                WHERE i.id = ?
            """, (estoque_item_id,))
            item = cursor.fetchone()
            if not item:
                flash("Item de estoque não encontrado.", "danger")
                conexao.close()
                return redirect(url_for('consultar_animal', prontuario=prontuario))
            unidade_final = item["unidade_codigo"] or unidade
            permite_decimal = item["permite_decimal"] if item["permite_decimal"] is not None else 1
            quantidade_valor = validar_quantidade(quantidade_utilizada, permite_decimal)
            if quantidade_valor is None or quantidade_valor <= 0:
                flash("Quantidade inválida para a unidade do item.", "danger")
                conexao.close()
                return redirect(url_for('consultar_animal', prontuario=prontuario))

        cursor.execute("""
            INSERT INTO aplicacoes_medicamentos (prontuario_animal, medicamento, dose, unidade, quantidade_utilizada, data_aplicacao, responsavel_id, observacoes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (prontuario, medicamento, dose, unidade_final, quantidade_valor, data_aplicacao, session.get('user_id'), observacoes))

        if estoque_item_id and quantidade_valor > 0:
            cursor.execute("""
                SELECT quantidade_atual
                FROM estoque_itens
                WHERE id = ?
            """, (estoque_item_id,))
            item = cursor.fetchone()
            if item:
                novo_total = item['quantidade_atual'] - quantidade_valor
                if novo_total < 0:
                    flash("Estoque insuficiente para a aplicação.", "danger")
                    conexao.close()
                    return redirect(url_for('consultar_animal', prontuario=prontuario))
                cursor.execute(
                    "UPDATE estoque_itens SET quantidade_atual=?, atualizado_em=? WHERE id=?",
                    (novo_total, datetime.now().isoformat(), estoque_item_id)
                )
                cursor.execute("""
                    INSERT INTO estoque_movimentos (item_id, tipo, quantidade, observacao, prontuario_animal, realizado_por, criado_em)
                    VALUES (?, 'saida', ?, ?, ?, ?, ?)
                """, (estoque_item_id, quantidade_valor, f"Aplicação em prontuário {prontuario}", prontuario, session.get('user_id'), datetime.now().isoformat()))

        conexao.commit()
        flash("Aplicação registrada com sucesso!", "success")
    except sqlite3.Error as e:
        conexao.rollback()
        flash(f"Erro ao registrar aplicação: {e}", "danger")
    finally:
        conexao.close()

    return redirect(url_for('consultar_animal', prontuario=prontuario))

@app.route("/consultas_anteriores/<int:prontuario>")
def consultas_anteriores(prontuario):
    if 'user_id' not in session or session['usuario_tipo'] == 'Leitor':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    animal = buscar_animal_por_prontuario(prontuario)
    if not animal:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for('veterinario'))

    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("""
        SELECT p.*, u.nome_completo_pessoa AS nome_veterinario
        FROM procedimentos p
        LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
        WHERE p.prontuario_animal = ?
        ORDER BY p.data_procedimento DESC
    """, (prontuario,))
    consultas = cursor.fetchall()
    conexao.close()
    return render_template("consultas_anteriores.html", animal=animal, consultas=consultas)

# Nova rota para visualizar prontuário (Editor/Admin)
@app.route("/prontuario/<int:prontuario>")
def prontuario(prontuario):
    if 'user_id' not in session or session['usuario_tipo'] not in ['Administrador', 'Editor', 'Veterinario', 'Leitor']:
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    contexto = obter_contexto_prontuario(prontuario)
    if not contexto:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for(obter_home_usuario()))

    return render_template(
        "prontuario.html",
        animal=contexto["animal"],
        consultas=contexto["consultas"],
        adocoes=contexto["adocoes"],
        agenda=contexto["agenda"],
        aplicacoes=contexto["aplicacoes"],
        anexos=contexto["anexos"],
        documentos_tutor=contexto["documentos_tutor"],
        endereco_tutor=contexto["endereco_tutor"],
        retorno_endpoint=obter_home_usuario(),
    )

@app.route("/prontuario/<int:prontuario>/chat", methods=["GET", "POST"])
def chat_prontuario(prontuario):
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        abort(403)

    conexao = conectar_banco()
    cursor = conexao.cursor()

    cursor.execute("SELECT prontuario FROM animais WHERE prontuario = ?", (prontuario,))
    existe = cursor.fetchone()
    if not existe:
        conexao.close()
        return jsonify({"error": "Prontuário não encontrado"}), 404

    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        mensagem = (payload.get("mensagem") or "").strip()
        if not mensagem:
            conexao.close()
            return jsonify({"error": "Mensagem obrigatória"}), 400

        cursor.execute("""
            INSERT INTO chat_mensagens (prontuario_animal, usuario_id, mensagem, criado_em)
            VALUES (?, ?, ?, ?)
        """, (prontuario, session.get('user_id'), mensagem, datetime.now().isoformat()))
        conexao.commit()
        conexao.close()
        return jsonify({"status": "ok"})

    cursor.execute("""
        SELECT c.id, c.mensagem, c.criado_em, u.nome_completo_pessoa AS usuario_nome, u.tipo AS usuario_tipo
        FROM chat_mensagens c
        LEFT JOIN usuarios u ON c.usuario_id = u.id
        WHERE c.prontuario_animal = ?
        ORDER BY c.criado_em ASC, c.id ASC
    """, (prontuario,))
    mensagens = [dict(row) for row in cursor.fetchall()]
    conexao.close()
    return jsonify(mensagens)

@app.route("/chat/geral", methods=["GET", "POST"])
def chat_geral():
    if 'user_id' not in session:
        abort(403)

    conexao = conectar_banco()
    cursor = conexao.cursor()
    executar_limpeza_chat_diaria(cursor)

    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        mensagem = (payload.get("mensagem") or "").strip()
        if not mensagem:
            conexao.close()
            return jsonify({"error": "Mensagem obrigatória"}), 400

        cursor.execute("""
            INSERT INTO chat_geral (usuario_id, mensagem, criado_em)
            VALUES (?, ?, ?)
        """, (session.get('user_id'), mensagem, datetime.now().isoformat()))
        conexao.commit()
        conexao.close()
        return jsonify({"status": "ok"})

    if session.get('usuario_tipo') == 'Administrador':
        cursor.execute("""
            SELECT c.id, c.mensagem, c.criado_em, u.nome_completo_pessoa AS usuario_nome, u.tipo AS usuario_tipo
            FROM chat_geral c
            LEFT JOIN usuarios u ON c.usuario_id = u.id
            ORDER BY c.criado_em ASC, c.id ASC
        """)
    else:
        cursor.execute("""
            SELECT c.id, c.mensagem, c.criado_em, u.nome_completo_pessoa AS usuario_nome, u.tipo AS usuario_tipo
            FROM chat_geral c
            LEFT JOIN usuarios u ON c.usuario_id = u.id
            ORDER BY c.criado_em ASC, c.id ASC
            LIMIT 60
        """)
    mensagens = []
    for row in cursor.fetchall():
        mensagem = dict(row)
        mensagem["is_alert"] = mensagem.get("mensagem", "").startswith("[ATENCAO]")
        mensagens.append(mensagem)
    conexao.close()
    return jsonify(mensagens)

@app.route("/chat/geral/limpar", methods=["POST"])
def chat_geral_limpar():
    if 'user_id' not in session or session.get('usuario_tipo') != 'Administrador':
        abort(403)

    agora = datetime.now()
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("DELETE FROM chat_geral")
    cursor.execute("DELETE FROM chat_privado")
    marcador = f"{agora.date().isoformat()}-{agora.hour:02d}"
    cursor.execute("""
        INSERT INTO chat_cleanup_state (id, last_cleanup_date)
        VALUES (1, ?)
        ON CONFLICT(id) DO UPDATE SET last_cleanup_date = excluded.last_cleanup_date
    """, (marcador,))
    conexao.commit()
    conexao.close()
    return jsonify({"status": "ok"})

@app.route("/chat/geral/atencao", methods=["POST"])
def chat_geral_atencao():
    if 'user_id' not in session:
        abort(403)

    nome_usuario = session.get('usuario_nome', 'Equipe')
    mensagem = f"[ATENCAO] {nome_usuario} pediu atencao no chat."

    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("""
        INSERT INTO chat_geral (usuario_id, mensagem, criado_em)
        VALUES (?, ?, ?)
    """, (session.get('user_id'), mensagem, datetime.now().isoformat()))
    conexao.commit()
    conexao.close()
    return jsonify({"status": "ok"})

@app.route("/chat/usuarios")
def chat_usuarios():
    if 'user_id' not in session:
        abort(403)

    conexao = conectar_banco()
    cursor = conexao.cursor()
    executar_limpeza_chat_diaria(cursor)
    # Só retorna usuários Editor e Veterinario (remove Administrador e Leitor)
    cursor.execute("""
        SELECT id, nome_completo_pessoa, tipo
        FROM usuarios
        WHERE id != ? AND tipo IN ('Editor', 'Veterinario')
        ORDER BY nome_completo_pessoa
    """, (session.get('user_id'),))
    usuarios = [dict(row) for row in cursor.fetchall()]
    conexao.close()
    return jsonify(usuarios)

@app.route("/chat/privado/<int:usuario_id>", methods=["GET", "POST"])
def chat_privado(usuario_id):
    if 'user_id' not in session:
        abort(403)

    usuario_logado = session.get('user_id')
    if usuario_id == usuario_logado:
        return jsonify({"error": "Conversa inválida"}), 400

    conexao = conectar_banco()
    cursor = conexao.cursor()
    executar_limpeza_chat_diaria(cursor)
    cursor.execute("SELECT id FROM usuarios WHERE id = ?", (usuario_id,))
    if not cursor.fetchone():
        conexao.close()
        return jsonify({"error": "Usuário não encontrado"}), 404

    if request.method == "POST":
        payload = request.get_json(silent=True) or request.form
        mensagem = (payload.get("mensagem") or "").strip()
        if not mensagem:
            conexao.close()
            return jsonify({"error": "Mensagem obrigatória"}), 400

        cursor.execute("""
            INSERT INTO chat_privado (remetente_id, destinatario_id, mensagem, criado_em)
            VALUES (?, ?, ?, ?)
        """, (usuario_logado, usuario_id, mensagem, datetime.now().isoformat()))
        conexao.commit()
        conexao.close()
        return jsonify({"status": "ok"})

    cursor.execute("""
        SELECT c.id, c.mensagem, c.criado_em,
               u.nome_completo_pessoa AS usuario_nome,
               u.tipo AS usuario_tipo,
               c.remetente_id
        FROM chat_privado c
        LEFT JOIN usuarios u ON c.remetente_id = u.id
        WHERE (c.remetente_id = ? AND c.destinatario_id = ?)
           OR (c.remetente_id = ? AND c.destinatario_id = ?)
        ORDER BY c.criado_em ASC, c.id ASC
        LIMIT 80
    """, (usuario_logado, usuario_id, usuario_id, usuario_logado))
    mensagens = [dict(row) for row in cursor.fetchall()]
    conexao.close()
    return jsonify(mensagens)

@app.route("/chat/privado/todos")
def chat_privado_todos():
    if 'user_id' not in session or session.get('usuario_tipo') != 'Administrador':
        abort(403)

    conexao = conectar_banco()
    cursor = conexao.cursor()
    executar_limpeza_chat_diaria(cursor)
    cursor.execute("""
        SELECT c.id, c.mensagem, c.criado_em,
               remetente.nome_completo_pessoa AS usuario_nome,
               remetente.tipo AS usuario_tipo,
               destinatario.nome_completo_pessoa AS destinatario_nome,
               destinatario.tipo AS destinatario_tipo
        FROM chat_privado c
        LEFT JOIN usuarios remetente ON c.remetente_id = remetente.id
        LEFT JOIN usuarios destinatario ON c.destinatario_id = destinatario.id
        ORDER BY c.criado_em ASC, c.id ASC
    """)
    mensagens = [dict(row) for row in cursor.fetchall()]
    conexao.close()
    return jsonify(mensagens)


@app.route("/agenda", methods=["GET", "POST"])
def agenda():
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    conexao = conectar_banco()
    cursor = conexao.cursor()

    if request.method == "POST":
        acao = request.form.get("acao")
        try:
            if acao == "criar":
                titulo = request.form.get("titulo", "").strip()
                data_evento = request.form.get("data_evento")
                hora_evento = request.form.get("hora_evento")
                hora_fim = request.form.get("hora_fim")  # Novo campo
                tipo_evento = request.form.get("tipo_evento")
                descricao = request.form.get("descricao")
                prontuario_animal = request.form.get("prontuario_animal") or None

                if not titulo or not data_evento:
                    flash("Título e data são obrigatórios.", "danger")
                else:
                    # Valida horário entre 08:00 e 16:00
                    if hora_evento:
                        hora_int = int(hora_evento.split(':')[0])
                        if hora_int < 8 or hora_int >= 16:
                            flash("O horário deve estar entre 08:00 e 16:00.", "danger")
                            conexao.close()
                            return redirect(url_for('agenda'))
                    
                    # Valida horário final
                    if hora_fim and hora_evento:
                        if hora_fim <= hora_evento:
                            flash("O horário final deve ser maior que o horário inicial.", "danger")
                            conexao.close()
                            return redirect(url_for('agenda'))
                    
                    cursor.execute("""
                        INSERT INTO agenda_eventos (titulo, descricao, tipo_evento, data_evento, hora_evento, hora_fim, prontuario_animal, responsavel_id, status, criado_em, nome_tutor, telefone_tutor)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Agendado', ?, ?, ?)
                    """, (titulo, descricao, tipo_evento, data_evento, hora_evento, hora_fim, prontuario_animal, session.get('user_id'), datetime.now().isoformat(), request.form.get('nome_tutor', ''), request.form.get('telefone_tutor', '')))
                    conexao.commit()
                    flash("Evento adicionado à agenda!", "success")
            elif acao == "status":
                evento_id = request.form.get("evento_id")
                novo_status = request.form.get("status")
                if evento_id and novo_status:
                    cursor.execute("UPDATE agenda_eventos SET status=? WHERE id=?", (novo_status, evento_id))
                    conexao.commit()
                    flash("Status atualizado com sucesso!", "success")
            elif acao == "excluir":
                evento_id = request.form.get("evento_id")
                if evento_id:
                    cursor.execute("UPDATE agenda_eventos SET status='Cancelado' WHERE id=?", (evento_id,))
                    conexao.commit()
                    flash("Evento cancelado com sucesso. O histórico foi preservado.", "success")
        except sqlite3.Error as e:
            conexao.rollback()
            flash(f"Erro ao atualizar agenda: {e}", "danger")

        conexao.close()
        return redirect(url_for('agenda'))

    cursor.execute("SELECT prontuario, nome_animal FROM animais WHERE COALESCE(status, '') NOT IN ('obito', 'arquivado') ORDER BY nome_animal")
    animais = cursor.fetchall()
    
    # Obtém a lista de veterinários e editores para可以选择 ao criar evento
    cursor.execute("SELECT id, nome_completo_pessoa FROM usuarios WHERE tipo = 'Veterinario' ORDER BY nome_completo_pessoa")
    veterinarios = cursor.fetchall()
    
    hoje = datetime.now().date()
    
    # Filtra eventos por usuário logado (Veterinários só veem seus próprios eventos)
    usuario_tipo = session.get('usuario_tipo')
    usuario_id = session.get('user_id')
    
    # Primeiro obtém os IDs dos animais com óbito para excluir dos eventos
    cursor.execute("SELECT prontuario FROM animais WHERE status IN ('obito', 'arquivado')")
    obitos_ids = [row[0] for row in cursor.fetchall()]
    
    if usuario_tipo == 'Veterinario':
        query_eventos = """
            SELECT e.*, a.nome_animal, u.nome_completo_pessoa AS responsavel_nome
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            LEFT JOIN usuarios u ON e.responsavel_id = u.id
            WHERE e.responsavel_id = ?
            ORDER BY e.data_evento ASC, e.hora_evento ASC
        """
        cursor.execute(query_eventos, (usuario_id,))
    else:
        query_eventos = """
            SELECT e.*, a.nome_animal, u.nome_completo_pessoa AS responsavel_nome
            FROM agenda_eventos e
            LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
            LEFT JOIN usuarios u ON e.responsavel_id = u.id
            ORDER BY e.data_evento ASC, e.hora_evento ASC
        """
        cursor.execute(query_eventos)
    eventos = cursor.fetchall()
    conexao.close()

    hoje = datetime.now().date()
    eventos_hoje, eventos_futuros, eventos_passados = [], [], []
    
    # Obtém a data selecionada (padrão: hoje)
    data_selecionada = request.args.get('data')
    if data_selecionada:
        try:
            data_view = datetime.strptime(data_selecionada, "%Y-%m-%d").date()
        except ValueError:
            data_view = hoje
    else:
        data_view = hoje
    
    # Obtém o veterinário selecionado (padrão: todos)
    vet_selecionado = request.args.get('veterinario')
    
    for evento in eventos:
        try:
            data_evento = datetime.strptime(evento['data_evento'], "%Y-%m-%d").date()
        except ValueError:
            data_evento = hoje
        if data_evento < hoje:
            eventos_passados.append(evento)
        elif data_evento == hoje:
            eventos_hoje.append(evento)
        else:
            eventos_futuros.append(evento)

    return render_template(
        "agenda.html",
        eventos_hoje=eventos_hoje,
        eventos_futuros=eventos_futuros,
        eventos_passados=eventos_passados,
        animais=animais,
        veterinarios=veterinarios,
        usuario_id=session.get('user_id'),
        nome_usuario=session.get('usuario_nome'),
        data_selecionada=data_selecionada,
        data_view=data_view,
        vet_selecionado=vet_selecionado
    )

@app.route("/relatorios")
def relatorios():
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    conexao = conectar_banco()
    cursor = conexao.cursor()

    cursor.execute("SELECT COUNT(*) AS total FROM animais")
    total_animais = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) AS total FROM procedimentos")
    total_consultas = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) AS total FROM aplicacoes_medicamentos")
    total_aplicacoes = cursor.fetchone()["total"]
    cursor.execute("SELECT COUNT(*) AS total FROM estoque_itens WHERE quantidade_atual <= quantidade_minima")
    itens_criticos = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT castracao, COUNT(*) AS quantidade
        FROM procedimentos
        WHERE castracao IS NOT NULL AND castracao != ''
        GROUP BY castracao
    """)
    castracao_stats = cursor.fetchall()

    cursor.execute("""
        SELECT COALESCE(s.nome, 'Não informado') AS especie, COUNT(*) AS quantidade
        FROM animais a
        LEFT JOIN species s ON a.species_id = s.id
        GROUP BY COALESCE(s.nome, 'Não informado')
        ORDER BY quantidade DESC
        LIMIT 5
    """)
    especies = cursor.fetchall()

    cursor.execute("""
        SELECT COALESCE(s.nome, 'Não informado') AS especie, COUNT(*) AS quantidade
        FROM procedimentos p
        JOIN animais a ON p.prontuario_animal = a.prontuario
        LEFT JOIN species s ON a.species_id = s.id
        GROUP BY COALESCE(s.nome, 'Não informado')
        ORDER BY quantidade DESC
    """)
    atendimentos_por_especie = cursor.fetchall()

    cursor.execute("""
        SELECT strftime('%Y-%m', data_procedimento) AS mes, COUNT(*) AS quantidade
        FROM procedimentos
        WHERE data_procedimento IS NOT NULL
        GROUP BY mes
        ORDER BY mes DESC
        LIMIT 6
    """)
    consultas_por_mes = cursor.fetchall()

    cursor.execute("""
        SELECT tipo_evento, COUNT(*) AS quantidade
        FROM agenda_eventos
        WHERE tipo_evento IS NOT NULL AND tipo_evento != ''
        GROUP BY tipo_evento
    """)
    eventos_por_tipo = cursor.fetchall()

    conexao.close()

    return render_template(
        "relatorios.html",
        total_animais=total_animais,
        total_consultas=total_consultas,
        total_aplicacoes=total_aplicacoes,
        itens_criticos=itens_criticos,
        castracao_stats=castracao_stats,
        especies=especies,
        atendimentos_por_especie=atendimentos_por_especie,
        consultas_por_mes=consultas_por_mes,
        eventos_por_tipo=eventos_por_tipo,
        nome_usuario=session.get('usuario_nome')
    )

@app.route("/editar_procedimento/<int:id_procedimento>", methods=["GET", "POST"])
def editar_procedimento(id_procedimento):
    if 'user_id' not in session or session['usuario_tipo'] != 'Veterinario':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("SELECT p.*, a.nome_animal FROM procedimentos p JOIN animais a ON p.prontuario_animal = a.prontuario WHERE p.id = ?", (id_procedimento,))
    procedimento = cursor.fetchone()

    if not procedimento:
        flash("Procedimento não encontrado.", "danger")
        conexao.close()
        return redirect(request.referrer or url_for('veterinario'))

    if request.method == "POST":
        data_procedimento = request.form["data_procedimento"]
        queixa = request.form["queixa"]
        anamnese = request.form["anamnese"]
        remedios = request.form.get("remedios")
        castracao = request.form.get("castracao")
        vacinas = request.form.get("vacinas")
        peso = request.form.get("peso")
        observacoes = request.form.get("observacoes")

        try:
            cursor.execute("""
                UPDATE procedimentos SET data_procedimento=?, queixa=?, anamnese=?, remedios=?,
                castracao=?, vacinas=?, peso=?, observacoes=?
                WHERE id=?
            """, (data_procedimento, queixa, anamnese, remedios, castracao, vacinas, peso, observacoes, id_procedimento))
            conexao.commit()
            flash("Procedimento atualizado com sucesso!", "success")
            return redirect(url_for('consultar_animal', prontuario=procedimento['prontuario_animal']))
        except sqlite3.Error as e:
            flash(f"Erro ao atualizar procedimento: {e}", "danger")

    conexao.close()
    return render_template("editar_procedimento.html", procedimento=procedimento)

# ROTA RENOMEADA: de /gerar_receita_html para /gerar_receita_form
@app.route("/gerar_receita_form/<int:prontuario_animal>")
def gerar_receita_form(prontuario_animal):
    if 'user_id' not in session or session['usuario_tipo'] != 'Veterinario':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    animal = buscar_animal_por_prontuario(prontuario_animal)
    if not animal:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for('veterinario'))
    
    # Verificar se o animal está em status de óbito
    if animal['status'] == 'obito':
        flash("Não é possível gerar receita para animal registrado como óbito.", "danger")
        return redirect(url_for('detalhes_animal', prontuario=prontuario_animal))

    veterinario_logado = obter_usuario_logado()

    return render_template("gerar_receita.html", animal=animal, veterinario=veterinario_logado)

@app.route("/gerar_receita_pdf/<int:prontuario_animal>", methods=["POST"])
def gerar_receita_pdf(prontuario_animal):
    if 'user_id' not in session or session['usuario_tipo'] != 'Veterinario':
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    animal = buscar_animal_por_prontuario(prontuario_animal)
    if not animal:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for('veterinario'))
    
    # Verificar se o animal está em status de óbito
    if animal['status'] == 'obito':
        flash("Não é possível gerar receita para animal registrado como óbito.", "danger")
        return redirect(url_for('detalhes_animal', prontuario=prontuario_animal))

    nomes_medicamentos = request.form.getlist('nome_medicamento[]')
    dosagens = request.form.getlist('dosagem[]')
    frequencias = request.form.getlist('frequencia[]')
    duracoes = request.form.getlist('duracao[]')
    observacoes_medicamentos = request.form.getlist('observacoes_receita[]')

    veterinario = obter_usuario_logado()
    if not veterinario:
        flash("Informações do veterinário não encontradas.", "danger")
        return redirect(url_for('veterinario'))

    remedios_linhas = []
    for i in range(len(nomes_medicamentos)):
        nome_med = (nomes_medicamentos[i] or "").strip()
        if not nome_med:
            continue
        partes = [nome_med]
        if dosagens[i]:
            partes.append(f"Dosagem: {dosagens[i]}")
        if frequencias[i]:
            partes.append(f"Frequência: {frequencias[i]}")
        if duracoes[i]:
            partes.append(f"Duração: {duracoes[i]}")
        if observacoes_medicamentos[i]:
            partes.append(f"Obs: {observacoes_medicamentos[i]}")
        remedios_linhas.append(" | ".join(partes))

    if remedios_linhas:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        try:
            cursor.execute("""
                INSERT INTO procedimentos (prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese, remedios, castracao, vacinas, peso, observacoes, veterinario_responsavel)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                prontuario_animal,
                datetime.now().strftime("%Y-%m-%d"),
                "clinica",
                "Receita emitida",
                "\n".join(remedios_linhas),
                None,
                None,
                None,
                None,
                "Receita gerada no sistema",
                session.get('user_id')
            ))
            conexao.commit()
        except sqlite3.Error as e:
            conexao.rollback()
            flash(f"Erro ao salvar receita no histórico: {e}", "danger")
        finally:
            conexao.close()

    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    
    width, height = letter
    y_position = height - 50

    # --- Logo do CEMAA (Usando 'Logo2.jpg') ---
    # Largura e altura da imagem original: 500x250 pixels (proporÃ§Ã£o 2:1)
    animal_luz_logo_path = os.path.join(app.static_folder, 'img', 'Logo2.jpg') 
    try:
        logo_width = 150 # Largura desejada no PDF
        logo_height = logo_width / 2 # MantÃ©m a proporÃ§Ã£o 2:1
        x_position_logo = (width - logo_width) / 2
        p.drawImage(animal_luz_logo_path, x_position_logo, y_position, width=logo_width, height=logo_height)
        y_position -= logo_height + 29
        print(f"DEBUG: Logo 'Logo2.jpg' carregado com sucesso de: {animal_luz_logo_path}")
    except Exception as e:
        print(f"ERRO DE IMAGEM: NÃ£o foi possÃ­vel carregar o logo 'Logo2.jpg': {e}")
        p.setFont("DejaVuSans-Bold", 16)
        p.drawCentredString(width / 2, y_position, "CEMAA")
        y_position -= 20
        p.setFont("DejaVuSans", 10)
        p.drawCentredString(width / 2, y_position, "Centro Municipal de Atendimento Animal")
        y_position -= 30
    
    p.setFont("DejaVuSans-Bold", 18)
    p.drawCentredString(width / 2, y_position, "RECEITA VETERINÁRIA")
    y_position -= 40

    p.setFont("DejaVuSans-Bold", 12)
    p.drawString(50, y_position, "Informações do Paciente:")
    y_position -= 15
    p.setFont("DejaVuSans", 12)
    p.drawString(50, y_position, f"Nome: {animal['nome_animal']}")
    p.drawString(300, y_position, f"Espécie: {animal['especie']}")
    y_position -= 15
    p.drawString(50, y_position, f"Tutor: {animal['nome_tutor']}")
    p.drawString(300, y_position, f"Raça: {animal['raca']}")
    y_position -= 30

    p.setFont("DejaVuSans-Bold", 14)
    p.drawString(50, y_position, "Medicações:")
    y_position -= 15
    p.setFont("DejaVuSans", 12)

    for i in range(len(nomes_medicamentos)):
        if nomes_medicamentos[i]:
            p.drawString(50, y_position, f"- {nomes_medicamentos[i]}")
            y_position -= 15
            if dosagens[i]:
                p.drawString(70, y_position, f"  Dosagem: {dosagens[i]}")
                y_position -= 15
            if frequencias[i]:
                p.drawString(70, y_position, f"  Frequencia: {frequencias[i]}")
                y_position -= 15
            if duracoes[i]:
                p.drawString(70, y_position, f"  Duração: {duracoes[i]}")
                y_position -= 15
            if observacoes_medicamentos[i]:
                p.drawString(70, y_position, f"  Obs: {observacoes_medicamentos[i]}")
                y_position -= 15
            y_position -= 10

            if y_position < 150:
                p.showPage()
                y_position = height - 50
                try:
                    p.drawImage(animal_luz_logo_path, x_position_logo, y_position, width=logo_width, height=logo_height)
                    y_position -= logo_height + 20
                    print(f"DEBUG: Logo 'Logo2.jpg' carregado com sucesso na nova pÃ¡gina de: {animal_luz_logo_path}")
                except Exception as e:
                    print(f"ERRO DE IMAGEM: NÃ£o foi possÃ­vel carregar o logo 'Logo2.jpg' na nova pÃ¡gina: {e}")
                    p.setFont("DejaVuSans-Bold", 16)
                    p.drawCentredString(width / 2, y_position, "CEMAA")
                    y_position -= 20
                    p.setFont("DejaVuSans", 10)
                    p.drawCentredString(width / 2, y_position, "Centro Municipal de Atendimento Animal")
                    y_position -= 30
                p.setFont("DejaVuSans-Bold", 18)
                p.drawCentredString(width / 2, y_position, "RECEITA VETERINÃRIA (continuaÃ§Ã£o)")
                y_position -= 40
                p.setFont("DejaVuSans-Bold", 14)
                p.drawString(50, y_position, "MedicaÃ§Ãµes (continuaÃ§Ã£o):")
                y_position -= 15
                p.setFont("DejaVuSans", 12)

    y_position = 150
    p.setFont("DejaVuSans", 12)
    p.drawString(50, y_position, "_______________________________")
    y_position -= 15
    p.setFont("DejaVuSans-Bold", 12)
    p.drawString(50, y_position, "Assinatura ou Carimbo do Veterinário")
    y_position -= 30
    p.setFont("DejaVuSans-Bold", 12)
    p.drawString(50, y_position, f"Veterinário: {session['usuario_nome']}")
    y_position -= 15
    crmv_info = veterinario['crmv'] if 'crmv' in veterinario.keys() and veterinario['crmv'] is not None else 'NÃ£o Informado'
    p.drawString(50, y_position, f"CRMV: {crmv_info}")

    # --- BrasÃ£o da Prefeitura (RodapÃ©) ---
    # Largura e altura da imagem original: 600x200 pixels (proporÃ§Ã£o 3:1)
    img_brasao_path = os.path.join(app.static_folder, 'img', 'brasao_juatuba2.jpg')
    try:
        brasao_height = 50 # Altura desejada no PDF
        brasao_width = brasao_height * 3 # MantÃ©m a proporÃ§Ã£o 3:1
        x_position_brasao = width - 50 - brasao_width
        y_position_brasao = 30
        p.drawImage(img_brasao_path, x_position_brasao, y_position_brasao, width=brasao_width, height=brasao_height)
        print(f"DEBUG: BrasÃ£o 'brasao_juatuba2.jpg' carregado com sucesso de: {img_brasao_path}")
    except Exception as e:
        print(f"ERRO DE IMAGEM: NÃ£o foi possÃ­vel carregar brasÃ£o 'brasao_juatuba2.jpg': {e}")
        p.setFont("DejaVuSans", 8)
        p.drawRightString(width - 50, 60, "Prefeitura Municipal de Juatuba")

    p.save()
    buffer.seek(0)

    return send_file(buffer, mimetype='application/pdf', download_name=f"receita_{animal['nome_animal']}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf")

def coordenadas_bairro(nome_bairro):
    base_lat = -19.9455
    base_lng = -44.3451
    if not nome_bairro:
        return {"lat": base_lat, "lng": base_lng}

    texto = nome_bairro.strip().lower()
    conhecidos = {
        "centro": {"lat": -19.9455, "lng": -44.3451},
        "satelite": {"lat": -19.9600, "lng": -44.3200},
        "satélite": {"lat": -19.9600, "lng": -44.3200},
        "distrito industrial": {"lat": -19.9300, "lng": -44.3600},
        "cidade nova": {"lat": -19.9520, "lng": -44.3360},
        "francelinos": {"lat": -19.9800, "lng": -44.3720},
    }
    if texto in conhecidos:
        return conhecidos[texto]

    acumulado = sum(ord(char) for char in texto)
    lat_offset = ((acumulado % 29) - 14) * 0.0014
    lng_offset = (((acumulado // 29) % 29) - 14) * 0.0014
    return {"lat": base_lat + lat_offset, "lng": base_lng + lng_offset}

@app.route("/leitor")
def leitor():
    if not usuario_tem_permissao('Leitor'):
        flash("Acesso restrito.", "danger")
        return redirect(url_for('login'))

    query = request.args.get("query", "")
    species_filtro = request.args.get("species_id", "")
    bairro_filtro = (request.args.get("bairro") or "").strip()
    status_filtro = (request.args.get("status") or "").strip()
    tipo_procedimento_filtro = (request.args.get("tipo_procedimento") or "").strip()
    veterinario_filtro = (request.args.get("veterinario_id") or "").strip()
    data_inicio = (request.args.get("data_inicio") or "").strip()
    data_fim = (request.args.get("data_fim") or "").strip()

    conexao = conectar_banco()
    cursor = conexao.cursor()
    species = listar_species_ativas(cursor)

    cursor.execute("SELECT DISTINCT bairro FROM animais WHERE bairro IS NOT NULL AND bairro != '' ORDER BY bairro")
    bairros = [row["bairro"] for row in cursor.fetchall()]
    cursor.execute("""
        SELECT DISTINCT queixa
        FROM procedimentos
        WHERE queixa IS NOT NULL AND queixa != '' AND queixa != 'Receita emitida'
        ORDER BY queixa
    """)
    tipos_procedimento = [row["queixa"] for row in cursor.fetchall()]
    cursor.execute("""
        SELECT id, nome_completo_pessoa
        FROM usuarios
        WHERE tipo = 'Veterinario'
        ORDER BY nome_completo_pessoa
    """)
    veterinarios = [dict(row) for row in cursor.fetchall()]

    filtros_animais = ["1=1"]
    params_animais = []
    if query:
        termo = f"%{query}%"
        filtros_animais.append("(a.nome_animal LIKE ? OR a.cpf LIKE ? OR a.nome_tutor LIKE ? OR CAST(a.prontuario AS TEXT) LIKE ?)")
        params_animais.extend([termo, termo, termo, termo])
    if species_filtro:
        filtros_animais.append("(a.species_id = ? OR s.nome = ?)")
        params_animais.extend([species_filtro, species_filtro])
    if bairro_filtro:
        filtros_animais.append("a.bairro = ?")
        params_animais.append(bairro_filtro)
    if status_filtro:
        filtros_animais.append("COALESCE(a.status, 'ativo') = ?")
        params_animais.append(status_filtro)

    filtros_procedimentos = ["1=1"]
    params_procedimentos = []
    if tipo_procedimento_filtro:
        filtros_procedimentos.append("p.queixa = ?")
        params_procedimentos.append(tipo_procedimento_filtro)
    if veterinario_filtro:
        filtros_procedimentos.append("p.veterinario_responsavel = ?")
        params_procedimentos.append(veterinario_filtro)
    if data_inicio:
        filtros_procedimentos.append("date(p.data_procedimento) >= date(?)")
        params_procedimentos.append(data_inicio)
    if data_fim:
        filtros_procedimentos.append("date(p.data_procedimento) <= date(?)")
        params_procedimentos.append(data_fim)

    existe_filtro_procedimento = any([tipo_procedimento_filtro, veterinario_filtro, data_inicio, data_fim])
    exists_sql = ""
    exists_params = []
    if existe_filtro_procedimento:
        exists_sql = f"""
            AND EXISTS (
                SELECT 1
                FROM procedimentos p
                WHERE p.prontuario_animal = a.prontuario
                  AND p.queixa != 'Receita emitida'
                  AND {' AND '.join(filtros_procedimentos)}
            )
        """
        exists_params = params_procedimentos[:]

    where_animais = " AND ".join(filtros_animais)
    cursor.execute(f"""
        SELECT a.*, s.nome AS especie
        FROM animais a
        LEFT JOIN species s ON a.species_id = s.id
        WHERE {where_animais}
        {exists_sql}
        ORDER BY a.nome_animal
    """, params_animais + exists_params)
    animais = [dict(row) for row in cursor.fetchall()]

    ids_animais = [animal["prontuario"] for animal in animais]
    total_animais = len(animais)
    total_tutores = len({(animal.get("cpf") or animal.get("nome_tutor") or "").strip() for animal in animais if (animal.get("cpf") or animal.get("nome_tutor"))})
    total_adocoes = sum(1 for animal in animais if animal.get("status") == "adotado")
    total_obitos = sum(1 for animal in animais if animal.get("status") == "obito")
    triagens_pendentes = sum(
        1 for animal in animais
        if animal.get("triagem_queixa") or animal.get("triagem_peso") or animal.get("triagem_medicamentos") or animal.get("triagem_anexo_exames")
    )

    total_consultas = 0
    total_aplicacoes = 0
    total_receitas = 0
    total_castracoes = 0
    eventos_pendentes = 0
    atendimentos_mes = []
    procedimentos_tipo = []
    atendimentos_especie = []
    atendimentos_bairro = []
    atendimentos_veterinario = []

    if ids_animais:
        placeholders = ",".join("?" for _ in ids_animais)
        filtros_proc_ids = [f"p.prontuario_animal IN ({placeholders})", "p.queixa != 'Receita emitida'"]
        params_proc_ids = ids_animais[:]
        if tipo_procedimento_filtro:
            filtros_proc_ids.append("p.queixa = ?")
            params_proc_ids.append(tipo_procedimento_filtro)
        if veterinario_filtro:
            filtros_proc_ids.append("p.veterinario_responsavel = ?")
            params_proc_ids.append(veterinario_filtro)
        if data_inicio:
            filtros_proc_ids.append("date(p.data_procedimento) >= date(?)")
            params_proc_ids.append(data_inicio)
        if data_fim:
            filtros_proc_ids.append("date(p.data_procedimento) <= date(?)")
            params_proc_ids.append(data_fim)
        where_proc_ids = " AND ".join(filtros_proc_ids)

        cursor.execute(f"SELECT COUNT(*) AS total FROM procedimentos p WHERE {where_proc_ids}", params_proc_ids)
        total_consultas = cursor.fetchone()["total"]

        filtros_receitas = [f"p.prontuario_animal IN ({placeholders})", "p.queixa = 'Receita emitida'"]
        params_receitas = ids_animais[:]
        if veterinario_filtro:
            filtros_receitas.append("p.veterinario_responsavel = ?")
            params_receitas.append(veterinario_filtro)
        if data_inicio:
            filtros_receitas.append("date(p.data_procedimento) >= date(?)")
            params_receitas.append(data_inicio)
        if data_fim:
            filtros_receitas.append("date(p.data_procedimento) <= date(?)")
            params_receitas.append(data_fim)
        cursor.execute(f"SELECT COUNT(*) AS total FROM procedimentos p WHERE {' AND '.join(filtros_receitas)}", params_receitas)
        total_receitas = cursor.fetchone()["total"]

        cursor.execute(f"SELECT COUNT(*) AS total FROM procedimentos p WHERE {where_proc_ids} AND p.castracao = 'Sim'", params_proc_ids)
        total_castracoes = cursor.fetchone()["total"]

        filtros_aplicacoes = [f"prontuario_animal IN ({placeholders})"]
        params_aplicacoes = ids_animais[:]
        if data_inicio:
            filtros_aplicacoes.append("date(data_aplicacao) >= date(?)")
            params_aplicacoes.append(data_inicio)
        if data_fim:
            filtros_aplicacoes.append("date(data_aplicacao) <= date(?)")
            params_aplicacoes.append(data_fim)
        cursor.execute(f"SELECT COUNT(*) AS total FROM aplicacoes_medicamentos WHERE {' AND '.join(filtros_aplicacoes)}", params_aplicacoes)
        total_aplicacoes = cursor.fetchone()["total"]

        filtros_eventos = [f"prontuario_animal IN ({placeholders})", "COALESCE(status, 'Agendado') != 'Concluído'"]
        params_eventos = ids_animais[:]
        if data_inicio:
            filtros_eventos.append("date(data_evento) >= date(?)")
            params_eventos.append(data_inicio)
        if data_fim:
            filtros_eventos.append("date(data_evento) <= date(?)")
            params_eventos.append(data_fim)
        cursor.execute(f"SELECT COUNT(*) AS total FROM agenda_eventos WHERE {' AND '.join(filtros_eventos)}", params_eventos)
        eventos_pendentes = cursor.fetchone()["total"]

        filtros_mes = filtros_proc_ids[:]
        params_mes = params_proc_ids[:]
        if not data_inicio and not data_fim:
            filtros_mes.append("date(p.data_procedimento) >= date('now', '-12 months')")
        cursor.execute(f"""
            SELECT strftime('%Y-%m', p.data_procedimento) AS mes, COUNT(*) AS total
            FROM procedimentos p
            WHERE {' AND '.join(filtros_mes)}
            GROUP BY strftime('%Y-%m', p.data_procedimento)
            ORDER BY mes
        """, params_mes)
        atendimentos_mes = [dict(row) for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT p.queixa AS tipo, COUNT(*) AS total
            FROM procedimentos p
            WHERE {where_proc_ids}
            GROUP BY p.queixa
            ORDER BY total DESC
        """, params_proc_ids)
        procedimentos_tipo = [dict(row) for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT COALESCE(s.nome, a.especie, 'Não informada') AS especie, COUNT(*) AS total
            FROM procedimentos p
            LEFT JOIN animais a ON p.prontuario_animal = a.prontuario
            LEFT JOIN species s ON a.species_id = s.id
            WHERE {where_proc_ids}
            GROUP BY COALESCE(s.nome, a.especie, 'Não informada')
            ORDER BY total DESC
        """, params_proc_ids)
        atendimentos_especie = [dict(row) for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT COALESCE(a.bairro, 'Não informado') AS bairro, COUNT(*) AS total
            FROM procedimentos p
            LEFT JOIN animais a ON p.prontuario_animal = a.prontuario
            WHERE {where_proc_ids}
            GROUP BY COALESCE(a.bairro, 'Não informado')
            ORDER BY total DESC
        """, params_proc_ids)
        atendimentos_bairro = [dict(row) for row in cursor.fetchall()]

        cursor.execute(f"""
            SELECT COALESCE(u.nome_completo_pessoa, 'Não informado') AS veterinario, COUNT(*) AS total
            FROM procedimentos p
            LEFT JOIN usuarios u ON p.veterinario_responsavel = u.id
            WHERE {where_proc_ids}
            GROUP BY COALESCE(u.nome_completo_pessoa, 'Não informado')
            ORDER BY total DESC
        """, params_proc_ids)
        atendimentos_veterinario = [dict(row) for row in cursor.fetchall()]

    mapa_bairros = []
    for item in atendimentos_bairro:
        coords = coordenadas_bairro(item["bairro"])
        mapa_bairros.append({
            "bairro": item["bairro"],
            "total": item["total"],
            "lat": coords["lat"],
            "lng": coords["lng"],
        })

    filtros_aplicados = any([query, species_filtro, bairro_filtro, status_filtro, tipo_procedimento_filtro, veterinario_filtro, data_inicio, data_fim])

    animais_detalhados = []
    for animal in animais:
        cursor.execute("""
            SELECT data_procedimento, castracao, vacinas, peso, observacoes, queixa
            FROM procedimentos
            WHERE prontuario_animal = ?
            ORDER BY data_procedimento DESC
            LIMIT 1
        """, (animal['prontuario'],))
        ultima_consulta = cursor.fetchone()

        cursor.execute("""
            SELECT medicamento, data_aplicacao, quantidade_utilizada, unidade
            FROM aplicacoes_medicamentos
            WHERE prontuario_animal = ?
            ORDER BY data_aplicacao DESC
            LIMIT 3
        """, (animal['prontuario'],))
        ultimas_aplicacoes = cursor.fetchall()

        cursor.execute("""
            SELECT titulo, data_evento, status
            FROM agenda_eventos
            WHERE prontuario_animal = ?
            ORDER BY data_evento ASC
            LIMIT 1
        """, (animal['prontuario'],))
        proximo_evento = cursor.fetchone()

        alerta = None
        if ultima_consulta and ultima_consulta['castracao'] == 'Para realizar':
            alerta = "Castração pendente"
        elif proximo_evento and proximo_evento['status'] != 'Concluído':
            alerta = f"Próximo: {proximo_evento['titulo']}"

        animais_detalhados.append({
            'animal': animal,
            'ultima_consulta': ultima_consulta,
            'ultimas_aplicacoes': ultimas_aplicacoes,
            'proximo_evento': proximo_evento,
            'alerta': alerta
        })

    conexao.close()

    nome_usuario = session.get('usuario_nome', 'Leitor')
    return render_template(
        "leitor.html",
        animais=animais_detalhados,
        query=query,
        nome_usuario=nome_usuario,
        total_animais=total_animais,
        total_tutores=total_tutores,
        total_consultas=total_consultas,
        total_aplicacoes=total_aplicacoes,
        total_receitas=total_receitas,
        eventos_pendentes=eventos_pendentes,
        total_adocoes=total_adocoes,
        total_castracoes=total_castracoes,
        total_obitos=total_obitos,
        triagens_pendentes=triagens_pendentes,
        atendimentos_mes=atendimentos_mes,
        procedimentos_tipo=procedimentos_tipo,
        atendimentos_especie=atendimentos_especie,
        atendimentos_bairro=atendimentos_bairro,
        atendimentos_veterinario=atendimentos_veterinario,
        mapa_bairros=mapa_bairros,
        species=species,
        species_filtro=species_filtro,
        bairros=bairros,
        bairro_filtro=bairro_filtro,
        status_filtro=status_filtro,
        tipos_procedimento=tipos_procedimento,
        tipo_procedimento_filtro=tipo_procedimento_filtro,
        veterinarios=veterinarios,
        veterinario_filtro=veterinario_filtro,
        data_inicio=data_inicio,
        data_fim=data_fim,
        filtros_aplicados=filtros_aplicados
    )

# ============================================
# PÁGINA PÚBLICA DO GERADOR - Termos para Tutores
# ============================================
@app.route("/gerador")
@app.route("/gerador.html")
def gerador():
    """Página pública para tutores verificarem termos pendentes"""
    return render_template("gerador.html")

# API para verificar se há termos pendentes para um prontuário
@app.route("/api/gerador/termos_pendentes")
def api_termos_pendentes():
    """API pública para verificar termos pendentes por prontuário ou CPF"""
    prontuario = request.args.get('prontuario', type=int)
    cpf = request.args.get('cpf', '')
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    termos_pendentes = []
    
    if prontuario:
        # Buscar animal pelo prontuário
        cursor.execute("""
            SELECT prontuario, nome_animal, raca, especie, nome_tutor, cpf, telefone
            FROM animais 
            WHERE prontuario = ?
        """, (prontuario,))
        animal = cursor.fetchone()
        
        if animal:
            animal_dict = dict(animal)
            # Sempre mostra o termo se o animal existir
            termos_pendentes.append({
                'prontuario': animal_dict['prontuario'],
                'nome_animal': animal_dict['nome_animal'],
                'especie': animal_dict['especie'],
                'raca': animal_dict['raca'],
                'nome_tutor': animal_dict['nome_tutor'],
                'tipo': 'eutanasia',
                'descricao': 'Termo de Consentimento para Eutanásia'
            })
    elif cpf:
        # Buscar animal pelo CPF do tutor
        cursor.execute("""
            SELECT prontuario, nome_animal, raca, especie, nome_tutor, cpf, telefone
            FROM animais 
            WHERE cpf = ?
        """, (cpf,))
        animais = cursor.fetchall()
        
        for animal in animais:
            animal_dict = dict(animal)
            # Verificar se há procedimento de eutanásia
            cursor.execute("""
                SELECT id, data_procedimento, queixa
                FROM procedimentos
                WHERE prontuario_animal = ? AND queixa = 'Eutanásia'
                ORDER BY data_procedimento DESC
                LIMIT 1
            """, (animal_dict['prontuario'],))
            proc = cursor.fetchone()
            
            if proc:
                termos_pendentes.append({
                    'prontuario': animal_dict['prontuario'],
                    'nome_animal': animal_dict['nome_animal'],
                    'especie': animal_dict['especie'],
                    'raca': animal_dict['raca'],
                    'nome_tutor': animal_dict['nome_tutor'],
                    'tipo': 'eutanasia',
                    'descricao': 'Termo de Consentimento para Eutanásia'
                })
    
    conexao.close()
    return jsonify({'termos': termos_pendentes})

@app.route("/gerador/termo/<tipo_termo>")
def gerador_termo(tipo_termo):
    """Página do Gerador para visualizar/preencher termos de consentimento
    
    Args:
        tipo_termo: Tipo de termo (eutanasia, cirurgia, adocao, etc.)
    """
    prontuario = request.args.get('prontuario', type=int)
    if not prontuario:
        flash("Prontuário não especificado.", "danger")
        return redirect(url_for('gerador'))
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    # Buscar dados do animal
    cursor.execute("""
        SELECT prontuario, nome_animal, raca, especie, nome_tutor, cpf,
               COALESCE(telefone_tutor, telefone) AS telefone, rua, bairro, estado
        FROM animais 
        WHERE prontuario = ?
    """, (prontuario,))
    animal = cursor.fetchone()
    conexao.close()
    
    if not animal:
        flash("Animal não encontrado.", "danger")
        return redirect(url_for('gerador'))
    
    animal_dict = dict(animal)
    animal_dict["endereco"] = montar_endereco_animal(animal)
    data_hora = datetime.now().strftime("%d/%m/%Y - %H:%M")
    
    # Renderizar o template apropriado baseado no tipo de termo
    if tipo_termo == 'eutanasia':
        return render_template("termo_eutanasia.html", 
                             animais=[animal_dict], 
                             data_hora=data_hora,
                             modo_gerador=True)
    elif tipo_termo == 'cirurgia':
        return render_template("termo_cirurgia.html",
                             animais=[animal_dict],
                             data_hora=data_hora,
                             modo_gerador=True)
    else:
        flash("Tipo de termo não reconhecido.", "danger")
        return redirect(url_for('gerador'))

@app.route("/logout")
def logout():
    session.pop('user_id', None)
    session.pop('usuario_tipo', None)
    session.pop('usuario_nome', None)
    flash("VocÃª foi desconectado.", "info")
    return redirect(url_for('login'))

@app.route("/api/gui-ajuda", methods=["POST"])
def api_gui_ajuda():
    if 'user_id' not in session:
        return jsonify({"error": "Acesso restrito"}), 403

    payload = request.get_json(silent=True) or request.form
    pergunta = payload.get("pergunta")
    return jsonify(responder_gui(pergunta))

# ============================================
# TESTE: Termo de Consentimento para Eutanásia
# ============================================
@app.route("/termo_eutanasia_teste")
def termo_eutanasia_teste():
    """
    Página de teste para o Termo de Consentimento de Eutanásia Animal
    Esta página é apenas para testes, não está vinculada ao sistema principal
    """
    from datetime import datetime
    
    # Buscar todos os animais usando o mesmo padrão do sistema
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("""
        SELECT prontuario, nome_animal, raca, especie, nome_tutor, cpf 
        FROM animais 
        WHERE nome_tutor IS NOT NULL AND cpf IS NOT NULL
        ORDER BY nome_animal
    """)
    animais_raw = cursor.fetchall()
    conexao.close()
    
    # Converter para formato de dicionário (igual ao restante do sistema)
    animais = [dict(row) for row in animais_raw]
    
    # Data/hora atual formatada
    data_hora = datetime.now().strftime("%d/%m/%Y - %H:%M")
    
    return render_template(
        "termo_eutanasia.html",
        animais=animais,
        data_hora=data_hora
    )

# API para buscar dados do animal
@csrf.exempt
@app.route('/api/animal/<int:prontuario>')
def api_animal(prontuario):
    conexao = conectar_banco()
    cursor = conexao.cursor()
    cursor.execute("SELECT nome_animal, nome_tutor, cpf FROM animais WHERE prontuario = ?", (prontuario,))
    resultado = cursor.fetchone()
    conexao.close()
    
    if resultado:
        return jsonify({
            'nome_animal': resultado[0],
            'nome_tutor': resultado[1],
            'cpf': resultado[2]
        })
    return jsonify({})

# API para buscar tutor por CPF
@csrf.exempt
@app.route('/api/tutor/buscar')
def api_buscar_tutor():
    """Busca dados do tutor pelo CPF para preenchimento automático"""
    cpf = request.args.get('cpf', '').strip()
    
    if not cpf:
        return jsonify({'encontrado': False, 'mensagem': 'CPF não informado'})
    
    # Normaliza o CPF para busca (remove pontos e traço)
    cpf_normalizado = ''.join(filter(str.isdigit, cpf))
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    # Busca o último cadastro do tutor (mais recente)
    # Usa REPLACE para comparar CPFs com ou sem formatação
    cursor.execute("""
        SELECT nome_tutor, cpf, telefone_tutor, email_tutor, cep, estado, bairro, rua, observacoes
        FROM animais 
        WHERE REPLACE(REPLACE(cpf, '.', ''), '-', '') = ?
        ORDER BY prontuario DESC
        LIMIT 1
    """, (cpf_normalizado,))
    resultado = cursor.fetchone()
    conexao.close()
    
    if resultado:
        return jsonify({
            'encontrado': True,
            'nome_tutor': resultado[0],
            'cpf': resultado[1],
            'telefone_tutor': resultado[2] or '',
            'email_tutor': resultado[3] or '',
            'cep': resultado[4] or '',
            'estado': resultado[5] or '',
            'bairro': resultado[6] or '',
            'rua': resultado[7] or '',
            'observacoes': resultado[8] or ''
        })
    
    return jsonify({'encontrado': False, 'mensagem': 'Tutor não encontrado'})

# API para confirmar termo de cirurgia
@csrf.exempt
@app.route('/api/termo/cirurgia', methods=['POST'])
def api_termo_cirurgia():
    prontuario = request.form.get('prontuario')
    nome_tutor = request.form.get('nome_tutor')
    cpf_tutor = request.form.get('cpf_tutor')
    aceito = request.form.get('aceito_termo')
    
    if aceito and prontuario:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        
        # Salva o termo confirmado
        cursor.execute("""
            INSERT INTO procedimentos (prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese)
            VALUES (?, datetime('now'), 'termo_cirurgia', 'Termo de Consentimento Cirúrgico', 
                    'Termo assinado por: ' || ? || ' | CPF: ' || ? || ' | Status: Confirmado')
        """, (prontuario, nome_tutor, cpf_tutor))
        conexao.commit()
        conexao.close()
        
        return jsonify({'success': True})
    
    return jsonify({'success': False})

# API para confirmar termo de eutanásia
@csrf.exempt
@app.route('/api/termo/eutanasia', methods=['POST'])
def api_termo_eutanasia():
    prontuario = request.form.get('prontuario')
    nome_tutor = request.form.get('nome_tutor')
    cpf_tutor = request.form.get('cpf_tutor')
    aceito = request.form.get('aceito_termo')
    
    if aceito and prontuario:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        
        cursor.execute("""
            INSERT INTO procedimentos (prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese)
            VALUES (?, datetime('now'), 'termo_eutanasia', 'Termo de Consentimento de Eutanásia', 
                    'Termo assinado por: ' || ? || ' | CPF: ' || ? || ' | Status: Confirmado')
        """, (prontuario, nome_tutor, cpf_tutor))
        conexao.commit()
        conexao.close()
        
        return jsonify({'success': True})
    
    return jsonify({'success': False})

# API para confirmar termo de adoção
@csrf.exempt
@app.route('/api/termo/adocao', methods=['POST'])
def api_termo_adocao():
    prontuario = request.form.get('prontuario')
    nome_tutor = request.form.get('nome_tutor')
    cpf_tutor = request.form.get('cpf_tutor')
    aceito = request.form.get('aceito_termo')
    
    if aceito and prontuario:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        
        cursor.execute("""
            INSERT INTO procedimentos (prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese)
            VALUES (?, datetime('now'), 'termo_adocao', 'Termo de Adoção', 
                    'Termo assinado por: ' || ? || ' | CPF: ' || ? || ' | Status: Confirmado')
        """, (prontuario, nome_tutor, cpf_tutor))
        conexao.commit()
        conexao.close()
        
        return jsonify({'success': True})
    
    return jsonify({'success': False})

# ==================== API PARA AGENDA (FullCalendar) ====================

@csrf.exempt
@app.route('/api/agenda', methods=['GET'])
def api_agenda():
    """Retorna eventos da agenda em formato FullCalendar"""
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    # Parâmetros de filtro
    data_inicio = request.args.get('start')
    data_fim = request.args.get('end')
    vet_id = request.args.get('veterinario')
    
    usuario_tipo = session.get('usuario_tipo')
    usuario_id = session.get('user_id')
    
    # Query base
    query = """
        SELECT e.id, e.titulo, e.descricao, e.tipo_evento, e.data_evento, 
               e.hora_evento, e.prontuario_animal, e.responsavel_id, 
               e.status, a.nome_animal, u.nome_completo_pessoa AS responsavel_nome,
               e.nome_tutor, e.telefone_tutor, e.nome_animal AS nome_animal_agenda
        FROM agenda_eventos e
        LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
        LEFT JOIN usuarios u ON e.responsavel_id = u.id
        WHERE 1=1
    """
    params = []
    
    # Filtrar por período
    if data_inicio:
        query += " AND e.data_evento >= ?"
        params.append(data_inicio[:10])
    if data_fim:
        query += " AND e.data_evento <= ?"
        params.append(data_fim[:10])
    
    # Veterinário vê todos os eventos (pode filtrar por responsável)
    # if usuario_tipo == 'Veterinario':
    #     query += " AND e.responsavel_id = ?"
    #     params.append(usuario_id)
    if vet_id:
        query += " AND e.responsavel_id = ?"
        params.append(vet_id)
    
    query += " ORDER BY e.data_evento ASC, e.hora_evento ASC"
    
    cursor.execute(query, params)
    eventos = cursor.fetchall()
    conexao.close()
    
    # Converter para formato FullCalendar
    eventos_cal = []
    cores = {
        'Consulta': '#3498db',
        'Cirurgia': '#e74c3c',
        'Castração': '#9b59b6',
        'Retorno': '#27ae60',
        'Vacinação': '#16a085',
        'Campanha': '#f39c12',
        'Emergencia': '#c0392b'
    }
    
    for evt in eventos:
        hora = evt['hora_evento'] or '09:00'
        eventos_cal.append({
            'id': evt['id'],
            'title': evt['titulo'],
            'start': f"{evt['data_evento']}T{hora}",
            'end': f"{evt['data_evento']}T{hora}",
            'description': evt['descricao'],
            'type': evt['tipo_evento'],
            'color': cores.get(evt['tipo_evento'], '#3498db'),
            'status': evt['status'],
            'prontuario': evt['prontuario_animal'],
            'animal_nome': evt['nome_animal_agenda'] or evt['nome_animal'],
            'responsavel_id': evt['responsavel_id'],
            'responsavel_nome': evt['responsavel_nome'],
            'nome_tutor': evt['nome_tutor'],
            'telefone_tutor': evt['telefone_tutor']
        })
    
    return jsonify(eventos_cal)

@csrf.exempt
@app.route('/api/agenda', methods=['POST'])
def api_agenda_criar():
    """Cria novo evento na agenda"""
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    dados = request.get_json()
    if not dados:
        return jsonify({'error': 'Dados inválidos'}), 400
    
    titulo = dados.get('titulo', '').strip()
    data_evento = dados.get('data', '').strip()
    hora_evento = dados.get('hora', '').strip()
    hora_fim = dados.get('hora_fim') or None  # Novo campo
    tipo_evento = dados.get('tipo', 'Consulta')
    descricao = dados.get('descricao', '')
    prontuario_animal = dados.get('prontuario')
    responsavel_id = dados.get('responsavel_id') or session.get('user_id')
    nome_tutor = dados.get('nome_tutor', '')
    telefone_tutor = dados.get('telefone_tutor', '')
    nome_animal = dados.get('nome_animal', '')
    
    if not titulo or not data_evento or not hora_evento:
        return jsonify({'error': 'Título, data e hora são obrigatórios'}), 400
    
    # Validar horário 08:00-16:00
    if hora_evento:
        try:
            hora_int = int(hora_evento.split(':')[0])
            if hora_int < 8 or hora_int >= 16:
                return jsonify({'error': 'Horário deve ser entre 08:00 e 16:00'}), 400
        except (ValueError, IndexError):
            return jsonify({'error': 'Horário inválido'}), 400
    
    # Validar horário final
    if hora_fim and hora_evento:
        if hora_fim <= hora_evento:
            return jsonify({'error': 'Horário final deve ser maior que o horário inicial'}), 400
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO agenda_eventos (titulo, descricao, tipo_evento, data_evento, hora_evento, hora_fim, prontuario_animal, responsavel_id, status, criado_em, nome_tutor, telefone_tutor, nome_animal)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Agendado', ?, ?, ?, ?)
        """, (titulo, descricao, tipo_evento, data_evento, hora_evento, hora_fim, prontuario_animal, responsavel_id, datetime.now().isoformat(), nome_tutor, telefone_tutor, nome_animal))
        conexao.commit()
        evento_id = cursor.lastrowid
        
        return jsonify({'success': True, 'id': evento_id})
    except sqlite3.Error as e:
        conexao.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        conexao.close()

@csrf.exempt
@app.route('/api/agenda/<int:evento_id>', methods=['PUT'])
def api_agenda_atualizar(evento_id):
    """Atualiza evento na agenda (drag & drop ou edição)"""
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    dados = request.get_json()
    if not dados:
        return jsonify({'error': 'Dados inválidos'}), 400
    
    titulo = dados.get('titulo', '').strip()
    data_evento = dados.get('data', '').strip()
    hora_evento = dados.get('hora', '').strip()
    hora_fim = dados.get('hora_fim')  # Novo campo
    tipo_evento = dados.get('tipo')
    descricao = dados.get('descricao', '')
    status = dados.get('status')
    responsavel_id = dados.get('responsavel_id')
    
    if not titulo or not data_evento or not hora_evento:
        return jsonify({'error': 'Título, data e hora são obrigatórios'}), 400
    
    # Validar horário se fornecido
    if hora_evento:
        try:
            hora_int = int(hora_evento.split(':')[0])
            if hora_int < 8 or hora_int >= 16:
                return jsonify({'error': 'Horário deve ser entre 08:00 e 16:00'}), 400
        except (ValueError, IndexError):
            return jsonify({'error': 'Horário inválido'}), 400
    
    # Validar horário final
    if hora_fim and hora_evento:
        if hora_fim <= hora_evento:
            return jsonify({'error': 'Horário final deve ser maior que o horário inicial'}), 400
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    try:
        cursor.execute("""
            UPDATE agenda_eventos 
            SET titulo=?, descricao=?, tipo_evento=?, data_evento=?, hora_evento=?, hora_fim=?, status=?, responsavel_id=?
            WHERE id=?
        """, (titulo, descricao, tipo_evento, data_evento, hora_evento, hora_fim, status, responsavel_id, evento_id))
        conexao.commit()
        
        return jsonify({'success': True})
    except sqlite3.Error as e:
        conexao.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        conexao.close()

@csrf.exempt
@app.route('/api/agenda/<int:evento_id>', methods=['DELETE'])
def api_agenda_excluir(evento_id):
    """Cancela evento da agenda preservando o histórico"""
    if not usuario_tem_permissao('Administrador', 'Editor'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    try:
        cursor.execute("UPDATE agenda_eventos SET status='Cancelado' WHERE id=?", (evento_id,))
        conexao.commit()
        
        return jsonify({'success': True})
    except sqlite3.Error as e:
        conexao.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        conexao.close()

@csrf.exempt
@app.route('/api/agenda/proximo', methods=['GET'])
def api_agenda_proximo():
    """Retorna o próximo paciente do veterinário logado"""
    if not usuario_tem_permissao('Veterinario'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    usuario_id = session.get('user_id')
    hoje = datetime.now().date().isoformat()
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    cursor.execute("""
        SELECT e.id, e.titulo, e.hora_evento, e.prontuario_animal, a.nome_animal, a.especie, a.raca
        FROM agenda_eventos e
        LEFT JOIN animais a ON e.prontuario_animal = a.prontuario
        WHERE e.responsavel_id = ? AND e.data_evento = ? AND e.status = 'Agendado'
        ORDER BY e.hora_evento ASC
        LIMIT 1
    """, (usuario_id, hoje))
    
    evento = cursor.fetchone()
    conexao.close()
    
    if evento:
        return jsonify({
            'id': evento['id'],
            'titulo': evento['titulo'],
            'hora': evento['hora_evento'],
            'prontuario': evento['prontuario_animal'],
            'animal_nome': evento['nome_animal'],
            'especie': evento['especie'],
            'raca': evento['raca']
        })
    
    return jsonify(None)

@csrf.exempt
@app.route('/api/veterinarios', methods=['GET'])
def api_veterinarios():
    """Retorna lista de veterinários"""
    if not usuario_tem_permissao('Administrador', 'Editor', 'Veterinario'):
        return jsonify({'error': 'Acesso restrito'}), 403
    
    conexao = conectar_banco()
    cursor = conexao.cursor()
    
    cursor.execute("SELECT id, nome_completo_pessoa FROM usuarios WHERE tipo IN ('Veterinario', 'Editor', 'Administrador') ORDER BY nome_completo_pessoa")
    vets = cursor.fetchall()
    conexao.close()
    
    return jsonify([{'id': v['id'], 'nome': v['nome_completo_pessoa']} for v in vets])

# Rota para download de documentos (apenas leitor)
@app.route("/documentos/<path:filename>")
def download_documento(filename):
    # Permite acesso para Veterinário, Editor e Administrador
    if not usuario_tem_permissao('Veterinario', 'Editor', 'Administrador'):
        flash("Acesso restrito.", "danger")
        abort(403)
    
    documentos_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'documentos')
    return send_from_directory(documentos_dir, filename, as_attachment=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
