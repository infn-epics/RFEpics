# Corrispondenza LabVIEW / Phoebus

Confronto del 2026-12-10 fra RF_Accumulator.vi (front panel esportato, eventi
del diagramma e coppie caption/label estratte dal VI) e i display generati da
tools/generate_opi.py. Le versioni prima del riordino sono
opi/RF_Accumulator_OLD.bob e opi/RF_Ring_OLD.bob.
Il pannello LabVIEW contiene anche le sezioni degli anelli;
in Phoebus queste sono nel file RF_Ring.bob, non RF_Accumulator.bob.

La GUI corrente usa ora le sezioni e le caption del pannello originale; le PV
mantengono i nomi interni del dataset. Non sono variabili diverse. Unica normalizzazione
di nome qui rilevante: RFRvrs del VI diventa RFRvrsm nel catalogo EPICS.

Nelle tabelle i nomi senza prefisso indicano la PV di
lettura. Prefisso accumulatore: TEST:RFS:RFSA1001:. Per un canale numerico
impostabile X la casella di scrittura usa X_SP (SETT); per un digitale X i
pulsanti 0/1 scrivono C_X (SWTC OFF/ON). La lettura non e un ACK hardware.

## Accumulatore: valori e controlli

| Sezione originale | Etichetta originale | PV lettura | Posizione attuale / differenza |
|---|---|---|---|
| RF | OFF / ON | RFOnOff | RF; comando singolo |
| RF | RF level | RFLevRef | RF; impostabile |
| RF | RF Phase | AbsPhsR | RF; impostabile |
| amplitude loop | OFF / ON | AGCOnOff | amplitude loop |
| amplitude loop | gain | AGCGain | amplitude loop |
| amplitude loop | level (off) | RFLvRefA | amplitude loop |
| amplitude loop | W.P. | AGCWP | amplitude loop; lettura |
| cavity voltage | indicatore e numero kV | RFLevel | cavity voltage; solo numero |
| klystron power | forward | RFFrw | klystron power; lettura |
| klystron power | reverse | RFRvrsm | klystron power; nome VI RFRvrs |
| cavity phase | OFF / ON | PhsFdbkO | cavity phase |
| cavity phase | gain | PhsLpGn | cavity phase |
| cavity phase | ref (OFF) | PhsFdbkR | cavity phase |
| cavity phase | W. P. | PhaseWP | cavity phase; lettura |
| cavity phase | ph. detect | PhsFdbk | cavity phase; lettura |
| cavity phase / WINDOW | width e center | PhsWndwP e PhsWndwM | NON equivalenti: oggi sono le due soglie dirette, non centro/larghezza |
| TUNER | Tuning | TnrWP | TUNER; solo numero, senza strumento analogico |
| TUNER | detuning angle | TnrPhsSh | TUNER; impostabile |
| TUNER | tuner: barra e posizione numerica | tunerPosition | TUNER; solo numero |
| TUNER | Man / Auto | TnrMnAt | TUNER; oggi 0/1, senza caption Man/Auto |
| TUNER | UP | TnrUp | TUNER; oggi ON/OFF espliciti, non pressione/rilascio |
| TUNER | DOWN | TnrDw | TUNER; oggi ON/OFF espliciti, non pressione/rilascio |
| TUNER | spia limite superiore | TnrUpLSw | TUNER; lettura |
| TUNER | spia limite inferiore | TnrDwLSw | TUNER; lettura |
| 0-mode feedback | OFF / ON | ZMdFdbkO | 0-mode feedback |
| 0-mode feedback | reference | ZMdFdbkP | 0-mode feedback |
| 0-mode feedback | W. P. | ZMdFdbk | 0-mode feedback; lettura |
| 0-mode feedback | beam phase | BeamPhs | 0-mode feedback; lettura |
| 0-mode feedback | ErIn OnOf | ErInOnOf | 0-mode feedback |
| Modo RF | CW / IMP | IMPCW | RF; oggi 0/1, senza caption CW/IMP |
| Allarmi | INTLK | PLCAllar | Allarmi |
| Allarmi | FastIntk | FstIntlk | Allarmi |

