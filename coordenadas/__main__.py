import argparse
import threading
import webbrowser

from .servidor import servir

ap = argparse.ArgumentParser(prog="coordenadas", description="Guia de estudo PRF: Coordenadas, Diário, Resumo, Resumo inteligente e flashcards Anki")
ap.add_argument("--porta", type=int, default=8765)
ap.add_argument("--sem-navegador", action="store_true")
ap.add_argument("--rede", action="store_true", help="aceita acesso de outros aparelhos (celular), em rede de confiança")
a = ap.parse_args()
if not a.sem_navegador:
    threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{a.porta}")).start()
servir(a.porta, a.rede)
