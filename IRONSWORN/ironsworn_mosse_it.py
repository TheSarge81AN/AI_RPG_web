"""Traduzione italiana delle mosse di Ironsworn Classic di Shawn Tomkin (CC BY 4.0)."""

NOMI_MOSSE = {
    "face_danger": "Affronta un Pericolo",
    "secure_an_advantage": "Procurati un Vantaggio",
    "gather_information": "Raccogli Informazioni",
    "heal": "Guarisci",
    "resupply": "Rifornisciti",
    "make_camp": "Accampati",
    "undertake_a_journey": "Intraprendi un Viaggio",
    "reach_your_destination": "Raggiungi la Tua Destinazione",
    "compel": "Costringi",
    "sojourn": "Soggiorna",
    "draw_the_circle": "Disegna il Cerchio",
    "forge_a_bond": "Crea un Legame",
    "test_your_bond": "Metti alla Prova il Tuo Legame",
    "aid_your_ally": "Aiuta il Tuo Alleato",
    "write_your_epilogue": "Scrivi il tuo Epilogo",
    "enter_the_fray": "Entra nella Mischia",
    "strike": "Colpisci",
    "clash": "Scontrati",
    "turn_the_tide": "Rovescia la Sorte",
    "end_the_fight": "Finisci la Lotta",
    "battle": "Battiti",
    "endure_harm": "Sopporta il Danno",
    "face_death": "Affronta la Morte",
    "companion_endure_harm": "Un Compagno Sopporta il Danno",
    "endure_stress": "Sopporta lo Stress",
    "face_desolation": "Affronta la Desolazione",
    "out_of_supply": "Provviste Finite",
    "face_a_setback": "Affronta una Battuta d’Arresto",
    "swear_an_iron_vow": "Fai un Giuramento di Ferro",
    "reach_a_milestone": "Raggiungi una Tappa",
    "fulfill_your_vow": "Adempi al Tuo Giuramento",
    "forsake_your_vow": "Rinuncia al tuo Giuramento",
    "advance": "Progredisci",
    "pay_the_price": "Paga il Prezzo",
    "ask_the_oracle": "Chiedi all’Oracolo",
}

# Titoli usati nei comandi delle versioni precedenti.
ALIAS_MOSSE = {
    "affrontare il pericolo": "face_danger",
    "ottenere un vantaggio": "secure_an_advantage",
    "raccogliere informazioni": "gather_information",
    "curare": "heal",
    "rifornirsi": "resupply",
    "rifornisci": "resupply",
    "accamparsi": "make_camp",
    "intraprendere un viaggio": "undertake_a_journey",
    "raggiungere la destinazione": "reach_your_destination",
    "convincere": "compel",
    "soggiornare": "sojourn",
    "tracciare il cerchio": "draw_the_circle",
    "stringere un legame": "forge_a_bond",
    "mettere alla prova un legame": "test_your_bond",
    "aiutare un alleato": "aid_your_ally",
    "scrivere il proprio epilogo": "write_your_epilogue",
    "entrare nella mischia": "enter_the_fray",
    "colpire": "strike",
    "scontrarsi": "clash",
    "ribaltare le sorti": "turn_the_tide",
    "porre fine allo scontro": "end_the_fight",
    "combattere": "battle",
    "resistere al danno": "endure_harm",
    "affrontare la morte": "face_death",
    "il compagno resiste al danno": "companion_endure_harm",
    "resistere allo stress": "endure_stress",
    "affrontare la desolazione": "face_desolation",
    "restare senza scorte": "out_of_supply",
    "affrontare una battuta d'arresto": "face_a_setback",
    "raggiungere un traguardo": "reach_a_milestone",
    "avanzare": "advance",
    "pagare il prezzo": "pay_the_price",
    "chiedere all'oracolo": "ask_the_oracle",
    "giurare un voto di ferro": "quest/swear_an_iron_vow",
    "adempiere al voto": "quest/fulfill_your_vow",
    "abbandonare il voto": "quest/forsake_your_vow",
}

