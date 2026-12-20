import json

import pytest

import memoria_narrativa
from ASIA import decisioni
from IRONSWORN import ironsworn_dadi as dadi, ironsworn_tracce as tracce


def prepara(tipo, punti):
    t = tracce.nuova_traccia(tipo, "Valle Scura", "dangerous", "Erding")
    t["tacche"] = punti * 4
    stato = {"ironsworn": {"tracce": [t], "registro": []},
             "memoria_narrativa": {"mondo": {"luogo": "In viaggio verso Valle Scura"}}}
    return stato, t


@pytest.mark.parametrize("punti,fase", [(0, "inizio"), (3, "inizio"), (4, "segnali"), (6, "segnali"),
                                        (7, "possibile conclusione"), (8, "possibile conclusione"),
                                        (9, "proposta esplicita"), (10, "proposta esplicita")])
def test_soglie_e_rinvio(punti, fase):
    stato, t = prepara("viaggio", punti)
    assert decisioni.fasi(stato)[0]["fase"] == fase
    assert (decisioni.scegli(stato, "Erding", None, "Avanzo.") is t) == (punti >= 7)
    assert decisioni.scegli(stato, "Erding", None, decisioni.AZIONI["viaggio"][2]) is None
    assert decisioni.scegli(stato, "Erding", "/danno 1", "Avanzo.") is None
    stato["memoria_narrativa"]["mondo"]["sosta"] = "Accampamento"
    assert decisioni.scegli(stato, "Erding", "/completa " + t["id"], "Attacco.") is None


def test_giuramento_richiede_pertinenza_e_proprietario():
    stato, t = prepara("voto", 9)
    comando = "/completa " + t["id"]
    assert decisioni.scegli(stato, "Erding", None, "") is None
    assert decisioni.scegli(stato, "Mara", comando, "") is None
    assert decisioni.scegli(stato, "Erding", comando, "") is t
    t["completata"] = True
    assert not decisioni.candidati(stato, "Erding")


def test_lotta_solo_con_iniziativa_e_successo_forte():
    stato, t = prepara("combattimento", 8)
    gioco = stato["ironsworn"]
    gioco["iniziativa"] = {"Erding": "personaggio"}
    assert decisioni.scegli(stato, "Erding", None, "") is None
    gioco["registro"].append({"attore": "Erding", "esito": {"esito": dadi.COLPO_FORTE}})
    assert decisioni.scegli(stato, "Erding", None, "") is t
    gioco["iniziativa"]["Erding"] = "nemico"
    assert decisioni.scegli(stato, "Erding", None, "") is None


@pytest.mark.parametrize("esito", [dadi.COLPO_FORTE, dadi.COLPO_DEBOLE, dadi.FALLIMENTO])
def test_posizione_determinata_dal_tiro(esito):
    stato, t = prepara("viaggio", 8)
    stato["memoria_narrativa"]["mondo"]["sosta"] = "Avamposto"
    t["esito_completamento"] = {"mossa": tracce.MOSSE_CHIUSURA["viaggio"], "esito": {"esito": esito}}
    stato["ironsworn"]["narrazione_in_sospeso"] = decisioni.esito_viaggio(stato, t)
    fallito = esito == dadi.FALLIMENTO
    patch = {"mondo": {"luogo": "Valle Scura" if fallito else "Skerry"}, "transizione": "Salto"}
    memoria_narrativa.extract({"stato_dungeon": stato}, "Nebbia.\n[MEMORIA] " + json.dumps(patch))
    mondo = stato["memoria_narrativa"]["mondo"]
    assert mondo["luogo"] == ("In viaggio verso Valle Scura" if fallito else "Valle Scura")
    assert ("sosta" in mondo) == fallito
