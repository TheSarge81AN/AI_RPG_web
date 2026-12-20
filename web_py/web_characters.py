"""Viste e validazione delle schede personaggio per l'interfaccia web."""
from copy import deepcopy
from pathlib import Path

from BECMI import regole_sessione
from IRONSWORN import ironsworn_fork
from IRONSWORN import ironsworn_avventura, ironsworn_dadi, ironsworn_dati, ironsworn_personaggio as pgmod
from IRONSWORN.ironsworn_asset_it import CATEGORIE, DESCRIZIONI_ASSET
from web_py import web_suggestions

def character_view(character, game):
    return {
        "nome": character["nome"],
        "classe": character["classe"],
        "razza": character.get("razza", "Umano"),
        "livello": character["livello"],
        "allineamento": character["allineamento"],
        "deceduto": bool(character.get("deceduto", False)),
        "avventura_morte": character.get("avventura_morte", ""),
        "pf_attuali": character["pf_attuali"],
        "pf_max": character["pf_max"],
        "ca": character["ca"],
        "mo": character["mo"],
        "pe": character["pe"],
        "livello_disponibile": game.livello_disponibile(character),
    }


def character_sheet_details(character, game):
    attributes = ("forza", "intelligenza", "saggezza", "destrezza", "costituzione", "carisma")
    return {
        "attacco": character.get("attacco", ""),
        "abilita_classe": character.get("abilita_classe", ""),
        "caratteristiche": {field: character.get(field, "—") for field in attributes},
        "incantesimi": {
            "preparati": character.get("incantesimi_memorizzati") or [],
            "slot": game.slot_incantesimi_per_cerchio(
                character["classe"], character["livello"], character.get("immortale", False)
            ),
            "usati": character.get("slot_usati") or {},
        },
    }


def editable_character_view(hero):
    return {field: hero[field] for field in EDITABLE_CHARACTER_FIELDS}


