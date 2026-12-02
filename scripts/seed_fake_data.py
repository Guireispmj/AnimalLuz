import argparse
import os
import random
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from werkzeug.security import generate_password_hash
except Exception:  # pragma: no cover - fallback for environments without deps
    def generate_password_hash(value: str) -> str:
        return f"dev-hash:{value}"


DEFAULT_YEARS = 5.5

NOMES = [
    "Ana", "Bruno", "Carla", "Daniel", "Eduarda", "Felipe", "Gabriela", "Henrique",
    "Isabela", "Joao", "Karen", "Lucas", "Marina", "Nicolas", "Olivia", "Paulo",
    "Rafaela", "Sofia", "Thiago", "Valentina", "Yasmin", "Arthur", "Bianca",
    "Caio", "Diego", "Elaine", "Fabricio", "Guilherme", "Helena", "Igor",
]
SOBRENOMES = [
    "Almeida", "Barbosa", "Cardoso", "Dias", "Esteves", "Fernandes", "Gomes",
    "Henrique", "Ibrahim", "Jardim", "Klein", "Lopes", "Macedo", "Nogueira",
    "Oliveira", "Pereira", "Queiroz", "Ramos", "Silva", "Teixeira", "Uchoa",
]
NOMES_ANIMAIS = [
    "Lua", "Thor", "Mia", "Rex", "Mel", "Nina", "Bob", "Lola", "Simba",
    "Max", "Amora", "Apolo", "Bela", "Pipoca", "Rubi", "Zeca", "Kiara",
    "Duke", "Paco", "Nala", "Pantera", "Bidu", "Nico", "Malu",
]
RACAS_CAES = [
    "Vira-lata", "Poodle", "Labrador", "Pinscher", "Golden", "Shih-tzu",
    "Schnauzer", "Beagle", "Border Collie", "Bulldog",
]
RACAS_GATOS = [
    "SRD", "Siames", "Persa", "Angora", "Maine Coon", "Bengal", "Ragdoll",
]
RACAS_OUTROS = ["Calopsita", "Coelho", "Hamster", "Papagaio", "Outro"]
CORES = ["Preto", "Branco", "Caramelo", "Marrom", "Cinza", "Rajado", "Dourado"]
BAIRROS = ["Centro", "Jardim", "Planalto", "Santa Helena", "Nova Vista", "Lagoa"]
RUAS = ["Rua das Flores", "Avenida Brasil", "Rua da Serra", "Av. Central", "Rua do Comercio"]

QUEIXAS = [
    "Consulta de rotina", "Vacina", "Coceira", "Vômito", "Tosse", "Claudicação",
    "Apatia", "Diarreia", "Retorno", "Exame preventivo",
]
ANAMNESES = [
    "Animal ativo, alimentação preservada.",
    "Tutor relata queda de apetite nos últimos dias.",
    "Sem alterações relevantes nas últimas 48h.",
    "Sintomas iniciaram há 3 dias.",
    "Paciente com histórico de alergia.",
]
TRATAMENTOS = [
    "Vitamina e vermifugação.",
    "Anti-inflamatório por 5 dias.",
    "Hidratação e dieta leve.",
    "Controle de dor com analgésico.",
    "Reforço vacinal.",
]
OBS_PROCEDIMENTO = [
    "Acompanhamento sem intercorrências.",
    "Retorno em 15 dias.",
    "Monitorar evolução.",
    "Encaminhado para exames.",
]

EVENTOS_TIPO = ["Consulta", "Retorno", "Vacina", "Exame", "Cirurgia"]
STATUS_EVENTO_PASSADO = ["Concluído", "Concluido", "Realizado", "Cancelado"]
STATUS_EVENTO_FUTURO = ["Agendado"]

CHAT_MENSAGENS = [
    "Paciente está bem hoje.",
    "Tutor orientado sobre medicação.",
    "Monitorar alimentação.",
    "Retorno confirmado.",
    "Agendar nova vacina.",
    "Sem sinais de dor.",
]
CHAT_GERAL = [
    "Equipe, reunião às 8h.",
    "Atenção para estoque crítico de vacinas.",
    "Nova escala publicada.",
    "Plantão confirmado.",
    "[ATENCAO] Chamado urgente na recepção.",
]
CHAT_PRIVADO = [
    "Pode revisar o prontuário?",
    "Tudo certo com o estoque?",
    "Vamos alinhar o retorno de amanhã.",
    "Obrigada pela ajuda hoje.",
    "Confirma o horário da cirurgia?",
]

