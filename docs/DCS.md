# Comandi RFS nel Dante Control System

Analisi aggiornata con gli HTML e le immagini esportati tramite PRINT di
LabVIEW, sotto LAB GUI/exports. Nessun VI e stato eseguito e nessun comando
e stato inviato. Per sendCommand1To3_eth.vi e TCP_DCS_query.vi sono disponibili
connector pane, front panel e i due case No Error/Error. Nei diagrammi visibili
non ci sono altre Case Structure o sequenze annidate: non emergono frame mancanti.
Sono inoltre disponibili RF_Accumulator (eventi e varianti delle strutture),
ResetRFS_2.0, RF_Off_RFS e highLowCmdPar. Per i rami descritti sotto sono
visibili i case alternativi; non emergono omissioni dovute alla stampa.
Questo non equivale ad avere il diagramma di ogni subVI chiamato.

## Servizi trovati

- SETT: compare nei rami di impostazione numerica del pannello e del dialogo.
- SWTC: compare con suffissi ,ON e ,OFF nei controlli digitali e nelle sequenze.
- TUNE: compare nel pannello principale associato ai campi service/parameters
  e alla costante 100000. Funzione e unita del parametro da verificare.

START, SENDCMD e WAIT sono anche eventi interni della GUI: non vanno assunti
come verbi del protocollo inviato al Devil. I nomi dei VI writeRF_* indicano
anche aggiornamenti degli indicatori del pannello, non necessariamente scritture
hardware; il punto comune di trasmissione e sendCommandCombo.vi.

## Accumulatore: impostazioni numeriche

Le 10 impostazioni del DACDynArray del PDF sono:

| Canale | Funzione descritta nel dataset/pannello |
|---|---|
| AbsPhsR | Riferimento fase assoluta |
| PhsFdbkR | Riferimento feedback di fase |
| RFLevRef | Riferimento livello RF |
| AGCGain | Guadagno AGC |
| PhsLpGn | Guadagno loop di fase |
| PhsWndwP | Una delle due soglie della finestra di fase cavita |
| PhsWndwM | Altra soglia della finestra di fase cavita |
| RFLvRefA | Riferimento livello del loop di ampiezza |
| TnrPhsSh | Phase shifter del tuner |
| ZMdFdbkP | Riferimento feedback modo zero |

Famiglia verificata SETT. Il PDF attribuisce descrizioni centro/larghezza a
PhsWndwP/M, ma il pannello usa highLowCmdPar.vi, FindHigLowIndex.vi e
CenterWidhtCalc2.0.vi: non trattare centro e larghezza come scritture dirette
indipendenti ai due canali. highLowCmdPar usa center, width, K, V offset,
metadati statici min/max e restituisce parameterHigh e parameterLow.
Il diagramma highLowCmdPard.png permette di ricostruire la trasformazione:

1. Limitare separatamente center e width all'intervallo [0,10].
2. Calcolare high = center + width/2 e low = center - width/2.
3. Limitare separatamente high e low a [0,10].
4. Per ciascuno calcolare K * valore - V_offset.
5. Limitare al minimo statico del relativo canale e al massimo statico meno 0.01.
6. Formare nomeCanale8 + virgola + valore numerico.

Il pannello invia prima SETT high, poi SETT low (d64/d66), senza WAIT
intermedio. Non e una scrittura atomica della coppia. I valori iniziali
visibili sono K=0.8166 e V_offset=3.7878 per cavita, K=1 e V_offset=0 per
klystron; prima di fissarli nell'IOC occorre verificare eventuali aggiornamenti
di questi parametri durante la configurazione.

## Accumulatore: controlli digitali

| Canale | Funzione |
|---|---|
| RFOnOff | Abilitazione RF |
| AGCOnOff | Abilitazione loop ampiezza |
| PhsFdbkO | Abilitazione feedback fase cavita |
| ZMdFdbkO | Abilitazione feedback modo zero |
| ErInOnOf | Controllo ErIn; significato operativo da confermare |
| IMPCW | Selezione IMP/CW; polarita da confermare |
| TnrMnAt | Selezione tuner manuale/automatico; polarita da confermare |
| TnrUp | Movimento tuner in un verso |
| TnrDw | Movimento tuner nel verso opposto |
| ResetPLC | Reset PLC; impulso ON/OFF con attesa di 500 ms |

Famiglia verificata SWTC, con stati ON/OFF. Non equiparare automaticamente ON a
CW o automatico. I campi direction/inverted del fork statico e il diagramma
servono per confermare le semantiche. Il tipo statico descrive direction=0
Output e direction=1 Input. TnrUpLSw, TnrDwLSw, PLCAllar, FstIntlk sono
letture di finecorsa/allarme, non controlli da scrivere.

## Sequenze e operazioni del pannello

- RESET (ResetRFS__2_0d.png e d2): SWTC AGCOnOff OFF -> SWTC RFOnOff OFF
  -> solo anelli SETT RfFbkOn 0.0 -> SWTC ResetPLC ON -> WAIT 500 ms
  -> SWTC ResetPLC OFF.
- RF OFF (RF__Off__RFSd.png e d2): SWTC AGCOnOff OFF -> SWTC RFOnOff OFF
  -> SWTC TnrMnAt OFF -> solo anelli SETT RfFbkOn 0.0.
- TnrUp/TnrDw (pannello d45/d47/d49/d51): SWTC ON su MouseDown;
  SWTC OFF su MouseUp oppure MouseLeave. Non e un impulso temporizzato.
