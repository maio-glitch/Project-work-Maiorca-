"""Verifiche automatiche del modello e dei vincoli produttivi."""
import copy
import unittest
from simulazione_maccarese import (
    carica_configurazione, confronta_scenari, genera_quantita,
    simula, valida_configurazione,
)


class TestSimulazione(unittest.TestCase):
    def setUp(self):
        self.config = carica_configurazione()
        self.q, self.r, self.g = confronta_scenari(self.config, seed=42)

    def test_quantita_casuali_e_intervalli(self):
        for seed in range(20):
            q = genera_quantita(self.config['prodotti'], seed)
            for n, p in self.config['prodotti'].items():
                self.assertLessEqual(p['quantita_min_t'], q[n])
                self.assertLessEqual(q[n], p['quantita_max_t'])
        self.assertNotEqual(genera_quantita(self.config['prodotti'], 1),
                            genera_quantita(self.config['prodotti'], 2))

    def test_riproducibilita(self):
        self.assertEqual((self.q, self.r, self.g), confronta_scenari(self.config, 42))

    def test_capacita_condivisa(self):
        for g in self.g:
            somma = sum(g[f'{n}_raccolti_kg'] for n in self.q)
            self.assertEqual(somma, g['raccolta_totale_kg'])
            self.assertLessEqual(somma, g['limite_raccolta_kg'])
        # Il vincolo e effettivamente saturato nel caso ordinario.
        self.assertTrue(any(g['raccolta_totale_kg'] == g['limite_raccolta_kg']
                            for g in self.g if g['scenario'] == 'ordinario'))

    def test_capacita_individuali(self):
        for g in self.g:
            for n in self.q:
                self.assertLessEqual(g[f'{n}_raccolti_kg'], g[f'{n}_limite_kg'])
                self.assertGreaterEqual(g[f'{n}_raccolti_kg'], 0)

    def test_ore_condivise(self):
        for g in self.g:
            calcolo = sum(g[f"{n}_{f['nome']}_kg"] * f['minuti_per_t']
                          for n, p in self.config['prodotti'].items() for f in p['fasi'])
            self.assertEqual(calcolo, g['tempo_usato_milliminuti'])
            self.assertLessEqual(calcolo, g['limite_tempo_milliminuti'])

    def test_precedenze_e_attese(self):
        for s in self.config['scenari']:
            giorni = [g for g in self.g if g['scenario'] == s]
            for n, p in self.config['prodotti'].items():
                for i in range(1, len(p['fasi'])):
                    prima, dopo = p['fasi'][i-1:i+1]
                    delay = 1 + prima['attesa_giorni']
                    for g in giorni:
                        d = g['giorno']
                        monte = sum(x[f"{n}_{prima['nome']}_kg"] for x in giorni
                                    if x['giorno'] <= d - delay)
                        valle = sum(x[f"{n}_{dopo['nome']}_kg"] for x in giorni
                                    if x['giorno'] <= d)
                        self.assertLessEqual(valle, monte)

    def test_conservazione_massa(self):
        for s in self.config['scenari']:
            giorni = [g for g in self.g if g['scenario'] == s]
            for n, p in self.config['prodotti'].items():
                for f in p['fasi']:
                    self.assertEqual(sum(g[f"{n}_{f['nome']}_kg"] for g in giorni), self.q[n] * 1000)
                self.assertEqual(sum(g[f'{n}_finiti_kg'] for g in giorni), self.q[n] * 1000)

    def test_tempi_e_lotto(self):
        for s in self.config['scenari']:
            righe = [r for r in self.r if r['scenario'] == s]
            totale = next(r for r in righe if r['prodotto'] == 'TOTALE')
            singoli = [r for r in righe if r['prodotto'] != 'TOTALE']
            self.assertEqual(totale['giorno_fine'], max(r['giorno_fine'] for r in singoli))
            self.assertEqual(totale['quantita_t'], sum(self.q.values()))
            for r in singoli:
                self.assertEqual(r['durata_dal_primo_intervento'], r['giorno_fine'] - r['giorno_inizio'] + 1)

    def test_confronto_scenari_esempio(self):
        durate = {r['scenario']: r['giorno_fine'] for r in self.r if r['prodotto'] == 'TOTALE'}
        self.assertEqual(durate, {'ordinario': 7, 'favorevole': 6, 'sfavorevole': 9})

    def test_configurazione_non_valida(self):
        config = copy.deepcopy(self.config)
        config['scenari']['ordinario']['capacita_complessiva_t_giorno'] = 0
        with self.assertRaises(ValueError):
            valida_configurazione(config)

    def test_lotti_minimi_e_massimi(self):
        for estremo in ('quantita_min_t', 'quantita_max_t'):
            q = {n: p[estremo] for n, p in self.config['prodotti'].items()}
            for s in self.config['scenari']:
                r, g = simula(self.config, q, s)
                self.assertEqual(r[-1]['completati_kg'], sum(q.values()) * 1000)
                self.assertTrue(all(x['raccolta_totale_kg'] <= x['limite_raccolta_kg'] for x in g))
                self.assertTrue(all(x['tempo_usato_milliminuti'] <= x['limite_tempo_milliminuti'] for x in g))

    def test_riduzione_capacita_complessiva(self):
        config = copy.deepcopy(self.config)
        config['scenari']['ordinario']['capacita_complessiva_t_giorno'] = 10
        r, g = simula(config, self.q, 'ordinario')
        self.assertTrue(all(x['raccolta_totale_kg'] <= 10000 for x in g))
        self.assertGreater(r[-1]['giorno_fine'], 7)


if __name__ == '__main__':
    unittest.main()