ESTOQUE_CATALOGO = [
    ("Vacina V8", "Vacina canina", "ml", True),
    ("Vacina V10", "Vacina canina", "ml", True),
    ("Vacina Antirrabica", "Vacina raiva", "ml", True),
    ("Vermifugo", "Uso oral", "comp", False),
    ("Antibiotico", "Uso veterinario", "ml", True),
    ("Analgésico", "Uso veterinario", "comp", False),
    ("Anti-inflamatorio", "Uso veterinario", "comp", False),
    ("Soro Fisiologico", "Solucao", "ml", True),
    ("Gaze", "Material esteril", "un", False),
    ("Seringa 5ml", "Insumo", "un", False),
]


@dataclass
class ScaleConfig:
    animals: int
    procedures: int
    applications: int
    agenda_events: int
    estoque_itens: int
    estoque_movimentos: int
    chat_geral: int
    chat_privado: int
    chat_msgs_per_animal: int
    admins: int
    vets: int
    editors: int
    leitores: int


SCALES = {
    "small": ScaleConfig(
        animals=220,
        procedures=2600,
        applications=1600,
        agenda_events=1200,
        estoque_itens=40,
        estoque_movimentos=2500,
        chat_geral=250,
        chat_privado=250,
        chat_msgs_per_animal=6,
        admins=2,
        vets=2,
        editors=2,
        leitores=3,
    ),
    "medium": ScaleConfig(
        animals=1600,
        procedures=30000,
        applications=18000,
        agenda_events=10000,
        estoque_itens=120,
        estoque_movimentos=18000,
        chat_geral=1600,
        chat_privado=1600,
        chat_msgs_per_animal=12,
        admins=2,
        vets=3,
        editors=3,
        leitores=5,
    ),
    "large": ScaleConfig(
        animals=3200,
        procedures=60000,
        applications=36000,
        agenda_events=20000,
        estoque_itens=180,
        estoque_movimentos=32000,
        chat_geral=3200,
        chat_privado=3200,
        chat_msgs_per_animal=20,
        admins=2,
        vets=4,
        editors=4,
        leitores=6,
    ),
}


def log(msg: str) -> None:
    print(msg, flush=True)


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name = ?",
        (table,),
    )
    return cur.fetchone() is not None


def get_table_sql(conn: sqlite3.Connection, table: str) -> str:
    cur = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name = ?",
        (table,),
    )
    row = cur.fetchone()
    return row["sql"] if row and row["sql"] else ""


def get_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    cur = conn.execute(f"PRAGMA table_info({table})")
    return [row["name"] for row in cur.fetchall()]


def get_unique_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    unique_cols: List[str] = []
    cur = conn.execute(f"PRAGMA index_list({table})")
    for row in cur.fetchall():
        if row["unique"]:
            idx_name = row["name"]
            idx_info = conn.execute(f"PRAGMA index_info({idx_name})").fetchall()
            for info in idx_info:
                unique_cols.append(info["name"])
    return list(dict.fromkeys(unique_cols))


def get_foreign_keys(conn: sqlite3.Connection, table: str) -> List[Tuple[str, str]]:
    cur = conn.execute(f"PRAGMA foreign_key_list({table})")
    return [(row["from"], row["table"]) for row in cur.fetchall()]


def get_check_values(conn: sqlite3.Connection, table: str, column: str) -> List[str]:
    sql = get_table_sql(conn, table)
    if not sql:
        return []
    pattern = re.compile(
        rf"CHECK\s*\(\s*{re.escape(column)}\s+IN\s*\(([^\)]+)\)\)",
        re.IGNORECASE,
    )
    match = pattern.search(sql)
    if not match:
        return []
    raw = match.group(1)
    values = []
    for item in raw.split(","):
        item = item.strip().strip("'").strip('"')
        if item:
            values.append(item)
    return values


