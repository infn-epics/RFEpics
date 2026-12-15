# RFS EPICS IOC

IOC Python per accumulatore e anelli RF DAΦNE, basato su
[epik8s-pyioc](https://github.com/infn-epics/epik8s-pyioc), iocmng e pythonSoftIOC.
Le schermate Phoebus riprendono le sezioni funzionali e le etichette del VI
`LAB GUI/LABVIEW/RFS/memcached/console/RF_Accumulator.vi`.
La tabella completa tra etichette LabVIEW, PV e funzioni mancanti e in
[docs/GUI_MAPPING.md](docs/GUI_MAPPING.md). Le versioni precedenti dei display
sono `opi/RF_Accumulator_OLD.bob` e `opi/RF_Ring_OLD.bob`.
I VI originali, il PDF RFS dataset e le relative estrazioni non sono distribuiti
nel repository. Configurazioni di sito e snapshot dei dati restano locali;
sono inclusi soltanto gli esempi di configurazione.

## Stato attuale

- Implementati decoder binari del dataset dinamico e statico, driver di lettura
  memcached, catalogo PV, simulazione e schermate `.bob`.
- Implementato invio DCS TCP di SETT/SWTC sulle PV esistenti, abilitabile con
  `dcs_enabled`. La risposta conferma l'accodamento, non il successo hardware.
  Nessun comando scrive nella cache. Implementate le sequenze RESET, RF OFF e
  START; TUNE e selezionabile per ogni esecuzione di START.
- Test locali verificano decoder, errori del driver e coerenza GUI/PV.
  L'avvio dell'IOC in WSL e la lettura del dataset reale da Phoebus su Windows
  sono stati verificati dall'operatore via Channel Access, usando la porta 5074.
  Il collaudo PVA e il test automatico di integrazione restano da eseguire.

## Avvio in simulazione

Su Linux con Python >=3.10 e le dipendenze EPICS del framework:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
pyioc check --spec src/rfs_ioc/pyioc.yaml
pyioc-run example.yaml --check
pyioc-run example.yaml
```

Le PV hanno prefisso `TEST:RFS:RFSA1001:`. Il simulatore non rappresenta la
fisica RF o interlock del PLC; rende verificabili le scritture dei singoli
canali, le sequenze RESET/RF OFF/START e i relativi readback simulati.

Aprire `opi/RF_Accumulator.bob` in Phoebus passando le macro `P` e `R`.
`P` e il prefisso IOC e `R` il nome dell'elemento; entrambi sono richiesti.
Esempio da launcher Phoebus:

```sh
phoebus.sh -resource 'opi/RF_Accumulator.bob?P=TEST:RFS&R=RFSA1001'
```

Per aprire direttamente un anello passare `P` e `R` analogamente, con `R` uguale
a `RFSEL001` o `RFSPS001` e un corrispondente device nell'IOC. I pulsanti
**Anello e−** e **Anello e+** dell'accumulatore ereditano `P` e passano il nome
di elemento appropriato come `R`.

```sh
phoebus.sh -resource 'opi/RF_Ring.bob?P=TEST:RFS&R=RFSEL001'
phoebus.sh -resource 'opi/RF_Ring.bob?P=TEST:RFS&R=RFSPS001'
```

Il display accumulatore non mostra i canali klystron/feedback RF che il PDF
documenta solo per gli anelli.

## Lettura reale memcached

Copiare `config/real.example.yaml`, sostituire il server e il prefisso EPICS,
quindi avviare con `pyioc-run <file.yaml>`. Non e necessario il fork statico
per leggere i valori ingegneristici: sono gia nel pacchetto dinamico.

| Dispositivo | Chiave predefinita | Byte dinamici |
|---|---|---:|
| Accumulatore | `RFSA1001_DYN` | 638 |
| Anello e- | `RFSEL001_DYN` | 950 |
| Anello e+ | `RFSPS001_DYN` | 950 |

`element` permette un nome EPICS diverso da quello dell'elemento DCS.
`dynamic_key` sovrascrive la chiave predefinita. `static_key` e opzionale e
senza default: il PDF non ne specifica il nome. Quando impostata, il fork
statico viene letto e validato a ogni connessione; non e ancora usato per
limiti di comando o conversioni.

`byte_order` ha default `big`, coerente col default di Flatten To String di
LabVIEW. Il PDF non dichiara l'impostazione del produttore: verificarla con un
dump reale; `little` e configurabile. I nomi sono reinterpretati dai byte,
mai convertiti numericamente da float.

I canali vengono associati per nome. La variante `RFRvrs` presente nel VI
viene normalizzata a `RFRvrsm`, come nel PDF. Valori mancanti,
conteggi inattesi, nomi duplicati e pacchetti incompleti generano un errore,
senza sostituire le misure con zeri. Il runtime iocmng gestisce gli errori
di lettura e la riconnessione. Il client memcached usa timeout finiti.

Le misure dinamiche `NaN`, `+inf` e `-inf` non interrompono la connessione:
vengono pubblicate sui readback e sulle PV `_Raw` con allarme READ/INVALID.
Le altre PV continuano ad aggiornarsi. `InvalidCount` conta le PV non finite
(inclusi raw e setpoint); `DataQuality` riassume i nomi, con elenco completo
nel log solo quando cambia. Al ritorno di valori finiti l'allarme si cancella.
I setpoint `_SP` non ricevono valori non finiti: conservano la richiesta
precedente, mentre il relativo readback segnala INVALID. Non si trasformano
misure mancanti in zeri e non si generano scritture al dispositivo.

**Freschezza:** il dataset non contiene timestamp o contatore del produttore.
`LastReadTime` indica una lettura riuscita della cache; non certifica che il
produttore stia aggiornando le misure. Una cache che restituisce dati vecchi
ma formalmente validi non e distinguibile con la sola specifica disponibile.

## PV e comandi

Catalogo completo: [docs/PVS.md](docs/PVS.md).

- ADC: `<canale>` e `<canale>_Raw`, sola lettura.
- DAC: `<canale>` (setting riportato dal DCS), `<canale>_Raw`,
  `<canale>_SP` (richiesta operatore, inviata tramite SETT).
- Digitali: `<canale>`; `C_<canale>` per i controlli, esclusi i quattro ingressi
  di finecorsa/allarme. I valori 0 e 1 inviano rispettivamente SWTC OFF e ON.
- Diagnostica: stato, console, maschere di errore, flag di sistema,
  `Connected`, `LastError`, `LastErrorLong`, `Simulation`, `CommandsEnabled`,
  `CommandStatus`, `CommandError`, `LastCommand`, `LastCommandTime`.

Le maschere U32 sono esposte come DOUBLE per conservare tutti i 32 bit,
compreso il bit alto, senza overflow del LONG EPICS con segno.
Le unita fisiche non sono dichiarate nel PDF e non vengono inventate.
`PhsWndwP/M` e `LowThKly/HigThKly` sono esposti come canali originali:
non viene applicata una trasformazione centro/larghezza non ancora verificata.
I pulsanti digitali inviano 0/1 al singolo canale: non rappresentano le
sequenze composite. I due pulsanti separati RESET e RF OFF nella barra
superiore eseguono invece le sequenze seguenti, anche in simulazione:

| Pulsante / PV comando | Sequenza |
|---|---|
| RESET / `SeqReset` | AGC OFF, RF OFF, solo anelli RfFbkOn=0, ResetPLC ON, attesa 500 ms, ResetPLC OFF |
| RF OFF / `SeqRFOff` | AGC OFF, RF OFF, TnrMnAt OFF, solo anelli RfFbkOn=0 |

Scrivere 1 alla PV comando avvia la sequenza; il framework ripristina 0
al termine, anche su errore. I pulsanti seguono la stessa abilitazione dei
comandi singoli. La sequenza occupa il worker del driver fino al termine:
altre richieste dello stesso IOC restano in coda, e il polling riprende dopo
la sequenza. Non blocca il dispatcher EPICS o le altre istanze dispositivo.
La pausa di RESET decorre dalla risposta di accodamento a ResetPLC ON;
non misura la durata effettiva dell'impulso sull'hardware.

Al primo errore la sequenza si ferma senza ritentare o inviare i passi
successivi. `CommandStatus` identifica sequenza e passo fallito; i passi gia
accodati non vengono annullati. In caso di errore su ResetPLC ON/OFF lo stato
hardware resta incerto, come per una scrittura singola. Non viene verificata
la cancellazione degli allarmi del PLC.

### START con TUNE selezionabile

Il pulsante START scrive 1 a `SeqStart`. La sequenza legge RFOnOff, AGCOnOff
e TnrMnAt, spegne quelli accesi e attende che le tre letture siano OFF.
Se `StartUseTune=1` invia `190 TUNE <elemento> 100000` (console configurabile),
altrimenti salta l'invio. Attende Busy=false, invia ResetPLC ON, attende 500 ms,
invia ResetPLC OFF e attende nuovamente Busy=false. Accende RFOnOff, attende
5 secondi, accende AGCOnOff e TnrMnAt. Solo per gli anelli termina con SETT
RfFbkOn=5.0. I tre canali vengono accesi anche se inizialmente erano spenti.

La OPI offre i pulsanti **Includi TUNE / Escludi TUNE** e la spia `StartUseTune`.
L'opzione e indipendente per ciascun elemento e viene acquisita all'inizio
di START; la spia `StartTuneUsed` mostra l'opzione acquisita nell'ultima
esecuzione. Una modifica durante START vale per la successiva richiesta.
Non invia alcun comando DCS quando si cambia il booleano.

```yaml
start_use_tune: true
start_wait_timeout: 30.0
```

`start_use_tune` e il valore iniziale al riavvio (default true); la modifica
via PV non viene salvata nel file. `start_wait_timeout` limita, separatamente,
ciascuna delle tre attese sui readback. Le attese di 500 ms e 5 s sono fisse.
La condizione Busy=false replica il LabVIEW: non richiede una precedente
transizione a true. Anche saltando TUNE si mantiene il controllo Busy=false.

Durante START `StartBusy=1` e `StartState` mostra il passo corrente; i controlli
di scrittura della OPI sono disabilitati. Il worker serializza le richieste
del dispositivo; i put esterni possono restare in coda fino a fine sequenza.
START effettua e pubblica letture memcached durante le attese, mentre gli altri
dispositivi continuano a lavorare con i propri worker. Le letture non includono
un timestamp del produttore: vale il limite di freschezza descritto sopra.

Al primo errore TCP, lettura invalida o timeout, START si ferma e indica il
passo fallito in `StartState` e il dettaglio in `CommandError`/log. Non ritenta
e non annulla i passi gia inviati. All'uscita `StartBusy` e `SeqStart` tornano
a 0 anche su errore; la chiusura dell'IOC interrompe le attese ed evita i passi
successivi. Il completamento della sequenza non verifica l'esito hardware
di TUNE o l'accensione finale. Non esiste una PV per inviare TUNE da solo.

### Abilitare i comandi reali

La copia locale `config/real.yaml` e configurata per il Devil 601. Negli
altri file aggiungere questi parametri (globali o per dispositivo):

```yaml
dcs_enabled: true
dcs_server: 192.168.198.159
dcs_port: 6342
dcs_timeout: 3.0
dcs_console: 190
```

Riavviare l'IOC, mantenendo le porte CA usate nell'impianto:

```sh
EPICS_CAS_SERVER_PORT=5074 EPICS_CA_SERVER_PORT=5074 pyioc-run config/real.yaml
```

Con `CommandsEnabled=1` e `Connected=1` i controlli Phoebus si abilitano.
`CommandsEnabled` indica la configurazione, non una connessione TCP verificata;
`Connected` continua a riferirsi alla lettura memcached. Nessun comando viene
inviato all'avvio o durante il polling. Con `dcs_enabled: false` le scritture
reali sono rifiutate, anche se effettuate fuori dalla GUI.

Ogni scrittura apre una connessione TCP, invia una sola richiesta con framing
big-endian (indipendente da `byte_order` della cache), legge la risposta e
chiude la connessione. Il timeout limita lo scambio; non ci sono ritentativi
automatici. SETT invia il valore ingegneristico: conversione DAC e limiti
sono applicati dal Devil. Non si aggiungono prenotazioni RESV automatiche.

`CommandStatus` indica `Queued; HW not verified` quando il servlet conferma
l'accodamento. In caso di timeout o errore indica `Failed; execution unknown`:
il comando potrebbe essere stato accodato prima del problema. `CommandError`
conserva l'ultimo errore fino alla richiesta successiva, anche se memcached
continua a funzionare. `LastCommand` e `CommandError` sono stringhe EPICS
limitate a 39 byte; il log riporta comando ed errore completi.
`LastCommandTime` e l'istante Unix dell'ultimo tentativo di invio.
Le letture e i setpoint pubblicati tornano dal dataset, senza inventare un
riscontro hardware sulla base della risposta TCP. La conferma di un put CA
indica la consegna al framework, non la conclusione dello scambio DCS.

I pulsanti digitali rimangono comandi espliciti ON/OFF: per TnrUp/TnrDw usare
OFF per arrestare, e per ResetPLC usare OFF per terminare l'attivazione.
Non sono pulsanti momentanei o sequenze RESET del pannello originale.
RfFbkOn/KlyFbkOn degli anelli sono SETT numerici, non SWTC.
Le evidenze recuperate dai VI sono in [docs/DCS.md](docs/DCS.md).

## Container ed epik8s

```sh
docker build -t rfs-ioc:local .
docker run --rm --network host \
  -v "$PWD/example.yaml:/tmp/iocconfig.yaml:ro" rfs-ioc:local
```

Il container usa `pyioc-run` e legge `/tmp/iocconfig.yaml` secondo il framework.
Le GUI sono incluse in `/opt/opi/rfs`.

L'immagine e pubblicata su GHCR come `ghcr.io/infn-epics/rfs` (pubblica):
la CI (`.github/workflows/ci.yml`) esegue test e build a ogni push e la
pubblica a ogni tag `v*`, con il tag della versione e `latest`. Prima release:
`ghcr.io/infn-epics/rfs:0.1.0`.

```sh
docker pull ghcr.io/infn-epics/rfs:0.1.0
```

`deploy/values.example.yaml` contiene un esempio da adattare alla rete del
sito. Per il launcher epik8s le GUI sono in `epik8s-opi/rfs-opi/`.

## Sviluppo e verifica

```sh
python tools/generate_opi.py
python -m pytest -q
```

`catalog.py` e la fonte unica delle PV e genera la configurazione iocmng per
ogni dispositivo: accumulatore e anelli hanno cataloghi diversi. Il generatore
aggiorna le due GUI e l'inventario PV. I test usano pacchetti sintetici costruiti
dagli offset del PDF, non acquisizioni reali. Il test di integrazione CA e
eseguibile su Linux dopo l'installazione di tutte le dipendenze:

```sh
RFS_TEST_CA=1 python -m pytest tests/test_ca.py -q
```

La verifica manuale ha confermato il formato del dataset reale e la lettura
via CA nelle GUI Phoebus. Restano da verificare PVA, il test automatico di
integrazione e il collaudo dei comandi DCS sull'impianto. I test TCP usano
esclusivamente un Devil fittizio su localhost.

## Diagnosi: IOC silenzioso o PV non raggiungibili da WSL

Avviare dalla stessa virtualenv in cui e stato installato il progetto:

```sh
python -u -m epik8s_pyioc.runner example.yaml
```

Il log ora indica costruzione PV, caricamento database, `iocInit`, avvio dei
task e `IOC running`. Dopo quest'ultimo messaggio l'attesa e normale.
`python src/rfs_ioc/ioc.py` non e il launcher supportato; `--check` valida la
configurazione e termina senza pubblicare PV.

In un secondo terminale WSL, con la stessa virtualenv:

```sh
python tools/check_pvs.py --address 127.0.0.1
```

Lo script richiede caproto (incluso in `.[test]`). Se tutte le letture riescono,
il server CA e raggiungibile in WSL. `Connected=0` indica un problema del driver,
non della connessione Channel Access. Se la configurazione usa un altro prefisso,
specificarlo con `--prefix <iocprefix>:<device>`.

Per Phoebus su Windows, individuare l'IPv4 WSL con `hostname -I` dentro WSL.
Copiare `opi/wsl.properties.example` in `opi/wsl.properties`, sostituire
`WSL_IP` con quell'indirizzo e riavviare Phoebus caricando il file tramite
`-settings <percorso-del-file>`. Il file imposta un indirizzo CA esplicito;
non modifica firewall o rete di Windows. Le preferenze valgono per il client
CA standard Phoebus/JCA, senza override `-Djca.use_env=true`.

Se la lettura locale riesce e Phoebus ancora non vede le PV, eseguire lo stesso
probe da Windows con `--address <IPv4-WSL>`. Un errore anche da Windows indica
un problema di raggiungibilita/interfaccia/porta; una lettura riuscita indirizza
la diagnosi alle preferenze Phoebus e alle macro P/R del display.

### Dataset con elenco DAC vuoto

Un elenco DAC di lunghezza zero viene accettato se ADC, digitali e resto del
pacchetto sono validi. Le letture disponibili continuano ad aggiornarsi e la
connessione resta attiva. I readback DAC e `_Raw` mancanti sono NaN con allarme
READ/INVALID; `DataQuality` e `InvalidCount` segnalano i valori non disponibili.
I setpoint `_SP` mantengono il valore precedente e i comandi restano utilizzabili.
Al ritorno dei DAC le riletture riprendono automaticamente. Conteggi parziali
inattesi e pacchetti corrotti continuano a essere rifiutati.
