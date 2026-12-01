"""Nucleo dei tiri Ironsworn: tiro azione, tiro progresso, slancio e coincidenze."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Optional

SLANCIO_MIN, SLANCIO_MAX, SLANCIO_INIZIALE = -6, 10, 2

COLPO_FORTE = "colpo_forte"
COLPO_DEBOLE = "colpo_debole"
FALLIMENTO = "fallimento"
NOMI_ESITO = {COLPO_FORTE: "Colpo forte", COLPO_DEBOLE: "Colpo debole", FALLIMENTO: "Fallimento"}
CHIAVE_DATASWORN = {COLPO_FORTE: "strong_hit", COLPO_DEBOLE: "weak_hit", FALLIMENTO: "miss"}


def valuta(punteggio: int, sfida: tuple[int, int]) -> str:
    """Batterne due e un colpo forte, uno un colpo debole, nessuno un fallimento."""
    battuti = sum(1 for d in sfida if punteggio > d)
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

    @property
    def descrizione(self) -> str:
        testo = NOMI_ESITO[self.esito]
        return f"{testo} (coincidenza)" if self.coincidenza else testo

    @property
    def bruciabile(self) -> bool:
        return self.esito_se_bruci is not None

    def brucia(self, slancio: int) -> "EsitoAzione":
        """Sostituisce il punteggio con lo slancio, se questo migliora l'esito."""
        nuovo = valuta(slancio, self.sfida)
        if nuovo == self.esito or slancio <= self.punteggio:
            return self
        return EsitoAzione(
            self.dado_azione, self.modificatore, slancio, self.sfida, nuovo,
            self.coincidenza, True, None, slancio,
        )

    def per_registrazione(self) -> dict:
        return {
            "dado_azione": self.dado_azione, "modificatore": self.modificatore,
            "punteggio": self.punteggio, "sfida": list(self.sfida), "esito": self.esito,
            "coincidenza": self.coincidenza, "slancio_bruciato": self.slancio_bruciato,
        }


def tira_sfida(rng) -> tuple[int, int]:
    return rng.randint(1, 10), rng.randint(1, 10)


def tiro_azione(
    statistica: int,
    bonus: int = 0,
    slancio: int = 0,
    rng: Optional[random.Random] = None,
) -> EsitoAzione:
    """d6 + statistica + bonus (max 10) contro 2d10."""
    generatore = rng or random
    dado = generatore.randint(1, 6)
    effettivo = 0 if slancio < 0 and dado == abs(slancio) else dado
    punteggio = min(10, effettivo + statistica + bonus)
    sfida = tira_sfida(generatore)
    esito = valuta(punteggio, sfida)
    migliore = valuta(slancio, sfida) if slancio > punteggio else None
    esito_se_bruci = migliore if migliore and migliore != esito else None
    return EsitoAzione(dado, statistica + bonus, punteggio, sfida, esito, sfida[0] == sfida[1],
                       esito_se_bruci=esito_se_bruci)


def tiro_azione_da_valori(
    punteggio: int,
    sfida: tuple[int, int],
    slancio: int,
) -> EsitoAzione:
    """Ricalcola l'esito di un tiro azione già effettuato, senza tirare un nuovo dado."""
    sfida = (*sfida,)
    esito = valuta(punteggio, sfida)
    migliore = valuta(slancio, sfida) if slancio > punteggio else None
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
