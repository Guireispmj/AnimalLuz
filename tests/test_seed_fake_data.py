import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

from scripts.seed_fake_data import SCALES, seed_database


class SeedFakeDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False)
        self.tmp.close()
        self.db_path = self.tmp.name

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def test_seed_creates_expected_counts(self):
        scale = SCALES["small"]
        stats = seed_database(
            db_path=self.db_path,
            years=5.5,
            scale=scale,
            seed=123,
            dry_run=False,
            truncate=True,
        )
        self.assertGreaterEqual(stats["animais"], scale.animals)
        self.assertGreaterEqual(stats["procedimentos"], scale.procedures)
        self.assertGreaterEqual(stats["agenda_eventos"], scale.agenda_events)

        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS total FROM animais")
            self.assertEqual(cursor.fetchone()["total"], scale.animals)
            cursor.execute("SELECT COUNT(*) AS total FROM procedimentos")
            self.assertEqual(cursor.fetchone()["total"], scale.procedures)
            cursor.execute("SELECT COUNT(*) AS total FROM agenda_eventos")
            self.assertEqual(cursor.fetchone()["total"], scale.agenda_events)
        finally:
            conn.close()

    def test_seed_date_range_spans_five_years(self):
        scale = SCALES["small"]
        seed_database(
            db_path=self.db_path,
            years=5.5,
            scale=scale,
            seed=321,
            dry_run=False,
            truncate=True,
        )
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT MIN(data_procedimento), MAX(data_procedimento) FROM procedimentos")
            min_date_str, max_date_str = cursor.fetchone()
            self.assertIsNotNone(min_date_str)
            self.assertIsNotNone(max_date_str)
            min_date = date.fromisoformat(min_date_str)
            max_date = date.fromisoformat(max_date_str)
            self.assertLessEqual(min_date, date.today() - timedelta(days=1820))
            self.assertGreaterEqual(max_date, date.today() - timedelta(days=2))
        finally:
            conn.close()

    def test_agenda_links_and_future(self):
        scale = SCALES["small"]
        seed_database(
            db_path=self.db_path,
            years=5.5,
            scale=scale,
            seed=77,
            dry_run=False,
            truncate=True,
        )
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM agenda_eventos ae
                LEFT JOIN animais a ON ae.prontuario_animal = a.prontuario
                WHERE a.prontuario IS NULL
                """
            )
            self.assertEqual(cursor.fetchone()["total"], 0)

            cursor.execute("SELECT COUNT(*) AS total FROM agenda_eventos WHERE date(data_evento) > date('now')")
            self.assertGreater(cursor.fetchone()["total"], 0)
        finally:
            conn.close()

    def test_applications_ratio_and_chats(self):
        scale = SCALES["small"]
        seed_database(
            db_path=self.db_path,
            years=5.5,
            scale=scale,
            seed=999,
            dry_run=False,
            truncate=True,
        )
        conn = self.connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS total FROM procedimentos")
            procedimentos = cursor.fetchone()["total"]
            cursor.execute("SELECT COUNT(*) AS total FROM aplicacoes_medicamentos")
            aplicacoes = cursor.fetchone()["total"]
            self.assertGreaterEqual(aplicacoes, int(procedimentos * 0.3))

            cursor.execute("SELECT COUNT(*) AS total FROM chat_mensagens")
            self.assertGreater(cursor.fetchone()["total"], 0)
            cursor.execute("SELECT COUNT(*) AS total FROM chat_geral")
            self.assertGreater(cursor.fetchone()["total"], 0)
            cursor.execute("SELECT COUNT(*) AS total FROM chat_privado")
            self.assertGreater(cursor.fetchone()["total"], 0)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