- LOAD/SAVE/APPLY: il dialogo RFS_Dialog_2.0.vi e i VI
  createRFS_String_Data.vi/RFS_FileString2DAC_Digital.vi gestiscono blocchi DAC
  e Digital; il dialogo usa SETT e SWTC per l'applicazione. SAVE e LOAD non
  sono per questo dimostrati come servizi del Devil.

START e una macchina a stati locale (pannello d69-d79), attivata da W_start:

| Stato | Azione / condizione per avanzare |
|---|---|
| 0 | Invia SWTC OFF ai controlli attualmente attivi, nell'ordine RFOnOff, AGCOnOff, TnrMnAt |
| 1 | Aspetta che i tre stati letti siano tutti false |
| 2 | Invia TUNE con parametro testuale 100000 |
| 3 | Aspetta busy=false |
| 4 | SWTC ResetPLC ON, WAIT 500 ms, SWTC ResetPLC OFF |
| 5 | Aspetta busy=false |
| 6 | SWTC RFOnOff ON, WAIT 5000 ms, SWTC AGCOnOff ON, SWTC TnrMnAt ON; solo anelli SETT RfFbkOn 5.0; disattiva W_start e riporta START a 0 |

Il ramo Timeout del ciclo principale rilegge i dati e genera USR_EVT_start
quando W_start e attivo. L'evento WAIT (d14) converte la stringa in numero e
chiama Wait (ms). Quindi 500 e 5000 sono rispettivamente 0.5 e 5 secondi.
Le attese su busy verificano il livello false: non si vede un requisito di
osservare prima una transizione a true. Questo va considerato nella replica
con telemetria asincrona. Il significato e l'unita di TUNE 100000 restano
da confermare sul Devil.

La condizione dei rami opzionali e ElementName != RFSA1001: i comandi
RfFbkOn non vengono generati per l'accumulatore in queste sequenze.

## Percorso di invio ricostruito

Pannello/evento -> dati {service, elementName, parameters} -> USR_EVT_SENDCMD
-> sendCommandCombo.vi -> ramo Ethernet sendCommand1To3_eth.vi
-> TCP_DCS_query.vi -> connessione TCP al Devil.

sendCommandCombo.vi mantiene anche il ramo VME (sendCommand1To2HP.vi).
La presenza del ramo Ethernet e certa, ma il trasporto effettivamente scelto
nell'installazione dipende dalla configurazione VME/ETH.

### Risultati verificati negli export HTML

La descrizione HTML esplicita il formato testuale:

    <consoleNumber> <service> <elementName>[ <parameters>]

Il simbolo di moltiplicazione nella descrizione rappresenta uno SPAZIO, non
una x letterale e non un newline. La parte spazio+parameters viene aggiunta
solo quando parameters non e una stringa vuota.

Nel diagramma sendCommand1To3_eth:

- il prefisso console e la costante `190\s` (190 seguito da uno spazio);
- serviceString, elementName e parameters sono ingressi del VI;
- addressArray[elementIndex] seleziona la connection ID per la chiamata TCP;
- il comando numerico passato a TCP_DCS_query e **2** (non SETT/SWTC numerici);
- transactionID e unitID non sono collegati in questo chiamante; i controlli
  del TCP VI mostrano 0 per entrambi;
- il controllo TCPTimeout mostra 3000 ms;
- la stringa e collegata anche al subVI globale di registrazione, identificato
  come GCmdRecorder.vi nei riferimenti del VI originale;
- il case Error propaga errorIn senza effettuare la trasmissione.

Il prefisso 190 e osservato nel codice. L'utente ha confermato che e il
prefisso generico usato quando non interessa identificare la console reale:
puo quindi essere il valore predefinito dell'IOC, senza ulteriori verifiche
sull'identita della console.
La descrizione HTML mantiene il termine mailbox, ma il diagramma mostrato
invoca effettivamente TCP_DCS_query.vi.

### Pacchetto di richiesta

Il diagramma TCP_DCS_query concatena command (U32 convertito a 4 byte) e dataIn.
Calcola la lunghezza di questo corpo, quindi antepone tre U32:

| Offset | Campo | Dimensione |
|---|---|---|
| 0 | byteNumber = lunghezza del corpo, cioe 4 + lunghezza di dataIn | 4 byte |
| 4 | transactionID | 4 byte |
| 8 | unitID | 4 byte |
| 12 | command, uguale a 2 nel chiamante RFS | 4 byte |
| 16 | dataIn: stringa DCS | lunghezza variabile |

Il totale e 16 + lunghezza(dataIn). byteNumber non include i 12 byte
iniziali. Non si vede l'aggiunta di un terminatore CR/LF: la delimitazione
avviene attraverso la lunghezza nel protocollo TCP.
Le conversioni sono rappresentate dai nodi di cast LabVIEW; prima di una
prova hardware va confermato il byte order con la semantica dei nodi o un
pacchetto noto. Non ricavarlo dall'endianness della macchina Windows.

### Risposta

Il VI legge esattamente 12 byte, interpreta il primo campo come U32 e lo
usa per leggere il corpo restante. I segmenti dell'header agli offset 4 e 8
sono estratti ma i loro output non risultano usati per confronti o correlazione.
Il corpo viene diviso in:

- primi 4 byte: packetCode, uscita di tipo STRINGA;
- resto: dataOut, anch'essa stringa.

Non trattare packetCode come un codice U32 senza conferma dal Devil.
Nel case Error il VI propaga connectionID/errorIn e restituisce stringhe vuote.

### Esito del comando

Nel diagramma sendCommand1To3_eth le uscite packetCode e dataOut di
TCP_DCS_query non vengono utilizzate; viene propagato errorOut. Non si vede
quindi una verifica applicativa dell'ACK del Devil in questo percorso.
Una lettura TCP riuscita non equivale necessariamente a comando hardware
accettato: per il nuovo driver dobbiamo conoscere i codici di risposta.

