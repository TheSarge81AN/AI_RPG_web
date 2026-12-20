from copy import deepcopy
import json
from unittest.mock import Mock

import pytest

import memoria_narrativa as dm


def scene(patch):
    return "Il vento si placa.\n[MEMORIA] " + json.dumps(patch, ensure_ascii=False)


@pytest.fixture
def adventure():
    adv = {"storia": [{"role": "user", "parts": [{"text": "Cerco il sigillo."}]}]}
    dm.extract(adv, scene({
        "mondo": {"luogo": "Skerry", "momento": "sera", "presenti": ["Mara"]},
        "png": {"Mara": {"luogo": "Skerry", "ruolo": "erborista", "voce": "pacata",
                         "segreti": "custodisce la lettera", "fazione": "Guaritori"},
                "Ulf": {"stato": "morto"}, "Enna": {"luogo": "Voldir", "voce": "rauca"}},
        "luoghi": {"Skerry": {"controllo": "Consiglio"}, "Voldir": {"stato": "distrutto"}},
        "fazioni": {"Consiglio": {"stato": "attivo"}, "Guaritori": {"stato": "neutrali"}},
        "eventi": {"ponte": "crollato"}
    }))
    return json.loads(json.dumps(adv))


def test_selection_and_public_view(adventure):
    context = dm.context(adventure)
    assert all(x in context for x in ("Guaritori", "Consiglio", "pacata", "custodisce la lettera"))
    assert "Enna" not in context and "Voldir" not in context
    assert "custodisce la lettera" not in dm.describe(adventure)
    adventure["storia"][-1]["parts"][0]["text"] = "Dov'è Enna?"
    assert "rauca" in dm.context(adventure) and "distrutto" in dm.context(adventure)
    dm.extract(adventure, scene({"png": {"mara": {"relazioni": "alleata"}}}))
    assert "alleata" in dm.describe(adventure) and "pacata" in dm.describe(adventure)


@pytest.mark.parametrize("patch", [
    {"mondo": {"luogo": "Voldir"}},
    {"mondo": {"presenti": ["Enna"]}},
    {"mondo": {"presenti": ["Ulf"]}},
    {"png": {"ULF": {"stato": "vivo"}}},
    {"luoghi": {"Voldir": {"stato": "intatto"}}},
    {"luoghi": {"Skerry": {"controllo": "Guaritori"}}},
    {"fazioni": {"Consiglio": {"stato": "sciolto"}}},
    {"eventi": {"ponte": "intatto"}},
])
def test_conflicts_are_atomic(adventure, patch):
    before = deepcopy(adventure)
    with pytest.raises(dm.Contradiction):
        dm.extract(adventure, scene({"indizi": {"falso": "invalido"}, **patch}))
    assert adventure == before


def test_rewrite_once(adventure):
    first = "Ulf ti sorride.\n[ESITO DM: OGGETTO|Aela|Spada]"
    second = scene({"mondo": {"luogo": "Riva", "presenti": []}, "transizione": "Guadi il fiume."})
    generate = Mock(side_effect=[first, second])
    assert dm.narrate(generate, adventure, None, "DM") == "Il vento si placa."
    assert generate.call_count == 2 and "Ulf" in generate.call_args.args[2]
    assert "Riva" in dm.describe(adventure)
    generate = Mock(return_value=first)
    with pytest.raises(ValueError, match="incoerente"):
        dm.narrate(generate, adventure, None, "DM")
    assert generate.call_count == 2


def test_no_update_out_of_game(adventure):
    before = deepcopy(adventure)
    response = 'Testo.\n[MEMORIA] {\n"png":{"Mara":{"segreti":"privato"}}\n}'
    assert dm.narrate(Mock(return_value=response), adventure, None, "DM", update=False) == "Testo."
    assert adventure == before


def test_legacy_and_partial_updates():
    adv = {"stato_dungeon": {dm.KEY: {"png": {"Mara": "alleata della comunità"}}}}
    dm.extract(adv, scene({"png": {"MARA": {"voce": "ferma", "segreti": "il passaggio"}}}))
    assert adv["stato_dungeon"][dm.KEY]["png"]["Mara"]["relazioni"] == "alleata della comunità"
    assert "ferma" in dm.describe(adv) and "il passaggio" not in dm.describe(adv)
    assert dm.extract(adv, "Risponde.\n[MEMORIA] {\n  testo privato") == "Risponde."


