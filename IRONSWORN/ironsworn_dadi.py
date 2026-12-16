"""Nucleo dei tiri Ironsworn: tiro azione, tiro progresso, slancio e coincidenze."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

SLANCIO_MIN, SLANCIO_MAX, SLANCIO_INIZIALE = -6, 10, 2

COLPO_FORTE = "colpo_forte"
COLPO_DEBOLE = "colpo_debole"
FALLIMENTO = "fallimento"
NOMI_ESITO = {COLPO_FORTE: "Successo forte", COLPO_DEBOLE: "Successo debole", FALLIMENTO: "Fallimento"}
CHIAVE_DATASWORN = {COLPO_FORTE: "strong_hit", COLPO_DEBOLE: "weak_hit", FALLIMENTO: "miss"}


def valuta(punteggio: int, sfida: tuple[int, int]) -> str:
    """Batterne due e un successo forte, uno un successo debole, nessuno un fallimento."""
    battuti = sum(1 for d in sfida if punteggio > d)
    return (FALLIMENTO, COLPO_DEBOLE, COLPO_FORTE)[battuti]


def valuta_slancio(punteggio: int, sfida: tuple[int, int], slancio: int) -> str:
    """Un dado annullato dallo Slancio conta come battuto."""
    battuti = sum(d < slancio or d < punteggio for d in sfida)
    return (FALLIMENTO, COLPO_DEBOLE, COLPO_FORTE)[battuti]


@dataclass
class EsitoAzione:
    """Risultato di un tiro azione o di un tiro progresso."""

    dado_azione: Optional[int]
    modificatore: int
    punteggio: int
    sfida: tuple[int, int]
    esito: str
    coincidenza: bool
    slancio_bruciato: bool = False
    esito_se_bruci: Optional[str] = None
    slancio_usato: Optional[int] = None
    dado_azione_annullato: bool = False

    @property
    def descrizione(self) -> str:
        testo = NOMI_ESITO[self.esito]
        return f"{testo} (dadi doppi)" if self.coincidenza else testo

    @property
    def bruciabile(self) -> bool:
        return self.esito_se_bruci is not None

    def brucia(self, slancio: int) -> "EsitoAzione":
        """Annulla i dadi sfida inferiori allo Slancio quando migliora l'esito."""
        nuovo = valuta_slancio(self.punteggio, self.sfida, slancio)
        if nuovo == self.esito:
            return self
        return EsitoAzione(
            self.dado_azione, self.modificatore, self.punteggio, self.sfida, nuovo,
            self.coincidenza, True, None, slancio,
        )

    def per_registrazione(self) -> dict:
        return {
            "dado_azione": self.dado_azione, "modificatore": self.modificatore,
            "punteggio": self.punteggio, "sfida": list(self.sfida), "esito": self.esito,
            "coincidenza": self.coincidenza, "slancio_bruciato": self.slancio_bruciato,
            "dado_azione_annullato": self.dado_azione_annullato, "slancio_usato": self.slancio_usato,
        }


class DadiRichiesti(Exception):
    def __init__(self, facce):
        self.facce = facce


class DadiManuali:
    """Riproduce i valori forniti e chiede il prossimo gruppo di dadi quando serve."""

    def __init__(self, valori):
        self.valori = valori
        self.usati = 0

    def tira(self, *facce):
        valori = self.valori[self.usati:self.usati + len(facce)]
        if not valori:
            raise DadiRichiesti(facce)
        if len(valori) != len(facce) or any(
            type(valore) is not int or not 1 <= valore <= massimo
            for valore, massimo in zip(valori, facce)
        ):
            raise ValueError(f"Inserisci i valori di {', '.join(f'd{massimo}' for massimo in facce)}.")
        self.usati += len(facce)
        return tuple(valori)

    def randint(self, minimo, massimo):
        if minimo != 1:
            raise ValueError("Intervallo del dado non supportato.")
        return self.tira(massimo)[0]


class SlancioRichiesto(Exception):
    def __init__(self, esito):
        self.esito = esito


FACCE_AZIONE = (6, 10, 10)


class RitiroRichiesto(Exception):
    def __init__(self, valori):
        self.valori = valori


