import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["COORDENADAS_DADOS"] = _tmp

from coordenadas import arquivos, calculo, dados, estado, exportar_anki, exportar_pdf, servidor  # noqa: E402


class Dados(unittest.TestCase):
    def test_perfis_embutidos(self):
        self.assertEqual(set(dados.perfis()), {"ingles", "espanhol", "pmpr"})
        for p in (dados.perfil("ingles"), dados.perfil("espanhol")):
            self.assertEqual(len(p["coordenadas"]), 17)
            self.assertEqual(len(p["diario"]), 17)
            self.assertTrue(p["curso"]["link"].startswith("https://www.grancursosonline.com.br/aluno/curso/s/"))
            self.assertTrue(p["curso"]["codigo"].isdigit())
            self.assertNotIn("outros_cursos", p)
            for x in p["coordenadas"]:
                if x["pdf"].startswith("Sem PDF"):
                    self.assertIn("anote os pontos importantes", x["pdf"].lower())

    def test_cursos_do_perfil(self):
        self.assertEqual(dados.perfil("ingles")["curso"]["codigo"], "206563")
        self.assertEqual(dados.perfil("espanhol")["curso"]["codigo"], "195694")

    def test_prf_sem_pmpr_nem_app_antigo(self):
        txt = json.dumps([dados.perfil("ingles"), dados.perfil("espanhol")], ensure_ascii=False).lower()
        self.assertNotIn("pmpr", txt)
        self.assertNotIn("app trilha", txt)

    def test_resumo_contagens(self):
        r = dados.resumo("ctb-art-1-4")
        self.assertEqual((len(r["pegadinhas"]), len(r["decorar"]), len(r["erros"])), (12, 15, 6))
        for e in r["erros"]:
            self.assertIn(e["conferencia"]["veredito"], {"confere", "erro_gran", "informacao_antiga", "a_confirmar"})
            self.assertTrue(e["conferencia"]["referencia"])

    def test_minutos_somam_como_na_planilha_sem_a_linha_do_app_antigo(self):
        for pid, esperado in (("ingles", [177, 149, 219, 113, 185, 147]), ("espanhol", [177, 149, 219, 113, 185, 150])):
            dias = calculo.resumo_dias(dados.perfil(pid)["diario"], {})["dias"]
            self.assertEqual([d["min_previstos"] for d in dias], esperado, pid)


class Calculo(unittest.TestCase):
    def test_percentual_e_meta(self):
        diario = [{"dia": 1, "min_previstos": 10}, {"dia": 1, "min_previstos": 20}, {"dia": 2, "min_previstos": 5}]
        est = {"0": {"questoes": 10, "acertos": 9}, "1": {"questoes": 10, "acertos": 7}, "2": {"questoes": 5, "acertos": 5}}
        r = calculo.resumo_dias(diario, est)
        self.assertAlmostEqual(r["dias"][0]["percentual"], 0.8)
        self.assertEqual(r["dias"][0]["resultado"], "Meta atingida")
        self.assertEqual(r["dias"][1]["percentual"], 1.0)
        self.assertAlmostEqual(r["semana"]["percentual"], 21 / 25)

    def test_abaixo_da_meta_e_sem_dados(self):
        r = calculo.resumo_dias([{"dia": 1, "min_previstos": 1}], {"0": {"questoes": 10, "acertos": 7}})
        self.assertEqual(r["dias"][0]["resultado"], "Repetir o trecho")
        vazio = calculo.resumo_dias([{"dia": 1, "min_previstos": 1}], {})
        self.assertIsNone(vazio["semana"]["percentual"])
        self.assertEqual(vazio["semana"]["resultado"], "")


class Estado(unittest.TestCase):
    def test_validacoes(self):
        with self.assertRaises(ValueError):
            estado.salvar_linha("ingles", 0, 17, {"questoes": 5, "acertos": 6})
        with self.assertRaises(ValueError):
            estado.salvar_linha("ingles", 0, 17, {"questoes": -1})
        with self.assertRaises(ValueError):
            estado.salvar_linha("ingles", 99, 17, {"questoes": 1})
        with self.assertRaises(ValueError):
            estado.salvar_linha("ingles", 0, 17, {"acertos": 3})
        with self.assertRaises(ValueError):
            estado.salvar_linha("../x", 0, 17, {})

    def test_salva_e_le(self):
        estado.salvar_linha("espanhol", 2, 17, {"questoes": "20", "acertos": "17", "obs": "art. 1"})
        self.assertEqual(estado.ler("espanhol")["2"], {"questoes": 20, "acertos": 17, "agregados": None, "nivel": None, "obs": "art. 1"})


