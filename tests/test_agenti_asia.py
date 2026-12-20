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


def test_riallineamento_legacy_prima_della_regia(asia):
    adv = partita("ironsworn")
    stato = adv["stato_dungeon"]
    stato[KEY] = {"piano": PIANO, "revisione": 2, "segnale": "vecchio"}
    stato[memoria_narrativa.KEY] = {"mondo": {"luogo": "Voldir", "presenti": ["Kael"]}}
    stato["ironsworn"] = {"tracce": [{"id": "v", "tipo": "viaggio", "nome": "Valle Scura"}]}
    adv["storia"] += [
        messaggio("Skerry ha deciso di ritirare il proprio sostegno.", "model"),
        messaggio("Proseguo."), messaggio("Ti rimetti in marcia verso la Valle Scura.", "model"),
        messaggio("[Domanda fuori gioco - A] Dove sono?"), messaggio("Risposta privata", "model"),
        messaggio("Esamino il sentiero."),
    ]
    correzione = {"mondo": {"luogo": "Valico", "presenti": [], "situazione": "in viaggio"},
                  "transizione": "Partenza", "conseguenze": {"Skerry": "Sostegno ritirato"}}
    genera = Mock(side_effect=[json.dumps(correzione), json.dumps(PIANO), "Piove."])
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert "Risposta privata" not in str(genera.call_args_list[0].args[0])
    memoria = richiesta(genera.call_args_list[1])["memoria"]
    assert memoria["mondo"] == correzione["mondo"]
    assert "Skerry" in memoria["conseguenze"]
    assert stato["asia_diagnostica"][-1]["storico"] == "ricostruita"
    assert stato[KEY]["revisione"] == 3


@pytest.mark.parametrize("campo,valore", [
    ("mondo", {"presenti": ["Mara"]}),
    ("fazioni", {"Consiglio": {"rapporti": "ostile"}}),
    ("png", {"Kael": {"relazioni": "alleato"}}),
])
def test_regia_rinnovata_senza_marcatore_svolta(asia, campo, valore):
    adv = partita()
    piano = json.dumps(PIANO)
    genera = Mock(side_effect=[piano, "Cambia.\n[MEMORIA] " + json.dumps({campo: valore}), piano, "Fine."])
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert adv["stato_dungeon"][KEY]["revisione"] == 2


def test_tappa_confermata_e_recupero_senza_ritiro(asia):
    adv = partita("ironsworn")
    adv["storia"] = [messaggio("[Erding] /mossa\n[ESITO DEL MOTORE]\nProgresso registrato: viaggio · Valle Scura")]
    stato = adv["stato_dungeon"]
    stato[memoria_narrativa.KEY] = {"mondo": {"luogo": "Voldir"}}
    scena = "Il sentiero entra nella gola."
    patch = {"mondo": {"luogo": "Gola", "presenti": []}, "transizione": "Prima tappa"}
    genera = Mock(side_effect=[json.dumps(PIANO), scena, json.dumps(patch)])
    assert asia.esegui(genera, adv, [], None, Turno.ESITO) == scena
    assert stato[memoria_narrativa.KEY]["mondo"]["luogo"] == "Gola"
    assert stato["asia_diagnostica"][-1]["memoria"] == "integrata"


def test_continuita_indisponibile_e_ripresa(asia):
    adv = partita()
    stato = adv["stato_dungeon"]
    scena = "Mara si unisce a te."
    genera = Mock(side_effect=[json.dumps(PIANO), scena, TimeoutError(),
                               '{"mondo":{"presenti":["Mara"]}}', json.dumps(PIANO), "Riparti."])
    assert asia.esegui(genera, adv, [], None, Turno.AZIONE) == scena
    assert stato["asia_diagnostica"][-1]["memoria"] == "incompleta"
    adv["storia"] += [messaggio(scena, "model"), messaggio("Proseguo.")]
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert stato[memoria_narrativa.KEY]["mondo"]["presenti"] == ["Mara"]
    assert "tradito" not in str(stato["asia_diagnostica"])


