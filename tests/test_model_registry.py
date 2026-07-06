import unittest

from prism.model_registry import choose_checkpoint_for_style


class ModelRegistryTests(unittest.TestCase):
    def test_choose_sprite_sheet_prefers_light_asset_model(self):
        models = {
            "checkpoints": [
                {"name": "sdXL_v10VAEFix.safetensors"},
                {"name": "dreamshaper_8.safetensors"},
            ]
        }
        self.assertEqual(choose_checkpoint_for_style(models, "sprite_sheet"), "dreamshaper_8.safetensors")

    def test_choose_photoreal_prefers_realistic_model(self):
        models = {
            "checkpoints": [
                {"name": "sdXL_v10VAEFix.safetensors"},
                {"name": "realisticVisionV60B1_v51HyperVAE.safetensors"},
            ]
        }
        self.assertEqual(
            choose_checkpoint_for_style(models, "photoreal"),
            "realisticVisionV60B1_v51HyperVAE.safetensors",
        )


if __name__ == "__main__":
    unittest.main()
