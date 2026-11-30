#!/usr/bin/env python3
"""Ağaç kurucunun testleri (elle yazılmış örnek JSONL'lerle; eBPF gerekmez).

Çalıştırma:  python3 -m unittest tree/test_agac.py -v
"""
import os
import sys
import unittest

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURASI)
import agac  # noqa: E402

ORNEK = os.path.join(BURASI, "ornekler", "ornek.jsonl")
YARIM = os.path.join(BURASI, "ornekler", "yarim.jsonl")


class AgacTestleri(unittest.TestCase):
    def setUp(self):
        self.s = agac.kur(ORNEK)
        self.d = self.s["dugumler"]

    def test_kok_kurulum_komutu(self):
        self.assertEqual(self.s["kok"], 100)
        self.assertEqual(self.d["100"]["ad"], "pip")

    def test_exec_etmeyen_alt_kabuk_agacta(self):
        # 103 hiç exec etmedi; yalnızca fork olayıyla ağaca girdi ve çocukları ona bağlı
        self.assertIn(103, self.d["101"]["cocuklar"])
        self.assertEqual(self.d["103"]["cocuklar"], [104, 105])
        self.assertEqual(self.d["103"]["ad"], "lsb_release")  # ebeveyninin kopyası

    def test_thread_atildi(self):
        self.assertNotIn("106", self.d)

    def test_orphan_koke_bagli_ve_isaretli(self):
        self.assertTrue(self.d["200"]["orphan"])
        self.assertIn(200, self.d["100"]["cocuklar"])

    def test_yeniden_ebeveyn(self):
        self.assertTrue(self.d["104"]["yeniden_ebeveyn"])
        self.assertIn(104, self.d["103"]["cocuklar"])  # ağaçtaki yeri değişmedi

    def test_olaylar_zamana_gore_sirali(self):
        ms = [o["ms"] for o in self.s["olaylar"]]
        self.assertEqual(ms, sorted(ms))

    def test_ozet(self):
        o = self.s["ozet"]
        self.assertEqual(o["process"], 7)
        self.assertEqual(o["derinlik"], 4)  # pip → lsb_release → alt kabuk → cut
        self.assertEqual(o["orphan"], 1)
        self.assertEqual(self.s["kayip"], 3)
        self.assertFalse(self.s["yarim_kayit"])

    def test_basarisiz_acma_ret_ile_gelir(self):
        rets = [o.get("ret") for o in self.s["olaylar"] if o["type"] == "open"]
        self.assertIn(-2, rets)

    def test_yarim_dosya_cokmeden_okunur(self):  # KG1
        s = agac.kur(YARIM)
        self.assertEqual(s["bozuk_satir"], 1)
        self.assertTrue(s["yarim_kayit"])
        self.assertIn("101", s["dugumler"])


if __name__ == "__main__":
    unittest.main()