_RIPOSO = (
    "\n• Recuperare: +1 Salute per te e i tuoi compagni.\n"
    "• Rifocillarsi: −1 Provviste e +1 Salute per te e i tuoi compagni.\n"
    "• Rilassarsi: +1 Spirito.\n• Concentrarsi: +1 Slancio.\n"
    "• Prepararsi: +1 al tiro di Intraprendi un Viaggio quando levi il campo."
)
_SOGGIORNO = (
    "\nCancellare una debolezza:\n• Guarire: rimuovi Ferito e ottieni +1 Salute.\n"
    "• Rincuorarsi: rimuovi Sconvolto e ottieni +1 Spirito.\n"
    "• Equipaggiarsi: rimuovi Impreparato e ottieni +1 Provviste.\n"
    "Recuperare:\n• Riprendersi: +2 Salute per te e i tuoi compagni.\n"
    "• Socializzare: +2 Spirito.\n• Fare provviste: +2 Provviste.\n• Pianificare: +2 Slancio.\n"
    "Prestare aiuto: immagina di cosa ha bisogno la comunità o quale problema ha (chiedi all’oracolo in caso di dubbio). "
    "Se decidi di aiutarla, fai un Giuramento di Ferro con +1.\n"
    "Ognuno può concentrarsi su una delle azioni di recupero scelte e tirare di nuovo con +Cuore "
    "(aggiungi +1 se condividi un legame). Con un successo forte ottieni +2 extra, con un successo debole +1 extra. "
    "Con un fallimento perdi tutti i benefici di quell’azione."
)
_DUELLO = (
    "\n• Concedi il primo colpo: l’avversario ha l’iniziativa.\n"
    "• Rinuncia alle protezioni: ignora armatura e scudo, e il nemico infligge +1 danno.\n"
    "• Rinuncia alle armi: infliggi 1 danno.\n• Ferisciti: Sopporta il Danno (1 danno).\n"
    "• Fino alla morte: il duello deve concludersi con una morte."
)
_DOMANDA_DUELLO = (
    "\nRisolvi il duello con le mosse. Se vinci, puoi avanzare una richiesta legittima, e l’avversario "
    "deve soddisfarla o perdere onore e posizione. Se rifiuti la sfida, ti arrendi o perdi, sarà lui a chiederti qualcosa."
)
_FINE_SCONTRO = (
    " Il nemico muore, è fuori combattimento, fugge o si arrende secondo la situazione e il tuo intento "
    "(chiedi all’oracolo in caso di dubbio)."
)

