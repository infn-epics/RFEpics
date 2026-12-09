# Comandi RFS nel Dante Control System

Analisi del 9 dicembre 2026 dei VI forniti. Nessun VI e stato eseguito e nessun
comando e stato inviato. Fonte: risorse e stringhe estratte anche dalle sezioni
zlib dei VI, insieme al PDF RFS dataset. Le stringhe dimostrano presenza di
servizi/canali e riferimenti ai subVI, ma non ricostruiscono da sole i fili,
le condizioni, l'ordine degli eventi o la codifica esatta del protocollo.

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

Famiglia attesa SETT. Il PDF attribuisce descrizioni centro/larghezza a
PhsWndwP/M, ma il pannello usa highLowCmdPar.vi, FindHigLowIndex.vi e
CenterWidhtCalc2.0.vi: non trattare centro e larghezza come scritture dirette
indipendenti ai due canali. highLowCmdPar usa center, width, K, V offset,
metadati statici min/max e restituisce parameterHigh e parameterLow.
Formula, clipping e ordine delle due scritture richiedono il diagramma.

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
| ResetPLC | Reset PLC; durata/impulso da verificare |

Famiglia attesa SWTC, con stati ON/OFF. Non equiparare automaticamente ON a
CW o automatico. I campi direction/inverted del fork statico e il diagramma
servono per confermare le semantiche. Il tipo statico descrive direction=0
Output e direction=1 Input. TnrUpLSw, TnrDwLSw, PLCAllar, FstIntlk sono
letture di finecorsa/allarme, non controlli da scrivere.

## Sequenze e operazioni del pannello

- RESET: ResetRFS_2.0.vi contiene riferimenti a ResetPLC, AGCOnOff, RFOnOff,
  RfFbkOn, servizi SWTC/SETT, suffissi ,ON/,OFF/,0.0, eventi SENDCMD/WAIT e
  costante 500. Il numero e certo; unita, canale e posizione nella sequenza no.
- RF OFF: RF_Off_RFS.vi coinvolge RFOnOff, AGCOnOff, TnrMnAt e RfFbkOn;
  contiene SWTC/SETT e suffissi ,OFF/,0.0. Non e semplicemente RFOnOff=0.
- START: RF_Accumulator.vi contiene W_start, USR_EVT_start, Value (Signaling),
  SENDCMD, WAIT e START, oltre a SWTC/SETT e costanti 5000 e ,5.0. Non e
  ancora ricostruita la sequenza; non assumere un comando remoto START.
- Tuner: oltre ai canali digitali esiste il servizio TUNE sopra indicato.
  Nel pannello compaiono anche ON/OFF con WAIT e costante 500; l'associazione
  esatta ai pulsanti e da verificare.
- LOAD/SAVE/APPLY: il dialogo RFS_Dialog_2.0.vi e i VI
  createRFS_String_Data.vi/RFS_FileString2DAC_Digital.vi gestiscono blocchi DAC
  e Digital; il dialogo usa SETT e SWTC per l'applicazione. SAVE e LOAD non
  sono per questo dimostrati come servizi del Devil.

RfFbkOn non appartiene ai DAC dell'accumulatore nel PDF, ma agli anelli.
La sua presenza nei VI condivisi non autorizza a inviarlo a RFSA1001:
va verificata la selezione del tipo di cavita nei relativi rami.

## Percorso di invio ricostruito

Pannello/evento -> dati {service, elementName, parameters} -> USR_EVT_SENDCMD
-> sendCommandCombo.vi -> ramo Ethernet sendCommand1To3_eth.vi
-> TCP_DCS_query.vi -> connessione TCP al Devil.

sendCommandCombo.vi mantiene anche il ramo VME (sendCommand1To2HP.vi).
La presenza del ramo Ethernet e certa, ma il trasporto effettivamente scelto
nell'installazione dipende dalla configurazione VME/ETH.

sendCommand1To3_eth.vi contiene il commento:

    <consoleNumber>x<service>
    <elementName>
    [<parameters>]

e 'append blank&params or nothing', piu la costante testuale '190 '. Sono
indizi del formato: NON una specifica di delimitatori/newline, del significato
della x o del numero di console da usare per il nuovo IOC. resizeto8byte.vi
viene usato per i nomi; padding/troncamento esatto da verificare.

Esempi dei campi logici (non messaggi TCP pronti da trasmettere):

| service | elementName | parameters concettuali |
|---|---|---|
| SETT | RFSA1001 | RFLevRef,<valore> |
| SWTC | RFSA1001 | RFOnOff<spazio>,ON |
| SWTC | RFSA1001 | RFOnOff<spazio>,OFF |

Nel secondo/terzo esempio lo spazio rappresenta il completamento del nome a
8 caratteri, da confermare nel diagramma.

TCP_DCS_query.vi scrive un header di 12 byte + dati, legge 12 byte di header
di risposta e poi i dati rimanenti. Sono presenti command, packetCode,
transactionID, unitID, byteNumber e TCPTimeout (3000), e il commento
'extract 4 bytes packetCode'. Non sono accertati layout, codici numerici,
byte order dell'header, significato ACK/NACK e gestione degli errori remoti.

Sono inoltre presenti GCmdRecorder.vi e l'evento DCS_EVT_LOGCMD, coerenti
con registrazione e log delle operazioni.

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

## Estensione agli anelli

Per RFSEL001/RFSPS001 il PDF aggiunge ai DAC: Amplitud, phaseFbk, SlopeFbk,
ZeroFbk, ManPhKly, LowThKly, HigThKly, RfFbkOn, KlyFbkOn. Gli ultimi due,
nonostante il nome, sono nel DACDynArray: non assumere SWTC come per gli I/O.
Anche LowThKly/HigThKly richiedono verifica della trasformazione
centro/larghezza. I 14 canali digitali sono gli stessi, con ordine diverso.

## Prossime verifiche mirate

1. Diagrammi TCP_DCS_query.vi e sendCommand1To3_eth.vi: framing e formato.
2. Configurazione elemento -> Devil/IP e relativa sezione TCP_DCS_PORT.
3. Diagrammi dei rami SETT/SWTC/TUNE del pannello: parametri e risposta.
4. Diagrammi ResetRFS_2.0.vi, RF_Off_RFS.vi e START: condizioni, ordine e attese.
5. highLowCmdPar.vi e CenterWidhtCalc2.0.vi: trasformazioni e limiti.
6. Eventuale parser dei comandi nel Devil: significato comandi, errori,
   identificazione console e prenotazione.

La prima implementazione dovrebbe coprire i comandi elementari con risposta
verificata, poi le sequenze. Non ripetere automaticamente un comando dopo
un timeout ambiguo: potrebbe essere gia stato eseguito.
