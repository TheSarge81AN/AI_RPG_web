from types import SimpleNamespace
from unittest.mock import patch

import dnd_fork as game
from rpg_core import CONFERMA_RIASSUNTO, prompt_contesto_narrativo
from web_py import web_actions


def scena():
    righe = [
        ("user", "Indizio superato"),
        ("model", CONFERMA_RIASSUNTO),
        ("user", "Interrogo Mara"),
        ("model", "Vuoi il sigillo o la lettera?"),
        ("user", "La seconda"),
    ]
    return {
        "storia": [{"role": role, "parts": [{"text": text}]} for role, text in righe],
        "stato_dungeon": {
            "riassunto_narrativo": "Mara è a Voldir.",
            "riassunto_narrativo_automatico": {"testo": "Mara offre una scelta.", "righe_cronaca_coperte": 4},
        },
    }


def test_scelta_dopo_riassunto_conserva_la_domanda():
    adv = scena()
    storia = game.prepara_storia_gemini(adv["storia"], web_actions.righe_da_omettere(adv))
    assert storia[-2:] == adv["storia"][-2:]
    assert "Indizio superato" not in str(storia) and CONFERMA_RIASSUNTO not in str(storia)
    assert str(storia).count("La seconda") == 1
    assert web_actions.righe_coperte_riassunto(adv) == 4


def test_memoria_invalida_non_nasconde_la_cronaca():
    adv = scena()
    stato = adv["stato_dungeon"]
    del stato["riassunto_narrativo"]
    for fine, testo in [(99, "Obsoleto"), (4, " "), (True, "Obsoleto")]:
        stato["riassunto_narrativo_automatico"] = {"testo": testo, "righe_cronaca_coperte": fine}
        assert web_actions.righe_da_omettere(adv) == 0
        assert "Obsoleto" not in prompt_contesto_narrativo(adv)


def test_modello_di_riserva_limitato_alla_richiesta():
    vuoto = SimpleNamespace(text="", candidates=[])
    valido = SimpleNamespace(text="ok", candidates=[])
    with (patch.object(game, "MODELLO", "preferito"),
          patch.object(game, "MODELLI_FALLBACK", ["preferito", "riserva"]),
          patch.object(game, "IndicatoreAttesaDM"),
          patch.object(game.genai, "Client") as client,
          patch.object(game.time, "sleep")):
        genera = client.return_value.__enter__.return_value.models.generate_content
        genera.side_effect = [vuoto, vuoto, valido, valido]
        for _ in range(2):
            assert game.chiama_gemini(scena()["storia"], "test", "DM") == "ok"
        assert [c.kwargs["model"] for c in genera.call_args_list] == [
            "preferito", "preferito", "riserva", "preferito",
        ]