Non confondere RFLevRef (RF level impostabile), RFLevel (lettura cavity
voltage) e RFLvRefA (level (off) dell'amplitude loop). Analogamente AbsPhsR
(RF Phase), PhaseWP (W.P.) e PhsFdbkR (ref (OFF)) sono tre canali distinti.
Le caption Man/Auto e CW/IMP sono presenti nelle sezioni nuove, ma i pulsanti
restano 0/1: la tabella identifica il canale senza dedurre la polarita hardware
dalla caption.

## Pulsanti e operazioni

| Originale | GUI/PV attuale | Stato |
|---|---|---|
| RESET (controllo LabVIEW chiamato ResetPLC) | RESET / SeqReset | Sequenza implementata: AGC OFF, RF OFF, solo anelli RfFbkOn=0, ResetPLC ON, attesa 500 ms, OFF |
| STOP (W_stop) | RF OFF / SeqRFOff | Sequenza implementata: AGC OFF, RF OFF, TnrMnAt OFF, solo anelli RfFbkOn=0 |
| START | START / SeqStart | Implementato; StartUseTune permette di includere/escludere TUNE 100000 per l'elemento selezionato |
| Impulso ResetPLC dentro RESET | ResetPLC / C_ResetPLC, pulsanti 0/1 | Controllo diretto aggiuntivo; NON equivale al RESET originale |
| MORE / LESS | Tutte le sezioni del display visibili | Espansione/riduzione non riprodotta |
| Menu RF_Cavity / selezione elemento | Macro P/R e display accumulatore/anelli | Selezione interattiva non riprodotta |
| Menu Save | Nessuno | Salvataggio configurazione non implementato |
| Menu Load e dialogo applicazione parametri | Nessuno | Caricamento/applicazione configurazione non implementati |
| loopSpeed | Nessun equivalente diretto nella GUI | Indicatore del ciclo LabVIEW non riprodotto; CYCLE_COUNT non ha lo stesso significato |

## Anelli: RF_Ring.bob

| Sezione originale | Etichetta originale | Canale attuale | Stato / differenza |
|---|---|---|---|
| RF feedback | OFF / ON | RfFbkOn | Campo numerico SETT, non interruttore; l'originale invia 0/5 |
| RF feedback | amplitude (ampltude nel VI) | Amplitud | Presente, sezione Feedback RF |
| RF feedback | phase | phaseFbk | Presente, sezione Feedback RF |
| RF feedback | slope | SlopeFbk | Presente, sezione Feedback RF |
| RF feedback | zero | ZeroFbk | Presente, sezione Feedback RF |
| RF feedback | Slide | SlideFbk | Lettura numerica, senza slider |
| klystron phase loop | OFF / ON | KlyFbkOn | Campo numerico SETT, non interruttore; nel VI il campo OFF seleziona 5.0, l'altro ramo 0: non uniformare a RfFbkOn |
| klystron phase loop | man phase | ManPhKly | Presente, sezione Klystron |
| klystron phase loop | W. P. | WpKlyFbk | Ora presente anche nella GUI |
| klystron phase loop | phase error | PhErrKly | Presente, sezione Klystron |
| klystron phase loop / WINDOW | width e center | LowThKly e HigThKly | Soglie dirette presenti; controlli centro/larghezza mancanti |
| Stato klystron | Klystron Ready | Klystron | Valore numerico presente, spia derivata mancante. Il VI calcola KlystronB con confronto Klystron > 3 |

Klystron e WpKlyFbk appartengono al dataset degli anelli, non a quello
RFSA1001: non sono semplicemente righe dimenticate nel display accumulatore.

## Differenze trasversali e aggiunte

- Non sono riprodotti strumenti analogici, barre, testi di stato, formati e
  unita visuali kV/kW del pannello originale. I numeri del dataset sono
  pubblicati senza una nuova conversione di scala; l'equivalenza del formato
  grafico e delle unita non va confusa con quella dei canali.
- La GUI abilita i comandi tramite CommandsEnabled e Connected. Non replica
  tutte le disabilitazioni per controllo del VI (per esempio tuner in funzione
  di TnrMnAt/busy, RESET in funzione degli allarmi/busy), ne lampeggi o tutte
  le presentazioni degli allarmi originali.
- La segnalazione originale COMUNICATION ERROR ha come riscontro funzionale
  Connected, LastError e DataQuality, con una presentazione diversa.
- Aggiunte diagnostiche: Simulation, CommandsEnabled, CommandStatus,
  CommandError, LastCommand; OnLine, ByPass, Remote e Busy sono ora mostrati
  esplicitamente. Altre PV diagnostiche esistono senza una casella nel display.
- RESET/RF OFF si fermano al primo errore TCP e indicano il passo fallito.
  Non e una conferma dell'esito hardware, ne la replica di un eventuale
  proseguimento della coda eventi LabVIEW dopo un errore.

Le mancanze operative principali sono finestre centro/larghezza,
gestione momentanea UP/DOWN, Load/Save e alcune presentazioni/abilitazioni
originali. WpKlyFbk e ora visualizzata nel display degli anelli.