Esempi dei campi logici:

| service | elementName | parameters concettuali |
|---|---|---|
| SETT | RFSA1001 | RFLevRef,<valore> |
| SWTC | RFSA1001 | RFOnOff<spazio>,ON |
| SWTC | RFSA1001 | RFOnOff<spazio>,OFF |

Il pannello costruisce i parametri come resizeto8byte(nome), virgola e valore:
per SETT usa la conversione Number to Fractional String; per SWTC ON/OFF.
Nei controlli C_* rimuove prima il prefisso C_. Il completamento con spazio
mostrato in tabella e confermato dall'export resizeto8byte: padding a destra
con spazi ASCII e troncamento ai primi 8 byte. Nessun terminatore NUL.

Nel pannello originale compare inoltre l'evento DCS_EVT_LOGCMD.

## Individuazione Devil e porta

connectionManager_eth_2.1.vi usa getRTDBAdd-Class-DEVIL_combo.vi e
GConnList1_eth.vi: i commenti descrivono riuso di connessioni esistenti,
apertura delle mancanti e sostituzione dell'indirizzo IP con connID per
l'invio successivo. Si trova anche IPHexToIPString.vi.

getTCP_DCSPort.vi cerca un file di preferenze con componenti DEVIL,
numero del Devil e .pref, sezione TCP_DCS, chiave TCP_DCS_PORT. La porta DCS
non si ricava dalla porta memcached e non e la porta EPICS 5074.
getOwnerDEVIL_eth.vi consulta GElemList1_eth.vi per ricavare il Devil che
possiede l'elemento: questo non dimostra un protocollo di prenotazione console.
Il consoleName del dataset descrive separatamente la console prenotante
(000 = non prenotato), e remote indica se accetta comandi remoti.

## Dispatcher del Devil 601

L'utente indica Devil 601 come probabile proprietario RF e descrive
l'architettura generale: un ciclo ctrl per le letture e un ciclo command
parallelo per i comandi. L'export command601.vi mostra il dispatcher di un
singolo comando, non questi cicli ne il server TCP.

Fonti: LAB GUI/exports/command601/command601.html e immagini d, d1, d2.
I tre case visibili sono:

