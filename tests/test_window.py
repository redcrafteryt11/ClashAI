import unittest
import numpy as np

from crki.emulator.window import fullscreen


class FullscreenTests(unittest.TestCase):
    def test_contains_full_capture_width(self):
        image = np.zeros((108, 192), dtype=np.uint8)
        image[:, :16] = 40
        image[:, -16:] = 220

        output = fullscreen(image, (96, 108))

        self.assertGreater(output[:, 0].mean(), 0)
        self.assertGreater(output[:, -1].mean(), output[:, 0].mean())


if __name__ == "__main__":
    unittest.main()
