# RFS EPICS IOC

IOC Python per accumulatore e anelli RF DAΦNE, basato su
[epik8s-pyioc](https://github.com/infn-epics/epik8s-pyioc), iocmng e pythonSoftIOC.
Le schermate Phoebus riprendono i gruppi funzionali e i nomi del VI
`LAB GUI/LABVIEW/RFS/memcached/console/RF_Accumulator.vi`.
I VI originali, il PDF RFS dataset e le relative estrazioni non sono distribuiti
nel repository. Configurazioni di sito e snapshot dei dati restano locali;
sono inclusi soltanto gli esempi di configurazione.

## Stato attuale

- Implementati decoder binari del dataset dinamico e statico, driver di lettura
  memcached, catalogo PV, simulazione e schermate `.bob`.
- **Invio comandi DCS reali ancora da implementare**: il PDF descrive i dati, non
  il protocollo di comando. Le scritture funzionano nel simulatore. In modalita
  reale `CommandsEnabled=0`, i controlli GUI sono disabilitati e il driver rifiuta
  le scritture. Nessun comando scrive nella cache.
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
fisica RF e non riproduce sequenze o interlock del PLC; rende verificabili le
scritture dei singoli canali e i relativi readback.

Aprire `opi/RF_Accumulator.bob` in Phoebus con macro `P=TEST:RFS,R=RFSA1001`.
I default sono gia nel display. Esempio da launcher Phoebus:

```sh
phoebus.sh -resource 'opi/RF_Accumulator.bob?P=TEST:RFS&R=RFSA1001'
```

Per gli anelli usare `opi/RF_Ring.bob`, con R uguale a `RFSEL001` o `RFSPS001`
e un corrispondente device nell'IOC. Il display accumulatore non mostra i canali
klystron/feedback RF che il PDF documenta solo per gli anelli.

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
  `<canale>_SP` (richiesta operatore, al momento solo simulata).
- Digitali: `<canale>`; `C_<canale>` per i controlli, esclusi i quattro ingressi
  di finecorsa/allarme. Direzione e semantica dei comandi devono essere
  confermate con la specifica DCS prima di abilitare l'impianto.
- Diagnostica: stato, console, maschere di errore, flag di sistema,
  `Connected`, `LastError`, `LastErrorLong`, `Simulation`, `CommandsEnabled`.

Le maschere U32 sono esposte come DOUBLE per conservare tutti i 32 bit,
compreso il bit alto, senza overflow del LONG EPICS con segno.
Le unita fisiche non sono dichiarate nel PDF e non vengono inventate.
`PhsWndwP/M` e `LowThKly/HigThKly` sono esposti come canali originali:
non viene applicata una trasformazione centro/larghezza non ancora verificata.
I pulsanti digitali inviano 0/1 al singolo canale: non rappresentano le
sequenze composite START, RESET o RF OFF del VI originale.

Per completare DCS servono framing, codici dei pacchetti, console/unit ID,
formato e limiti dei parametri, acknowledgement, errori, ownership e sequenze.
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
integrazione e, dopo l'implementazione, il percorso dei comandi DCS.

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