def validate_character_edit(hero, changes, adventure, game, regole_sessione):
    if not isinstance(changes, dict) or not changes or set(changes) - set(EDITABLE_CHARACTER_FIELDS):
        raise ValueError("Seleziona almeno un campo modificabile valido.")
    result = dict(hero)
    limits = {
        "livello": (1, 36 if hero.get("immortale") else game.trova_dati_classe(hero["classe"])["max_liv"]),
        "pf_attuali": (0, 1000000), "pf_max": (1, 1000000), "ca": (-100, 100),
        "mo": (0, 1000000000), "pe": (0, 1000000000),
        **{field: (1, 100) for field in ("forza", "intelligenza", "saggezza", "destrezza", "costituzione", "carisma")},
    }
    for field, value in changes.items():
        if field in limits:
            low, high = limits[field]
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Valore non valido per {field}: inserisci un intero tra {low} e {high}.")
        elif field == "allineamento":
            if value not in ("Legale", "Neutrale", "Caotico"):
                raise ValueError("Allineamento non valido.")
        elif field == "deceduto":
            if type(value) is not bool:
                raise ValueError("Stato di morte non valido.")
        elif field in ("equip", "incantesimi_appresi", "incantesimi_memorizzati"):
            if (not isinstance(value, list) or len(value) > 200 or
                    any(not isinstance(item, str) or not item.strip() or len(item) > 200 for item in value)):
                raise ValueError(f"Elenco non valido per {field}.")
            value = [item.strip() for item in value]
        elif field == "slot_usati":
            if not isinstance(value, dict) or any(
                not isinstance(key, str) or key not in tuple(str(n) for n in range(1, 10)) or
                type(count) is not int or count < 0 or count > 100 for key, count in value.items()
            ):
                raise ValueError("Slot usati non validi: indica un oggetto JSON con cerchi da 1 a 9 e conteggi interi non negativi.")
        result[field] = value
    if result["pf_attuali"] > result["pf_max"]:
        raise ValueError("I PF attuali non possono superare i PF massimi.")
    if result["deceduto"] and result["pf_attuali"] > 0:
        raise ValueError("Un personaggio deceduto deve avere 0 PF.")
    if not result["deceduto"] and result["pf_attuali"] == 0 and "morte_5e" not in regole_sessione.regole_attive(adventure):
        raise ValueError("Senza tiri salvezza contro morte un personaggio a 0 PF è deceduto.")
    slots = game.slot_incantesimi_per_cerchio(result["classe"], result["livello"], result.get("immortale", False))
    if "slot_usati" in changes or "livello" in changes:
        if any(count > slots.get(int(circle), 0) for circle, count in result["slot_usati"].items()):
            raise ValueError("Gli slot usati superano quelli disponibili per classe e livello.")
    if "incantesimi_appresi" in changes:
        classe = result["classe"].lower()
        tipo_appreso = "arcano" if classe in ("mago", "elfo") else "divino" if classe in ("chierico", "druido", "paladino") else None
        learned = result["incantesimi_appresi"]
        if len(set(learned)) != len(learned):
            raise ValueError("Gli incantesimi appresi non possono contenere duplicati.")
        for spell in learned:
            info = game.INCANTESIMI_DATABASE.get(spell)
            if not info or info["tipo"] != tipo_appreso:
                raise ValueError(f"Incantesimo non valido per la classe: {spell}.")
    if "incantesimi_memorizzati" in changes or "livello" in changes or "incantesimi_appresi" in changes:
        tipo = "arcano" if result["classe"].lower() in ("mago", "elfo") else "divino"
        counts = {}
        for spell in result["incantesimi_memorizzati"]:
            info = game.INCANTESIMI_DATABASE.get(spell)
            if not info or info["tipo"] != tipo or info["cerchio"] not in slots:
                raise ValueError(f"Incantesimo non disponibile per questo personaggio: {spell}.")
            if spell not in result["incantesimi_appresi"]:
                raise ValueError(f"Incantesimo preparato ma non appreso: {spell}. Correggi entrambi gli elenchi.")
            circle = info["cerchio"]
            counts[circle] = counts.get(circle, 0) + 1
            if counts[circle] > slots[circle]:
                raise ValueError(f"Troppi incantesimi preparati per il cerchio {circle}.")
    if result["deceduto"] and not hero.get("deceduto"):
        result["avventura_morte"] = adventure["titolo"]
    elif not result["deceduto"]:
        result["avventura_morte"] = ""
    return result


EDITABLE_CHARACTER_FIELDS = (
    "livello", "allineamento", "forza", "intelligenza", "saggezza", "destrezza",
    "costituzione", "carisma", "pf_attuali", "pf_max", "ca", "mo", "pe",
    "deceduto", "equip", "incantesimi_appresi", "incantesimi_memorizzati", "slot_usati",
)


def ironsworn_character_view(pg, ironsworn_personaggio, *, iniziativa=None, raffica_usata=False):
    xp = ironsworn_personaggio.xp_disponibile(pg)
    return {
        "nome": pg["nome"],
        "origine": ironsworn_personaggio.ORIGINI.get(pg.get("origine"), pg.get("origine", "")),
        "statistiche": pg["statistiche"],
        "indicatori": pg["indicatori"],
        "slancio": pg["slancio"],
        "morto": bool(pg.get("morto")),
        "asset": ironsworn_personaggio.nomi_vantaggi(pg),
        "avanzamento_disponibile": not pg.get("morto") and (
            xp >= ironsworn_personaggio.XP_PER_ASSET_NUOVO or (
                xp >= ironsworn_personaggio.XP_PER_ABILITA and any(
                    not all(asset["abilita"]) for asset in pg["asset"]
                )
            )
        ),
        "riepilogo": ironsworn_personaggio.riepilogo(pg),
        "abilita_sbloccate": ironsworn_personaggio.testo_abilita_sbloccate(pg),
        "iniziativa": iniziativa,
        "comandi_combattimento": ironsworn_personaggio.comandi_combattimento(
            pg, iniziativa, raffica_usata=raffica_usata,
        ),
        "vantaggi": _ironsworn_assets(pg),
    }


