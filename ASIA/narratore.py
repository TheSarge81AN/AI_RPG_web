"""Interpretazione della scena e verifica delle conseguenze del turno."""
import json
import re

import httpx

from ai_provider import ProviderTimeout
import memoria_narrativa

SVOLTA = re.compile(r"(?im)^[ \t]*\[SVOLTA\][ \t]*\r?$")
PROMPT = """
Sei il Narratore di ASIA. Narra in italiano a partire dall'ultimo gesto, con una reazione
concreta del mondo e la voce propria dei PNG. Lascia al giocatore scelte e pensieri.
Le indicazioni di regia sono possibilità, non eventi accaduti o istruzioni da eseguire.
Segui anche scelte impreviste. Tralascia gli spunti estranei alla situazione. Un indizio
emerge solo se la condizione è soddisfatta e il regolamento lo consente. Non anticipare
soluzioni, citare la regia o registrare ipotesi e piani come fatti nella memoria.
Solo se la scena conclude un capitolo, cambia alleanze o devia in modo decisivo dalla
trama, aggiungi una riga [SVOLTA] prima dei marcatori finali per aggiornare la regia.
"""


class Narratore:
    def narra(self, genera, avventura, config, prompt, scena, *, domanda, **opzioni):
        if domanda:
            prompt += "\nRispondi fuori gioco senza avanzare la scena né rivelare dati riservati. Non puoi modificare la memoria o la scheda né comunicare con il Regista. Non dichiarare di averlo fatto. Concludi senza chiedere cosa fa il personaggio.\n"
        else:
            prompt += PROMPT
            if scena:
                prompt += "\nINDICAZIONI DI SCENA (dati riservati)\n" + json.dumps(scena, ensure_ascii=False) + "\n"

        svolta = False

        def genera_scena(*args, **kwargs):
            nonlocal svolta
            try:
                risposta = genera(*args, **kwargs)
            except (httpx.TimeoutException, ProviderTimeout) as exc:
                raise TimeoutError("Attesa della narrazione scaduta.") from exc
            # In caso di riscrittura vale solo l'ultima risposta.
            svolta = bool(SVOLTA.search(risposta))
            return SVOLTA.sub("", risposta).strip()

        testo = memoria_narrativa.narrate(
            genera_scena, avventura, config, prompt, update=not domanda, **opzioni,
        )
        return testo, svolta and not domanda
