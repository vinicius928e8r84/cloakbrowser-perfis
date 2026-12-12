from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from backend import database as db


class ContingenciaTest(TestCase):
    def test_sequencia_resiste_a_criacoes_simultaneas_e_renomeacao(self):
        with TemporaryDirectory() as tmp, patch.object(db, "DB_PATH", Path(tmp) / "profiles.db"):
            db.init_db()
            with patch.object(db, "_now", return_value="2026-12-12T02:59:00+00:00"):
                self.assertEqual(db.sugerir_nome_contingencia("shopify"), "[SHOPIFY] - [11/12] - #01")
                db.create_profile("[SHOPIFY] - [11/12] - #04")
                self.assertEqual(db.sugerir_nome_contingencia("shopify"), "[SHOPIFY] - [11/12] - #05")

                def criar(_):
                    return db.create_profile("sugestão antiga", contingencia_categoria="shopify")

                with ThreadPoolExecutor(max_workers=2) as pool:
                    perfis = list(pool.map(criar, range(2)))
                self.assertEqual({p["name"] for p in perfis}, {"[SHOPIFY] - [11/12] - #05", "[SHOPIFY] - [11/12] - #06"})
                for perfil in perfis:
                    db.update_profile(perfil["id"], name=f"Renomeado {perfil['id']}")
                self.assertEqual(db.sugerir_nome_contingencia("shopify"), "[SHOPIFY] - [11/12] - #07")
                self.assertEqual(db.sugerir_nome_contingencia("stripe"), "[STRIPE] - [11/12] - #01")
            with patch.object(db, "_now", return_value="2026-12-12T03:00:00+00:00"):
                self.assertEqual(db.sugerir_nome_contingencia("shopify"), "[SHOPIFY] - [12/12] - #01")