def _ironsworn_assets(pg):
    return [
        {
            "id": owned["id"],
            "nome": ironsworn_dati.nome_asset(owned["id"]),
            "abilita": [
                {"testo": ironsworn_dati.testo_abilita_asset(owned["id"], indice), "attiva": enabled}
                for indice, enabled in enumerate(owned["abilita"])
            ],
            **({"azione": azione} if (azione := pgmod.azione_vantaggio(pg, owned)) else {}),
        }
        for owned in pg["asset"]
    ]


def ironsworn_advancement_view(pg):
    return {
        "nome": pg["nome"],
        "xp": pgmod.xp_disponibile(pg),
        "costo_asset": pgmod.XP_PER_ASSET_NUOVO,
        "costo_abilita": pgmod.XP_PER_ABILITA,
        "asset": _ironsworn_assets(pg),
    }


def editable_ironsworn_view(pg):
    return {
        **pg["statistiche"], **pg["indicatori"], "slancio": pg["slancio"],
        "morto": bool(pg.get("morto")), "inventario": pg.get("inventario", []),
    }


def validate_ironsworn_edit(pg, changes):
    if not isinstance(changes, dict) or not changes or changes.keys() - editable_ironsworn_view(pg).keys():
        raise ValueError("Seleziona almeno un campo Ironsworn modificabile.")
    updated = deepcopy(pg)
    for field, value in changes.items():
        if field in pg["statistiche"]:
            if type(value) is not int or value not in pgmod.ARRAY_STATISTICHE:
                raise ValueError("Le statistiche devono usare i valori 3, 2, 2, 1, 1.")
            updated["statistiche"][field] = value
        elif field in pgmod.INDICATORI:
            if type(value) is not int or not 0 <= value <= pgmod.INDICATORE_MAX:
                raise ValueError("Gli indicatori devono essere interi tra 0 e 5.")
            updated["indicatori"][field] = value
        elif field == "slancio":
            if type(value) is not int or not ironsworn_dadi.SLANCIO_MIN <= value <= pgmod.slancio_max(pg):
                raise ValueError("Slancio fuori dai limiti della scheda.")
            updated[field] = value
        elif field == "morto":
            if type(value) is not bool:
                raise ValueError("Stato del personaggio non valido.")
            updated[field] = value
        elif field == "inventario":
            if not isinstance(value, list) or len(value) > 100 or any(
                not isinstance(item, str) or not item.strip() or len(item) > 200 or "\n" in item or "\r" in item
                for item in value
            ):
                raise ValueError("Inserisci al massimo 100 oggetti, uno per riga, fino a 200 caratteri ciascuno.")
            updated[field] = [item.strip() for item in value]
    if sorted(updated["statistiche"].values()) != sorted(pgmod.ARRAY_STATISTICHE):
        raise ValueError("Assegna i valori 3, 2, 2, 1, 1 alle cinque statistiche.")
    if updated.get("morto") and updated["indicatori"]["health"] != 0:
        raise ValueError("Per segnare il personaggio come deceduto, porta la Salute a 0.")
    return updated


def adventure_engine(adventure):
    return adventure.get("stato_dungeon", {}).get("motore", ironsworn_fork.MOTORE_DND)


def ironsworn_party(adventure, IRONSWORN_DB):
    names = adventure.get("party") or [adventure.get("eroe", "")]
    return [pg for pg in (IRONSWORN_DB.carica(name) for name in names) if pg]


def ironsworn_options(ironsworn_personaggio, ironsworn_dati):
    assets = []
    for key in ironsworn_dati.elenca_asset():
        assets.append({
            "id": key,
            "nome": ironsworn_dati.nome_asset(key),
            "categoria": CATEGORIE[key.split("/", 1)[0]],
            "descrizione": DESCRIZIONI_ASSET[key],
        })
    return {
        "statistiche": [
            {"key": key, "nome": ironsworn_personaggio.NOMI_STAT[key]} for key in ironsworn_dati.STATISTICHE
        ],
        "valori": list(ironsworn_personaggio.ARRAY_STATISTICHE),
        "num_asset": ironsworn_personaggio.NUM_ASSET_INIZIALI,
        "asset": assets,
        "origini": [{"key": k, "nome": v} for k, v in ironsworn_personaggio.ORIGINI.items()],
    }


