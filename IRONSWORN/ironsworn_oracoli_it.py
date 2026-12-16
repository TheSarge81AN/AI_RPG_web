"""Tabelle italiane di Ironsworn Classic di Shawn Tomkin (CC BY 4.0).

Le voci seguono l'ordine delle righe di Datasworn. Per le tabelle incluse nello
SRD si usa la traduzione italiana 1.1, con lievi ritocchi redazionali.
"""

NOMI_ORACOLI = {
    "action_and_theme/action": "Azione", "action_and_theme/theme": "Tema",
    "character/role": "Ruolo del personaggio", "character/goal": "Obiettivo del personaggio",
    "character/descriptor": "Tratto del personaggio", "moves/endure_harm": "Sopporta il Danno",
    "moves/endure_stress": "Sopporta lo Stress", "moves/pay_the_price": "Paga il Prezzo",
    "name/elf": "Nomi elfici", "place/region": "Regione", "place/location": "Luogo",
    "place/coastal_waters_location": "Luogo in acque costiere", "place/descriptor": "Tratto del luogo",
    "settlement/trouble": "Guai dell’insediamento", "settlement/name": "Nome dell’insediamento",
    "turning_point/combat_action": "Azione di combattimento",
    "turning_point/mystic_backlash": "Contraccolpo mistico",
    "turning_point/major_plot_twist": "Colpo di scena", "turning_point/challenge_rank": "Grado della sfida",
}