def test_nuovo_viaggio_interrompe_attesa_regia(asia):
    adv = partita("ironsworn")
    stato = adv["stato_dungeon"]
    stato["ironsworn"] = {"tracce": []}
    genera = Mock(side_effect=[TimeoutError(), "Attendi.", json.dumps(PIANO), "Un ponte."])
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    stato["ironsworn"]["tracce"].append({"tipo": "viaggio", "nome": "Valle Scura", "id": "v"})
    asia.esegui(genera, adv, [], None, Turno.ESITO)
    assert richiesta(genera.call_args_list[2])["viaggi_aperti"][0]["nome"] == "Valle Scura"
    assert stato["asia_diagnostica"][-1]["regista"] == "nuovo"


def test_diagnostica_limitata_e_domande_senza_regia(asia):
    adv = partita()
    genera = Mock(return_value="Risposta.")
    for _ in range(22):
        asia.esegui(genera, adv, [], None, Turno.DOMANDA)
    registro = adv["stato_dungeon"]["asia_diagnostica"]
    assert len(registro) == 20
    assert genera.call_count == 22
    assert all(r["regista"] == "escluso" and r["memoria"] == "esclusa" for r in registro)


def test_piano_di_viaggio_non_salvato_se_fallisce_la_scena(asia):
    adv = partita("ironsworn")
    adv["stato_dungeon"]["ironsworn"] = {"tracce": []}
    prima = deepcopy(adv)
    piano = dict(PIANO, viaggio={"nuovo": True, "destinazione": "Valle Scura"})
    genera = Mock(side_effect=[json.dumps(piano), TimeoutError()])
    with pytest.raises(TimeoutError):
        asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert adv == prima


def test_perdita_fiducia_senza_svolta_o_memoria(asia):
    adv = partita("ironsworn")
    adv["storia"] = [messaggio("[Erding] /mossa\n[ESITO DEL MOTORE]\nPaga il Prezzo (d100 5): Una comunità perde fede in te.")]
    patch = {"conseguenze": {"Skerry": "Il consiglio chiude i contatti."}}
    piano = json.dumps(PIANO)
    genera = Mock(side_effect=[piano, "Skerry chiude i contatti.", json.dumps(patch), piano, "Attendi."])
    risposta = asia.esegui(genera, adv, [], None, Turno.ESITO)
    adv["storia"] += [messaggio(risposta, "model"), messaggio("Attendo.")]
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert richiesta(genera.call_args_list[3])["memoria"] == patch


def test_solo_intenzione_non_sposta_il_gruppo(asia):
    adv = partita()
    adv["stato_dungeon"]["memoria_narrativa"] = {"mondo": {"luogo": "Voldir"}}
    genera = Mock(side_effect=[json.dumps(PIANO), "Potresti partire per la Valle Scura."])
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert genera.call_count == 2
    assert adv["stato_dungeon"]["memoria_narrativa"]["mondo"]["luogo"] == "Voldir"


def test_scontro_durante_viaggio_non_rigenera_la_scena(asia):
    adv = partita("ironsworn")
    adv["storia"] = [messaggio("[Erding] Mando Arduo all’attacco.")]
    stato = adv["stato_dungeon"]
    stato["ironsworn"] = {"narrazione_in_sospeso": {"riga": 1}}
    luogo = "In viaggio verso Valle Scura"
    stato[memoria_narrativa.KEY] = {"mondo": {"luogo": luogo, "presenti": ["Arduo"]},
                                    "png": {"Arduo": {"luogo": luogo}}}
    patch = {"mondo": {"luogo": "Canalone", "situazione": "Scontro nel canalone"},
             "png": {"Arduo": {"luogo": "Canalone", "stato": "vivo"}}}
    scena = "Arduo balza sulle guardie mentre lasci partire una freccia."
    genera = Mock(side_effect=[json.dumps(PIANO), scena + "\n[MEMORIA] " + json.dumps(patch)])
    assert asia.esegui(genera, adv, [], None, Turno.AZIONE) == scena
    assert genera.call_count == 2
    memoria = stato[memoria_narrativa.KEY]
    assert memoria["mondo"] == {"luogo": luogo, "presenti": ["Arduo"], "situazione": "Scontro nel canalone"}
    assert memoria["png"]["Arduo"] == {"luogo": luogo, "stato": "vivo"}
