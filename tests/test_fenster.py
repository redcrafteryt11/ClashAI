import unittest
import numpy as np

from crki.emulator.fenster import vollbild


class VollbildTests(unittest.TestCase):
    def test_enthaelt_die_ganze_breite_des_captures(self):
        bild = np.zeros((108, 192), dtype=np.uint8)
        bild[:, :16] = 40
        bild[:, -16:] = 220

        ausgabe = vollbild(bild, (96, 108))

        self.assertGreater(ausgabe[:, 0].mean(), 0)
        self.assertGreater(ausgabe[:, -1].mean(), ausgabe[:, 0].mean())


if __name__ == "__main__":
    unittest.main()