_RIGHE = {
    "action_and_theme/action": """
    Tramare | Scontrarsi | Indebolire | Iniziare a | Creare | Giurare | Vendicare | Sorvegliare | Sconfiggere | Controllare |
    Rompere | Rischiare | Arrendersi | Ispezionare | Razziare | Evadere | Assaltare | Deviare | Minacciare | Attaccare |
    Lasciare | Preservare | Manipolare | Rimuovere | Eliminare | Ritirare | Abbandonare | Investigare | Trattenere | Concentrarsi |
    Scoprire | Infrangere | Aiutare | Sostenere | Vacillare | Reprimere | Cacciare | Condividere | Distruggere | Evitare |
    Rifiutare | Chiedere | Esplorare | Potenziare | Afferrare | Piangere un lutto | Rivelare | Raccogliere | Sfidare | Trasformare |
    Perseverare | Servire | Cominciare | Muovere | Coordinare | Resistere | Aspettare | Impressionare | Prendere | Opporre |
    Catturare | Soverchiare | Sfidare | Acquisire | Proteggere | Finire | Rinforzare | Ripristinare | Progredire | Comandare |
    Rifiutare | Trovare | Consegnare | Nascondere | Fortificare | Tradire | Assicurare | Arrivare | Influire | Cambiare |
    Difendere | Dibattere | Supportare | Seguire | Costruire | Localizzare | Sopportare | Rilasciare | Perdere | Ridurre |
    Aggravare | Distrarre | Viaggiare | Scortare | Imparare | Comunicare | Abbandonare | Cercare | Caricare | Evocare
    """,
    "action_and_theme/theme": """
    Rischio | Abilità | Prezzo | Alleato | Battaglia | Sicurezza | Sopravvivenza | Arma | Ferita | Rifugio |
    Leader | Paura | Tempo | Dovere | Segreto | Innocenza | Fama | Direzione | Morte | Onore |
    Lavoro | Soluzione | Strumento | Equilibrio | Amore | Barriera | Creazione | Decadimento | Commercio | Legame |
    Speranza | Superstizione | Pace | Inganno | Storia | Mondo | Giuramento | Protezione | Natura | Opinione |
    Fardello | Vendetta | Opportunità | Fazione | Pericolo | Corruzione | Libertà | Debito | Odio | Possesso |
    Straniero | Passaggio | Terra | Creatura | Malattia | Vantaggio | Sangue | Lingua | Voce | Debolezza |
    Avidità | Famiglia | Risorsa | Struttura | Sogno | Comunità | Guerra | Presagio | Premio | Destino |
    Slancio | Potere | Memoria | Rovina | Misticismo | Rivale | Problema | Idea | Vendetta | Salute |
    Compagnia | Avversario | Religione | Spirito | Fame | Desolazione | Forza | Conoscenza | Verità | Missione |
    Orgoglio | Perdita | Legge | Sentiero | Avvertimento | Relazione | Ricchezza | Casa | Strategia | Provviste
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
    Il danno è mortale. Affronta la Morte. |
    Stai morendo. Devi Guarire in un’ora o due, o Affrontare la Morte. |
    Sei svenuto e fuori dall’azione. Se vieni lasciato stare, rinvieni in un’ora o due. Se sei vulnerabile a un nemico non incline a mostrare pietà, Affronta la Morte. |
    Stai barcollando e combattendo per restare cosciente. Se ti impegni in qualsiasi attività vigorosa (come correre o combattere) prima di fare una pausa per qualche minuto, tira ancora su questa tabella (prima di risolvere le altre mosse). |
    Sei distrutto ma ancora in piedi.
    """,
    "moves/endure_stress": """
    Sei sopraffatto. Affronta la Desolazione. |
    Ti arrendi. Rinuncia al tuo Giuramento (se possibile, uno rilevante alla tua crisi attuale). |
    Cedi a una paura o a una compulsione, e agisci contro i tuoi migliori istinti. |
    Perseveri.
    """,
    "moves/pay_the_price": """
    Tira ancora e applica quel risultato ma rendilo peggiore. Se tiri questo risultato di nuovo, pensa a qualcosa di orribile che cambi il corso della tua missione (Chiedi all'Oracolo se non sei sicuro) e fallo succedere. |
    Una persona o comunità di cui ti fidi perde fede in te, o agisce contro di te. |
    Una persona o comunità a cui tieni è esposta al pericolo. |
    Vieni separato da qualcosa o qualcuno. |
    La tua azione ha un effetto involontario. |
    Qualcosa di valore è perduto o distrutto. |
    La situazione corrente peggiora. |
    Un nuovo pericolo o nemico viene rivelato. |
    Provoca un ritardo o ti mette in svantaggio. |
    È dannoso. |
    È stressante. |
    Uno sviluppo sorprendente complica la tua missione. |
    Spreca risorse. |
    Ti costringe ad agire contro le tue migliori intenzioni. |
    Un amico, compagno, o alleato è messo in pericolo (o tu, se sei solo). |
    Tira altre due volte su questa tabella. Entrambi i risultati si verificano. Se sono lo stesso risultato, rendilo peggiore.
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
    Costringere a una resa. |
    Coordinarsi con gli alleati. |
    Raccogliere rinforzi. |
    Afferrare qualcosa o qualcuno. |
    Suscitare una risposta avventata. |
    Intimidire o spaventare. |
    Rivelare una sorprendente verità. |
    Sposta l’attenzione verso qualcuno o qualcos’altro. |
    Distruggere qualcosa, o renderla inutile. |
    Intraprendere un’azione decisiva. |
    Rinforzare le difese. |
    Preparare un’azione. |
    Usare il terreno per ottenere vantaggio. |
    Sfruttare il vantaggio di un’arma o un’abilità. |
    Creare un’opportunità. |
    Attaccare con precisione. |
    Attaccare con potenza. |
    Intraprendere un’azione completamente inaspettata.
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
    Era tutto un diversivo. |
    Viene rivelato un segreto oscuro. |
    Scatta una trappola. |
    Un’ipotesi si rivela falsa. |
    Un’alleanza segreta si rivela. |
    Le tue azioni beneficiano un avversario. |
    Qualcuno ritorna inaspettatamente. |
    Un nemico più pericoloso si rivela. |
    Tu e un avversario condividete un obiettivo. |
    Una vera identità si rivela. |
    Vieni tradito da qualcuno di cui ti fidavi. |
    Sei arrivato troppo tardi. |
    Il vero avversario si rivela. |
    L’avversario ottiene nuovi alleati. |
    Compare un nuovo pericolo. |
    Qualcuno o qualcosa sparisce. |
    Si rivela la verità su una relazione. |
    Due situazioni apparentemente scorrelate si dimostrano essere connesse. |
    Si rivelano poteri o abilità inaspettati. |
    Tira altre due volte su questa tabella. Entrambi i risultati si verificano. Se sono lo stesso risultato, rendilo più drammatico.
    """,
    "turning_point/challenge_rank": "Preoccupante | Pericoloso | Spaventoso | Estremo | Epico",
}

RIGHE_ORACOLI = {chiave: tuple(voce.strip() for voce in testo.split("|")) for chiave, testo in _RIGHE.items()}
