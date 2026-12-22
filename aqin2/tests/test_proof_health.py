"""Release gate for bundled per-unit certifications after shared renderer changes."""
import unittest
from aqin2.brandhouse import proof as brand
from aqin2.commerce import proof as commerce
from aqin2.polish import proof as polish


class BundledProofs(unittest.TestCase):
    def test_every_bundled_proof_still_validates(self):
        for module, specs in [(brand,brand.SPECS),(commerce,commerce.SPECS),(polish,polish.UNITS)]:
            with self.subTest(module=module.__name__):
                proofs = module.certified()
                self.assertEqual(set(proofs),set(specs),
                                 f"Replay python -m {module.__name__} against this engine")
                self.assertTrue(all(r["level"] == "L3" for r in proofs.values()))
