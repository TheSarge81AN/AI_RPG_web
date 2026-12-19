from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from ASIA.moduli import carica_modulo
from ASIA.orchestratore import Orchestratore, Turno
import dnd_fork as game
from rpg_core import prompt_contesto_narrativo

GEMINI = SimpleNamespace(provider="gemini")
ALTRO = SimpleNamespace(provider="openai")


def avventura(motore="dnd", testo="Apro la porta."):
    return {"stato_dungeon": {"motore": motore}, "storia": [
        {"role": "user", "parts": [{"text": testo}]}
    ]}


def test_turni_concorrenti_e_memoria():
    asia = Orchestratore({"dnd": lambda adv, pg: "BECMI", "ironsworn": lambda adv, pg: "Ironsworn"})
    prima, seconda = avventura(), avventura("ironsworn")

    def genera(history, config, prompt, **options):
        if config is ALTRO:
            assert prompt.startswith("BECMI") and "[MEMORIA]" not in prompt
            return 'Domanda.\n[MEMORIA] {"scena":"invalida"}'
        assert prompt.startswith("Ironsworn") and "Non ripetere i tiri" in prompt
        return 'Esito.\n[MEMORIA] {"scena":"Skerry"}'

    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(asia.esegui, genera, prima, [], ALTRO, Turno.DOMANDA)
        b = pool.submit(asia.esegui, genera, seconda, [], GEMINI, Turno.RIPRESA)
        assert a.result() == "Domanda." and b.result() == "Esito."
    assert "memoria_narrativa" not in prima["stato_dungeon"]
    assert seconda["stato_dungeon"]["memoria_narrativa"]["scena"] == "Skerry"
    assert len(seconda["storia"]) == 1


def test_sintesi_prima_del_prompt_e_rollback():
    adv = avventura()
    adv["storia"] *= 151
    asia = Orchestratore({"dnd": lambda a, pg: prompt_contesto_narrativo(a)})
    genera = Mock(side_effect=["La chiave è nel pozzo.", "{}", TimeoutError()])
    with pytest.raises(TimeoutError):
        asia.esegui(genera, adv, [], GEMINI, Turno.AZIONE)
    assert "La chiave è nel pozzo." in genera.call_args.args[2]
    assert genera.call_args.kwargs["righe_coperte"] == 142
    assert "riassunto_narrativo_automatico" not in adv["stato_dungeon"]


def test_pdf_con_testo_senza_poppler(tmp_path):
    writer = PdfWriter()
    page = writer.add_blank_page(width=400, height=400)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
    })
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 14 Tf 50 300 Td (La torre di pietra) Tj ET")
    page[NameObject("/Contents")] = content
    writer.write(tmp_path / "torre.pdf")
    with patch.object(game.subprocess, "run", side_effect=FileNotFoundError):
        nome, testo = carica_modulo(tmp_path, "torre.pdf", game.prepara_contenuto_modulo, ALTRO)
    assert nome == "torre.pdf" and "La torre di pietra" in testo


def test_pdf_senza_testo(tmp_path):
    path = tmp_path / "mappa.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=200)
    writer.write(path)
    with pytest.raises(ValueError, match="Gemini"):
        carica_modulo(tmp_path, path.name, game.prepara_contenuto_modulo, ALTRO)
    adv = avventura("ironsworn")
    adv["modulo_pdf"], adv["modulo_testo"] = carica_modulo(tmp_path, path.name, game.prepara_contenuto_modulo, GEMINI)
    asia = Orchestratore({"ironsworn": lambda a, pg: a["modulo_pdf"]})
    genera = Mock(return_value="Una mappa.")
    asia.esegui(genera, adv, [], GEMINI, Turno.INIZIO)
    assert genera.call_args.kwargs["pdf_path"] == str(path)
    assert str(tmp_path) not in genera.call_args.args[2]
    path.unlink()
    with pytest.raises(ValueError, match="disponibile"):
        asia.esegui(genera, adv, [], GEMINI, Turno.AZIONE)
    assert genera.call_count == 2
    assert genera.call_args_list[0].kwargs["pdf_path"] == str(path)