def ensure_schema(conn: sqlite3.Connection) -> None:
    # Schema from app.py to allow initializing empty DBs.
    ddl = [
        """
        CREATE TABLE IF NOT EXISTS species (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE,
            ativo INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS unidades_medida (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            nome TEXT NOT NULL,
            permite_decimal INTEGER DEFAULT 1,
            ativo INTEGER DEFAULT 1
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            nome TEXT NOT NULL DEFAULT '',
            nome_completo_pessoa TEXT NOT NULL DEFAULT '',
            senha TEXT NOT NULL,
            tipo TEXT CHECK(tipo IN ('Administrador', 'Veterinario', 'Editor', 'Leitor')) NOT NULL,
            crmv TEXT
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS animais (
            prontuario INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_animal TEXT NOT NULL,
            raca TEXT,
            sexo TEXT CHECK(sexo IN ('Macho', 'FÃªmea')),
            especie TEXT,
            species_id INTEGER,
            cor TEXT,
            data_nascimento TEXT,
            nome_tutor TEXT NOT NULL,
            cpf TEXT NOT NULL UNIQUE,
            telefone_tutor TEXT,
            email_tutor TEXT,
            cep TEXT,
            estado TEXT,
            bairro TEXT,
            rua TEXT,
            observacoes TEXT,
            FOREIGN KEY (species_id) REFERENCES species(id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS procedimentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            data_procedimento TEXT NOT NULL,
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
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prontuario_animal INTEGER NOT NULL,
            usuario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_geral (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_privado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remetente_id INTEGER NOT NULL,
            destinatario_id INTEGER NOT NULL,
            mensagem TEXT NOT NULL,
            criado_em TEXT NOT NULL
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS chat_cleanup_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            last_cleanup_date TEXT
        );
        """,
        """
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
        """,
        """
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
        """,
        """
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
        """,
        """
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
            FOREIGN KEY (prontuario_animal) REFERENCES animais(prontuario),
            FOREIGN KEY (responsavel_id) REFERENCES usuarios(id)
        );
        """,
    ]
    for stmt in ddl:
        conn.execute(stmt)
    conn.commit()


def seed_species(conn: sqlite3.Connection) -> None:
    if not table_exists(conn, "species"):
        return
    now = datetime.now().isoformat()
    for nome in ["Cão", "Gato", "Outro"]:
        conn.execute(
            "INSERT OR IGNORE INTO species (nome, ativo, created_at, updated_at) VALUES (?, 1, ?, ?)",
            (nome, now, now),
        )
    conn.commit()


def seed_unidades(conn: sqlite3.Connection) -> None:
    if not table_exists(conn, "unidades_medida"):
        return
    unidades = [
        ("un", "Unidade", 0),
        ("comp", "Comprimido", 0),
        ("ml", "Mililitro", 1),
        ("gota", "Gota", 0),
        ("g", "Grama", 1),
        ("mg", "Miligrama", 1),
        ("fr", "Frasco", 0),
        ("cx", "Caixa", 0),
    ]
    conn.executemany(
        """
        INSERT OR IGNORE INTO unidades_medida (codigo, nome, permite_decimal, ativo)
        VALUES (?, ?, ?, 1)
        """,
        unidades,
    )
    conn.commit()


def random_name() -> str:
    return f"{random.choice(NOMES)} {random.choice(SOBRENOMES)}"


def random_email(nome: str) -> str:
    handle = nome.lower().replace(" ", ".")
    return f"{handle}@exemplo.com"


def random_phone() -> str:
    return f"31 9{random.randint(10000000, 99999999)}"


def random_cep() -> str:
    return f"{random.randint(30000, 39999)}-{random.randint(100, 999)}"


def cpf_check_digits(base: str) -> str:
    nums = [int(c) for c in base]
    total = sum((10 - i) * nums[i] for i in range(9))
    d1 = (total * 10) % 11
    d1 = 0 if d1 == 10 else d1
    total = sum((11 - i) * nums[i] for i in range(9)) + d1 * 2
    d2 = (total * 10) % 11
    d2 = 0 if d2 == 10 else d2
    return f"{d1}{d2}"


def generate_unique_cpfs(existing: set, total: int) -> List[str]:
    cpfs = []
    seq = random.randint(100000000, 999999999)
    while len(cpfs) < total:
        base = f"{seq:09d}"
        if base not in existing:
            digits = cpf_check_digits(base)
            cpf = f"{base[:3]}.{base[3:6]}.{base[6:9]}-{digits}"
            if cpf not in existing:
                cpfs.append(cpf)
                existing.add(cpf)
        seq += 1
    return cpfs


def weighted_random_date(start: date, end: date) -> date:
    days = (end - start).days
    if days <= 0:
        return start
    while True:
        chosen = start + timedelta(days=random.randint(0, days))
        weight = 1.0
        if chosen.weekday() >= 5:
            weight = 0.35
        if chosen.month in {1, 12}:
            weight *= 0.8
        if random.random() <= weight:
            return chosen


def random_time() -> str:
    hour = random.randint(8, 18)
    minute = random.choice([0, 10, 20, 30, 40, 50])
    return f"{hour:02d}:{minute:02d}"


