import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import dnd_fork as game


class TestGrimorioCatalogo(unittest.TestCase):
	def test_catalogo_filtra_tipo_e_cerchi_accessibili(self):
		mage = {'nome': 'Elara', 'classe': 'Mago', 'livello': 3,
				'incantesimi_appresi': ['Sonno', 'Invisibilita', 'Palla di Fuoco']}
		divine = {'nome': 'Kael', 'classe': 'Druido', 'livello': 4,
				'incantesimi_appresi': ['Benedizione', 'Cura Malattie']}
		mage_spells = game.incantesimi_disponibili_per_eroe(mage)
		divine_spells = game.incantesimi_disponibili_per_eroe(divine)
		self.assertIn('Invisibilita', mage_spells)
		self.assertNotIn('Palla di Fuoco', mage_spells)
		self.assertNotIn('Cura Ferite Leggere', mage_spells)
		self.assertIn('Benedizione', divine_spells)
		self.assertNotIn('Cura Malattie', divine_spells)
		self.assertNotIn('Dardo Incantato', divine_spells)
		with patch.object(game, 'slot_incantesimi_per_cerchio', return_value={2: 1}):
			spells = game.incantesimi_disponibili_per_eroe(mage)
			self.assertIn('Invisibilita', spells)
			self.assertNotIn('Sonno', spells)

	def test_slot_occupati_e_usati_distinti(self):
		hero = {'nome': 'Elara', 'classe': 'Mago', 'livello': 3,
				'incantesimi_memorizzati': ['Sonno'], 'slot_usati': {'1': 1}}
		self.assertEqual(game.slot_liberi_per_preparazione(hero, 1), 0)
		self.assertEqual(game.slot_liberi_per_preparazione(hero, 2), 1)
		output = io.StringIO()
		with redirect_stdout(output):
			game.mostra_grimorio_e_incantesimi(hero)
		self.assertIn('liberi per preparazione: 0', output.getvalue())
		self.assertIn('liberi per preparazione: 1', output.getvalue())

	def test_personaggio_senza_slot(self):
		hero = {'nome': 'Dorian', 'classe': 'Guerriero', 'livello': 1}
		self.assertEqual(game.incantesimi_disponibili_per_eroe(hero), [])
		output = io.StringIO()
		with redirect_stdout(output):
			game.mostra_grimorio_e_incantesimi(hero)
		self.assertIn('non ha ancora slot', output.getvalue())
		self.assertNotIn('Catalogo compatibile', output.getvalue())


if __name__ == '__main__':
	unittest.main()
