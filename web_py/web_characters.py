"""Viste e validazione delle schede personaggio per l'interfaccia web."""
from BECMI import regole_sessione
from IRONSWORN import ironsworn_fork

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
        "caratteristiche": {field: character.get(field, "—") for field in attributes},
        "equipaggiamento": character.get("equip") or [],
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


def ironsworn_character_view(pg, ironsworn_personaggio, ironsworn_dati):
    return {
        "nome": pg["nome"],
        "origine": ironsworn_personaggio.ORIGINI.get(pg.get("origine"), pg.get("origine", "")),
        "statistiche": pg["statistiche"],
        "indicatori": pg["indicatori"],
        "slancio": pg["slancio"],
        "morto": bool(pg.get("morto")),
        "asset": [ironsworn_dati.get_asset(a["id"])["name"] for a in pg["asset"]],
        "riepilogo": ironsworn_personaggio.riepilogo(pg),
    }


def adventure_engine(adventure):
    return adventure.get("stato_dungeon", {}).get("motore", ironsworn_fork.MOTORE_DND)


def ironsworn_party(adventure, IRONSWORN_DB):
    names = adventure.get("party") or [adventure.get("eroe", "")]
    return [pg for pg in (IRONSWORN_DB.carica(name) for name in names) if pg]


def ironsworn_options(ironsworn_personaggio, ironsworn_dati):
    assets = []
    for key, asset in ironsworn_dati.elenca_asset().items():
        ability = next((item["text"] for item in asset["abilities"] if item.get("enabled")), "")
        description = ironsworn_dati.pulisci_testo(ability or asset.get("requirement") or "").strip()
        first_line = description.partition("\n")[0]
        sentence, separator, _ = first_line.partition(". ")
        assets.append({
            "id": key,
            "nome": asset["name"],
            "categoria": asset["category"],
            "descrizione": sentence + ("." if separator else ""),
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


def adventure_view(adventure, user, game, ironsworn_fork, IRONSWORN_DB, ironsworn_personaggio, ironsworn_dati):
    party = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    storia = adventure.get("storia", [])
    return {
        "id": adventure["id"],
        "titolo": adventure["titolo"],
        "party": party,
        "data": adventure.get("data", ""),
        "modulo_pdf": adventure.get("modulo_pdf", ""),
        "modalita": adventure.get("stato_dungeon", {}).get("modalita_gioco", game.MODALITA_GIOCO),
        "motore": adventure_engine(adventure),
        "motore_info": ironsworn_fork.INFO_MOTORI[adventure_engine(adventure)],
        "schede_ironsworn": [
            {**ironsworn_character_view(pg, ironsworn_personaggio, ironsworn_dati), "owned_by_current_user": IRONSWORN_DB.proprietario(pg["nome"]) == user["id"]}
            for pg in (ironsworn_party(adventure, IRONSWORN_DB) if adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN else [])
        ],
        "regole_aggiuntive": adventure.get("stato_dungeon", {}).get("regole_aggiuntive", []),
        "storia": [
            {
                "role": message["role"],
                "text": "".join(part.get("text", "") for part in message.get("parts", []))
            }
            for message in storia[-200:]
            if message.get("parts")
        ],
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