| classID | Azione |
|---|---|
| 3 | Chiama il subVI con icona Cmd RFS (CmdRFS, secondo il nome indicato dall'utente) |
| 21 | Chiama il subVI con icona Cmd SER e annotazione versione _eth (SerCmd) |
| 0, Default | Nessuna chiamata; restituisce delete=true |

cmdData contiene classID, serviceID, elemID, issuingConsole e parameters.
Il selettore e classID; il cluster cmdData completo viene passato al subVI
selezionato. Nei case 3 e 21 l'uscita booleana del subVI e collegata a delete.
Il chiamante DEVIL__eth, ora esportato, usa delete per rimuovere il comando
dalla progress queue (vedi sotto). Non rappresenta un ACK di successo.

L'export comprende tutti e tre i case mostrati e non contiene altre strutture
annidate da espandere. Non contiene parsing della stringa DCS, socket TCP,
gestione del packetCode, ne implementazione SETT/SWTC/TUNE. classID=3 e
classID=21 sono discriminanti interni del dispatcher, distinti dal command=2
del pacchetto TCP. Non vanno aggiunti alla stringa inviata dalla console.

Sono ora disponibili RFSCmd, gli esecutori e il chiamante DEVIL__eth.
Ricezione/parsing dettagliato e costruzione della risposta TCP sono ancora
delegati a subVI non esportati. SerCmd versione _eth e utile per ricostruire
il ramo classID=21, ma questo diagramma non mostra che sia attraversato dai
comandi RF di classe 3. La porta e l'indirizzo di Devil 601 restano da reperire
nella configurazione; il numero 601 non determina la porta TCP.

## Framework generico DEVIL__eth

Fonte: LAB GUI/exports/DEVIL__eth/DEVIL__eth.html, diagramma d e varianti
d1-d49. Le varianti includono inizializzazione, gestione delle code, server
TCP, logging e chiusura. Non emergono case mancanti per i passaggi descritti;
gli interni dei subVI chiamati non sono inclusi automaticamente nel PRINT.

### Configurazione e collegamento ai VI specifici

- L'inizializzazione legge DCS_CPU_NUM, DCS_ENV_PATHNAME e le preferenze
  globali/specifiche del Devil (d5).
- Carica la configurazione classi/servizi da GCLASSANDSERV_PATHNAME (d16).
- Il frame 10 chiama build refs v2.0 usando CPUNumber e DEVIL_PATH (d21).
  I riferimenti prodotti alimentano le chiamate dinamiche dei VI specifici,
  fra cui command6xx e control6xx. Questo conferma il meccanismo generico;
  la composizione esatta del percorso command601.vi e interna al subVI.
- Carica il database DEVIL<CPUNumber>.DB sotto DBFILES_PATH (d22), inizializza
  l'hardware e poi il decoder/controllo con elemName, elemID, classID della
  lista elementi (d23-d24).

### Code e significato di delete

Nel ciclo principale (d), un messaggio viene prelevato dal meccanismo mailbox/
coda e passato a Check command. Se valido, viene cercato un comando gia in
esecuzione sul medesimo elemento: in quel caso il nuovo comando va in wait
queue, altrimenti in progress queue (d32 mostra il secondo ramo).

Il ciclo richiama dinamicamente command6xx per il comando in progress queue.
Se restituisce delete=true, rimuove quel comando e trasferisce dalla wait
queue un eventuale comando per lo stesso elemento. Con delete=false lo
mantiene (d38). Questo chiarisce perche gli esecutori SETT/SWTC possono
restituire true anche dopo un errore: hanno finito di trattare il comando,
che non deve restare in esecuzione.

Nel diagramma esportato CTRL e COMMAND sono due chiamate per riferimento
nello stesso grande ciclo principale, in rami distinti; CTRL scorre gli
elementi ciclicamente. Server TCP e client MySQL sono invece cicli separati.
La separazione logica letture/comandi e confermata, senza dedurre che in
questa versione CTRL e COMMAND siano due while loop indipendenti.

### TCP e registrazione degli errori

Il listener usa TCPPort da GDefines3_eth (d7-d8). Il ciclo TCPServer accetta
le connessioni e avvia un servlet: nel ramo template VI imposta connectionID
e cmdQueueRef, quindi Run VI con Wait Until Done=false (d26); l'altro ramo
usa il percorso TCPServletPath. Il corpo del servlet, inclusi pacchetti di
risposta e inserimento in coda, non e visibile in questo export.

Un ciclo MySQL separato legge messaggi dalla coda errori e costruisce INSERT
con campi time, sender, description, location, parameters. I rami ERRO e WARN
usano rispettivamente mysqlErrorTable e mysqlWarningTable (d e d30).
Esiste quindi un percorso di registrazione degli errori nel framework, ma
non si vede una sua correlazione con la risposta sulla connessione TCP del
comando. L'assenza di verifica applicativa in RF_Accumulator resta coerente
con i diagrammi gia esaminati: il client ignora packetCode/dataOut.

### Decisione per il lavoro sull'IOC

TUNE e la replica integrale di START sono rinviati, come richiesto dall'utente.
Non occorre inventare un ACK hardware per abilitare in futuro SETT/SWTC:
si puo dichiarare l'invio/scambio TCP completato mantenendo distinto l'esito
hardware, non verificato. Le letture memcached restano il riscontro osservabile,
senza attribuire automaticamente un cambiamento a uno specifico comando.
La risposta del servlet va comunque letta per mantenere allineato il flusso
TCP; ignorarne la semantica non significa saltarne la ricezione.

Per chiudere il trasporto bastano prioritariamente configurazione IP/porta
del Devil e, se disponibile, il servlet indicato da TCPServletPath. Il subVI
build refs v2.0 serve solo se occorre verificare il percorso concreto dei VI;
non e necessario replicare questa selezione dinamica nell'IOC.

## RFSCmd e implementazione dei servizi

Fonti: LAB GUI/exports/RFSCmd e le quattro cartelle exeSETT(RFS),
exeSWTC(RFS), exeRESV(RFS), exePUTT(RFS), immagini d e varianti numerate.
Il nome effettivo del VI esportato e RFSCmd.vi. I case presenti sono SWTC,
RESV, SETT e PUTT. Il serviceID ha etichette testuali, ma il terminale e il
filo nel diagramma sono blu, coerenti con un enum LabVIEW; il comando esterno
resta testuale. Il parsing da stringa DCS a questo tipo non e mostrato.

Non compare un case TUNE: la sequenza START della console lo invia, ma il
suo supporto in questa versione del Devil NON e dimostrato. Occorre stabilire
se ci sia un altro livello di gestione o una differenza di versione.
Questa verifica e rinviata e non blocca il lavoro sui comandi elementari.
Le immagini coprono i quattro case esportati e le varianti visibili degli
esecutori; l'assenza di TUNE non basta da sola a provare un export incompleto.

Le descrizioni HTML di SETT e SWTC parlano di prenotazione ON/OFF, mentre i
diagrammi eseguono scritture DAC/I/O. Anche PUTT cita CHV/MAU nel testo:
queste descrizioni sembrano riutilizzate e non sono una specifica affidabile.

### SETT: parametro nomeCanale,valore

- Separa il parametro alla virgola e cerca il nome nel catalogo DAC statico
  dell'elemento. Nel diagramma non si vede una normalizzazione degli spazi.
- Converte la parte numerica, usa conversionMatrix/functionID tramite un
  subVI e verifica i limiti min/max. La formula del subVI di conversione
  non e disponibile in questo export.
- Nel ramo valido calcola il valore hardware con sottrazione di offset e
  divisione per slope, quindi chiama il subVI di scrittura DAC usando
  baseAdd e chNum. Questo tratto di conversione appartiene al Devil:
  l'IOC deve inviare il valore di impostazione, non preconvertirlo in raw.
- Su esito hardware senza errore aggiorna settingraw e setting nel dataset
  DAC dinamico. Gli altri rami registrano outMinMaxSett, IP-DACErr o
  channelNotFound tramite il gestore ERR/WARN.
- Aggiorna consoleName con issuingConsole; DELETE e collegato alla costante
  true anche quando vengono percorsi i rami di errore.

### SWTC: parametro nomeCanale,ON oppure nomeCanale,OFF

- Separa il parametro alla virgola e confronta lo stato con ON, con nodo di
  confronto senza distinzione maiuscole/minuscole. Lo stato booleano e false
  quando il confronto fallisce: il diagramma non distingue OFF da un testo
  non riconosciuto. L'IOC dovra emettere solo ON/OFF validi.
- Cerca il nome nel catalogo I/O statico e seleziona il ramo tramite direction.
  I case 0 e 2 chiamano due subVI hardware differenti; i case 1 e 3 segnalano
  channelIsInput. Non ridurre quindi direction a un semplice booleano.
- Un esito hardware senza errore permette l'aggiornamento del campo value
  nel dataset I/O dinamico. Sono visibili anche IP-DIOErr e channelNotFound.
- Aggiorna consoleName con issuingConsole e restituisce DELETE=true.

### RESV: prenotazione

Il parametro viene confrontato con la stringa OFF. Se uguale, scrive
consoleName=0; altrimenti scrive issuingConsole. Non si vede una validazione
che accetti esclusivamente ON nel secondo ramo. DELETE e sempre true.
I commenti reserve/release nei due case appaiono invertiti rispetto ai fili:
fa fede il valore scritto. Questi diagrammi non mostrano un controllo che
impedisca l'operazione se l'elemento e prenotato da un'altra console.
La nota "Element not Reserved or Reserved by the same Console" in RFSCmd
non basta a dimostrare un controllo eseguibile; potrebbe essere a monte.
Il prefisso generico 190 rimane utilizzabile, ma non dimostra un'esenzione
dalla gestione delle prenotazioni.

### PUTT: dati statici serializzati

Il diagramma legge una struttura statica RFS, la usa come tipo per Unflatten
From String dei parameters e, nel ramo senza errore, la riscrive mediante
write&updt. Sono presenti rami badUnflatten e badParameters. Non e un comando
di setpoint ordinario: non occorre esporlo nella prima GUI operativa.
Il formato completo della struttura non e documentato da queste immagini.

### Conseguenze per l'esito dei comandi

DELETE=true non equivale a successo hardware: SETT e SWTC lo restituiscono
anche nei percorsi con errori. I dettagli vengono passati al gestore ERR/WARN,
ma non si vede il collegamento di questi errori alla risposta TCP packetCode/
dataOut. Anche consoleName puo essere aggiornato senza successo della
scrittura, quindi non e un ACK. Per l'IOC vanno distinti invio TCP, esito
applicativo se disponibile e conferma della lettura successiva.

## Estensione agli anelli (comandi)

Per RFSEL001/RFSPS001 il PDF aggiunge ai DAC: Amplitud, phaseFbk, SlopeFbk,
ZeroFbk, ManPhKly, LowThKly, HigThKly, RfFbkOn, KlyFbkOn. Gli ultimi due,
nonostante il nome, sono nel DACDynArray e il pannello usa SETT (d60/d62).
Per C_RfFbkOn il campo ON seleziona 5.0 se true, 0 se false. Per C_KlyFbkOn
il campo collegato e invece OFF, con gli stessi valori 5.0/0: non uniformare
la polarita dei due controlli senza verificare la semantica del cluster GUI.
LowThKly/HigThKly usano la trasformazione highLowCmdPar descritta sopra.
I 14 canali digitali sono gli stessi, con ordine diverso.

## Prossime verifiche mirate

1. Confermare byte order dei cast e codici di risposta del Devil.
2. Configurazione elemento -> Devil/IP e relativa sezione TCP_DCS_PORT.
3. Padding verificato: resizeto8byte usa spazi ASCII a destra fino a 8 byte.
4. In coda, fuori dal primo intervento: individuare il gestore TUNE e
   chiarire semantica/unita di TUNE 100000 prima di replicare START.
5. CenterWidhtCalc2.0.vi solo per verificare la conversione inversa delle
   letture in centro/larghezza; la trasformazione dei comandi e ricostruita.
6. Servlet TCP e Check command: conversione dei nomi, eventuali controlli
   di prenotazione/remote e semantica della risposta. Il chiamante DEVIL__eth
   e ora analizzato; un ACK hardware non e un requisito gia dimostrato.

La prima implementazione dovrebbe coprire i comandi elementari con scambio
TCP completo ed esito riportato senza implicare successo hardware, poi le
sequenze; TUNE/START rimangono in coda. Non ripetere automaticamente un comando dopo
un timeout ambiguo: potrebbe essere gia stato eseguito.
## Configurazione ambiente individuata

Il file locale LAB GUI/DCS_Environment_eth..txt e indicato dall'utente come
quello usato dal Devil in esecuzione (campo DCS_ENV_PATHNAME).
DCS_TCP_SERVLET_PATH punta a:

    Z:\source_windows\devils\DEVIL_eth\servlet_eth_3.6.vit

Questo identifica il template da esportare per analizzare ricezione e risposta
TCP. DCS_DEVILPREFS_PATH punta a Z:\prefs\devils: qui cercare DEVIL601.pref
per confermare TCP_DCS_PORT. Il file ambiente non specifica la porta DCS;
DCS_MC_PORT=11211 riguarda soltanto memcached.

L'utente ha identificato il processo Devil con PID 4756 sul PC
192.168.198.159. netstat mostra il listener 0.0.0.0:6342 e una connessione
entrante da 192.168.192.7. Endpoint candidato: 192.168.198.159:6342,
ancora da confermare tramite TCPPort o preferenze. Il PID 475 visibile nella
copia dell'output era troncato, come confermato dall'utente.
### Porta confermata dalle preferenze

LAB GUI/DEVIL601.pref contiene [TCP_DCS] TCP_DCS_PORT=6342.
L'endpoint DCS e quindi 192.168.198.159:6342, coerente con netstat.
La sezione [Memory] contiene VMEMastExtAdd=E0000000,
VMESlavePhisicalRAMAdd=480 e VMESlaveExtAdd=E0400000. Sono parametri
relativi alla mappatura VME: la loro presenza non dimostra che tale ramo
sia attivo nell'istanza corrente. Non servono al client IOC che comunica
con il Devil attraverso TCP; non sono indirizzi di rete ne porte.
[Devil_Parameters] contiene idleTime=10; il file non ne specifica l'unita.
Non usarlo come timeout TCP o periodo di polling IOC.
## Servlet Ethernet 3.6: accodamento confermato

Fonte: LAB GUI/exports/servlet__eth__3_6/servlet__eth__3_6_3.html e immagini
 d, d1-d10. L'utente conferma che il suffisso 3 e quello dell'istanza del
 template corretto, servlet_eth_3.6.vit, non una revisione del protocollo.

L'inizializzazione acquisisce connectionID, cmdQueueRef e TCPTimeout da
GDefines3_eth. Nel ciclo operativo chiama un subVI di ricezione, interpreta
il codice della richiesta e seleziona il servizio. Il case numerico 2 (d4),
quello usato da sendCommand1To3_eth, inserisce la stringa ricevuta nella
commandQueue mediante Enqueue Element. Il dato testuale di risposta in
questo case e una stringa vuota. Il filo di errore prosegue verso il subVI
send comune, esterno al case. Non c'e attesa di command601, DELETE o di un
risultato hardware: la risposta riguarda il trattamento della richiesta nel
servlet e l'accodamento, non l'esecuzione dell'apparato.

Altri case esportati: 1/5 accesso tramite riferimenti alle interfacce delle
strutture globali, 3 buffer U8, 4 echo, 6 CPUNumber/aliveCounter, 7 buffer
stringa; default funzione sconosciuta. Nel case 4 la risposta dati e il
payload ricevuto. Questo offre una possibile verifica futura del framing
senza inviare comandi hardware. Nessuna prova di rete e stata eseguita.

I dettagli della lettura e della composizione della risposta restano nei
due subVI con icona di ricezione (a sinistra del case No Error) e send
(a destra). Il diagramma non mostra i loro nomi completi. In particolare
non attribuire un valore al packetCode del caso 2 solo perche il payload
e vuoto: header, codice e dataOut sono parti distinte del protocollo.
Se servono ulteriori export per chiudere questi dettagli, sono questi due
subVI, non altri dispatcher o esecutori RF.

Conclusione operativa: nessuna verifica aggiuntiva di successo hardware
richiesta nell'IOC, come concordato con l'utente. Leggere la risposta TCP
completa, riportare errori di trasporto/protocollo e continuare a pubblicare
letture/allarmi da memcached. Non descrivere una risposta del servlet come
comando hardware riuscito. TUNE/START rimangono rinviati.
## Lettura e invio dei pacchetti TCP: export verificati

Fonti: TCP__DCS__readPacket_vi (immagine 2860002d) e
TCP__DCS__sendPacket (immagini 3390002d e d1), sotto LAB GUI/exports.

TCP_DCS_readPacket legge un header di 12 byte. Il timeout di questa prima
lettura e -1 (annotato no timeout); il timeout configurabile, indicato come
3000 nel controllo, viene usato per il corpo. I primi 4 byte dell'header
sono convertiti in U32 e indicano quanti byte leggere successivamente.
transactionID e unitID sono estratti rispettivamente agli offset 4 e 8 come
stringhe di 4 byte. Il corpo viene diviso in command (primi 4 byte, stringa)
e data (tutti i restanti byte).

TCP_DCS_sendPacket, nel case No Error, concatena packetCode e data, calcola
la lunghezza di questo corpo, la converte in U32 e poi in stringa binaria.
Il pacchetto scritto e:

    length_U32 | transactionID_4bytes | unitID_4bytes | packetCode | data

Non introduce CR/LF, prefissi ASCII o un altro campo di stato. transactionID
e unitID rimangono byte string provenienti dalla richiesta. Nel servlet il
codice della richiesta percorre il tunnel verso send anche nel case 2;
quest'ultimo sostituisce data con una stringa vuota dopo l'accodamento.
La risposta ordinaria al comando 2 ha quindi corpo di 4 byte e lunghezza
totale 16 byte, con gli identificativi e il codice della richiesta.
Non e un ACK di esecuzione hardware.

Nel case Error, sendPacket propaga connectionID/errorIn senza eseguire TCP
Write. Un errore di ricezione o accodamento non viene quindi trasformato da
questo VI in un pacchetto di errore applicativo. Il servlet passa poi al ramo
di chiusura quando errorOut.status e true. Il client deve gestire timeout,
EOF e risposte incomplete, senza ritentare automaticamente il comando.

Gli export mostrano l'intero diagramma di readPacket e i due case di
sendPacket. Non sono necessari altri export per ricostruire il framing.
I cast binari restano quelli LabVIEW gia osservati nel client originale;
la compatibilita dell'implementazione va verificata prima con test locali
su pacchetti e poi, se autorizzato, con la funzione echo 4 del servlet.
Il timeout infinito sull'header del server non deve essere copiato nel
client IOC: il client deve mantenere un timeout finito configurabile.

Resta distinta dal framing la normalizzazione dei nomi canale mediante
resizeto8byte, gia annotata sopra. Nessun comando di apparato e stato inviato
per questa analisi e nessuna modifica al driver e stata effettuata.
## Padding dei nomi canale: confermato

Fonte: LAB GUI/exports/resizeto8byte/resizeto8byted.png.
Il VI concatena la stringa in ingresso con una costante di spazi (visualizzati
come \s), quindi estrae una sottostringa di lunghezza 8 dall'inizio.
Quindi completa i nomi corti con spazi ASCII 0x20 a destra e tronca quelli
lunghi ai primi 8 byte. Non inserisce NUL, newline o altri delimitatori.
Per i nomi ASCII del catalogo l'equivalente Python e:

    channel.encode('ascii').ljust(8, b' ')[:8]

Esempi dei parametri e della stringa DCS (spazi interni significativi):

    190 SWTC RFSA1001 RFOnOff ,ON
    190 SWTC RFSA1001 TnrUp   ,OFF
    190 SETT RFSA1001 RFLevRef,1.25

La virgola segue sempre gli 8 byte del nome. Nel driver e preferibile validare
prima il nome contro il catalogo noto, evitando che un nome arbitrario troppo
lungo sia silenziosamente troncato in un altro canale valido.
Questo export chiude la verifica del formato dei parametri elementari
SETT/SWTC. Nessun comando hardware e stato inviato.
## Implementazione SETT/SWTC (2026-12-10)

Il driver ora integra DCSClient (src/rfs_ioc/dcs.py) quando dcs_enabled=true.
La configurazione locale config/real.yaml usa 192.168.198.159:6342 e console
190; l'esempio distribuito resta disabilitato. Le scritture *_SP inviano SETT,
C_* inviano SWTC, con nomi dal catalogo e padding verificato. Sono rifiutati
canali di sola lettura, valori digitali diversi da 0/1 e setpoint non finiti.
Le conversioni e i limiti hardware restano nel Devil; nessuna scrittura alla
cache e nessuna prenotazione automatica. TUNE/START e sequenze composite non
sono implementati. I controlli tuner e ResetPLC sono ON/OFF espliciti.

Ogni richiesta usa una connessione TCP dedicata, chiusa dopo lo scambio;
transactionID/unitID=0, command=2 e interi big-endian. Il client ricompone
letture frammentate, limita la lunghezza della risposta, verifica identificativi,
codice e payload vuoto. Un timeout finito limita l'intero scambio; nessun
ritentativo automatico. Il limite di dimensione evita allocazioni arbitrarie
in presenza di un header non valido.

CommandStatus/CommandError persistono attraverso i poll di telemetria e sono
aggiornati al comando successivo. LastCommand (39 byte, completo nel log) e
LastCommandTime identificano l'ultimo tentativo di invio. Queued; HW not
verified significa risposta di accodamento, non successo hardware.
CommandsEnabled indica l'abilitazione configurata; Connected resta lo stato
del driver memcached. Gli errori DCS non interrompono la telemetria.

Verifica: test automatici con server TCP fittizio su localhost per byte del
pacchetto, padding, frammentazione, risposte malformate, EOF, timeout senza
reinvio, validazione dei comandi e separazione dalla telemetria. Nessuna
connessione al Devil reale durante lo sviluppo. L'avvio CA in WSL non e stato
rieseguito: l'accesso a WSL dalla sessione di sviluppo e negato.
## Sequenze RESET e RF OFF implementate

Aggiornamento: SeqReset e SeqRFOff sono PV bool con access=cmd del framework
iocmng (scrittura 1 avvia, ritorno automatico a 0 anche su errore). I pulsanti
RESET/RF OFF sono nella barra superiore delle due GUI. Restano distinti dai
comandi singoli C_ResetPLC e C_RFOnOff. TUNE/START rimangono esclusi.

SeqReset: SWTC AGCOnOff OFF -> SWTC RFOnOff OFF -> solo anelli SETT RfFbkOn
0.0 -> SWTC ResetPLC ON -> attesa 0.5 s -> SWTC ResetPLC OFF.
SeqRFOff: SWTC AGCOnOff OFF -> SWTC RFOnOff OFF -> SWTC TnrMnAt OFF -> solo
anelli SETT RfFbkOn 0.0. I nomi sono completati a 8 byte come per i comandi
singoli. La logica condivisa e usata anche dal simulatore, senza cancellare
artificialmente gli allarmi.

L'intera sequenza viene eseguita sincronicamente nel worker driver iocmng:
nessun interleaving con le altre scritture servite dallo stesso worker.
La pausa di 500 ms e successiva alla risposta del servlet al comando ON,
non alla conferma hardware. Le letture periodiche attendono la fine della
sequenza. Al primo errore si interrompe, senza retry, rollback o invio dei
passi successivi; CommandStatus riporta nome sequenza e indice del passo.
LastCommand resta il comando DCS dell'ultimo tentativo di invio. La conferma
di fine sequenza significa che tutti i passi sono stati accodati.

Verifica locale: ordine esatto per accumulatore ed entrambi gli anelli,
attesa fra ON/OFF, stop a ogni punto di errore, fallimento del comando OFF,
comandi disabilitati/disconnessi, simulazione e presenza dei pulsanti/PV.
Spec cmd validata anche con PluginSpec del framework installato. Nessun
comando all'impianto; il test CA resta opt-in e non eseguito in questa sessione.

## Registro classi/servizi e nodo di decodifica

Il file fornito LAB GUI/LABVIEW/GClassAndServices.pref contiene:

    RFS:RESV:SETT:SWTC:PUTT:TUNE
    SER:RESV:PUTT:INIT:SEND:GETT:QMSG

TUNE e quindi dichiarato come servizio RFS nel registro fornito, anche se non
compare nei case esportati di RFSCmd. Questo non dimostra l'esecuzione di
TUNE, ma rende concreta la discrepanza fra registro e gestore. RFS e la quarta
riga (indice 3), SER la ventiduesima (indice 21), coerenti col dispatcher.

La scritta Check command nel diagramma DEVIL__ethd.png e un'annotazione sotto
il nodo con icona di forme geometriche nere e cifra 3, subito a destra della
lettura mailbox e prima del case command valid. Non era un nome VI verificato.
La stessa icona compare nel frame 14 di inizializzazione (DEVIL__ethd24.png),
con init=true e ingressi elemName/elemID/classID.
Nel materiale locale esiste LAB GUI/LABVIEW/3_hell/commandDecode3_eth.vi,
candidato corrispondente a tale nodo; aprirlo dal diagramma consente di
confermare il collegamento. Il suo diagramma non e ancora esportato.

## Decoder commandDecode3_eth: TUNE accettato come servizio RFS

L'export commandDecode3__eth mostra che il decoder estrae console (3 byte,
offset 0), servizio (4 byte, offset 4), elemento (8 byte, offset 9) e
parametri (da offset 18). Cerca l'elemento nella lista inizializzata e da
quella voce ricava classID e numero elemento nella classe. Cerca poi il
servizio nella riga della classe, escludendo la colonna del nome classe.
Se entrambi esistono restituisce validCommand=true e il cluster con classID,
serviceID, elemID, issuingConsole e parameters. serviceID e l'indice a partire
da zero nella lista servizi; il decoder non esegue il comando.

