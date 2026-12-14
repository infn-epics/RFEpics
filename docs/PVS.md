# Inventario PV

Prefisso: `$(P):$(R):`. Le unita fisiche non sono specificate nel PDF.

| PV | Tipo EPICS | Accesso | Presente |
|---|---|---|---|
| `BeamPhs` | float | ro | tutti |
| `BeamPhs_Raw` | float | ro | tutti |
| `PhaseWP` | float | ro | tutti |
| `PhaseWP_Raw` | float | ro | tutti |
| `AGCWP` | float | ro | tutti |
| `AGCWP_Raw` | float | ro | tutti |
| `RFFrw` | float | ro | tutti |
| `RFFrw_Raw` | float | ro | tutti |
| `RFLevel` | float | ro | tutti |
| `RFLevel_Raw` | float | ro | tutti |
| `RFRvrsm` | float | ro | tutti |
| `RFRvrsm_Raw` | float | ro | tutti |
| `PhsFdbk` | float | ro | tutti |
| `PhsFdbk_Raw` | float | ro | tutti |
| `TnrWP` | float | ro | tutti |
| `TnrWP_Raw` | float | ro | tutti |
| `ZMdFdbk` | float | ro | tutti |
| `ZMdFdbk_Raw` | float | ro | tutti |
| `SlideFbk` | float | ro | anelli |
| `SlideFbk_Raw` | float | ro | anelli |
| `PhErrKly` | float | ro | anelli |
| `PhErrKly_Raw` | float | ro | anelli |
| `WpKlyFbk` | float | ro | anelli |
| `WpKlyFbk_Raw` | float | ro | anelli |
| `Klystron` | float | ro | anelli |
| `Klystron_Raw` | float | ro | anelli |
| `AbsPhsR` | float | ro | tutti |
| `AbsPhsR_Raw` | float | ro | tutti |
| `PhsFdbkR` | float | ro | tutti |
| `PhsFdbkR_Raw` | float | ro | tutti |
| `RFLevRef` | float | ro | tutti |
| `RFLevRef_Raw` | float | ro | tutti |
| `AGCGain` | float | ro | tutti |
| `AGCGain_Raw` | float | ro | tutti |
| `PhsLpGn` | float | ro | tutti |
| `PhsLpGn_Raw` | float | ro | tutti |
| `PhsWndwP` | float | ro | tutti |
| `PhsWndwP_Raw` | float | ro | tutti |
| `PhsWndwM` | float | ro | tutti |
| `PhsWndwM_Raw` | float | ro | tutti |
| `RFLvRefA` | float | ro | tutti |
| `RFLvRefA_Raw` | float | ro | tutti |
| `TnrPhsSh` | float | ro | tutti |
| `TnrPhsSh_Raw` | float | ro | tutti |
| `ZMdFdbkP` | float | ro | tutti |
| `ZMdFdbkP_Raw` | float | ro | tutti |
| `Amplitud` | float | ro | anelli |
| `Amplitud_Raw` | float | ro | anelli |
| `phaseFbk` | float | ro | anelli |
| `phaseFbk_Raw` | float | ro | anelli |
| `SlopeFbk` | float | ro | anelli |
| `SlopeFbk_Raw` | float | ro | anelli |
| `ZeroFbk` | float | ro | anelli |
| `ZeroFbk_Raw` | float | ro | anelli |
| `ManPhKly` | float | ro | anelli |
| `ManPhKly_Raw` | float | ro | anelli |
| `LowThKly` | float | ro | anelli |
| `LowThKly_Raw` | float | ro | anelli |
| `HigThKly` | float | ro | anelli |
| `HigThKly_Raw` | float | ro | anelli |
| `RfFbkOn` | float | ro | anelli |
| `RfFbkOn_Raw` | float | ro | anelli |
| `KlyFbkOn` | float | ro | anelli |
| `KlyFbkOn_Raw` | float | ro | anelli |
| `AbsPhsR_SP` | float | rw | tutti |
| `PhsFdbkR_SP` | float | rw | tutti |
| `RFLevRef_SP` | float | rw | tutti |
| `AGCGain_SP` | float | rw | tutti |
| `PhsLpGn_SP` | float | rw | tutti |
| `PhsWndwP_SP` | float | rw | tutti |
| `PhsWndwM_SP` | float | rw | tutti |
| `RFLvRefA_SP` | float | rw | tutti |
| `TnrPhsSh_SP` | float | rw | tutti |
| `ZMdFdbkP_SP` | float | rw | tutti |
| `Amplitud_SP` | float | rw | anelli |
| `phaseFbk_SP` | float | rw | anelli |
| `SlopeFbk_SP` | float | rw | anelli |
| `ZeroFbk_SP` | float | rw | anelli |
| `ManPhKly_SP` | float | rw | anelli |
| `LowThKly_SP` | float | rw | anelli |
| `HigThKly_SP` | float | rw | anelli |
| `RfFbkOn_SP` | float | rw | anelli |
| `KlyFbkOn_SP` | float | rw | anelli |
| `TnrUpLSw` | bool | ro | tutti |
| `TnrDwLSw` | bool | ro | tutti |
| `PLCAllar` | bool | ro | tutti |
| `FstIntlk` | bool | ro | tutti |
| `ZMdFdbkO` | bool | ro | tutti |
| `C_ZMdFdbkO` | bool | rw | tutti |
| `TnrDw` | bool | ro | tutti |
| `C_TnrDw` | bool | rw | tutti |
| `ResetPLC` | bool | ro | tutti |
| `C_ResetPLC` | bool | rw | tutti |
| `IMPCW` | bool | ro | tutti |
| `C_IMPCW` | bool | rw | tutti |
| `TnrUp` | bool | ro | tutti |
| `C_TnrUp` | bool | rw | tutti |
| `AGCOnOff` | bool | ro | tutti |
| `C_AGCOnOff` | bool | rw | tutti |
| `PhsFdbkO` | bool | ro | tutti |
| `C_PhsFdbkO` | bool | rw | tutti |
| `TnrMnAt` | bool | ro | tutti |
| `C_TnrMnAt` | bool | rw | tutti |
| `RFOnOff` | bool | ro | tutti |
| `C_RFOnOff` | bool | rw | tutti |
| `ErInOnOf` | bool | ro | tutti |
| `C_ErInOnOf` | bool | rw | tutti |
| `tunerPosition` | float | ro | tutti |
| `ElementName` | string | ro | tutti |
| `DeviceStatus` | int | ro | tutti |
| `ConsoleName` | int | ro | tutti |
| `ErrorMask` | float | ro | tutti |
| `ErrorMaskADC` | float | ro | tutti |
| `ErrorMaskDAC` | float | ro | tutti |
| `ErrorMaskIO` | float | ro | tutti |
| `OnLine` | bool | ro | tutti |
| `ByPass` | bool | ro | tutti |
| `Remote` | bool | ro | tutti |
| `Busy` | bool | ro | tutti |
| `Simulation` | bool | ro | tutti |
| `CommandsEnabled` | bool | ro | tutti |
| `LastReadTime` | float | ro | tutti |
| `CommandStatus` | string | ro | tutti |
| `CommandError` | string | ro | tutti |
| `LastCommand` | string | ro | tutti |
| `LastCommandTime` | float | ro | tutti |
| `StartUseTune` | bool | rw | tutti |
| `StartBusy` | bool | ro | tutti |
| `StartTuneUsed` | bool | ro | tutti |
| `StartState` | string | ro | tutti |
| `SeqReset` | bool | cmd | tutti |
| `SeqRFOff` | bool | cmd | tutti |
| `SeqStart` | bool | cmd | tutti |

Diagnostica aggiuntiva: `Connected`, `LastError`, `LastErrorLong`, `InvalidCount`, `DataQuality` e PV standard iocmng.
Le PV RW inviano SETT/SWTC quando dcs_enabled=true; altrimenti il driver reale rifiuta le scritture.
`SeqReset` e `SeqRFOff`: scrivere 1 per avviare RESET/RF OFF; il framework ripristina 0 al termine, anche su errore.
`SeqStart`: avvia START; `StartUseTune` (0/1) seleziona TUNE per la prossima esecuzione. Default true da start_use_tune.
`StartState`, `StartBusy` e `StartTuneUsed` indicano passo corrente, esecuzione in corso e opzione acquisita all'avvio.
`CommandsEnabled` indica configurazione abilitata, non connessione TCP o successo HW.
`CommandStatus`/`CommandError` conservano l'esito fino al prossimo comando; `LastCommandTime` e Unix time della richiesta.
I valori `_Raw` sono letture grezze; i DAC senza suffisso sono i setting pubblicati dal DCS.
`LastReadTime` e Unix time della lettura della cache, non timestamp della misura.