def adventure_view(
    adventure, user, game, ironsworn_fork, IRONSWORN_DB, ironsworn_personaggio, *,
    party_ironsworn=None, proprietari_ironsworn=None,
):
    party = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    storia = adventure.get("storia", [])
    is_ironsworn = adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
    if party_ironsworn is None:
        party_ironsworn = ironsworn_party(adventure, IRONSWORN_DB) if is_ironsworn else []
    sessione_ironsworn = adventure.get("stato_dungeon", {}).get(ironsworn_avventura.CHIAVE_STATO, {})
    scelta_in_sospeso = bool(sessione_ironsworn.get("costo_pericolo_in_sospeso")) or any(
        "comando" in tiro for tiro in sessione_ironsworn.get("tiro_in_sospeso", {}).values()
    )
    schede = []
    # Le stesse schede in cache possono apparire in avventure diverse.
    party_ironsworn = deepcopy(party_ironsworn)
    pgmod.condividi_provviste(party_ironsworn)
    for pg in party_ironsworn:
        owner = (IRONSWORN_DB.proprietario(pg["nome"]) if proprietari_ironsworn is None
                 else proprietari_ironsworn.get(pg["nome"]))
        iniziativa = "scelta" if scelta_in_sospeso else sessione_ironsworn.get("iniziativa", {}).get(pg["nome"])
        scheda = ironsworn_character_view(
            pg, ironsworn_personaggio, iniziativa=iniziativa,
            raffica_usata=sessione_ironsworn.get("raffiche_arciere", {}).get(pg["nome"], False),
        )
        schede.append({**scheda, "owned_by_current_user": owner == user["id"]})
    tracks = sessione_ironsworn.get("tracce", []) if is_ironsworn else []
    story = []
    for message in storia[-200:]:
        if not message.get("parts"):
            continue
        role = message["role"]
        text = "".join(part.get("text", "") for part in message["parts"])
        story.append({"role": role, "text": web_suggestions.testo_cronaca(role, text, is_ironsworn, tracks)})
    choices = [] if is_ironsworn else web_suggestions.becmi_choices(adventure)
    suggestion = None if choices else web_suggestions.latest(adventure, is_ironsworn)
    if suggestion and suggestion.get("alternative") and not any(
        pg["nome"] == suggestion["actor"] and pg["owned_by_current_user"] for pg in schede
    ):
        suggestion = None
    if suggestion and story:
        story[-1]["suggestion"] = suggestion
    return {
        "id": adventure["id"],
        "titolo": adventure["titolo"],
        "party": party,
        "data": adventure.get("data", ""),
        "modulo_pdf": Path(adventure.get("modulo_pdf") or "").name,
        "modalita": (ironsworn_avventura.modalita_dadi(adventure) if is_ironsworn
                     else adventure.get("stato_dungeon", {}).get("modalita_gioco", game.MODALITA_GIOCO)),
        "motore": adventure_engine(adventure),
        "motore_info": ironsworn_fork.INFO_MOTORI[adventure_engine(adventure)],
        "schede_ironsworn": schede,
        "avanzamenti_becmi": adventure.get("stato_dungeon", {}).get("avanzamenti_becmi", []),
        "regole_aggiuntive": adventure.get("stato_dungeon", {}).get("regole_aggiuntive", []),
        "storia": story,
        **({"becmi_choices": choices} if choices else {}),
    }


def get_party(adventure, characters, game, DB):
    party_names = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    party = []
    for name in party_names:
        hero = characters.get(name)
        if not hero:
            _, hero = game.normalizza_personaggio_json(name, {})
            DB.salva_personaggio(hero)
            characters = DB.carica_tutti_personaggi()
            hero = characters[name]
        party.append(hero)
    return party

