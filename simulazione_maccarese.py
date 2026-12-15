"""Simulazione didattica di tre raccolte agricole, con risorse condivise."""
import argparse
import csv
import json
import random
from collections import deque
from pathlib import Path


CONFIG = Path(__file__).with_name('configurazione.json')


def intero(valore, minimo=1):
    """Accetta esclusivamente interi entro il limite inferiore."""
    if type(valore) is not int or valore < minimo:
        raise ValueError(f'Valore intero non valido: {valore!r} (minimo {minimo})')
    return valore


def valida_configurazione(config):
    prodotti = config['prodotti']
    if len(prodotti) < 3:
        raise ValueError('Occorrono almeno tre prodotti.')
    for p in prodotti.values():
        minimo = intero(p['quantita_min_t'])
        if intero(p['quantita_max_t']) < minimo:
            raise ValueError('Intervallo delle quantita non valido.')
        intero(p['capacita_raccolta_t_giorno'])
        if len(p['fasi']) < 2:
            raise ValueError('Occorrono almeno due fasi per prodotto.')
        if len({f['nome'] for f in p['fasi']}) != len(p['fasi']):
            raise ValueError('I nomi delle fasi devono essere distinti per prodotto.')
        for f in p['fasi']:
            intero(f['minuti_per_t'])
            intero(f['attesa_giorni'], 0)
        if p['fasi'][-1]['attesa_giorni'] != 0:
            raise ValueError('L ultima fase non puo avere un attesa successiva.')
    if len({tuple(f['nome'] for f in p['fasi']) for p in prodotti.values()}) < 2:
        raise ValueError('Occorrono almeno due sequenze differenti.')
    if not config['scenari']:
        raise ValueError('Occorre almeno uno scenario.')
    for s in config['scenari'].values():
        intero(s['capacita_complessiva_t_giorno'])
        intero(s['ore_squadra_giorno'])
        if any(f['minuti_per_t'] > s['ore_squadra_giorno'] * 60000
               for p in prodotti.values() for f in p['fasi']):
            raise ValueError('Tempo giornaliero insufficiente per lavorare un kg.')
    intero(config['giorni_massimi'])
    return config


def carica_configurazione(percorso=CONFIG):
    with Path(percorso).open(encoding='utf-8') as file:
        return valida_configurazione(json.load(file))


def genera_quantita(prodotti, seed=None):
    """Genera una domanda casuale in tonnellate intere per ogni prodotto."""
    rng = random.Random(seed)
    return {nome: rng.randint(p['quantita_min_t'], p['quantita_max_t'])
            for nome, p in prodotti.items()}


def disponibili(coda, giorno):
    return sum(kg for data, kg in coda if data <= giorno)


def preleva(coda, giorno, kg):
    """Preleva una quantita disponibile rispettando l'ordine FIFO."""
    while kg:
        data, lotto = coda.popleft()
        if data > giorno:
            raise RuntimeError('Tentativo di lavorare un lotto non disponibile.')
        preso = min(kg, lotto)
        kg -= preso
        if lotto > preso:
            coda.appendleft((data, lotto - preso))


