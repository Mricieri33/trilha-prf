"""Servidor local (só 127.0.0.1). Sem login, sem internet: o app nunca acessa o Gran."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlparse

from . import arquivos, backup, calculo, dados, estado, exportar_anki, exportar_pdf

WEB = Path(__file__).resolve().parent / "web"
ESTATICOS = {"/": ("index.html", "text/html; charset=utf-8"),
             "/index.html": ("index.html", "text/html; charset=utf-8"),
             "/app.js": ("app.js", "text/javascript; charset=utf-8"),
             "/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
             "/icone.svg": ("icone.svg", "image/svg+xml"),
             "/favicon-32.png": ("favicon-32.png", "image/png"),
             "/icone-192.png": ("icone-192.png", "image/png"),
             "/icone-512.png": ("icone-512.png", "image/png"),
             "/manifesto.webmanifest": ("manifesto.webmanifest", "application/manifest+json"),
             "/sw.js": ("sw.js", "text/javascript; charset=utf-8")}
HOSTS_LOCAIS = re.compile(r"^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$")
IPV4 = re.compile(r"^\d{1,3}(\.\d{1,3}){3}(:\d+)?$")
# Modo rede (--rede): aceita também IPs e os nomes listados em COORDENADAS_HOSTS (ex.: nome do Tailscale).
CONFIG = {"rede": False}


def _perfil_completo(pid: str) -> dict:
    p = dict(dados.perfil(pid))
    est = estado.ler(pid)
    p["estado"] = est
    p["calculo"] = calculo.resumo_dias(p["diario"], est)
    baralhos = {r["materia"]: r["deck"] for r in dados.resumos().values() if r.get("deck")}
    p["efetivos"] = calculo.efetivos(p["diario"], est)
    p["niveis"] = calculo.niveis(p["diario"], est)
    p["reforcos"] = (calculo.reforcos(p["diario"], p["coordenadas"], est, baralhos)
                     + calculo.reforcos_redacao(p["diario"], p["coordenadas"], p["temas_redacao"], est))
    p["calculo"]["redacao"] = calculo.resumo_redacao(p["diario"], est)
    return p


def _lista_resumos() -> list:
    return [{"id": r["id"], "titulo": r["titulo"], "materia": r["materia"], "aula": r["aula"],
             "n_pegadinhas": len(r["pegadinhas"]), "n_decorar": len(r["decorar"]), "n_erros": len(r["erros"])}
            for r in dados.resumos().values()]


def _info_backup() -> dict:
    return {"pasta_dados": str(estado.pasta_dados()), "pasta_backup": str(backup.pasta_backup()),
            "manter": backup.MANTER, "itens": backup.listar()}


def _info_arquivos() -> dict:
    return {"pasta": str(arquivos.pasta_arquivos()), "itens": arquivos.listar()}


class Handler(BaseHTTPRequestHandler):
    server_version = "Coordenadas"

    def log_message(self, fmt, *args):  # silencioso
        pass

    def _host_ok(self) -> bool:
        host = self.headers.get("Host", "")
        if HOSTS_LOCAIS.match(host):
            return True
        if not CONFIG["rede"]:
            return False
        if IPV4.match(host):
            return True
        nome = host.rsplit(":", 1)[0].lower() if ":" in host and not host.endswith("]") else host.lower()
        extras = {h.strip().lower() for h in os.environ.get("COORDENADAS_HOSTS", "").split(",") if h.strip()}
        return nome in extras

    def _enviar(self, status, corpo: bytes, tipo, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def _so_neste_computador(self) -> bool:
        """Backup e pasta de arquivos são só de quem rodou o app: no modo rede, outros aparelhos não acessam."""
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _json(self, obj, status=200):
        self._enviar(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _erro(self, status, msg):
        self._json({"erro": msg}, status)

    def do_GET(self):
        if not self._host_ok():
            return self._erro(403, "host não permitido")
        caminho = urlparse(self.path).path
        if caminho in ESTATICOS:
            nome, tipo = ESTATICOS[caminho]
            arq = WEB / nome
            if not arq.exists():
                return self._erro(404, "não encontrado")
            return self._enviar(200, arq.read_bytes(), tipo)
        try:
            if caminho == "/api/perfis":
                return self._json([{"id": p["id"], "nome": p["nome"]} for p in dados.perfis().values()])
            m = re.fullmatch(r"/api/perfil/([a-z0-9]+)", caminho)
            if m:
                return self._json(_perfil_completo(m.group(1)))
            if caminho in ("/api/arquivos", "/api/backup") and not self._so_neste_computador():
                return self._erro(403, "disponível só no computador que roda o app")
            if caminho == "/api/backup":
                return self._json(_info_backup())
            if caminho == "/api/arquivos":
                return self._json(_info_arquivos())
            if caminho == "/api/resumos":
                return self._json(_lista_resumos())
            m = re.fullmatch(r"/api/resumo/([a-z0-9-]+)", caminho)
            if m:
                return self._json(dados.resumo(m.group(1)))
            m = re.fullmatch(r"/baixar/([a-z0-9-]+)\.(pdf|apkg)", caminho)
            if m:
                r = dados.resumo(m.group(1))
                if m.group(2) == "pdf":
                    corpo, tipo = exportar_pdf.gerar_bytes(r), "application/pdf"
                else:
                    corpo, _ = exportar_anki.gerar_bytes(r)
                    tipo = "application/octet-stream"
                try:
                    arquivos.salvar(r, m.group(2), corpo)  # guarda também uma cópia na pasta arquivos/
                except OSError:
                    pass
                nome = quote(f"Resumo {r['titulo']}.{m.group(2)}")
                return self._enviar(200, corpo, tipo,
                                    {"Content-Disposition": f"attachment; filename*=UTF-8''{nome}"})
        except KeyError as e:
            return self._erro(404, str(e).strip("'\""))
        return self._erro(404, "não encontrado")

    def do_POST(self):
        if not self._host_ok():
            return self._erro(403, "host não permitido")
        caminho = urlparse(self.path).path
        try:
            if (caminho.startswith("/api/arquivos") or caminho.startswith("/api/backup")) and not self._so_neste_computador():
                return self._erro(403, "disponível só no computador que roda o app")
            if caminho == "/api/arquivos/abrir":
                if CONFIG["rede"]:
                    return self._erro(400, "no modo rede, abra a pasta pelo caminho mostrado na tela")
                n = int(self.headers.get("Content-Length") or 0)
                qual = (json.loads(self.rfile.read(min(n, 1024)) or b"{}") or {}).get("pasta", "raiz")
                return self._json({"pasta": str(arquivos.abrir(qual))})
            if caminho == "/api/arquivos":
                arquivos.atualizar_todos()
                return self._json(_info_arquivos())
            if caminho == "/api/backup":
                bid = backup.criar("manual")
                if bid is None:
                    return self._erro(400, "ainda não há dados para guardar: preencha o Diário primeiro")
                return self._json(_info_backup())
            m = re.fullmatch(r"/api/backup/([0-9a-z_-]+)/restaurar", caminho)
            if m:
                r = backup.restaurar(m.group(1))
                return self._json({**_info_backup(), **r})
        except KeyError as e:
            return self._erro(404, str(e).strip("'\""))
        except ValueError as e:
            return self._erro(400, str(e))
        except OSError as e:
            return self._erro(500, f"não consegui concluir: {e.strerror or e}")
        return self._erro(404, "não encontrado")

    def do_PUT(self):
        if not self._host_ok():
            return self._erro(403, "host não permitido")
        caminho = urlparse(self.path).path
        m = re.fullmatch(r"/api/perfil/([a-z0-9]+)/diario/(\d+)", caminho)
        mr = re.fullmatch(r"/api/perfil/([a-z0-9]+)/reforco", caminho)
        if not m and not mr:
            return self._erro(404, "não encontrado")
        if "application/json" not in self.headers.get("Content-Type", ""):
            return self._erro(415, "use JSON")
        try:
            tam = int(self.headers.get("Content-Length", "0"))
            if tam > 10_000:
                return self._erro(413, "corpo grande demais")
            corpo = json.loads(self.rfile.read(tam) or b"{}")
            if not isinstance(corpo, dict):
                raise ValueError("corpo inválido")
            pid = (m or mr).group(1)
            p = dados.perfil(pid)
            if mr:
                dia, materia = corpo.get("dia"), corpo.get("materia")
                if not any(l["dia"] == dia and l["materia"] == materia for l in p["diario"]):
                    raise ValueError("reforço inexistente")
                item = next((x for x in _perfil_completo(pid)["reforcos"] if x["dia"] == dia and x["materia"] == materia), None)
                if item is None:
                    raise ValueError("essa matéria não está abaixo de 80% neste dia")
                if item.get("tipo") == "redacao":
                    estado.salvar_reforco_redacao(pid, dia, corpo)
                    return self._json(_perfil_completo(pid))
                na = int(corpo.get("acertos") or 0)
                if na > item["erradas"]:
                    raise ValueError(f"acertos não pode passar das questões que você errou ({item['erradas']})")
                depois = (item["acertos"] + na) / item["questoes"]
                if corpo.get("flashcards") is True and (corpo.get("leitura") is not True or depois < calculo.META):
                    raise ValueError("os flashcards vêm depois: estude o PDF e chegue a 80% no dia")
                estado.salvar_reforco(pid, dia, materia, corpo)
                estado.distribuir_erros_refeitos(pid, p["diario"], dia, materia, na)
            else:
                estado.salvar_linha(pid, int(m.group(2)), len(p["diario"]), corpo)
            return self._json(_perfil_completo(pid))
        except KeyError as e:
            return self._erro(404, str(e).strip("'\""))
        except (ValueError, json.JSONDecodeError) as e:
            return self._erro(400, str(e))


def criar(porta: int = 8765, rede: bool = False) -> ThreadingHTTPServer:
    CONFIG["rede"] = rede
    return ThreadingHTTPServer(("0.0.0.0" if rede else "127.0.0.1", porta), Handler)


def servir(porta: int = 8765, rede: bool = False):
    srv = criar(porta, rede)
    try:
        backup.criar("inicio")  # cópia de segurança dos dados ao abrir o app
    except OSError:
        pass
    try:
        arquivos.atualizar_todos()  # PDFs e flashcards sempre atualizados na pasta arquivos/
    except OSError:
        pass
    print(f"Trilha PRF em http://127.0.0.1:{porta}  (Ctrl+C para sair)")
    if rede:
        print("Modo rede ligado: outros aparelhos da sua rede podem abrir este endereço. Use só em rede de confiança.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