Con RFS:RESV:SETT:SWTC:PUTT:TUNE, TUNE e serviceID=4. Se l'elemento e presente
e classificato RFS, il comando viene quindi accettato dal decoder come RFS;
non viene reindirizzato a SER per il nome del servizio. Elemento o servizio
assenti producono invece validCommand=false e una segnalazione ERR/WARN.

Questo rafforza l'ipotesi di una voce TUNE rimasta nel registro/console senza
implementazione nel gestore RFSCmd esportato. Non dimostra pero che il case
con serviceID=4 venga ignorato senza effetti: resta da accertare il trattamento
di quel valore nel selettore enum/case di RFSCmd (ed eventuali differenze di
versione rispetto al Devil in esecuzione). Il decoder stesso non imposta Busy
e non attende una conclusione hardware.

## Conversione serviceID verificata dall'utente

L'utente ha verificato il comportamento della conversione verso l'enumerato
RFSCmd: valori maggiori di 3 selezionano PUTT; valori negativi selezionano
la prima voce, RESV. Si tratta di limitazione agli estremi dell'enumerato,
non di un case ignorato o di una conversione modulo il numero delle voci.

Con il registro RFS:RESV:SETT:SWTC:PUTT:TUNE, il decoder produce 4 per TUNE;
la conversione descritta lo porta a 3, cioe PUTT. Pertanto TUNE 100000 viene
interpretato dal gestore PUTT con parameters="100000", se questo e il medesimo
percorso/versione del Devil in esecuzione. Non e un'esecuzione di tuning.

