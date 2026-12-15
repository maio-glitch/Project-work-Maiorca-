# Simulazione e pianificazione dei processi di raccolta agricola mediante Python: il caso Maccarese S.p.A.

Project work — Informatica per le aziende digitali (L-31), Università Pegaso. Tema 1, traccia 15.

## Obiettivo

Il programma simula la raccolta e le lavorazioni successive di frumento duro, mais da insilato ed erba medica. Genera le quantità del lotto in modo casuale, confronta tre scenari sul medesimo carico e calcola i giorni di completamento dei singoli prodotti e del lotto complessivo.

Il caso è ispirato all'azienda agricola Maccarese S.p.A. Le colture sono documentate nelle fonti pubbliche elencate in fondo. Quantità, tempi, capacità e sequenze operative sono ipotesi didattiche, non dati gestionali rilevati presso l'azienda. Il modello considera lotti pronti all'avvio, anche se nella realtà le colture hanno calendari stagionali diversi. La massa è conservata come equivalente alla raccolta: non si simulano perdite o riduzioni di umidità.

## File

| File | Contenuto |
| --- | --- |
| `simulazione_maccarese.py` | Programma e funzioni di simulazione |
| `configurazione.json` | Intervalli, capacità, tempi e scenari modificabili |
| `test_simulazione.py` | Test automatici con unittest |
| `risultati.csv` | Riepilogo dei tempi e delle quantità per prodotto e scenario |
| `registro_giornaliero.csv` | Registro delle lavorazioni e delle risorse giornaliere |
| `output.txt` | Report testuale di un'esecuzione riproducibile |
| `esito_test.txt` | Esito dell'esecuzione dei test |
| `requirements.txt` | Indicazione delle dipendenze |

## Esecuzione

È sufficiente Python 3.9 o successivo. Non occorre installare librerie esterne. Scaricare i file nella stessa directory, aprire un terminale in tale directory e digitare:

```bash
python simulazione_maccarese.py --seed 42
python -m unittest -v test_simulazione
```

Su sistemi in cui Python 3 è richiamato con `python3`, sostituire `python` con `python3`. Il seed 42 serve esclusivamente a riprodurre i risultati di esempio. Per una nuova estrazione casuale, eseguire senza seed. Per non sovrascrivere i risultati allegati, utilizzare una directory diversa:

```bash
python simulazione_maccarese.py --output-dir nuova_simulazione
```

L'opzione `--config` permette di utilizzare una configurazione JSON alternativa. La configurazione predefinita viene letta dalla directory del programma. Per riprodurre i file allegati usare il JSON originale e il seed 42.

## Modello produttivo

| Prodotto | Intervallo (t) | Limite raccolta (t/giorno) | Sequenza e minuti per tonnellata |
| --- | ---: | ---: | --- |
| Frumento duro | 80–140 | 45 | Mietitrebbiatura 7; trasporto 3; stoccaggio 2 |
| Mais | 100–180 | 60 | Trinciatura 5; trasporto 3; insilamento 3 |
| Erba medica | 40–75 | 30 | Sfalcio 6; imballaggio 8; trasporto e stoccaggio 4 |

Dopo lo sfalcio sono previsti due giorni interi aggiuntivi di essiccazione passiva. Ogni fase può iniziare non prima del giorno successivo a quello in cui è stata lavorata la relativa frazione di lotto nella fase precedente. Questa discretizzazione giornaliera è una semplificazione, non una durata tecnica misurata sul campo.

Le fasi attive consumano un monte ore equivalente di squadra condiviso; tale monte può comprendere più operatori e mezzi. I tempi per unità sono ipotetici. Il modello non distingue i singoli mezzi né risolve un problema di ottimizzazione globale. Le priorità ruotano giornalmente e, all'interno di un prodotto, le fasi a valle sono esaminate per prime. Le code FIFO conservano le frazioni in attesa di lavorazione.

| Scenario | Capacità complessiva di raccolta (t/giorno) | Ore equivalenti di squadra/giorno |
| --- | ---: | ---: |
| Ordinario | 90 | 16 |
| Favorevole | 120 | 24 |
| Sfavorevole | 55 | 10 |

Il limite complessivo si applica alla somma delle quantità raccolte di tutti i prodotti nello stesso giorno. Ogni prelievo riduce il residuo condiviso; il limite non si rigenera per ogni coltura. Il limite individuale si applica alla prima fase di ogni prodotto. Anche le lavorazioni successive consumano il monte ore condiviso. Masse e tempi sono contabilizzati internamente come kg e millesimi di minuto: il costo di 1 kg in millesimi di minuto coincide numericamente con il tempo unitario in minuti per tonnellata.

## Risultati dell'esecuzione di esempio (seed 42)

Lotto: 120 t di frumento, 114 t di mais e 41 t di erba medica, per un totale di 275 t.

| Scenario | Fine frumento | Fine mais | Fine erba medica | Fine intero lotto |
| --- | ---: | ---: | ---: | ---: |
| Ordinario | 6 | 5 | 7 | 7 |
| Favorevole | 5 | 4 | 6 | 6 |
| Sfavorevole | 8 | 7 | 9 | 9 |

I valori indicano il giorno di completamento a partire dal giorno 1. Il CSV distingue il giorno iniziale, quello finale e la durata inclusiva dal primo intervento del singolo prodotto. La durata del lotto è il giorno di completamento dell'ultimo prodotto, non la somma delle durate. Il monte ore complessivo di lavoro attivo è 57,2 ore in tutti e tre gli scenari, perché le quantità e i tempi unitari sono uguali; cambiano i vincoli giornalieri e la distribuzione del lavoro.

Nel registro giornaliero le colonne `raccolta_totale_kg` e `limite_raccolta_kg` permettono di verificare il vincolo complessivo; le colonne `tempo_usato_milliminuti` e `limite_tempo_milliminuti` verificano il monte ore (dividere per 60.000 per ottenere le ore). Le altre colonne riportano le masse raccolte, completate e lavorate per fase. I giorni senza lavorazioni, se presenti, sono inclusi nella durata.

## Verifiche e limiti

I test controllano la riproducibilità, gli intervalli casuali, la condivisione delle capacità e delle ore, i limiti individuali, le precedenze, l'attesa, la conservazione delle masse, i tempi di completamento, la configurazione e gli estremi delle quantità. I risultati sono simulati; il modello non include previsioni meteo, umidità, costi, guasti, disponibilità stagionale o vincoli specifici dei singoli macchinari. Un'eventuale applicazione operativa richiederebbe calibrazione con dati aziendali.

## Fonti di riferimento

- Maccarese S.p.A., [Agricoltura](https://www.maccaresespa.com/agricoltura/).
- Maccarese S.p.A., [documento Intersezioni (2021)](https://www.maccaresespa.com/wp-content/uploads/2021/04/Intersezioni_2021.pdf), p. 1: piano colturale con mais, medica e frumento duro.
- Python Software Foundation, [random](https://docs.python.org/3/library/random.html), [collections](https://docs.python.org/3/library/collections.html), [unittest](https://docs.python.org/3/library/unittest.html).