def test_unannounced_location_in_prose(adventure):
    with pytest.raises(dm.Contradiction):
        dm.extract(adventure, "Ti trovi a Voldir. La porta è aperta.")


def test_limited_context(adventure):
    for start in range(0, 60, 10):
        clues = {f"pista {i}": "x" * 300 for i in range(start, start + 10)}
        dm.extract(adventure, scene({"indizi": clues}))
    adventure["storia"][-1]["parts"][0]["text"] = "Ricordo la pista 0."
    selected = dm.selected(adventure["stato_dungeon"][dm.KEY], adventure["storia"])
    assert "pista 0" in selected["indizi"] and "pista 12" not in selected["indizi"]
    assert len(json.dumps(selected, ensure_ascii=False)) <= 10000


@pytest.mark.parametrize("prima", ["", TimeoutError(), "Ulf ti sorride."])
def test_ripresa_automatica_ironsworn(adventure, prima):
    adventure["stato_dungeon"]["ironsworn"] = {"narrazione_in_sospeso": {"riga": 1}}
    generate = Mock(side_effect=[prima, "Ulf ti sorride.", "Il sentiero è libero."])
    assert dm.narrate(generate, adventure, "key", "prompt") == "Il sentiero è libero."
    assert generate.call_count == 3 and generate.call_args.kwargs["temperature"] == 0.2


def test_ripresa_limitata_conserva_memoria(adventure):
    adventure["stato_dungeon"]["ironsworn"] = {"narrazione_in_sospeso": {"riga": 1}}
    before = deepcopy(adventure)
    generate = Mock(return_value="Ulf ti sorride.")
    with pytest.raises(dm.Contradiction):
        dm.narrate(generate, adventure, "key", "prompt")
    assert generate.call_count == 3 and adventure == before


def test_transizione_annidata_nel_mondo(adventure):
    dm.extract(adventure, scene({"mondo": {"luogo": "Riva", "transizione": "Guadi il fiume."}}))
    assert adventure["stato_dungeon"][dm.KEY]["mondo"]["luogo"] == "Riva"


@pytest.mark.parametrize("luogo,testo", [
    ("Valle Scura", "Le guardie ti cercano."),
    ("Voldir", "La porta si apre."),
    ("Porto", "Ti trovi al porto."),
    ("Canalone", "Ulf ti sorride."),
])
def test_viaggio_non_accetta_salti_o_png_morti(adventure, luogo, testo):
    state = adventure["stato_dungeon"]
    state[dm.KEY]["mondo"] = {"luogo": "In viaggio verso Valle Scura"}
    state["ironsworn"] = {"narrazione_in_sospeso": {"riga": 1}}
    before = deepcopy(adventure)
    generate = Mock(return_value=testo + '\n[MEMORIA] ' + json.dumps({"mondo": {"luogo": luogo}}))
    with pytest.raises(dm.Contradiction):
        dm.narrate(generate, adventure, None, "DM")
    assert adventure == before


def test_sosta_durante_viaggio_e_ripartenza(adventure):
    state = adventure["stato_dungeon"]
    percorso = "In viaggio verso Valle Scura"
    state[dm.KEY]["mondo"] = {"luogo": percorso}
    state["ironsworn"] = {"narrazione_in_sospeso": {"riga": 1}}
    generate = Mock(side_effect=[
        scene({"mondo": {"luogo": "Accampamento", "situazione": "Attacco per ottenere informazioni"}}),
        scene({"mondo": {"luogo": "Canalone"}}),
        scene({"mondo": {"sosta": None, "situazione": "Ripresa del viaggio"}}),
    ])
    for _ in range(2):
        dm.narrate(generate, adventure, None, "DM")
        assert state[dm.KEY]["mondo"] == {"luogo": percorso, "sosta": "Accampamento",
                                         "situazione": "Attacco per ottenere informazioni"}
        assert "Accampamento" in dm.context(adventure) and "Accampamento" in dm.describe(adventure)
    dm.narrate(generate, adventure, None, "DM")
    assert state[dm.KEY]["mondo"] == {"luogo": percorso, "situazione": "Ripresa del viaggio"}
    assert generate.call_count == 3
