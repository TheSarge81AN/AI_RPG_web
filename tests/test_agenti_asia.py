import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

import memoria_narrativa
from ASIA.orchestratore import Orchestratore, Turno
from ASIA.regista import ATTESA, KEY, leggi_piano
from rpg_core import prompt_contesto_narrativo


PIANO = {
    "fase": "Inseguimento",
    "conflitto": "Recuperare la reliquia",
    "segreti": ["Il consigliere ha tradito"],
    "sviluppi": [
        {"se": "Interroga il prigioniero", "allora": "Il capo offre un patto"},
        {"se": "Lo libera", "allora": "Il capo fugge a Voldir"},
    ],
    "scena": {"spunto": "Una corda tesa", "tensione": "Si avvicina la marea",
              "indizi": [{"condizione": "Esamina la barca", "segnale": "Tracce di cera"}]},
}


def prompt(adv, party):
    assert KEY not in adv["stato_dungeon"]
    return prompt_contesto_narrativo(adv)


def messaggio(testo, ruolo="user"):
    return {"role": ruolo, "parts": [{"text": testo}]}


def partita(motore="dnd"):
    return {"stato_dungeon": {"motore": motore}, "storia": [messaggio("Esploro la spiaggia.")]}


def richiesta(call):
    assert call.kwargs["desc_attesa"] == ATTESA
    return json.loads(call.args[0][0]["parts"][0]["text"])


@pytest.fixture
def asia():
    return Orchestratore({"dnd": prompt, "ironsworn": prompt})


@pytest.mark.parametrize("motore", ["dnd", "ironsworn"])
def test_regia_riservata_e_svolta(asia, motore):
    adv = partita(motore)
    adv["modulo_testo"] = "La baia di Skerry"
    secondo = deepcopy(PIANO)
    secondo["fase"] = "Alleanza"
    secondo["scena"]["spunto"] = "Il patto richiede un pegno"
    genera = Mock(side_effect=[
        json.dumps(PIANO), "La barca oscilla.", "Il capo accetta.\n[SVOLTA]",
        json.dumps(secondo), "Il capo ti porge la mano.",
    ])
    testo = asia.esegui(genera, adv, [], None, Turno.INIZIO)
    assert richiesta(genera.call_args_list[0])["modulo"] == adv["modulo_testo"]
    assert "Una corda tesa" in genera.call_args.args[2]
    assert "Tracce di cera" in genera.call_args.args[2]
    assert "tradito" not in genera.call_args.args[2] + testo + memoria_narrativa.describe(adv)
    assert "fugge" not in genera.call_args.args[2]
    adv = json.loads(json.dumps(adv))
    adv["storia"] += [messaggio(testo, "model"), messaggio("Mi alleo col capo.")]
    testo = asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert testo == "Il capo accetta." and genera.call_count == 3
    adv["storia"] += [messaggio(testo, "model"), messaggio("Accetto.")]
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    dati = richiesta(genera.call_args_list[3])
    assert dati["piano_precedente"] == PIANO
    assert dati["cronaca"][-2]["testo"] == "Il capo accetta."
    assert "pegno" in genera.call_args.args[2] and "corda tesa" not in genera.call_args.args[2]
    assert adv["stato_dungeon"][KEY]["revisione"] == 2


def test_giuramento_indizi_riassunto_e_domande(asia):
    adv = partita("ironsworn")
    stato = adv["stato_dungeon"]
    traccia = {"tipo": "voto", "nome": "Salvare Mara", "completata": False}
    stato["ironsworn"] = {"tracce": [traccia]}
    piano = json.dumps(PIANO)
    genera = Mock(side_effect=[piano, "Inizio", "Risposta", piano, "Fine", piano, "Scena", piano, "Scena"])
    asia.esegui(genera, adv, [], None, Turno.INIZIO)
    traccia["completata"] = True
    asia.esegui(genera, adv, [], None, Turno.DOMANDA)
    assert "corda tesa" not in genera.call_args.args[2]
    assert genera.call_count == 3
    asia.esegui(genera, adv, [], None, Turno.ESITO)
    assert richiesta(genera.call_args_list[3])["giuramenti"][0]["completato"]
    stato[memoria_narrativa.KEY] = {"indizi": {"Barca": "Cera"}}
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert richiesta(genera.call_args_list[5])["memoria"]["indizi"]["Barca"] == "Cera"
    stato["riassunto_narrativo_automatico"] = {"testo": "La barca è partita.", "righe_cronaca_coperte": 1}
    adv["storia"].append(messaggio("Attendo."))
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert richiesta(genera.call_args_list[7])["riepilogo_automatico"] == "La barca è partita."


def test_errore_regia_non_blocca_e_non_riprova_subito(asia):
    adv = partita()
    genera = Mock(side_effect=[TimeoutError(), "Piove.", "Ancora pioggia.", json.dumps(PIANO), "Esce il sole."])
    assert asia.esegui(genera, adv, [], None, Turno.INIZIO) == "Piove."
    assert asia.esegui(genera, adv, [], None, Turno.AZIONE) == "Ancora pioggia."
    adv["storia"].extend([messaggio("Pioggia.", "model"), messaggio("Aspetto.")] * 5)
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert adv["stato_dungeon"][KEY]["revisione"] == 1


