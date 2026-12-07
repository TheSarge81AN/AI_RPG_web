"""Tabelle italiane di Ironsworn Classic di Shawn Tomkin (CC BY 4.0).

Le voci seguono l'ordine delle righe di Datasworn. I nomi propri elfici
restano quelli del regolamento.
"""

NOMI_ORACOLI = {
    "action_and_theme/action": "Azione", "action_and_theme/theme": "Tema",
    "character/role": "Ruolo del personaggio", "character/goal": "Obiettivo del personaggio",
    "character/descriptor": "Tratto del personaggio", "moves/endure_harm": "Resistere al danno",
    "moves/endure_stress": "Resistere allo stress", "moves/pay_the_price": "Pagare il prezzo",
    "name/elf": "Nomi elfici", "place/region": "Regione", "place/location": "Luogo",
    "place/coastal_waters_location": "Luogo in acque costiere", "place/descriptor": "Tratto del luogo",
    "settlement/trouble": "Guai dell’insediamento", "settlement/name": "Nome dell’insediamento",
    "turning_point/combat_action": "Azione di combattimento",
    "turning_point/mystic_backlash": "Contraccolpo mistico",
    "turning_point/major_plot_twist": "Colpo di scena", "turning_point/challenge_rank": "Rango della sfida",
}