def chunked(iterable: Sequence[Tuple[Any, ...]], size: int = 1000) -> Iterable[List[Tuple[Any, ...]]]:
    for i in range(0, len(iterable), size):
        yield iterable[i:i + size]


def build_insert(table: str, columns: List[str]) -> str:
    cols = ", ".join(columns)
    placeholders = ", ".join(["?"] * len(columns))
    return f"INSERT INTO {table} ({cols}) VALUES ({placeholders})"


def filter_row(columns: List[str], row: Dict[str, Any]) -> Tuple[Any, ...]:
    return tuple(row.get(col) for col in columns)


def truncate_tables(conn: sqlite3.Connection, tables: List[str]) -> None:
    conn.execute("PRAGMA foreign_keys = OFF")
    for table in tables:
        if table_exists(conn, table):
            conn.execute(f"DELETE FROM {table}")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.commit()


def create_users(
    conn: sqlite3.Connection,
    columns: List[str],
    admins: int,
    vets: int,
    editors: int,
    leitores: int,
) -> Dict[str, List[int]]:
    tipos = get_check_values(conn, "usuarios", "tipo") or [
        "Administrador", "Veterinario", "Editor", "Leitor"
    ]
    tipo_admin = next((t for t in tipos if "Admin" in t), "Administrador")
    tipo_vet = next((t for t in tipos if "Vet" in t), "Veterinario")
    tipo_editor = next((t for t in tipos if "Editor" in t), "Editor")
    tipo_leitor = next((t for t in tipos if "Leitor" in t), "Leitor")

    users_rows = []
    def add_user(idx: int, tipo: str, nome: str, crmv: Optional[str]) -> None:
        row = {
            "usuario": f"{tipo.lower()}{idx:02d}",
            "nome": nome.split()[0],
            "nome_completo_pessoa": nome,
            "senha": generate_password_hash("senha123"),
            "tipo": tipo,
            "crmv": crmv,
        }
        users_rows.append(filter_row(columns, row))

    for i in range(1, admins + 1):
        add_user(i, tipo_admin, f"Admin {i}", None)
    for i in range(1, vets + 1):
        add_user(i, tipo_vet, random_name(), f"CRMV-{random.randint(1000, 9999)}")
    for i in range(1, editors + 1):
        add_user(i, tipo_editor, random_name(), None)
    for i in range(1, leitores + 1):
        add_user(i, tipo_leitor, random_name(), None)

    conn.executemany(build_insert("usuarios", columns), users_rows)
    conn.commit()

    ids = defaultdict(list)
    cur = conn.execute("SELECT id, tipo FROM usuarios")
    for row in cur.fetchall():
        ids[row["tipo"]].append(row["id"])
    return ids


