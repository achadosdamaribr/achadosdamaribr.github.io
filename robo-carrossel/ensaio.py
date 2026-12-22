#!/usr/bin/env python3
"""ENSAIO (não publica nada): roda a produção de verdade para DATA e guarda o resultado em teste-referencia/ensaio."""
import os, shutil
from pathlib import Path
os.environ.setdefault("DATA", "2026-12-25")
import producao as P
E_ = Path(__file__).resolve().parent.parent / "teste-referencia" / "ensaio"; shutil.rmtree(E_, ignore_errors=True); E_.mkdir(parents=True)
for n in ("fila.json", "usados.json"):
    shutil.copy(P.POSTS / n, E_ / n)
P.POSTS = E_; P.main()