class Backup(unittest.TestCase):
    def setUp(self):
        from coordenadas import backup
        self.backup = backup
        self.dir = Path(tempfile.mkdtemp())
        self._env = {k: os.environ.get(k) for k in ("COORDENADAS_DADOS", "COORDENADAS_BACKUP")}
        os.environ["COORDENADAS_DADOS"] = str(self.dir / "dados")
        os.environ.pop("COORDENADAS_BACKUP", None)
        backup._ultimo_auto = None

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_sem_dados_nao_cria(self):
        self.assertIsNone(self.backup.criar("manual"))

    def test_criar_listar_e_pasta_dentro_dos_dados(self):
        estado.salvar_linha("ingles", 0, 5, {"questoes": 20, "acertos": 12})
        self.assertTrue(self.backup.pasta_backup().is_relative_to(self.dir))
        itens = self.backup.listar()
        self.assertEqual(len(itens), 1)  # o salvamento já fez o backup automático
        self.assertEqual(itens[0]["motivo"], "auto")
        bid = self.backup.criar("manual")
        self.assertEqual({i["id"] for i in self.backup.listar()}, {itens[0]["id"], bid})
        self.assertTrue((self.backup.pasta_backup() / bid / "diario_ingles.json").exists())

    def test_automatico_respeita_intervalo(self):
        estado.salvar_linha("ingles", 0, 5, {"questoes": 20, "acertos": 12})
        estado.salvar_linha("ingles", 1, 5, {"questoes": 10, "acertos": 9})
        estado.salvar_linha("ingles", 2, 5, {"questoes": 10, "acertos": 9})
        self.assertEqual(len(self.backup.listar()), 1)  # 3 salvamentos seguidos, 1 backup

    def test_rotacao_guarda_so_os_ultimos(self):
        estado.salvar_linha("ingles", 0, 5, {"questoes": 20, "acertos": 12})
        for _ in range(self.backup.MANTER + 5):
            self.backup.criar("manual")
        self.assertEqual(len(self.backup.listar()), self.backup.MANTER)

    def test_restaurar_com_copia_de_seguranca(self):
        estado.salvar_linha("ingles", 0, 5, {"questoes": 20, "acertos": 12})
        bid = self.backup.criar("manual")
        estado.salvar_linha("ingles", 0, 5, {"questoes": 99, "acertos": 50})
        r = self.backup.restaurar(bid)
        self.assertEqual(r["restaurados"], 1)
        self.assertEqual(estado.ler("ingles")["0"]["questoes"], 20)
        # a versão que foi sobrescrita ficou guardada e dá para voltar
        self.backup.restaurar(r["seguranca"])
        self.assertEqual(estado.ler("ingles")["0"]["questoes"], 99)
        with self.assertRaises(ValueError):
            self.backup.restaurar("../../etc")
        with self.assertRaises(KeyError):
            self.backup.restaurar("2020-01-01_00-00-00-manual")

    def test_arquivo_corrompido_volta_do_backup(self):
        estado.salvar_linha("ingles", 0, 5, {"questoes": 20, "acertos": 12})
        self.backup.criar("manual")
        arq = estado.pasta_dados() / "diario_ingles.json"
        arq.write_text("{ isto nao e json", encoding="utf-8")
        self.assertEqual(estado.ler("ingles")["0"]["questoes"], 20)  # recuperou do backup
        self.assertTrue(list(estado.pasta_dados().glob("diario_ingles.json.corrompido-*")))  # e guardou a cópia ruim
        arq.write_text("{ ruim", encoding="utf-8")
        for d in self.backup.pasta_backup().iterdir():
            import shutil
            shutil.rmtree(d)
        self.assertEqual(estado.ler("ingles"), {})  # sem backup: começa vazio, mas sem apagar a cópia ruim