exePUTT tenta di deserializzare parameters nella struttura statica RFS.
La stringa ASCII 100000 non rappresenta quella struttura: ci si aspetta il
ramo di errore di deserializzazione, non una normale scrittura della struttura.
L'effettiva segnalazione sul Devil non e stata osservata durante questa analisi.
La spiegazione storica della rimozione intenzionale di TUNE resta un'ipotesi;
il comportamento ora individuato e il ripiego su PUTT, non un no-op esplicito.

## START implementato con TUNE selezionabile (2026-12-11)

SeqStart e un comando del framework (1 avvia; ritorno a 0 al termine).
StartUseTune e un booleano RW locale, indipendente per dispositivo: default
true, inizializzabile tramite start_use_tune. Viene acquisito all'inizio della
sequenza e mostrato in StartTuneUsed. La sua modifica non invia comandi DCS
ed e mantenuta fino al riavvio del processo, non salvata nel file YAML.

START legge la cache e spegne, se accesi, RFOnOff, AGCOnOff e TnrMnAt in questo
ordine; attende che le tre letture siano OFF. Se abilitato, invia esattamente
<console a 3 cifre> TUNE <elemento a 8 caratteri> 100000. Attende Busy=false
anche nel percorso senza TUNE. Esegue ResetPLC ON, pausa 500 ms, ResetPLC OFF,
attende Busy=false, RFOnOff ON, pausa 5 s, AGCOnOff ON, TnrMnAt ON; sugli anelli
aggiunge SETT RfFbkOn,5.0. Il risultato finale non ripristina gli stati iniziali.

