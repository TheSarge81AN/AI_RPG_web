#!/usr/bin/env python
"""Estrae GS e XP dei mostri dallo SRD 5.2.1 (PDF) e scrive bestiario_srd521.json.

Uso:
    python tools/estrai_bestiario_srd.py SRD_CC_v5.2.1.pdf [bestiario_srd521.json]

Il PDF si scarica da https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf
Contenuto SRD 5.2.1 (c) Wizards of the Coast LLC, licenza CC BY 4.0.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction

TAGLIE = "Tiny|Small|Medium|Large|Huge|Gargantuan"
RE_TIPO = re.compile(
    rf"^(?P<taglia>(?:{TAGLIE})(?: or (?:{TAGLIE}))?)\s+(?P<tipo>[A-Za-z][A-Za-z \-]*?)"
    r"(?:\s*\((?P<sottotipo>[^)]*)\))?,\s*(?P<allineamento>[A-Za-z][A-Za-z ,\-]*)$"
)
RE_GS = re.compile(r"\bCR\s+(?P<gs>\d+(?:/\d+)?)\s*\(\s*XP\s+(?P<xp>[\d,]+)")
RE_PB = re.compile(r"PB\s*\+(\d+)")
RE_CA = re.compile(r"^AC\s+(\d+)")
RE_PF = re.compile(r"^HP\s+(\d+)\s*(?:\(([^)]*)\))?")
MAX_RIGHE_INDIETRO = 80
FONTE = {
    "nome": "System Reference Document 5.2.1 (SRD 5.2.1)",
    "autore": "Wizards of the Coast LLC",
    "licenza": "CC BY 4.0",
    "url": "https://www.dndbeyond.com/srd",
    "attribuzione": (
        "This work includes material from the System Reference Document 5.2.1 (\"SRD 5.2.1\") by "
        "Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed "
        "under the Creative Commons Attribution 4.0 International License, available at "
        "https://creativecommons.org/licenses/by/4.0/legalcode."
    ),
}


def testo_pdf(percorso: str) -> str:
    if shutil.which("pdftotext"):
        risultato = subprocess.run(["pdftotext", percorso, "-"], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=300)
        if risultato.returncode == 0 and risultato.stdout.strip():
            return risultato.stdout
    from pypdf import PdfReader
    return "\n".join((pagina.extract_text() or "") for pagina in PdfReader(percorso).pages)


def valore_gs(gs: str) -> float:
    return float(Fraction(gs))


def estrai_mostri(testo: str) -> tuple[list[dict], list[str]]:
    righe = [r.strip() for r in testo.splitlines()]
    mostri, avvisi, visti = [], [], set()
    ultimo_gs = -1
    for indice, riga in enumerate(righe):
        gs = RE_GS.search(riga)
        if not gs:
            continue
        inizio = max(0, indice - MAX_RIGHE_INDIETRO, ultimo_gs + 1)
        ultimo_gs = indice
        posizione_tipo = next((j for j in range(indice - 1, inizio - 1, -1) if RE_TIPO.match(righe[j])), None)
        if posizione_tipo is None:
            avvisi.append(f"riga {indice + 1}: CR {gs.group('gs')} senza riga di tipo")
            continue
        tipo = RE_TIPO.match(righe[posizione_tipo])
        if tipo is None:
            avvisi.append(f"riga {posizione_tipo + 1}: riga di tipo non riconosciuta")
            continue
        nome = next((righe[j] for j in range(posizione_tipo - 1, max(-1, posizione_tipo - 4), -1) if righe[j]), "")
        if not nome or len(nome) > 60:
            avvisi.append(f"riga {posizione_tipo + 1}: nome non riconosciuto ({nome[:40]!r})")
            continue
        blocco = righe[posizione_tipo + 1:indice + 1]
        ca = next((int(m.group(1)) for m in map(RE_CA.match, blocco) if m), None)
        pf = next((int(m.group(1)) for m in map(RE_PF.match, blocco) if m), None)
        pb = RE_PB.search(riga)
        chiave = (nome.casefold(), gs.group("gs"), tipo.group("tipo").casefold())
        if chiave in visti:
            continue
        visti.add(chiave)
        mostri.append({
            "nome": nome,
            "gs": gs.group("gs"),
            "gs_valore": valore_gs(gs.group("gs")),
            "xp": int(gs.group("xp").replace(",", "")),
            "taglia": tipo.group("taglia"),
            "tipo": tipo.group("tipo").strip(),
            "sottotipo": (tipo.group("sottotipo") or "").strip(),
            "allineamento": tipo.group("allineamento").strip(),
            "ca": ca,
            "pf": pf,
            "bonus_competenza": int(pb.group(1)) if pb else None,
            "ambienti": [],
        })
    mostri.sort(key=lambda m: (m["gs_valore"], m["nome"].casefold()))
    return mostri, avvisi


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    destinazione = argv[2] if len(argv) > 2 else "bestiario_srd521.json"
    mostri, avvisi = estrai_mostri(testo_pdf(argv[1]))
    with open(destinazione, "w", encoding="utf-8") as f:
        json.dump({"fonte": FONTE, "mostri": mostri}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Mostri estratti: {len(mostri)} -> {destinazione}")
    for avviso in avvisi:
        print("AVVISO:", avviso)
    senza_dati = [m["nome"] for m in mostri if m["ca"] is None or m["pf"] is None]
    if senza_dati:
        print(f"AVVISO: {len(senza_dati)} mostri senza CA/PF (primi 10): {senza_dati[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