_RIGHE = {
    "action_and_theme/action": """
    Tramare | Scontrarsi | Indebolire | Dare avvio | Creare | Giurare | Vendicare | Sorvegliare | Sconfiggere | Controllare |
    Spezzare | Rischiare | Arrendersi | Ispezionare | Razziare | Eludere | Assaltare | Deviare | Minacciare | Attaccare |
    Lasciare | Preservare | Manipolare | Rimuovere | Eliminare | Ritirarsi | Abbandonare | Investigare | Trattenere | Concentrarsi |
    Scoprire | Fare breccia | Aiutare | Sostenere un principio | Vacillare | Reprimere | Cacciare | Condividere | Distruggere | Evitare |
    Respingere | Esigere | Esplorare | Puntellare | Impadronirsi | Piangere una perdita | Rivelare | Raccogliere | Sfidare l’autorità | Trasformare |
    Perseverare | Servire | Iniziare | Muoversi | Coordinare | Resistere | Attendere | Impressionare | Prendere | Opporsi |
    Catturare | Sopraffare | Lanciare una sfida | Acquisire | Proteggere | Concludere | Rafforzare | Ripristinare | Avanzare | Comandare |
    Rifiutare | Trovare | Consegnare | Nascondere | Fortificare | Tradire | Mettere al sicuro | Arrivare | Influire | Cambiare |
    Difendere | Discutere | Appoggiare | Seguire | Costruire | Localizzare | Sopportare | Liberare | Perdere | Ridurre |
    Alimentare lo scontro | Distrarre | Viaggiare | Scortare | Imparare | Comunicare | Partire | Cercare | Caricare | Evocare
    """,
    "action_and_theme/theme": """
    Rischio | Abilità | Prezzo | Alleato | Battaglia | Sicurezza | Sopravvivenza | Arma | Ferita | Riparo |
    Capo | Paura | Tempo | Dovere | Segreto | Innocenza | Reputazione | Direzione | Morte | Onore |
    Lavoro | Soluzione | Strumento | Equilibrio | Amore | Barriera | Creazione | Decadenza | Commercio | Legame |
    Speranza | Superstizione | Pace | Inganno | Storia | Mondo | Giuramento | Protezione | Natura | Opinione |
    Fardello | Vendetta | Opportunità | Fazione | Pericolo | Corruzione | Libertà | Debito | Odio | Possesso |
    Straniero | Passaggio | Terra | Creatura | Malattia | Vantaggio | Sangue | Lingua | Diceria | Debolezza |
    Avidità | Famiglia | Risorsa | Struttura | Sogno | Comunità | Guerra | Presagio | Premio | Destino |
    Slancio | Potere | Memoria | Rovina | Misticismo | Rivale | Problema | Idea | Rivalsa | Salute |
    Fratellanza | Nemico | Religione | Spirito | Fama | Desolazione | Forza | Sapere | Verità | Missione |
    Orgoglio | Perdita | Legge | Sentiero | Avvertimento | Relazione | Ricchezza | Casa | Strategia | Scorte
    """,
    "character/role": """
    Criminale | Guaritore | Bandito | Guida | Artista di spettacolo | Minatore | Mercenario | Esiliato | Vagabondo | Boscaiolo |
    Viaggiatore | Mistico | Sacerdote | Marinaio | Pellegrino | Ladro | Avventuriero | Raccoglitore | Capo | Guardia |
    Artigiano | Esploratore | Pastore | Pescatore | Guerriero | Cacciatore | Predone | Mercante | Contadino | Ruolo insolito
    """,
    "character/goal": """
    Procurarsi un oggetto | Stringere un accordo | Costruire una relazione | Sabotare una relazione | Cercare la verità |
    Saldare un debito | Smentire una falsità | Danneggiare un rivale | Curare un male | Trovare una persona |
    Trovare casa | Impadronirsi del potere | Ricucire una relazione | Fabbricare un oggetto | Raggiungere un luogo |
    Procurarsi provviste | Ribellarsi al potere | Riscuotere un debito | Custodire un segreto | Diffondere la propria fede |
    Arricchirsi | Proteggere una persona | Difendere lo stato delle cose | Migliorare la propria posizione | Difendere un luogo |
    Vendicare un torto | Compiere un dovere | Acquisire conoscenze | Dimostrare il proprio valore | Redimersi |
    Sfuggire a qualcosa | Risolvere una disputa | Tira due volte
    """,
    "character/descriptor": """
    Stoico | Affascinante | Passivo | Distaccato | Affettuoso | Generoso | Compiaciuto | Armato | Intelligente | Coraggioso |
    Brutto | Socievole | Condannato | Introdotto | Audace | Geloso | Furioso | Attivo | Sospettoso | Ostile |
    Insensibile | Affermato | Talentuoso | Esperto | Bugiardo | Ambizioso | Aggressivo | Presuntuoso | Orgoglioso | Severo |
    Dipendente | Diffidente | Forte | Perspicace | Pericoloso | Eccentrico | Allegro | Sfigurato | Intollerante | Abile |
    Avaro | Timido | Indelicato | Selvaggio | Amareggiato | Furbo | Pentito | Gentile | Seducente | Inconsapevole |
    Critico | Prudente | Intraprendente | Esausto | Ferito | Ansioso | Potente | Atletico | Motivato | Crudele |
    Silenzioso | Onesto | Famigerato | Morente | Solitario | Artistico | Disabile | Confuso | Manipolatore | Rilassato |
    Furtivo | Sicuro di sé | Debole | Amichevole | Saggio | Influente | Giovane | Avventuroso | Oppresso | Vendicativo |
    Collaborativo | Corazzato | Apatico | Determinato | Leale | Malato | Religioso | Egoista | Anziano | Fervente |
    Violento | Cordiale | Irascibile | Testardo | Incompetente | Avido | Codardo | Ossessionato | Sconsiderato | Legato a un giuramento di ferro
    """,
    "moves/endure_harm": """
    La ferita è mortale. Affronta la morte. |
    Stai morendo. Devi essere curato entro un’ora o due, oppure Affrontare la morte. |
    Perdi i sensi e sei fuori combattimento. Se ti lasciano in pace, riprendi i sensi entro un’ora o due. Se sei alla mercé di un nemico spietato, Affronta la morte. |
    Barcolli e fatichi a restare cosciente. Se corri, combatti o compi un altro sforzo prima di riposare qualche minuto, ritira su questa tabella prima di risolvere la mossa. |
    Sei malconcio, ma ancora in piedi.
    """,
    "moves/endure_stress": """
    Sei sopraffatto. Affronta la desolazione. |
    Ti arrendi. Abbandona un giuramento, possibilmente legato alla crisi che stai attraversando. |
    Cedi a una paura o a una compulsione e agisci contro il tuo buon senso. |
    Perseveri.
    """,
    "moves/pay_the_price": """
    Ritira e applica il nuovo esito aggravandolo. Se ottieni di nuovo questo risultato, immagina un evento terribile che cambi il corso della missione, chiedi all’oracolo in caso di dubbio e fallo accadere. |
    Una persona o comunità di cui ti fidavi perde fiducia in te o agisce contro di te. |
    Una persona o comunità a cui tieni è esposta a un pericolo. |
    Vieni separato da qualcosa o qualcuno. |
    La tua azione produce un effetto involontario. |
    Qualcosa di valore va perduto o distrutto. |
    La situazione peggiora. |
    Si rivela un nuovo pericolo o nemico. |
    Si verifica un ritardo o finisci in svantaggio. |
    Subisci un danno. |
    Subisci stress. |
    Uno sviluppo inatteso complica la missione. |
    Sprechi risorse. |
    Sei costretto ad agire contro le tue migliori intenzioni. |
    Un amico, compagno o alleato è in pericolo. Se sei solo, lo sei tu. |
    Tira altre due volte su questa tabella. Applica entrambi gli esiti. Se coincidono, aggravali.
    """,
    "place/region": """
    Isole Barriera | Costa Frastagliata | Terre Selvagge Profonde | Terre Allagate | Rifugi |
    Entroterra | Colline Tempestose | Montagne Velate | Lande Spezzate | Altrove
    """,
    "place/location": """
    Nascondiglio | Rovina | Miniera | Desolazione | Sito mistico | Sentiero | Avamposto | Muro | Campo di battaglia | Tugurio |
    Sorgente | Tana | Forte | Ponte | Accampamento | Tumulo o tomba | Carovana | Cascata | Grotta | Palude |
    Acquitrino | Gola | Strada | Albero | Stagno | Campi | Pantano | Podere | Rapide | Valico |
    Pista | Radura | Pianura | Crinale | Rupe | Bosco sacro | Villaggio | Brughiera | Boscaglia | Guado |
    Valle | Baia o fiordo | Colline pedemontane | Lago | Fiume | Foresta | Costa | Collina | Montagna | Bosco | Anomalia
    """,
    "place/coastal_waters_location": """
    Flotta | Distesa di sargassi | Detriti galleggianti | Sito mistico | Tana | Relitto | Porto | Nave o barca |
    Scogli | Fiordo | Estuario | Cala | Baia | Ghiaccio | Isola | Mare aperto | Anomalia
    """,
    "place/descriptor": """
    Elevato | Remoto | Esposto | Piccolo | Spezzato | Variegato | Accidentato | Buio | Ombroso | Conteso |
    Cupo | Selvaggio | Fertile | Bloccato | Antico | Pericoloso | Nascosto | Occupato | Ricco | Grande |
    Selvatico | Difeso | Inaridito | Mistico | Inaccessibile | Protetto | Abbandonato | Ampio | Malsano | Morto |
    In rovina | Sterile | Freddo | Devastato | Basso | Bello | Abbondante | Rigoglioso | Inondato | Vuoto |
    Strano | Corrotto | Pacifico | Dimenticato | Sconfinato | Abitato | Denso | Civilizzato | Desolato | Isolato
    """,
    "settlement/trouble": """
    Forestieri respinti | Scoperta pericolosa | Presagi terribili | Disastro naturale | Vecchie ferite riaperte |
    Un oggetto importante è perduto | Qualcuno è stato catturato | Fenomeno misterioso | Rivolta contro un capo | Esiliato in cerca di vendetta |
    Insediamento rivale | La natura si ribella | Qualcuno è scomparso | La produzione si ferma | Omicidi misteriosi |
    Un debito giunge a scadenza | Governo ingiusto | Incidente disastroso | In combutta col nemico | I predoni si accaniscono sui deboli |
    Passato maledetto | Un innocente è accusato | Corruzione da magia oscura | Isolato dal maltempo | Scarseggiano le provviste |
    Malattia fuori controllo | Gli alleati diventano nemici | Attacco imminente | Carovana perduta | Rivelato un oscuro segreto |
    Spedizione urgente | Un capo cade | Famiglie in conflitto | Guida incompetente | Irresponsabile sete di guerra |
    Bestia a caccia | Tradimento dall’interno | Tregua infranta | Spirito furioso | Conflitto con i Primogeniti |
    Via commerciale bloccata | Presi tra due fuochi | Uno straniero semina discordia | Evento importante minacciato | Tradizione pericolosa | Tira due volte
    """,
    "settlement/name": """
    Un elemento del paesaggio. Immagina quale. Che cosa lo rende insolito o riconoscibile? |
    Una costruzione. Di che cosa si tratta? Perché è importante per la storia del villaggio? |
    Una creatura. Perché la gente l’ha scelta come totem? Come la rappresenta nell’arte o nei rituali? |
    Un evento storico. Che cos’è successo qui? Quale luogo o usanza lo ricorda? |
    Una parola in una lingua del Vecchio Mondo. A quale cultura appartiene? Che cosa significa? |
    Una stagione o un aspetto dell’ambiente. Come influisce il clima sul villaggio? |
    Qualcos’altro.
    """,
    "turning_point/combat_action": """
    Costringe alla resa. | Si coordina con gli alleati. | Raduna rinforzi. | Si impadronisce di qualcosa o qualcuno. |
    Provoca una reazione avventata. | Intimidisce o spaventa. | Rivela una verità sorprendente. | Sposta l’attenzione altrove. |
    Distrugge qualcosa o lo rende inutilizzabile. | Compie un’azione decisiva. | Rafforza le difese. | Si prepara ad agire. |
    Sfrutta il terreno per ottenere un vantaggio. | Sfrutta un’arma o un’abilità. | Crea un’opportunità. |
    Attacca con precisione. | Attacca con forza. | Compie un gesto del tutto inatteso.
    """,
    "turning_point/mystic_backlash": """
    Il rituale ha l’effetto opposto. | Perdi le forze. | Il rituale danneggia un amico, alleato o compagno. |
    Distruggi un oggetto importante. | Evochi involontariamente un orrore. | Crolli in un sonno agitato. |
    Un tormento fisico ti lascia un segno. | Voci spettrali sussurrano oscuri presagi. |
    Ti perdi nelle ombre e riemergi altrove senza ricordare come ci sei arrivato. | Metti in allarme qualcuno o qualcosa. |
    Non sei in te e agisci contro un amico, alleato o compagno. | Turbi o danneggi ciò che ti circonda, con possibili conseguenze nocive. |
    Sprechi risorse. | Perdi un senso per diverse ore. | Perdi il contatto con la magia per circa un giorno e non puoi celebrare rituali. |
    Il rituale ha un effetto inatteso e problematico sul bersaglio. | Il rituale rivela una verità sorprendente e inquietante. |
    Poteri oscuri ti tentano. | Hai una visione inquietante del futuro. |
    Non puoi ripetere questo rituale finché non trovi un componente importante. | Sviluppi una strana paura o compulsione. |
    Il rituale rende alcune creature strane o aggressive. | Un’apparizione del tuo passato ti tormenta. |
    Ti colpisce una malattia improvvisa. | Tira altre due volte su questa tabella. Applica entrambi gli esiti. Se coincidono, aggravali.
    """,
    "turning_point/major_plot_twist": """
    Era tutto un diversivo. | Si rivela un oscuro segreto. | Scatta una trappola. | Una supposizione si rivela falsa. |
    Si scopre un’alleanza segreta. | Le tue azioni avvantaggiano un nemico. | Qualcuno torna inaspettatamente. |
    Si rivela un nemico più pericoloso. | Tu e un nemico condividete un obiettivo. | Emerge una vera identità. |
    Ti tradisce qualcuno di cui ti fidavi. | Arrivi troppo tardi. | Si rivela il vero nemico. | Il nemico trova nuovi alleati. |
    Compare un nuovo pericolo. | Qualcuno o qualcosa scompare. | Si rivela la verità su una relazione. |
    Due situazioni apparentemente scollegate risultano connesse. | Emergono poteri o capacità inattesi. |
    Tira altre due volte su questa tabella. Applica entrambi gli esiti. Se coincidono, rendili più drammatici.
    """,
    "turning_point/challenge_rank": "Problematico | Pericoloso | Formidabile | Estremo | Epico",
}

RIGHE_ORACOLI = {chiave: tuple(voce.strip() for voce in testo.split("|")) for chiave, testo in _RIGHE.items()}
