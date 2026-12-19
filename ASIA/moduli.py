"""Riferimenti ai moduli esterni nel formato già usato dai salvataggi."""
from pathlib import Path


def allegato_pdf(avventura, config):
    """Le scansioni sono conservate come percorsi assoluti, il testo direttamente nel DB."""
    nome = avventura.get("modulo_pdf")
    if avventura.get("modulo_testo") or not nome or not Path(nome).is_absolute():
        return None
    if getattr(config, "provider", "gemini") != "gemini":
        raise ValueError("Questa avventura richiede Gemini per leggere il PDF scansionato.")
    file = Path(nome)
    if not file.is_file():
        raise ValueError("Il modulo PDF scansionato non è più disponibile sul server.")
    if file.stat().st_size > 18 * 1024 * 1024:
        raise ValueError("Il PDF scansionato supera il limite di 18 MB.")
    return str(file)


def carica_modulo(cartella, nome, estrai, config):
    if not nome:
        return "", ""
    base = Path(cartella).resolve()
    file = (base / Path(nome).name).resolve()
    if file.parent != base or file.suffix.lower() != ".pdf" or not file.is_file():
        raise ValueError("Il modulo PDF selezionato non è disponibile. Aggiorna l’elenco dei moduli.")
    testo, scansione = estrai(str(file))
    if testo and testo.strip():
        return file.name, testo
    if not scansione:
        raise ValueError("Il modulo PDF non contiene testo estraibile ed è troppo grande per essere analizzato.")
    return allegato_pdf({"modulo_pdf": str(file)}, config), ""
