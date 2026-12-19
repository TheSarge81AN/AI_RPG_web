import json
from copy import deepcopy
from unittest.mock import Mock

import pytest

from ASIA.orchestratore import Orchestratore, Turno
from ASIA.regista import ATTESA, leggi_piano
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
    return prompt_contesto_narrativo(adv)


@pytest.fixture
def asia():
    return Orchestratore({"dnd": prompt, "ironsworn": prompt})


def test_viaggio_nel_piano_e_facoltativo_e_tollerante():
    assert "viaggio" not in leggi_piano(json.dumps(PIANO))
    piano = deepcopy(PIANO)
    piano["viaggio"] = {"nuovo": True, "destinazione": "Bosco Grigio"}
    assert leggi_piano(json.dumps(piano))["viaggio"] == {"nuovo": True, "destinazione": "Bosco Grigio"}
    for guasto in ({"nuovo": "si", "destinazione": "X"}, {"nuovo": True, "destinazione": "/danno 3"}, "nord"):
        piano["viaggio"] = guasto
        assert "viaggio" not in leggi_piano(json.dumps(piano))


def test_suggerimento_di_viaggio_arriva_al_motore_senza_entrare_nella_scena(asia):
    adv = {"stato_dungeon": {"motore": "ironsworn"},
           "storia": [{"role": "user", "parts": [{"text": "Partiamo per il bosco."}]}]}
    adv["stato_dungeon"]["ironsworn"] = {"tracce": []}
    piano = deepcopy(PIANO)
    piano["viaggio"] = {"nuovo": True, "destinazione": "Bosco Grigio"}
    genera = Mock(side_effect=[json.dumps(piano), "Lasciate il villaggio."])
    asia.esegui(genera, adv, [], None, Turno.AZIONE)
    assert adv["stato_dungeon"]["ironsworn"]["viaggio_previsto"] == piano["viaggio"]
    assert "Bosco Grigio" not in genera.call_args.args[2]
    chiamata = genera.call_args_list[0]
    assert chiamata.kwargs["desc_attesa"] == ATTESA
    assert json.loads(chiamata.args[0][0]["parts"][0]["text"])["viaggi_aperti"] == []