def simula(config, quantita_t, nome_scenario):
    """Pianifica a giorni interi e restituisce riepilogo e registro giornaliero.

    Le masse sono espresse internamente in kg; i tempi in millesimi di
    minuto, per applicare i limiti senza errori di arrotondamento.
    """
    valida_configurazione(config)
    prodotti = config['prodotti']
    scenario = config['scenari'][nome_scenario]
    nomi = list(prodotti)
    if set(quantita_t) != set(nomi):
        raise ValueError('Le quantita devono corrispondere ai prodotti configurati.')
    obiettivi = {n: intero(quantita_t[n]) * 1000 for n in nomi}
    code = {n: [deque() for _ in prodotti[n]['fasi']] for n in nomi}
    for n in nomi:
        code[n][0].append((1, obiettivi[n]))
    completati = dict.fromkeys(nomi, 0)
    minuti_millesimi = dict.fromkeys(nomi, 0)
    inizio = dict.fromkeys(nomi, None)
    fine = dict.fromkeys(nomi, None)
    registro = []
    limite_kg = scenario['capacita_complessiva_t_giorno'] * 1000
    limite_tempo = scenario['ore_squadra_giorno'] * 60000
    giorno = 0

    while any(completati[n] < obiettivi[n] for n in nomi):
        giorno += 1
        if giorno > config['giorni_massimi']:
            raise RuntimeError('Superato il limite di giorni: verificare i parametri.')
        residuo_kg = limite_kg
        residuo_tempo = limite_tempo
        raccolti = dict.fromkeys(nomi, 0)
        finiti_oggi = dict.fromkeys(nomi, 0)
        lavorati = {n: [0] * len(prodotti[n]['fasi']) for n in nomi}
        # La priorita ruota ogni giorno per ridurre la precedenza sistematica.
        offset = (giorno - 1) % len(nomi)
        ordine = nomi[offset:] + nomi[:offset]
        for n in ordine:
            p = prodotti[n]
            # Le fasi a valle hanno precedenza per smaltire i semilavorati.
            for i in reversed(range(len(p['fasi']))):
                fase = p['fasi'][i]
                costo = fase['minuti_per_t']
                kg = min(disponibili(code[n][i], giorno), residuo_tempo // costo)
                if i == 0:
                    kg = min(kg, residuo_kg,
                             p['capacita_raccolta_t_giorno'] * 1000 - raccolti[n])
                if kg == 0:
                    continue
                preleva(code[n][i], giorno, kg)
                tempo = kg * costo
                residuo_tempo -= tempo
                minuti_millesimi[n] += tempo
                lavorati[n][i] += kg
                if i == 0:
                    residuo_kg -= kg
                    raccolti[n] += kg
                    if inizio[n] is None:
                        inizio[n] = giorno
                if i == len(p['fasi']) - 1:
                    completati[n] += kg
                    finiti_oggi[n] += kg
                    if completati[n] == obiettivi[n]:
                        fine[n] = giorno
                else:
                    # Il lotto passa alla fase successiva dal giorno seguente;
                    # l'attesa aggiuntiva modella, ad esempio, l'essiccazione.
                    pronto = giorno + 1 + fase['attesa_giorni']
                    code[n][i + 1].append((pronto, kg))

        riga = {'scenario': nome_scenario, 'giorno': giorno,
                'limite_raccolta_kg': limite_kg,
                'raccolta_totale_kg': limite_kg - residuo_kg,
                'limite_tempo_milliminuti': limite_tempo,
                'tempo_usato_milliminuti': limite_tempo - residuo_tempo}
        for n in nomi:
            riga[f'{n}_limite_kg'] = prodotti[n]['capacita_raccolta_t_giorno'] * 1000
            riga[f'{n}_raccolti_kg'] = raccolti[n]
            riga[f'{n}_finiti_kg'] = finiti_oggi[n]
            for i, fase in enumerate(prodotti[n]['fasi']):
                riga[f"{n}_{fase['nome']}_kg"] = lavorati[n][i]
        registro.append(riga)

    riepilogo = []
    for n in nomi:
        riepilogo.append({'scenario': nome_scenario, 'prodotto': n,
                          'quantita_t': quantita_t[n], 'completati_kg': completati[n],
                          'giorno_inizio': inizio[n], 'giorno_fine': fine[n],
                          'durata_dal_giorno_1': fine[n],
                          'durata_dal_primo_intervento': fine[n] - inizio[n] + 1,
                          'ore_squadra': round(minuti_millesimi[n] / 60000, 4)})
    riepilogo.append({'scenario': nome_scenario, 'prodotto': 'TOTALE',
                      'quantita_t': sum(quantita_t.values()),
                      'completati_kg': sum(completati.values()),
                      'giorno_inizio': min(inizio.values()), 'giorno_fine': giorno,
                      'durata_dal_giorno_1': giorno,
                      'durata_dal_primo_intervento': giorno - min(inizio.values()) + 1,
                      'ore_squadra': round(sum(minuti_millesimi.values()) / 60000, 4)})
    return riepilogo, registro


def confronta_scenari(config, seed=None):
    """Usa un unico lotto casuale per tutti gli scenari."""
    quantita = genera_quantita(config['prodotti'], seed)
    risultati, giornate = [], []
    for scenario in config['scenari']:
        r, g = simula(config, quantita, scenario)
        risultati.extend(r)
        giornate.extend(g)
    return quantita, risultati, giornate


def scrivi_csv(percorso, righe):
    with Path(percorso).open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(righe[0]))
        writer.writeheader()
        writer.writerows(righe)


def crea_report(config, quantita, risultati, giornate, seed):
    testo = ['SIMULAZIONE AGRICOLA - MACCARESE S.P.A.',
             f'Seed: {seed if seed is not None else "None (casuale)"}',
             'Quantita del lotto (t): ' + ', '.join(f'{n}={q}' for n, q in quantita.items()),
             'Valori ipotetici; giorni interi e ore equivalenti di squadra.', '']
    for nome, s in config['scenari'].items():
        testo.append(f"SCENARIO {nome.upper()} | raccolta max {s['capacita_complessiva_t_giorno']} t/giorno | ore squadra max {s['ore_squadra_giorno']}/giorno")
        for r in risultati:
            if r['scenario'] == nome:
                testo.append(f"  {r['prodotto']:15s} {r['quantita_t']:4d} t | inizio giorno {r['giorno_inizio']:2d} | fine giorno {r['giorno_fine']:2d} | durata dal primo intervento {r['durata_dal_primo_intervento']:2d} gg | ore squadra {r['ore_squadra']:.2f}")
        righe = [g for g in giornate if g['scenario'] == nome]
        picco = max(g['raccolta_totale_kg'] for g in righe) / 1000
        picco_ore = max(g['tempo_usato_milliminuti'] for g in righe) / 60000
        testo.append(f'  Picco raccolta giornaliera: {picco:.3f} t; picco ore squadra: {picco_ore:.2f}')
        testo.append('')
    return '\n'.join(testo) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--seed', type=int, default=None)
    parser.add_argument('--output-dir', type=Path, default=Path('.'))
    args = parser.parse_args()
    config = carica_configurazione(args.config)
    quantita, risultati, giornate = confronta_scenari(config, args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    scrivi_csv(args.output_dir / 'risultati.csv', risultati)
    scrivi_csv(args.output_dir / 'registro_giornaliero.csv', giornate)
    report = crea_report(config, quantita, risultati, giornate, args.seed)
    (args.output_dir / 'output.txt').write_text(report, encoding='utf-8')
    print(report, end='')


if __name__ == '__main__':
    main()
