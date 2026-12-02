import importlib.util
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app.py"


class AppCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.tmp.close()
        self.db_path = self.tmp.name
        os.environ["DATABASE_PATH"] = self.db_path

        spec = importlib.util.spec_from_file_location("animal_luz_test_app", APP_PATH)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.mod.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        self.client = self.mod.app.test_client()
        self.seed_data()

    def tearDown(self):
        os.environ.pop("DATABASE_PATH", None)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def seed_data(self):
        conn = self.connect()
        try:
            cur = conn.cursor()
            senha = self.mod.generate_password_hash("123456")
            cur.execute(
                """
                INSERT INTO usuarios (id, usuario, nome, nome_completo_pessoa, senha, tipo, crmv)
                VALUES (1, 'editor', 'Editor', 'Editor Sistema', ?, 'Editor', NULL)
                """,
                (senha,),
            )
            cur.execute(
                """
                INSERT INTO usuarios (id, usuario, nome, nome_completo_pessoa, senha, tipo, crmv)
                VALUES (2, 'leitor', 'Leitor', 'Leitor Sistema', ?, 'Leitor', NULL)
                """,
                (senha,),
            )
            cur.execute(
                """
                INSERT INTO usuarios (id, usuario, nome, nome_completo_pessoa, senha, tipo, crmv)
                VALUES (3, 'vet', 'Veterinario', 'Veterinario Sistema', ?, 'Veterinario', '1234')
                """,
                (senha,),
            )
            cur.execute(
                """
                INSERT INTO animais (
                    prontuario, nome_animal, raca, sexo, especie, species_id, cor, nome_tutor, cpf,
                    telefone_tutor, email_tutor, bairro, rua, estado, observacoes,
                    documento_identidade, comprovante_residencia, triagem_peso, triagem_queixa
                )
                VALUES (
                    10, 'Lua', 'SRD', 'Fêmea', 'Gato', NULL, 'Preta', 'Maria', '12345678900',
                    '31999999999', 'maria@example.com', 'Centro', 'Rua A', 'MG', 'Animal calmo',
                    'doc.pdf', 'comp.pdf', 4.2, 'Tutor relata apatia'
                )
                """
            )
            cur.execute(
                """
                INSERT INTO procedimentos (
                    prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese,
                    remedios, castracao, vacinas, peso, observacoes, veterinario_responsavel
                )
                VALUES (10, '2026-05-01', 'clinica', 'Consulta geral', 'Paciente estável',
                        'Dipirona', 'Sim', '', 4.2, 'Sem intercorrências', 1)
                """
            )
            cur.execute(
                """
                INSERT INTO animais (
                    prontuario, nome_animal, raca, sexo, especie, species_id, cor, nome_tutor, cpf,
                    telefone_tutor, email_tutor, bairro, rua, estado, observacoes, status
                )
                VALUES (
                    11, 'Thor', 'SRD', 'Macho', 'Cachorro', NULL, 'Caramelo', 'Carlos', '98765432100',
                    '31888887777', 'carlos@example.com', 'Satelite', 'Rua C', 'MG', 'Retorno agendado', 'ativo'
                )
                """
            )
            cur.execute(
                """
                INSERT INTO procedimentos (
                    prontuario_animal, data_procedimento, tipo_consulta, queixa, anamnese,
                    remedios, castracao, vacinas, peso, observacoes, veterinario_responsavel
                )
                VALUES (11, '2026-05-03', 'clinica', 'Denúncia', 'Atendimento sob denúncia',
                        '', 'Sim', '', 12.0, 'Caso acompanhado', 3)
                """
            )
            cur.execute(
                """
                INSERT INTO agenda_eventos (
                    titulo, descricao, tipo_evento, data_evento, hora_evento, prontuario_animal,
                    responsavel_id, status, criado_em, nome_tutor, telefone_tutor, nome_animal
                )
                VALUES (
                    'Consulta clínica', 'Retorno de rotina', 'consulta', '2026-05-05', '09:30', 11,
                    3, 'Agendado', '2026-05-05 08:00:00', 'Carlos', '31888887777', 'Thor'
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def login_session(self, user_id, user_type, user_name):
        with self.client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["usuario_tipo"] = user_type
            sess["usuario_nome"] = user_name

    def test_prontuario_is_available_for_leitor(self):
        self.login_session(2, "Leitor", "Leitor Sistema")
        response = self.client.get("/prontuario/10")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Prontuário consolidado", body)
        self.assertIn("Documentos do Tutor", body)

    def test_leitor_dashboard_exibe_filtros_e_indicadores(self):
        self.login_session(2, "Leitor", "Leitor Sistema")
        response = self.client.get("/leitor")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Painel Analítico do Leitor", body)
        self.assertIn("Tutores distintos", body)
        self.assertIn('name="bairro"', body)
        self.assertIn('name="tipo_procedimento"', body)
        self.assertIn("Mapa por bairro", body)

    def test_leitor_filtra_por_bairro_e_tipo_procedimento(self):
        self.login_session(2, "Leitor", "Leitor Sistema")
        response = self.client.get("/leitor?bairro=Satelite&tipo_procedimento=Den%C3%BAncia")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Thor", body)
        self.assertNotIn("Lua", body)
        self.assertIn("Filtros ativos", body)
        self.assertIn("Denúncia", body)

    def test_gui_help_endpoint_returns_answer(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post("/api/gui-ajuda", json={"pergunta": "como gerar receita?"})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("receita", payload["resposta"].lower())
        self.assertTrue(payload["sugestoes"])

    def test_gui_help_handles_operational_question(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post("/api/gui-ajuda", json={"pergunta": "quem pode editar o animal?"})
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertIn("editor", payload["resposta"].lower())
        self.assertIn("leitor", payload["resposta"].lower())

    def test_buscar_tutor_por_cpf_retorna_dados_existentes(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.get("/api/tutor/buscar?cpf=123.456.789-00")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["encontrado"])
        self.assertEqual(payload["nome_tutor"], "Maria")

    def test_rotas_antigas_de_edicao_redirecionam_para_rota_unica(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.get("/editar_animal_form/10", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/animal/10/editar", response.headers["Location"])

        response = self.client.get("/editar_animal?prontuario=10", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/animal/10/editar", response.headers["Location"])

    def test_editor_pode_editar_animal_na_rota_unica(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post(
            "/animal/10/editar",
            data={
                "nome_animal": "Lua Atualizada",
                "species_id": "",
                "raca": "SRD",
                "sexo": "Fêmea",
                "cor": "Preta",
                "idade": "3",
                "idade_unidade": "anos",
                "nome_tutor": "Maria da Silva",
                "cpf": "123.456.789-00",
                "telefone_tutor": "31911112222",
                "email_tutor": "nova@example.com",
                "cep": "35675-000",
                "estado": "MG",
                "bairro": "Centro",
                "rua": "Rua B",
                "observacoes": "Atualizado pelo editor",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT nome_animal, nome_tutor, cpf, email_tutor, observacoes FROM animais WHERE prontuario = 10")
            row = cur.fetchone()
            self.assertEqual(row["nome_animal"], "Lua Atualizada")
            self.assertEqual(row["nome_tutor"], "Maria da Silva")
            self.assertEqual(row["cpf"], "12345678900")
            self.assertEqual(row["email_tutor"], "nova@example.com")
            self.assertEqual(row["observacoes"], "Atualizado pelo editor")
        finally:
            conn.close()

    def test_gerador_termo_uses_real_animal_columns(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.get("/gerador/termo/eutanasia?prontuario=10")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Lua", response.get_data(as_text=True))

    def test_adocao_uses_logged_user_id(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post(
            "/animal/10/adocao",
            data={
                "nome_adotante": "João",
                "cpf_adotante": "11122233344",
                "telefone": "3133334444",
                "endereco": "Rua Nova",
                "data_adocao": "2026-05-05",
                "observacoes": "Adoção responsável",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT responsavel_id, nome_adotante FROM adocoes WHERE prontuario_animal = 10")
            row = cur.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["responsavel_id"], 1)
            self.assertEqual(row["nome_adotante"], "João")
        finally:
            conn.close()

    def test_veterinario_cannot_register_triagem_as_procedure(self):
        self.login_session(3, "Veterinario", "Veterinario Sistema")
        page = self.client.get("/consultar_animal/10")
        self.assertEqual(page.status_code, 200)
        body = page.get_data(as_text=True)
        self.assertNotIn('<option value="triagem">', body)
        self.assertIn("Pré-consulta Pendente do Editor", body)

        response = self.client.post(
            "/consultar_animal/10",
            data={
                "data_procedimento": "2026-05-05",
                "tipo_consulta": "triagem",
                "queixa": "Tentativa inválida",
                "anamnese": "",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("pré-consulta temporária do Editor", response.get_data(as_text=True))

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) AS total FROM procedimentos WHERE prontuario_animal = 10")
            self.assertEqual(cur.fetchone()["total"], 1)
        finally:
            conn.close()

    def test_veterinario_home_prioriza_fila_clinica(self):
        self.login_session(3, "Veterinario", "Veterinario Sistema")
        response = self.client.get("/veterinario")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Pré-consultas Pendentes", body)
        self.assertIn("Tutor relata apatia", body)
        self.assertIn("Consulta clínica", body)
        self.assertIn("Buscar Animal", body)
        self.assertNotIn("Utilize a busca para encontrar um animal.", body)

    def test_veterinario_busca_manual_continua_disponivel(self):
        self.login_session(3, "Veterinario", "Veterinario Sistema")
        response = self.client.get("/veterinario?query=11")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Animais Encontrados", body)
        self.assertIn("Thor", body)

    def test_login_redireciona_para_home_do_perfil(self):
        response = self.client.post(
            "/",
            data={"usuario": "editor", "senha": "123456"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/editor", response.headers["Location"])

        response = self.client.post(
            "/",
            data={"usuario": "vet", "senha": "123456"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/veterinario", response.headers["Location"])

        response = self.client.post(
            "/",
            data={"usuario": "leitor", "senha": "123456"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/leitor", response.headers["Location"])

    def test_leitor_nao_pode_abrir_agenda(self):
        self.login_session(2, "Leitor", "Leitor Sistema")
        response = self.client.get("/agenda", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/", response.headers["Location"])

    def test_editor_pode_salvar_pre_consulta(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post(
            "/editor",
            data={
                "triagem": "1",
                "triagem_prontuario": "11",
                "triagem_peso": "12.8",
                "triagem_queixa": "Tutor relata coceira",
                "triagem_medicamentos": "Nenhum",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT triagem_peso, triagem_queixa, triagem_medicamentos
                FROM animais
                WHERE prontuario = 11
            """)
            row = cur.fetchone()
            self.assertEqual(row["triagem_peso"], 12.8)
            self.assertEqual(row["triagem_queixa"], "Tutor relata coceira")
            self.assertEqual(row["triagem_medicamentos"], "Nenhum")
        finally:
            conn.close()

    def test_atendimento_veterinario_limpa_pre_consulta_pendente(self):
        self.login_session(3, "Veterinario", "Veterinario Sistema")
        response = self.client.post(
            "/consultar_animal/10",
            data={
                "data_procedimento": "2026-05-05",
                "tipo_consulta": "clinica",
                "queixa": "Consulta de retorno",
                "anamnese": "Paciente reavaliado",
                "remedios": "Dipirona",
                "peso": "4.5",
                "observacoes": "Sem sinais de dor",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("""
                SELECT triagem_peso, triagem_queixa, triagem_medicamentos, triagem_anexo_exames
                FROM animais
                WHERE prontuario = 10
            """)
            row = cur.fetchone()
            self.assertIsNone(row["triagem_peso"])
            self.assertIsNone(row["triagem_queixa"])
            self.assertIsNone(row["triagem_medicamentos"])
            self.assertIsNone(row["triagem_anexo_exames"])

            cur.execute("SELECT COUNT(*) AS total FROM procedimentos WHERE prontuario_animal = 10")
            self.assertEqual(cur.fetchone()["total"], 2)
        finally:
            conn.close()

    def test_editor_pode_criar_evento_na_agenda(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.post(
            "/agenda",
            data={
                "acao": "criar",
                "titulo": "Retorno dermatológico",
                "data_evento": "2026-05-06",
                "hora_evento": "10:00",
                "hora_fim": "10:30",
                "tipo_evento": "consulta",
                "descricao": "Rever evolução clínica",
                "prontuario_animal": "10",
                "nome_tutor": "Maria",
                "telefone_tutor": "31999999999",
            },
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT titulo, prontuario_animal, status FROM agenda_eventos WHERE titulo = 'Retorno dermatológico'")
            row = cur.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["prontuario_animal"], 10)
            self.assertEqual(row["status"], "Agendado")
        finally:
            conn.close()

    def test_arquivar_animal_preserva_registro(self):
        self.login_session(1, "Editor", "Editor Sistema")
        response = self.client.get("/remover_animal/10", follow_redirects=False)
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT status, nome_animal FROM animais WHERE prontuario = 10")
            row = cur.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["status"], "arquivado")
            self.assertEqual(row["nome_animal"], "Lua")
        finally:
            conn.close()

    def test_cancelar_evento_preserva_historico(self):
        self.login_session(1, "Editor", "Editor Sistema")
        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT id FROM agenda_eventos WHERE prontuario_animal = 11 LIMIT 1")
            evento_id = cur.fetchone()["id"]
        finally:
            conn.close()

        response = self.client.post(
            "/agenda",
            data={"acao": "excluir", "evento_id": str(evento_id)},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT status FROM agenda_eventos WHERE id = ?", (evento_id,))
            row = cur.fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["status"], "Cancelado")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
