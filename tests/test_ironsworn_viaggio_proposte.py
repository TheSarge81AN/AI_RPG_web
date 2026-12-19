from IRONSWORN import ironsworn_tracce as tracce
from web_py import web_suggestions


def test_il_modello_non_puo_creare_ne_far_avanzare_viaggi():
    viaggio = tracce.nuova_traccia("viaggio", "Costa", "pericoloso")
    voto = tracce.nuova_traccia("voto", "Salvare il villaggio", "pericoloso")
    tracks = [viaggio, voto]
    assert web_suggestions._track_suggestion("/traccia viaggio pericoloso Costa Nord", tracks) is None
    assert web_suggestions._track_suggestion(f"/segna {viaggio['id']}", tracks) is None
    assert web_suggestions._track_suggestion(f"/segna {voto['id']}", tracks)["action"] == f"/segna {voto['id']}"
    assert web_suggestions._track_suggestion("/traccia combattimento pericoloso Lupi", tracks)