class Exportacao(unittest.TestCase):
    def test_pdf(self):
        pdf = exportar_pdf.gerar_bytes(dados.resumo("ctb-art-1-4"))
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 5000)

    def test_apkg(self):
        corpo, n = exportar_anki.gerar_bytes(dados.resumo("ctb-art-1-4"))
        self.assertEqual(n, 33)
        d = tempfile.mkdtemp()
        zipfile.ZipFile(io.BytesIO(corpo)).extract("collection.anki2", d)
        c = sqlite3.connect(os.path.join(d, "collection.anki2"))
        total, unicos = c.execute("select count(*), count(distinct guid) from notes").fetchone()
        self.assertEqual((total, unicos), (33, 33))
        self.assertEqual(c.execute("select count(*) from notes where tags like '% erro %'").fetchone()[0], 6)
        self.assertEqual(c.execute("select count(*) from notes where flds like '%Q4785079%'").fetchone()[0], 1)
        # gabarito dos 6 erros confirmado pelo Gran: sem etiqueta de conferência nos erros
        self.assertEqual(c.execute("select count(*) from notes where tags like '% erro %' and tags like '%conferir%'").fetchone()[0], 0)

    def test_guids_iguais_aos_do_baralho_anterior(self):
        # mesmo identificador de antes: importar de novo atualiza, não duplica
        import genanki
        corpo, _ = exportar_anki.gerar_bytes(dados.resumo("ctb-art-1-4"))
        d = tempfile.mkdtemp()
        zipfile.ZipFile(io.BytesIO(corpo)).extract("collection.anki2", d)
        c = sqlite3.connect(os.path.join(d, "collection.anki2"))
        guids = {g for (g,) in c.execute("select guid from notes")}
        self.assertIn(genanki.guid_for("trilha-prf", "gran:Q1617472"), guids)


class ResumoPortugues(unittest.TestCase):
    def test_resumo_acentuacao_consistente(self):
        r = dados.resumo("portugues-acentuacao")
        self.assertEqual(r["materia"], "Português")
        self.assertEqual(len(r["erros"]), 5)
        for e in r["erros"]:
            self.assertIn(e["gabarito"], ("CERTO", "ERRADO"))
            self.assertEqual(e["conferencia"]["veredito"], "confere")
        _, n = exportar_anki.montar(r)
        self.assertEqual(n, len(r["pegadinhas"]) + len(r["decorar"]) + len(r["erros"]))
        self.assertTrue(exportar_pdf.gerar_bytes(r).startswith(b"%PDF"))

    def test_aulas_de_acentuacao_ligadas_ao_resumo_e_deck_do_reforco(self):
        for pid in ("ingles", "espanhol"):
            lig = [c for c in dados.perfil(pid)["coordenadas"] if c.get("resumo") == "portugues-acentuacao"]
            self.assertEqual({c["dia"] for c in lig}, {1, 2, 3})
        baralhos = {x["materia"]: x["deck"] for x in dados.resumos().values() if x.get("deck")}
        self.assertEqual(baralhos["Português"], "PRF::Língua Portuguesa::Acentuação gráfica")

    def test_ctb_mantem_guids_antigos(self):
        import hashlib, genanki
        c = dados.resumo("ctb-art-1-4")
        pkg, _ = exportar_anki.montar(c)
        antigo = genanki.guid_for("trilha-prf", "ctb1a4:pegadinha:" + hashlib.sha1(c["pegadinhas"][0]["frente"].encode()).hexdigest()[:10])
        self.assertEqual(pkg.decks[0].notes[0].guid, antigo)


class ConteudoRecarrega(unittest.TestCase):
    def test_conteudo_novo_vale_sem_reiniciar(self):
        import shutil, time
        arq = dados.RAIZ / "perfis.json"
        original = arq.read_bytes()
        try:
            antes = dados.perfis()["ingles"]["nome"]
            alterado = original.replace(antes.encode(), (antes + " TESTE").encode(), 1)
            time.sleep(0.01)
            arq.write_bytes(alterado)
            self.assertEqual(dados.perfis()["ingles"]["nome"], antes + " TESTE")
        finally:
            arq.write_bytes(original)
        self.assertEqual(dados.perfis()["ingles"]["nome"], antes)