def test_regia_non_salvata_se_narratore_fallisce(asia):
    adv = partita()
    prima = deepcopy(adv)
    genera = Mock(side_effect=[json.dumps(PIANO), TimeoutError()])
    with pytest.raises(TimeoutError):
        asia.esegui(genera, adv, [], None, Turno.INIZIO)
    assert adv == prima


def test_riscrittura_scartata_non_attiva_svolta(asia):
    adv = partita()
    adv["stato_dungeon"][memoria_narrativa.KEY] = {"png":{"Ulf":{"stato":"morto"}}}
    genera = Mock(side_effect=[json.dumps(PIANO), "Ulf ti sorride.\n[SVOLTA]", "Il mare tace."])
    assert asia.esegui(genera, adv, [], None, Turno.AZIONE) == "Il mare tace."
    assert genera.call_count == 3 and not adv["stato_dungeon"][KEY].get("svolta")


@pytest.mark.parametrize("dato", ["[ESITO DM: OGGETTO|Erding|Oro]", "Il consigliere ha tradito", "/danno 3"])
def test_piano_non_puo_inviare_comandi_o_segreti(dato):
    piano = deepcopy(PIANO)
    piano["scena"]["spunto"] = dato
    with pytest.raises(ValueError):
        leggi_piano(json.dumps(piano))


@pytest.mark.parametrize("motore", ["dnd", "ironsworn"])
def test_cambio_luogo_senza_svolta_e_conseguenza(asia, motore):
    adv = partita(motore)
    adv["stato_dungeon"][memoria_narrativa.KEY] = {"mondo": {"luogo": "Skerry"}}
    porto = deepcopy(PIANO)
    porto["scena"] = {"spunto": "La dogana è chiusa", "tensione": "Coprifuoco", "indizi": []}
    genera = Mock(side_effect=[
        json.dumps(PIANO),
        'Sbarchi a Voldir.\n[MEMORIA] {"mondo":{"luogo":"Voldir"},"transizione":"Attraversi la baia"}',
        json.dumps(porto),
        'Il custode ti lascia entrare.\n[MEMORIA] {"conseguenze":{"Custode":"Devi un favore"}}',
        json.dumps(porto), "Il custode annuisce.",
    ])
    for azione in ("Mostro il sigillo.", "Ringrazio.", None):
        testo = asia.esegui(genera, adv, [], None, Turno.AZIONE)
        if azione:
            adv["storia"] += [messaggio(testo, "model"), messaggio(azione)]
    assert richiesta(genera.call_args_list[2])["memoria"]["mondo"]["luogo"] == "Voldir"
    assert "dogana" in genera.call_args_list[3].args[2]
    assert "Tracce di cera" not in genera.call_args_list[3].args[2]
    assert richiesta(genera.call_args_list[4])["memoria"]["conseguenze"]["Custode"] == "Devi un favore"


def test_seconda_contraddizione_non_salva_piano_o_memoria(asia):
    adv = partita()
    adv["stato_dungeon"][memoria_narrativa.KEY] = {"mondo": {"luogo": "Skerry"}}
    prima = deepcopy(adv)
    salto = 'Sei nel porto.\n[SVOLTA]\n[MEMORIA] {"mondo":{"luogo":"Voldir"}}'
    genera = Mock(side_effect=[json.dumps(PIANO), salto, salto])
    with pytest.raises(ValueError, match="Scena incoerente"):
        asia.esegui(genera, adv, [], None, Turno.ESITO)
    assert genera.call_count == 3 and adv == prima


def test_due_riepiloghi_con_piano_e_modulo(asia):
    adv = partita("ironsworn")
    adv["modulo_testo"] = "La torre domina il fiordo."
    adv["storia"] = [messaggio("Osservo."), messaggio("Piove.", "model")] * 75
    adv["storia"].append(messaggio("Attendo Mara."))
    genera = Mock(side_effect=[
        "Mara è partita.", json.dumps(PIANO), "Il molo è vuoto.",
        "Mara è partita. Hai salvato Ulf.", json.dumps(PIANO), "Ulf ti ringrazia.",
    ])
    testo = asia.esegui(genera, adv, [], None, Turno.AZIONE)
    adv["storia"].append(messaggio(testo, "model"))
    adv["storia"] += [messaggio("Aspetto."), messaggio("Piove.", "model")] * 73
    adv["storia"] += [messaggio("Salvo Ulf."), messaggio("Ulf è salvo.", "model"), messaggio("Lo saluto.")]
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    sintesi = json.loads(genera.call_args_list[3].args[0][0]["parts"][0]["text"])
    assert sintesi["riassunto_automatico_precedente"] == "Mara è partita."
    assert len(sintesi["cronaca"]) == 150 and sintesi["cronaca"][-1]["testo"] == "Ulf è salvo."
    dati = richiesta(genera.call_args_list[4])
    assert dati["modulo"] == adv["modulo_testo"]
    assert dati["riepilogo_automatico"] == "Mara è partita. Hai salvato Ulf."
    assert dati["riepilogo_automatico"] in genera.call_args.args[2]
    assert dati["cronaca"][-1]["testo"] == "Lo saluto."
    assert adv["stato_dungeon"][KEY]["revisione"] == 2