start_wait_timeout (default 30 s) limita ciascuna attesa sui readback, letti
a intervalli di circa 200 ms oltre al tempo della cache. Come nel LabVIEW,
si verifica il livello Busy=false senza esigere una transizione precedente
a true. Non si introduce una verifica del risultato hardware di TUNE.
Il timeout di lettura memcached resta separato; una lettura in corso puo
terminare dopo la scadenza, ma prima di avanzare viene controllato il termine.

StartState e StartBusy sono pubblicati durante l'esecuzione; il callback IOC
pubblica anche la telemetria letta nelle attese. I record comando non vengono
inclusi negli aggiornamenti di lettura, per evitare reset prematuri del
pulsante di avvio. Il worker serializza le richieste dello stesso dispositivo.
La OPI disabilita le scritture durante StartBusy; le richieste CA esterne
possono accodarsi e sono eseguite successivamente. La scelta TUNE in corso
non cambia anche se l'opzione viene modificata dopo l'inizio.

Errore TCP, errore di lettura o timeout interrompono la sequenza senza retry,
rollback o passi successivi. Lo stato riporta la fase fallita. La chiusura
IOC segnala l'interruzione ai driver prima di fermare i worker. Il segnale
interrompe le pause e impedisce l'avvio dei passi successivi; gli scambi gia
in corso restano limitati dai rispettivi timeout. Nessuna azione compensativa
ResetPLC OFF viene inviata dopo un errore ambiguo o dopo la chiusura.

Le due OPI correnti hanno START, Includi TUNE, Escludi TUNE, la spia opzione
corrente, quella acquisita nell'ultimo START e il passo corrente. I display
OLD sono conservati. Validazione locale: sequenze sui tre elementi con e
senza TUNE, readback ritardati, timeout prima/dopo reset, errori TCP/cache,
selezione indipendente e acquisita all'avvio, shutdown e simulazione.
Nessun invio al Devil reale; collaudo operativo Phoebus/CA ancora da eseguire.