def seed_database(
    db_path: str,
    years: float,
    scale: ScaleConfig,
    seed: Optional[int],
    dry_run: bool,
    truncate: bool,
) -> Dict[str, int]:
    if seed is not None:
        random.seed(seed)

    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = connect(db_path)
    try:
        ensure_schema(conn)
        if dry_run:
            log("Dry-run: schema validado, nenhum dado inserido.")
            return {}
        seed_species(conn)
        seed_unidades(conn)

        tables_order = [
            "chat_privado",
            "chat_geral",
            "chat_mensagens",
            "agenda_eventos",
            "aplicacoes_medicamentos",
            "estoque_movimentos",
            "procedimentos",
            "estoque_itens",
            "animais",
            "chat_cleanup_state",
        ]

        if truncate and not dry_run:
            truncate_tables(conn, tables_order)

        columns = {
            table: get_columns(conn, table)
            for table in tables_order + ["usuarios", "species", "unidades_medida"]
            if table_exists(conn, table)
        }
        fk_map = {
            table: get_foreign_keys(conn, table)
            for table in columns.keys()
        }
        if fk_map:
            log(f"Schema carregado (tabelas={len(columns)}).")

        # Usuarios
        log("Criando usuarios...")
        user_cols = columns.get("usuarios")
        if user_cols:
            ids_by_tipo = create_users(
                conn,
                user_cols,
                admins=scale.admins,
                vets=scale.vets,
                editors=scale.editors,
                leitores=scale.leitores,
            )
        else:
            ids_by_tipo = defaultdict(list)

        user_ids = [uid for ids in ids_by_tipo.values() for uid in ids]
        vet_ids = ids_by_tipo.get("Veterinario") or user_ids

        # Species / unidades
        species_map = {}
        if table_exists(conn, "species"):
            cur = conn.execute("SELECT id, nome FROM species")
            species_map = {row["nome"]: row["id"] for row in cur.fetchall()}
        unidade_map = {}
        if table_exists(conn, "unidades_medida"):
            cur = conn.execute("SELECT id, codigo, permite_decimal FROM unidades_medida")
            unidade_map = {row["codigo"]: (row["id"], row["permite_decimal"]) for row in cur.fetchall()}

        # Animais
        log("Criando animais...")
        animal_cols = columns.get("animais", [])
        if not animal_cols:
            log("Tabela 'animais' ausente. Seed interrompido.")
            return {}
        cpf_unique = "cpf" in get_unique_columns(conn, "animais")
        target_animals = scale.animals
        existing_cpfs = set()
        if cpf_unique:
            cur = conn.execute("SELECT cpf FROM animais")
            existing_cpfs.update(row["cpf"] for row in cur.fetchall() if row["cpf"])
        tutor_count = target_animals if cpf_unique else max(1, int(target_animals * 0.6))
        cpfs = generate_unique_cpfs(existing_cpfs, tutor_count)
        tutores = []
        for i in range(tutor_count):
            nome_tutor = random_name()
            tutores.append({
                "nome_tutor": nome_tutor,
                "cpf": cpfs[i],
                "telefone_tutor": random_phone(),
                "email_tutor": random_email(nome_tutor),
                "cep": random_cep(),
                "estado": "MG",
                "bairro": random.choice(BAIRROS),
                "rua": random.choice(RUAS),
            })

        sexo_vals = get_check_values(conn, "animais", "sexo") or ["Macho", "Femea"]

        animal_rows = []
        for i in range(target_animals):
            especie = random.choice(list(species_map.keys()) or ["Cão", "Gato", "Outro"])
            if especie.lower().startswith("cao"):
                raca = random.choice(RACAS_CAES)
            elif especie.lower().startswith("gato"):
                raca = random.choice(RACAS_GATOS)
            else:
                raca = random.choice(RACAS_OUTROS)
            tutor = tutores[i] if cpf_unique else random.choice(tutores)
            row = {
                "nome_animal": random.choice(NOMES_ANIMAIS),
                "raca": raca,
                "sexo": random.choice(sexo_vals),
                "especie": especie,
                "species_id": species_map.get(especie),
                "cor": random.choice(CORES),
                "data_nascimento": (date.today() - timedelta(days=random.randint(90, 3650))).isoformat(),
                "nome_tutor": tutor["nome_tutor"],
                "cpf": tutor["cpf"],
                "telefone_tutor": tutor["telefone_tutor"],
                "email_tutor": tutor["email_tutor"],
                "cep": tutor["cep"],
                "estado": tutor["estado"],
                "bairro": tutor["bairro"],
                "rua": tutor["rua"],
                "observacoes": "Paciente acompanhado regularmente.",
            }
            animal_rows.append(filter_row(animal_cols, row))

        conn.executemany(build_insert("animais", animal_cols), animal_rows)
        conn.commit()

        cur = conn.execute("SELECT prontuario FROM animais ORDER BY prontuario DESC LIMIT ?", (target_animals,))
        animal_ids = [row["prontuario"] for row in cur.fetchall()]

        # Estoque
        log("Criando estoque...")
        estoque_cols = columns.get("estoque_itens", [])
        movimentos_cols = columns.get("estoque_movimentos", [])
        estoque_rows = []
        estoque_ids = []
        saldo_por_item: Dict[int, float] = {}
        if estoque_cols:
            for i in range(scale.estoque_itens):
                base = random.choice(ESTOQUE_CATALOGO)
                nome, descricao, unidade, permite_decimal_flag = base
                unidade_id, permite_decimal = unidade_map.get(unidade, (None, 1))
                quantidade = round(random.uniform(200, 800), 2)
                row = {
                    "nome": f"{nome} {i + 1}" if i >= len(ESTOQUE_CATALOGO) else nome,
                    "descricao": descricao,
                    "unidade": unidade,
                    "unidade_base_id": unidade_id,
                    "permite_decimal": permite_decimal,
                    "embalagem_nome": "Caixa" if random.random() < 0.4 else None,
                    "embalagem_conteudo": 10 if random.random() < 0.4 else None,
                    "embalagem_unidade_id": unidade_id,
                    "fator_conversao": 10 if random.random() < 0.4 else None,
                    "quantidade_atual": quantidade,
                    "quantidade_minima": random.randint(10, 40),
                    "atualizado_em": datetime.now().isoformat(),
                }
                estoque_rows.append(filter_row(estoque_cols, row))

            conn.executemany(build_insert("estoque_itens", estoque_cols), estoque_rows)
            conn.commit()

            cur = conn.execute("SELECT id, quantidade_atual FROM estoque_itens")
            for row in cur.fetchall():
                estoque_ids.append(row["id"])
                saldo_por_item[row["id"]] = row["quantidade_atual"]

        start_date = date.today() - timedelta(days=int(years * 365.25))
        end_date = date.today()

        # Procedimentos
        log("Criando procedimentos...")
        proc_cols = columns.get("procedimentos", [])
        if not proc_cols:
            log("Tabela 'procedimentos' ausente. Pulando procedimentos.")
        else:
            castracao_vals = get_check_values(conn, "procedimentos", "castracao") or ["Sim", "Não", "Para realizar"]
            procedure_rows = []
            procedure_dates: List[date] = []
            if scale.procedures > 0:
                procedure_dates.append(start_date)
            if scale.procedures > 1:
                procedure_dates.append(end_date)
            for _ in range(max(0, scale.procedures - len(procedure_dates))):
                procedure_dates.append(weighted_random_date(start_date, end_date))

            for data_proc in procedure_dates:
                row = {
                    "prontuario_animal": random.choice(animal_ids),
                    "data_procedimento": data_proc.isoformat(),
                    "queixa": random.choice(QUEIXAS),
                    "anamnese": random.choice(ANAMNESES),
                    "remedios": random.choice(TRATAMENTOS) if random.random() < 0.85 else "",
                    "castracao": random.choice(castracao_vals),
                    "vacinas": "V8, Raiva" if random.random() < 0.6 else "",
                    "peso": round(random.uniform(2.0, 35.0), 1),
                    "observacoes": random.choice(OBS_PROCEDIMENTO),
                    "veterinario_responsavel": random.choice(vet_ids) if vet_ids else None,
                }
                procedure_rows.append(filter_row(proc_cols, row))

            for chunk in chunked(procedure_rows, 2000):
                conn.executemany(build_insert("procedimentos", proc_cols), chunk)
            conn.commit()

        # Aplicacoes medicamentos
        log("Criando aplicacoes de medicamentos...")
        app_cols = columns.get("aplicacoes_medicamentos", [])
        if app_cols:
            app_rows = []
            for i in range(scale.applications):
                data_aplicacao = weighted_random_date(start_date, end_date)
                estoque_item_id = random.choice(estoque_ids) if estoque_ids and random.random() < 0.7 else None
                unidade = "ml"
                quantidade = round(random.uniform(0.5, 5.0), 2)
                if estoque_item_id:
                    saldo = saldo_por_item.get(estoque_item_id, 0)
                    if saldo < quantidade:
                        quantidade = max(0.1, saldo)
                    saldo_por_item[estoque_item_id] = max(0, saldo - quantidade)
                row = {
                    "prontuario_animal": random.choice(animal_ids),
                    "medicamento": random.choice(["V8", "Raiva", "Anti-inflamatorio", "Vermifugo"]),
                    "dose": "1",
                    "unidade": unidade,
                    "quantidade_utilizada": quantidade,
                    "data_aplicacao": data_aplicacao.isoformat(),
                    "responsavel_id": random.choice(vet_ids) if vet_ids else None,
                    "observacoes": "Aplicacao registrada.",
                }
                app_rows.append(filter_row(app_cols, row))

                if estoque_item_id and movimentos_cols:
                    mov_row = {
                        "item_id": estoque_item_id,
                        "tipo": "saida",
                        "quantidade": quantidade,
                        "observacao": "Aplicacao em atendimento",
                        "prontuario_animal": row["prontuario_animal"],
                        "realizado_por": row["responsavel_id"],
                        "criado_em": datetime.now().isoformat(),
                    }
                    conn.execute(build_insert("estoque_movimentos", movimentos_cols), filter_row(movimentos_cols, mov_row))

            for chunk in chunked(app_rows, 2000):
                conn.executemany(build_insert("aplicacoes_medicamentos", app_cols), chunk)
            conn.commit()

        # Movimentos de estoque (entradas/saidas extras)
        if movimentos_cols and estoque_ids:
            log("Criando movimentos adicionais de estoque...")
            movimentos_rows = []
            for _ in range(scale.estoque_movimentos):
                item_id = random.choice(estoque_ids)
                tipo = "entrada" if random.random() < 0.55 else "saida"
                quantidade = round(random.uniform(1, 50), 2)
                if tipo == "saida" and saldo_por_item.get(item_id, 0) < quantidade:
                    tipo = "entrada"
                if tipo == "entrada":
                    saldo_por_item[item_id] = saldo_por_item.get(item_id, 0) + quantidade
                else:
                    saldo_por_item[item_id] = max(0, saldo_por_item.get(item_id, 0) - quantidade)
                row = {
                    "item_id": item_id,
                    "tipo": tipo,
                    "quantidade": quantidade,
                    "observacao": "Reposicao" if tipo == "entrada" else "Uso interno",
                    "prontuario_animal": random.choice(animal_ids) if random.random() < 0.4 else None,
                    "realizado_por": random.choice(user_ids) if user_ids else None,
                    "criado_em": datetime.now().isoformat(),
                }
                movimentos_rows.append(filter_row(movimentos_cols, row))
            for chunk in chunked(movimentos_rows, 2000):
                conn.executemany(build_insert("estoque_movimentos", movimentos_cols), chunk)
            conn.commit()

        # Agenda eventos
        log("Criando agenda...")
        agenda_cols = columns.get("agenda_eventos", [])
        if agenda_cols:
            agenda_rows = []
            future_end = end_date + timedelta(days=120)
            agenda_dates: List[Tuple[date, bool]] = []
            if scale.agenda_events > 0:
                agenda_dates.append((end_date + timedelta(days=30), True))
            if scale.agenda_events > 1:
                agenda_dates.append((end_date - timedelta(days=30), False))
            for _ in range(max(0, scale.agenda_events - len(agenda_dates))):
                is_future = random.random() < 0.25
                data_evento = weighted_random_date(end_date - timedelta(days=365 * 2), future_end if is_future else end_date)
                agenda_dates.append((data_evento, is_future))

            for data_evento, is_future in agenda_dates:
                status = random.choice(STATUS_EVENTO_FUTURO if is_future and data_evento > end_date else STATUS_EVENTO_PASSADO)
                row = {
                    "titulo": "Consulta agendada",
                    "descricao": "Retorno ou vacina.",
                    "tipo_evento": random.choice(EVENTOS_TIPO),
                    "data_evento": data_evento.isoformat(),
                    "hora_evento": random_time(),
                    "prontuario_animal": random.choice(animal_ids),
                    "responsavel_id": random.choice(user_ids) if user_ids else None,
                    "status": status,
                    "criado_em": datetime.now().isoformat(),
                }
                agenda_rows.append(filter_row(agenda_cols, row))
            for chunk in chunked(agenda_rows, 2000):
                conn.executemany(build_insert("agenda_eventos", agenda_cols), chunk)
            conn.commit()

        # Chat por prontuario
        log("Criando chat por prontuario...")
        chat_cols = columns.get("chat_mensagens", [])
        if chat_cols:
            chat_rows = []
            for animal_id in animal_ids:
                for _ in range(scale.chat_msgs_per_animal):
                    data_msg = weighted_random_date(start_date, end_date)
                    row = {
                        "prontuario_animal": animal_id,
                        "usuario_id": random.choice(user_ids) if user_ids else None,
                        "mensagem": random.choice(CHAT_MENSAGENS),
                        "criado_em": datetime.combine(data_msg, datetime.min.time()).isoformat(),
                    }
                    chat_rows.append(filter_row(chat_cols, row))
            for chunk in chunked(chat_rows, 2000):
                conn.executemany(build_insert("chat_mensagens", chat_cols), chunk)
            conn.commit()

        # Chat geral
        log("Criando chat geral...")
        chat_geral_cols = columns.get("chat_geral", [])
        if chat_geral_cols:
            chat_geral_rows = []
            for _ in range(scale.chat_geral):
                data_msg = weighted_random_date(start_date, end_date)
                row = {
                    "usuario_id": random.choice(user_ids) if user_ids else None,
                    "mensagem": random.choice(CHAT_GERAL),
                    "criado_em": datetime.combine(data_msg, datetime.min.time()).isoformat(),
                }
                chat_geral_rows.append(filter_row(chat_geral_cols, row))
            for chunk in chunked(chat_geral_rows, 2000):
                conn.executemany(build_insert("chat_geral", chat_geral_cols), chunk)
            conn.commit()

        # Chat privado
        log("Criando chat privado...")
        chat_priv_cols = columns.get("chat_privado", [])
        if chat_priv_cols:
            chat_priv_rows = []
            if len(user_ids) >= 2:
                for _ in range(scale.chat_privado):
                    remetente, destinatario = random.sample(user_ids, 2)
                    data_msg = weighted_random_date(start_date, end_date)
                    row = {
                        "remetente_id": remetente,
                        "destinatario_id": destinatario,
                        "mensagem": random.choice(CHAT_PRIVADO),
                        "criado_em": datetime.combine(data_msg, datetime.min.time()).isoformat(),
                    }
                    chat_priv_rows.append(filter_row(chat_priv_cols, row))
            for chunk in chunked(chat_priv_rows, 2000):
                conn.executemany(build_insert("chat_privado", chat_priv_cols), chunk)
            conn.commit()

        # Chat cleanup state
        if table_exists(conn, "chat_cleanup_state"):
            conn.execute(
                "INSERT OR REPLACE INTO chat_cleanup_state (id, last_cleanup_date) VALUES (1, ?)",
                (f"{date.today().isoformat()}-08",),
            )
            conn.commit()

        # Atualizar saldos de estoque conforme saldo calculado
        if table_exists(conn, "estoque_itens") and saldo_por_item:
            for item_id, saldo in saldo_por_item.items():
                conn.execute(
                    "UPDATE estoque_itens SET quantidade_atual=?, atualizado_em=? WHERE id=?",
                    (saldo, datetime.now().isoformat(), item_id),
                )
            conn.commit()

        stats = {}
        for table in [
            "usuarios",
            "animais",
            "procedimentos",
            "aplicacoes_medicamentos",
            "agenda_eventos",
            "estoque_itens",
            "estoque_movimentos",
            "chat_mensagens",
            "chat_geral",
            "chat_privado",
        ]:
            if table_exists(conn, table):
                cur = conn.execute(f"SELECT COUNT(*) AS total FROM {table}")
                stats[table] = cur.fetchone()["total"]
        return stats
    finally:
        conn.close()