class PerfilPMPR(unittest.TestCase):
    def test_prova_fecha_60_questoes(self):
        pm = dados.perfil("pmpr")
        self.assertEqual(sum(m["questoes"] for m in pm["prova"]["materias"]), 60)
        self.assertEqual(pm["prova"]["total"]["questoes"], 60)
        self.assertEqual(len(pm["prova"]["materias"]), 9)

    def test_plano_por_dia_vem_do_curso_190194(self):
        pm = dados.perfil("pmpr")
        self.assertEqual(pm["curso"]["codigo"], "190194")
        self.assertTrue(pm["curso"]["link"].startswith("https://www.grancursosonline.com.br/aluno/curso/s/"))
        self.assertEqual(pm["temas_redacao"], [])
        self.assertEqual(set(dados.perfis()), {"ingles", "espanhol", "pmpr"})
        dias = sorted({c["dia"] for c in pm["coordenadas"]})
        self.assertEqual(dias, list(range(1, len(dias) + 1)))
        # dia 6 de cada semana e so revisao
        for d in dias:
            mats = {c["materia"] for c in pm["coordenadas"] if c["dia"] == d}
            self.assertEqual(mats == {"Revisão"}, d % 6 == 0, d)
        for c in pm["coordenadas"]:
            self.assertGreater(c["duracao"], 0)
            self.assertEqual(c["meta"], 0.8)
            self.assertTrue(c["onde"] and c["videos"])
        # nenhum dia passa de 3h20 de video
        for d in dias:
            self.assertLessEqual(sum(c["duracao"] for c in pm["coordenadas"] if c["dia"] == d), 200, d)

    def test_diario_da_semana_1_e_datas(self):
        pm = dados.perfil("pmpr")
        self.assertEqual({r["dia"] for r in pm["diario"]}, set(range(1, 7)))
        datas = {r["dia"]: r["data"] for r in pm["diario"]}
        self.assertEqual(datas[1], "2026-12-28")
        self.assertEqual(datas[6], "2027-01-02")

    def test_resumo_acentuacao_no_dia_da_aula_2(self):
        pm = dados.perfil("pmpr")
        lig = [(c["dia"], c["materia"]) for c in pm["coordenadas"] if c.get("resumo") == "portugues-acentuacao"]
        self.assertEqual(lig, [(1, "Português")])


class ResumoRedacao(unittest.TestCase):
    def test_resumo_redacao_sem_erros_do_gran(self):
        r = dados.resumo("redacao-modalidades-cebraspe")
        self.assertEqual(r["materia"], "Redação")
        self.assertEqual(r["erros"], [])
        for it in r["pegadinhas"]:
            self.assertIn(it["gabarito"], ("CERTO", "ERRADO"))
        pkg, n = exportar_anki.montar(r)
        self.assertEqual(n, len(r["pegadinhas"]) + len(r["decorar"]))
        self.assertEqual(len(pkg.decks), 1)  # sem subbaralho vazio de erros
        self.assertTrue(exportar_pdf.gerar_bytes(r).startswith(b"%PDF"))

    def test_redacao_dia_1_ligada_ao_resumo(self):
        for pid in ("ingles", "espanhol"):
            lig = [c for c in dados.perfil(pid)["coordenadas"] if c.get("resumo") == "redacao-modalidades-cebraspe"]
            self.assertEqual([(c["dia"], c["materia"]) for c in lig], [(1, "Redação")])


class SemDadosPessoaisNoGit(unittest.TestCase):
    def test_estado_backup_e_arquivos_nao_sao_versionados(self):
        import subprocess
        raiz = Path(__file__).resolve().parent.parent
        if not (raiz / ".git").exists():
            self.skipTest("fora de um clone do Git")
        rastreados = subprocess.run(["git", "ls-files"], cwd=raiz, capture_output=True, text=True, check=True).stdout.split("\n")
        for f in rastreados:
            self.assertFalse(f.startswith(("dados/", "backup/", "arquivos/")), f)
            self.assertNotRegex(f, r"diario_.*\.json$")