# Ordine: successo forte, successo debole, fallimento.
ESITI_MOSSE = {
    "face_danger": (
        "Riesci. Ottieni +1 Slancio.",
        "Riesci, ma devi scegliere un costo.",
        "Fallisci o un imprevisto compromette il tuo progresso. Paga il prezzo.",
    ),
    "secure_an_advantage": (
        "Ottieni un vantaggio. Scegli: effettua subito un’altra mossa con +1 (esclusi i tiri di progresso), oppure ottieni +2 Slancio.",
        "Il vantaggio dura poco. Ottieni +1 Slancio.",
        "Fallisci o le tue supposizioni ti tradiscono. Paga il prezzo.",
    ),
    "gather_information": (
        "Scopri qualcosa di utile e concreto. La strada o l’azione necessaria per progredire diventa chiara. Immagina cosa apprendi (chiedi all’oracolo in caso di dubbio). Ottieni +2 Slancio.",
        "La scoperta complica la missione o introduce un nuovo pericolo. Immagina cosa apprendi (chiedi all’oracolo in caso di dubbio). Ottieni +1 Slancio.",
        "La ricerca porta alla luce una grave minaccia o una verità sgradita che compromette la missione. Paga il prezzo.",
    ),
    "heal": (
        "Le cure aiutano. Puoi rimuovere Ferito da te o dall’alleato che stai curando. Poi ottieni o assegna fino a +2 Salute.",
        "Le cure aiutano, ma perdi 1 Provviste o 1 Slancio, a tua scelta. Puoi rimuovere Ferito da te o dall’alleato che stai curando. Poi ottieni o assegna fino a +2 Salute.",
        "Le cure sono inefficaci. Paga il prezzo.",
    ),
    "resupply": (
        "Rafforzi le tue risorse. Ottieni +2 Provviste.",
        "Ottieni fino a +2 Provviste e perdi 1 Slancio per ogni punto di Provviste ottenuto.",
        "Non trovi nulla di utile. Paga il prezzo.",
    ),
    "make_camp": ("Tu e i tuoi alleati scegliete due opzioni ciascuno." + _RIPOSO,
                  "Tu e i tuoi alleati scegliete un’opzione ciascuno." + _RIPOSO,
                  "Non trovi ristoro. Paga il prezzo."),
    "undertake_a_journey": (
        "Raggiungi una tappa. Se ti è ignota, immaginala (chiedi all’oracolo in caso di dubbio). Scegli se segnare progresso, oppure segnare progresso e ottenere +1 Slancio al costo di −1 Provviste.",
        "Raggiungi una tappa e segni progresso, ma perdi 1 Provviste.",
        "Un evento pericoloso ostacola il viaggio. Paga il prezzo.",
    ),
    "reach_your_destination": (
        "Alla destinazione trovi una situazione favorevole. Scegli se fare subito un’altra mossa con +1 (esclusi i tiri di progresso) oppure ottenere +1 Slancio.",
        "Arrivi, ma affronti un pericolo o una complicazione imprevisti. Immagina cosa trovi (chiedi all’oracolo in caso di dubbio).",
        "Ti perdi, il tuo obiettivo sfuma o qualcuno ti ha ingannato sulla destinazione. Se il viaggio continua, conserva una sola casella di progresso piena e aumenta il grado di uno, fino a Epico.",
    ),
    "compel": (
        "Fanno ciò che vuoi o condividono ciò che sanno. Ottieni +1 Slancio. Se sfrutti lo scambio per fare la mossa «Raccogli Informazioni», effettua subito la mossa con +1.",
        "Fanno ciò che vuoi o condividono ciò che sanno, ma chiedono qualcosa in cambio. Immagina cosa (chiedi all’oracolo in caso di dubbio). Ottieni +1 Slancio. Se sfrutti lo scambio per fare la mossa «Raccogli Informazioni», effettua subito la mossa con +1.",
        "Rifiutano o pongono una condizione molto onerosa. Paga il prezzo.",
    ),
    "sojourn": ("Tu e i tuoi alleati scegliete due opzioni ciascuno." + _SOGGIORNO,
                "Tu e i tuoi alleati scegliete un’opzione ciascuno." + _SOGGIORNO,
                "Qui non trovi aiuto. Paga il prezzo."),
    "draw_the_circle": (
        "Ottieni +1 Slancio. Puoi anche scegliere fino a tre vanterie e ottenere +1 Slancio per ciascuna." + _DUELLO + _DOMANDA_DUELLO,
        "Puoi scegliere una condizione di sfida in cambio di +1 Slancio." + _DUELLO + _DOMANDA_DUELLO,
        "Cominci il duello in svantaggio. Il nemico ha l’iniziativa. Paga il prezzo." + _DOMANDA_DUELLO,
    ),
    "forge_a_bond": (
        "Annota il legame, segna una spunta sulla traccia dei legami e scegli +1 Spirito o +2 Slancio.",
        "Prima ti chiedono qualcosa. Immagina cosa (chiedi all’oracolo in caso di dubbio), fallo o fai un Giuramento di Ferro, poi segna il legame. Se rifiuti o fallisci, paga il prezzo.",
        "Ti respingono. Paga il prezzo.",
    ),
    "test_your_bond": (
        "La prova rafforza il legame. Scegli +1 Spirito o +2 Slancio.",
        "Il legame è fragile e devi dimostrare la tua lealtà. Immagina la richiesta (chiedi all’oracolo in caso di dubbio), soddisfala o fai un Giuramento di Ferro. Se rifiuti o fallisci, cancella il legame e paga il prezzo.",
        "Cancella il legame e paga il prezzo.",
    ),
    "write_your_epilogue": (
        "Le cose vanno come speravi.",
        "La vita prende una piega imprevista, forse anche favorevole. Trascorri i tuoi giorni con qualcuno o in un luogo inatteso. Immaginalo (chiedi all’oracolo in caso di dubbio).",
        "I tuoi timori si avverano.",
    ),
    "enter_the_fray": (
        "Ottieni +2 Slancio e hai l’iniziativa.",
        "Scegli se rafforzare la tua posizione con +2 Slancio o prendere l’iniziativa.",
        "Inizi a combattere in svantaggio. Paga il prezzo. Il nemico ha l’iniziativa.",
    ),
    "strike": (
        "Infliggi +1 danno e mantieni l’iniziativa.",
        "Infliggi il tuo danno e perdi l’iniziativa.",
        "Il tuo attacco fallisce. Paga il prezzo. Il nemico ha l’iniziativa.",
    ),
    "clash": (
        "Infliggi il tuo danno e ottieni l’iniziativa. Scegli se ottenere +1 Slancio o infliggere +1 danno.",
        "Infliggi il tuo danno, poi paga il prezzo. Il nemico ha l’iniziativa.",
        "Il nemico ha la meglio. Paga il prezzo. Il nemico ha l’iniziativa.",
    ),
    "end_the_fight": (
        "Il nemico non combatte più." + _FINE_SCONTRO,
        "Il nemico non combatte più, ma scegli un costo:\n• Sopporta il Danno.\n• Sopporta lo Stress.\n"
        "• Compare una minaccia o un nemico, o peggiora un pericolo esistente.\n"
        "• Qualcosa di valore va distrutto o perduto, oppure una persona importante paga il prezzo.\n"
        "• Un obiettivo diventa irraggiungibile.\n• Qualcuno giura vendetta contro di te." + _FINE_SCONTRO,
        "Hai perso lo scontro. Paga il prezzo.",
    ),
    "battle": (
        "Raggiungi il tuo obiettivo senza condizioni. Ottieni +2 Slancio.",
        "Raggiungi il tuo obiettivo a un costo. Paga il prezzo.",
        "Sei sconfitto e perdi il tuo obiettivo. Paga il prezzo.",
    ),
    "endure_harm": (
        "Scegli se ottenere +1 Slancio o, se hai più di 0 Salute, perdere 1 Slancio in cambio di +1 Salute.",
        "Resisti e prosegui.",
        "Perdi anche 1 Slancio. A 0 Salute, segna Ferito o Mutilato se disponibile, oppure tira sulla tabella Sopporta il Danno.",
    ),
    "face_death": (
        "La morte ti respinge nel mondo dei mortali.",
        "Scegli se morire compiendo prima un nobile sacrificio, oppure se accettare ciò che la morte chiede in cambio della tua vita. "
        "Nel secondo caso immagina la richiesta (chiedi all’oracolo in caso di dubbio) e fai un Giuramento di Ferro Spaventoso o Estremo. "
        "Se rifiuti o fallisci il tiro del giuramento, muori. Altrimenti torni tra i vivi e segni Maledetto, che puoi rimuovere solo completando la missione.",
        "Muori.",
    ),
    "companion_endure_harm": (
        "Il compagno si riprende. Dagli +1 Salute.",
        "Il compagno è malconcio. Se ha 0 Salute, non può aiutarti finché non ne recupera almeno 1.",
        "Perdi anche 1 Slancio. A 0 Salute il compagno è gravemente ferito e fuori combattimento. Senza aiuto muore entro un’ora o due. "
        "Con un 1 sul dado azione e il compagno a 0 Salute, muore subito. Ottieni 1 XP per ogni abilità attiva del vantaggio e rimuovilo.",
    ),
    "endure_stress": (
        "Scegli se ottenere +1 Slancio o, se hai più di 0 Spirito, perdere 1 Slancio in cambio di +1 Spirito.",
        "Resisti e prosegui.",
        "Perdi anche 1 Slancio. A 0 Spirito, segna Sconvolto o Corrotto se disponibile, oppure tira sulla tabella Sopporta lo Stress.",
    ),
    "face_desolation": (
        "Resisti e prosegui.",
        "Scegli se cedere, compiendo prima un nobile sacrificio, oppure affrontare un futuro terribile che hai intravisto. "
        "Nel secondo caso immagina la visione (chiedi all’oracolo in caso di dubbio) e fai un Giuramento di Ferro Spaventoso o Estremo per impedirla. "
        "Se rifiuti o fallisci il tiro del giuramento, sei perduto. Altrimenti torni in te e segni Tormentato, rimovibile solo completando la missione.",
        "Cedi alla disperazione o all’orrore e sei perduto.",
    ),
    "swear_an_iron_vow": (
        "Ritrovi il coraggio e sai come procedere (chiedi all’oracolo in caso di dubbio). Ottieni +2 Slancio.",
        "Sei determinato, ma cominci con più domande che risposte. Ottieni +1 Slancio e immagina come trovare una pista.",
        "Un ostacolo importante ti impedisce di cominciare. Immaginalo (chiedi all’oracolo in caso di dubbio). Scegli se perdere 2 Slancio e affrontarlo oppure abbandonare il giuramento.",
    ),
    "fulfill_your_vow": (
        "La missione è compiuta. Ottieni XP in base al grado: Preoccupante 1, Pericoloso 2, Spaventoso 3, Estremo 4, Epico 5.",
        "Resta qualcosa da fare o scopri la verità sulla missione. Immagina cosa scopri (chiedi all’oracolo in caso di dubbio). "
        "Ottieni XP in base al grado: Preoccupante 0, Pericoloso 1, Spaventoso 2, Estremo 3, Epico 4. Puoi fare un nuovo giuramento per rimediare, con +1 al tiro.",
        "La missione va in fumo. Immagina cosa accade (chiedi all’oracolo in caso di dubbio) e scegli. "
        "Se rinnovi l’impegno, conserva una sola casella di progresso piena e aumenta il grado di uno, fino a Epico. Altrimenti abbandona il giuramento.",
    ),
}