def validate_database(conn: sqlite3.Connection) -> Dict[str, Any]:
    results = {}
    if table_exists(conn, "animais"):
        cur = conn.execute("SELECT COUNT(*), COUNT(DISTINCT cpf) FROM animais")
        total, distinct_cpf = cur.fetchone()
        results["cpf_unicos"] = (total == distinct_cpf)
    if table_exists(conn, "procedimentos"):
        cur = conn.execute("SELECT MIN(data_procedimento), MAX(data_procedimento) FROM procedimentos")
        results["procedimentos_intervalo"] = cur.fetchone()
    if table_exists(conn, "agenda_eventos"):
        cur = conn.execute("SELECT COUNT(*) FROM agenda_eventos WHERE date(data_evento) > date('now')")
        results["agenda_futura"] = cur.fetchone()[0]
    if table_exists(conn, "aplicacoes_medicamentos"):
        cur = conn.execute(
            "SELECT COUNT(*) FROM aplicacoes_medicamentos WHERE quantidade_utilizada > 0"
        )
        results["aplicacoes_validas"] = cur.fetchone()[0]
    if table_exists(conn, "estoque_itens") and table_exists(conn, "estoque_movimentos"):
        cur = conn.execute(
            """
            SELECT i.id, i.quantidade_atual
            FROM estoque_itens i
            WHERE i.quantidade_atual < 0
            """
        )
        results["estoque_negativo"] = len(cur.fetchall())
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Seed completo para CEMAA (SQLite).")
    parser.add_argument("--db", default=os.environ.get("DATABASE_PATH", "banco.db"))
    parser.add_argument("--years", type=float, default=DEFAULT_YEARS)
    parser.add_argument("--scale", choices=sorted(SCALES.keys()), default="medium")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--truncate", action="store_true")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    scale = SCALES[args.scale]

    log(f"Seed iniciado (scale={args.scale}, years={args.years}, dry_run={args.dry_run})")
    stats = seed_database(
        db_path=args.db,
        years=args.years,
        scale=scale,
        seed=args.seed,
        dry_run=args.dry_run,
        truncate=args.truncate,
    )

    conn = connect(args.db)
    try:
        validation = validate_database(conn)
    finally:
        conn.close()

    if stats:
        log("Resumo de contagens:")
        for key, value in stats.items():
            log(f"- {key}: {value}")
    if validation:
        log("Validacoes:")
        for key, value in validation.items():
            log(f"- {key}: {value}")


if __name__ == "__main__":
    main()