def indici_ritiro(maschera):
    return tuple(i for i in range(len(FACCE_AZIONE)) if maschera & (1 << i))


def ritira_dadi_azione(valori, indici, rng=None):
    finali = list(valori)
    if indici:
        nuovi = _tira(rng or random, *(FACCE_AZIONE[i] for i in indici))
        for i, valore in zip(indici, nuovi):
            finali[i] = valore
    return finali


class DadiConSlancio:
    """Conserva i tre dadi d'azione e delega eventuali tiri successivi."""
    def __init__(self, rng, scelta=None, valori=None, *, ritiro_deciso=False):
        self.rng = rng or random
        self.scelta = scelta
        self.valori = valori
        self.ritiro_deciso = ritiro_deciso

    def tira(self, *facce):
        if self.valori is not None:
            valori, self.valori = self.valori, None
            return tuple(valori)
        return _tira(self.rng, *facce)

    def randint(self, minimo, massimo):
        return self.rng.randint(minimo, massimo)

    def risolvi(self, esito, slancio):
        if esito.bruciabile and self.scelta is None:
            raise SlancioRichiesto(esito)
        if self.scelta == "brucia":
            if not esito.bruciabile:
                raise ValueError("Lo Slancio non migliora più questo tiro. Scegli Mantieni il risultato.")
            return esito.brucia(slancio)
        esito.esito_se_bruci = None
        return esito


def _tira(rng, *facce):
    if isinstance(rng, (DadiManuali, DadiConSlancio)):
        return rng.tira(*facce)
    return tuple(rng.randint(1, massimo) for massimo in facce)


def tira_sfida(rng) -> tuple[int, int]:
    return _tira(rng, 10, 10)


def tiro_azione(
    statistica: int,
    bonus: int = 0,
    slancio: int = 0,
    rng: Optional[random.Random] = None,
    *,
    proponi_ritiro: bool = False,
) -> EsitoAzione:
    """d6 + statistica + bonus (max 10) contro 2d10."""
    generatore = rng or random
    valori = _tira(generatore, *FACCE_AZIONE)
    if proponi_ritiro and not (isinstance(rng, DadiConSlancio) and rng.ritiro_deciso):
        raise RitiroRichiesto(valori)
    dado, sfida_1, sfida_2 = valori
    annullato = slancio < 0 and dado == abs(slancio)
    effettivo = 0 if annullato else dado
    punteggio = min(10, effettivo + statistica + bonus)
    sfida = (sfida_1, sfida_2)
    esito = valuta(punteggio, sfida)
    migliore = valuta_slancio(punteggio, sfida, slancio)
    esito_se_bruci = migliore if migliore and migliore != esito else None
    risultato = EsitoAzione(dado, statistica + bonus, punteggio, sfida, esito, sfida[0] == sfida[1],
                            esito_se_bruci=esito_se_bruci, dado_azione_annullato=annullato)
    return rng.risolvi(risultato, slancio) if isinstance(rng, DadiConSlancio) else risultato


def tiro_azione_da_valori(
    punteggio: int,
    sfida: tuple[int, int],
    slancio: int,
) -> EsitoAzione:
    """Ricalcola l'esito di un tiro azione già effettuato, senza tirare un nuovo dado."""
    sfida = (*sfida,)
    esito = valuta(punteggio, sfida)
    migliore = valuta_slancio(punteggio, sfida, slancio)
    esito_se_bruci = migliore if migliore and migliore != esito else None
    return EsitoAzione(
        None,
        0,
        punteggio,
        sfida,
        esito,
        sfida[0] == sfida[1],
        esito_se_bruci=esito_se_bruci,
    )


def tiro_progresso(segni: int, rng: Optional[random.Random] = None) -> EsitoAzione:
    """Il punteggio e il numero di caselle riempite (segni // 4), senza dado azione."""
    generatore = rng or random
    punteggio = min(10, segni // 4)
    sfida = tira_sfida(generatore)
    return EsitoAzione(None, 0, punteggio, sfida, valuta(punteggio, sfida), sfida[0] == sfida[1])


def limita_slancio(valore: int) -> int:
    return max(SLANCIO_MIN, min(SLANCIO_MAX, valore))