class SoNesteComputador(unittest.TestCase):
    def test_backup_e_arquivos_so_do_computador_local(self):
        class H(servidor.Handler):
            def __init__(self, ip):
                self.client_address = (ip, 1)
        self.assertTrue(H("127.0.0.1")._so_neste_computador())
        self.assertTrue(H("::1")._so_neste_computador())
        self.assertFalse(H("192.168.0.9")._so_neste_computador())
        self.assertFalse(H("100.64.1.2")._so_neste_computador())

    def test_perfis_trazem_data_da_conferencia_do_edital(self):
        for pid in ("ingles", "espanhol"):
            p = dados.perfil(pid)
            self.assertRegex(p["edital_conferido_em"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertNotRegex(p["aviso_edital"], r"\d{2}/\d{2}/\d{4}")


class Arquivos(unittest.TestCase):
    def test_nomes_pasta_e_conteudo(self):
        n = arquivos.atualizar_todos()
        self.assertEqual(n, 2 * len(dados.resumos()))
        itens = arquivos.listar()
        nomes = {(i["materia"], i["nome"]) for i in itens}
        self.assertIn(("Trânsito CTB", "CTB arts. 1 a 4 e Anexo I - Resumo.pdf"), nomes)
        self.assertIn(("Trânsito CTB", "CTB arts. 1 a 4 e Anexo I - Flashcards.apkg"), nomes)
        raiz = arquivos.pasta_arquivos()
        pdf = raiz / "PDFs" / "Trânsito CTB" / "CTB arts. 1 a 4 e Anexo I - Resumo.pdf"
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertTrue((raiz / "FLASHCARDS" / "Trânsito CTB" / "CTB arts. 1 a 4 e Anexo I - Flashcards.apkg").read_bytes().startswith(b"PK"))

    def test_migra_layout_antigo_sem_perder_arquivos(self):
        raiz = arquivos.pasta_arquivos()
        velho = raiz / "Matéria Antiga"
        velho.mkdir(parents=True, exist_ok=True)
        (velho / "Tema - Resumo.pdf").write_bytes(b"%PDF-velho")
        (velho / "Tema - Flashcards.apkg").write_bytes(b"PKvelho")
        arquivos.atualizar_todos()
        self.assertFalse(velho.exists())
        self.assertEqual((raiz / "PDFs" / "Matéria Antiga" / "Tema - Resumo.pdf").read_bytes(), b"%PDF-velho")
        self.assertEqual((raiz / "FLASHCARDS" / "Matéria Antiga" / "Tema - Flashcards.apkg").read_bytes(), b"PKvelho")
        self.assertFalse([p for p in raiz.rglob(".tmp-*")])

    def test_abrir_pasta_so_as_fixas(self):
        from unittest import mock
        with mock.patch("coordenadas.arquivos.subprocess.Popen") as pop:
            p = arquivos.abrir("pdfs")
            self.assertEqual(p.name, "PDFs")
            self.assertTrue(pop.called)
        with self.assertRaises(ValueError):
            arquivos.abrir("../..")

    def test_nome_seguro(self):
        self.assertEqual(arquivos._nome('Art. 1º/2ª: "teste"?*'), "Art. 1 2 teste")
        self.assertEqual(arquivos._nome("..."), "Sem nome")


class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = servidor.criar(0)
        cls.porta = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def req(self, caminho, metodo="GET", corpo=None, host=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.porta}{caminho}", method=metodo,
                                   data=json.dumps(corpo).encode() if corpo is not None else None,
                                   headers={"Content-Type": "application/json", **({"Host": host} if host else {})})
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def test_arquivos_api_e_download_salva_copia(self):
        st, corpo, _ = self.req("/api/arquivos", "POST", {})
        self.assertEqual(st, 200)
        info = json.loads(corpo)
        self.assertTrue(info["pasta"].endswith("arquivos"))
        self.assertTrue(info["itens"])
        self.assertEqual(self.req("/baixar/ctb-art-1-4.pdf")[0], 200)
        self.assertEqual({i["materia"] for i in json.loads(self.req("/api/arquivos")[1])["itens"]} >= {"Trânsito CTB"}, True)
        self.assertEqual(self.req("/api/arquivos/abrir", "POST", {"pasta": "../../etc"})[0], 400)

    def test_paginas_e_api(self):
        for c in ("/", "/app.js", "/estilo.css", "/icone.svg", "/favicon-32.png", "/icone-192.png", "/icone-512.png", "/manifesto.webmanifest", "/sw.js"):
            self.assertEqual(self.req(c)[0], 200, c)
        self.assertEqual(len(json.loads(self.req("/api/perfis")[1])), 3)
        self.assertEqual(json.loads(self.req("/api/perfil/ingles")[1])["curso"]["codigo"], "206563")
        self.assertEqual(self.req("/api/perfil/pmpr")[0], 200)
        self.assertEqual(self.req("/api/perfil/inexistente")[0], 404)

    def test_diario_ponta_a_ponta(self):
        st, corpo, _ = self.req("/api/perfil/ingles/diario/0", "PUT", {"questoes": 20, "acertos": 17, "obs": "ok"})
        self.assertEqual(st, 200)
        self.assertAlmostEqual(json.loads(corpo)["calculo"]["dias"][0]["percentual"], 0.85)
        self.assertEqual(self.req("/api/perfil/ingles/diario/0", "PUT", {"questoes": 5, "acertos": 9})[0], 400)
        self.assertEqual(self.req("/api/perfil/ingles/diario/500", "PUT", {"questoes": 5})[0], 400)

    def test_downloads(self):
        st, corpo, h = self.req("/baixar/ctb-art-1-4.pdf")
        self.assertEqual((st, corpo[:4]), (200, b"%PDF"))
        self.assertIn("attachment", h["Content-Disposition"])
        st, corpo, _ = self.req("/baixar/ctb-art-1-4.apkg")
        self.assertEqual((st, corpo[:2]), (200, b"PK"))
        self.assertEqual(self.req("/baixar/nao-existe.pdf")[0], 404)

    def test_reforco_materia_abaixo_de_80(self):
        from coordenadas import calculo
        diario = [{"dia": 1, "materia": "Trânsito (CTB)", "min_previstos": 10}, {"dia": 1, "materia": "Português", "min_previstos": 10},
                  {"dia": 2, "materia": "Português", "min_previstos": 10}]
        coord = [{"dia": 1, "materia": "Trânsito (CTB)", "caderno": "Caderno X", "pdf": "PDF 2"}]
        bar = {"Trânsito (CTB)": "PRF::Trânsito"}
        est = {"0": {"questoes": 20, "acertos": 12}, "1": {"questoes": 10, "acertos": 9}, "2": {"questoes": 10, "acertos": 8}}
        r = calculo.reforcos(diario, coord, est, bar)
        self.assertEqual([(x["dia"], x["materia"]) for x in r], [(1, "Trânsito (CTB)")])  # só quem ficou abaixo de 80%
        self.assertEqual((r[0]["refazer"], r[0]["restantes"], r[0]["bonus"]), (8, 8, 0))
        self.assertEqual(r[0]["material"], "PDF 2")
        self.assertFalse(r[0]["feito"])
        est["0"]["agregados"] = 4  # 12 + 4 = 16/20 = 80%
        est["reforcos"] = {"1|Trânsito (CTB)": {"leitura": True, "flashcards": False, "questoes": 99, "acertos": 99}}
        r = calculo.reforcos(diario, coord, est, bar)[0]
        self.assertEqual((r["bonus"], r["restantes"], r["faltam"]), (4, 4, 0))
        self.assertFalse(r["feito"])  # faltam os flashcards
        est["reforcos"]["1|Trânsito (CTB)"]["flashcards"] = True
        self.assertTrue(calculo.reforcos(diario, coord, est, bar)[0]["feito"])
        est["reforcos"]["1|Trânsito (CTB)"]["leitura"] = False
        self.assertFalse(calculo.reforcos(diario, coord, est, bar)[0]["feito"])  # falta estudar o PDF
        est["reforcos"]["1|Trânsito (CTB)"]["leitura"] = True
        est["0"]["agregados"] = 1  # dia ainda abaixo de 80%
        r = calculo.reforcos(diario, coord, est, bar)[0]
        self.assertFalse(r["feito"])
        self.assertEqual(r["faltam"], 3)
        self.assertNotIn("novo_percentual", r)

    def test_agregados_corrigem_diario_e_resumo(self):
        from coordenadas import calculo
        diario = [{"dia": 1, "materia": "A", "min_previstos": 10}, {"dia": 1, "materia": "B", "min_previstos": 10}]
        est = {"0": {"questoes": 10, "acertos": 5, "agregados": 4}, "1": {"questoes": 10, "acertos": 10}}
        ef = calculo.efetivos(diario, est)
        self.assertEqual(ef["0"], {"acertos": 9, "bonus": 4})
        self.assertEqual(ef["1"]["bonus"], 0)
        est["0"]["agregados"] = 50  # nunca passa das erradas
        self.assertEqual(calculo.efetivos(diario, est)["0"], {"acertos": 10, "bonus": 5})
        d1 = calculo.resumo_dias(diario, est)["dias"][0]
        self.assertEqual((d1["questoes"], d1["acertos"], d1["percentual"]), (20, 20, 1.0))
        # as caixas do reforço não mexem no Diário
        est2 = {"0": {"questoes": 10, "acertos": 5}, "reforcos": {"1|A": {"leitura": True, "flashcards": True, "questoes": 5, "acertos": 5}}}
        self.assertEqual(calculo.efetivos(diario, est2)["0"]["bonus"], 0)

    def test_agregados_validacao(self):
        estado.salvar_linha("espanhol", 0, 5, {"questoes": 10, "acertos": 6, "agregados": 4})
        for ruim in ({"questoes": 10, "acertos": 6, "agregados": 5}, {"agregados": 1}):
            with self.assertRaises(ValueError):
                estado.salvar_linha("espanhol", 0, 5, ruim)

    def test_reforco_servidor(self):
        PUTL = lambda c: self.req("/api/perfil/ingles/diario/0", "PUT", c)
        PUTL({"questoes": 20, "acertos": 10})
        st, corpo, _ = self.req("/api/perfil/ingles")
        r = [x for x in json.loads(corpo)["reforcos"] if x.get("tipo") != "redacao"]  # (o estado é compartilhado entre os testes do servidor)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["materia"], "Trânsito (CTB)")
        self.assertTrue(r[0]["baralho"].startswith("PRF::"))
        PUT = lambda c: self.req("/api/perfil/ingles/reforco", "PUT", {"dia": 1, "materia": "Trânsito (CTB)", **c})[0]
        # os acertos do reforço vão para a coluna Erros refeitos do Diário e atualizam o %
        self.assertEqual(PUT({"leitura": False, "flashcards": False, "questoes": 10, "acertos": 4}), 200)
        pf = json.loads(self.req("/api/perfil/ingles")[1])
        pf["reforcos"] = [x for x in pf["reforcos"] if x.get("tipo") != "redacao"]
        self.assertEqual(pf["estado"]["0"]["agregados"], 4)
        self.assertEqual(pf["efetivos"]["0"]["acertos"], 14)
        self.assertEqual(pf["calculo"]["dias"][0]["acertos"], 14)
        self.assertEqual(PUT({"leitura": True, "flashcards": True, "questoes": 10, "acertos": 4}), 400)  # dia ainda a 70%
        self.assertEqual(PUT({"leitura": False, "flashcards": True, "questoes": 10, "acertos": 6}), 400)  # falta estudar o PDF
        self.assertEqual(PUT({"leitura": True, "flashcards": True, "questoes": 10, "acertos": 6}), 200)   # 16/20 = 80%
        pf = json.loads(self.req("/api/perfil/ingles")[1])
        self.assertTrue([x for x in pf["reforcos"] if x.get("tipo") != "redacao"][0]["feito"])
        self.assertEqual(pf["efetivos"]["0"]["acertos"], 16)
        self.assertEqual(PUT({"leitura": True, "flashcards": True, "questoes": 10, "acertos": 11}), 400)  # mais que as erradas
        # edição manual da coluna no Diário continua valendo
        self.assertEqual(PUTL({"questoes": 20, "acertos": 10, "agregados": 7})[0], 200)
        self.assertEqual([x for x in json.loads(self.req("/api/perfil/ingles")[1])["reforcos"] if x.get("tipo") != "redacao"][0]["bonus"], 7)
        self.assertEqual(PUTL({"questoes": 20, "acertos": 10, "agregados": 11})[0], 400)
        for ruim in ({"dia": 1, "materia": "Inventada", "leitura": True, "flashcards": True},
                     {"dia": 1, "materia": "Trânsito (CTB)", "leitura": True, "flashcards": "sim"},
                     {"dia": 1, "materia": "Trânsito (CTB)", "leitura": True, "flashcards": True, "questoes": 5, "acertos": 9}):
            self.assertEqual(self.req("/api/perfil/ingles/reforco", "PUT", ruim)[0], 400)

    def test_redacao_niveis_e_reforco(self):
        from coordenadas import calculo
        diario = [{"dia": 1, "materia": "Redação", "min_previstos": 70}, {"dia": 3, "materia": "Redação", "min_previstos": 80}]
        coord = [{"dia": 1, "materia": "Redação", "pdf": "PDF + tema 1 da tabela Redação abaixo"}]
        temas = [["2018", "PRF", "Tema Um", "aspectos", "A fazer"]]
        est = {"0": {"nivel": "medio"}, "1": {"nivel": "facil"}}
        nv = calculo.niveis(diario, est)
        self.assertEqual((nv["0"]["percentual"], nv["1"]["percentual"]), (0.6, 0.8))
        r = calculo.reforcos_redacao(diario, coord, temas, est)
        self.assertEqual(len(r), 1)  # só o Médio (60%) pede reforço; Fácil (80%) passa
        self.assertEqual((r[0]["dia"], r[0]["tema"], r[0]["nivel_nome"], r[0]["feito"]), (1, "Tema Um", "Médio", False))
        est["reforcos"] = {"1|Redação": {"revisado": True, "refeito": True, "nivel_refeito": "medio", "pontos": "conclusão"}}
        self.assertFalse(calculo.reforcos_redacao(diario, coord, temas, est)[0]["feito"])  # refez e ainda ficou em 60%
        est["reforcos"]["1|Redação"]["nivel_refeito"] = "muito_facil"
        r = calculo.reforcos_redacao(diario, coord, temas, est)[0]
        self.assertTrue(r["feito"])
        self.assertEqual(r["percentual_depois"], 1.0)
        self.assertEqual(calculo.resumo_redacao(diario, est), {"textos": 2, "media": 0.9})  # (100% refeito + 80%) / 2
        est["reforcos"]["1|Redação"]["revisado"] = False
        self.assertFalse(calculo.reforcos_redacao(diario, coord, temas, est)[0]["feito"])

    def test_redacao_servidor(self):
        idx = next(i for i, l in enumerate(json.loads(self.req("/api/perfil/ingles")[1])["diario"]) if l["materia"] == "Redação")
        self.assertEqual(self.req(f"/api/perfil/ingles/diario/{idx}", "PUT", {"nivel": "ótimo"})[0], 400)
        self.assertEqual(self.req(f"/api/perfil/ingles/diario/{idx}", "PUT", {"nivel": "dificil"})[0], 200)
        pf = json.loads(self.req("/api/perfil/ingles")[1])
        self.assertEqual(pf["niveis"][str(idx)]["percentual"], 0.4)
        red = [r for r in pf["reforcos"] if r["tipo"] == "redacao"]
        self.assertEqual(len(red), 1)
        dia = red[0]["dia"]
        PUT = lambda c: self.req("/api/perfil/ingles/reforco", "PUT", {"dia": dia, "materia": "Redação", **c})[0]
        self.assertEqual(PUT({"revisado": True, "refeito": False, "nivel_refeito": "facil", "pontos": "x"}), 400)  # avaliar antes de refazer
        self.assertEqual(PUT({"revisado": True, "refeito": True, "nivel_refeito": "facil", "pontos": "estrutura"}), 200)
        pf = json.loads(self.req("/api/perfil/ingles")[1])
        self.assertTrue([r for r in pf["reforcos"] if r["tipo"] == "redacao"][0]["feito"])
        self.assertEqual(pf["calculo"]["redacao"]["media"], 0.8)

    def test_instalavel(self):
        m = json.loads(self.req("/manifesto.webmanifest")[1])
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["name"], "Trilha PRF")
        for ic in m["icons"]:
            self.assertEqual(self.req(ic["src"])[0], 200, ic["src"])
        self.assertIn(b"fetch", self.req("/sw.js")[1])

    def test_host_estranho_recusado(self):
        self.assertEqual(self.req("/api/perfis", host="evil.example.com")[0], 403)


if __name__ == "__main__":
    unittest.main()
