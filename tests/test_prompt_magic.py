import unittest

from resonance_image.prompt_magic import parse_prompt, size_from_aspect


class PromptMagicTests(unittest.TestCase):
    def test_aspect_size_snaps_to_64(self):
        self.assertEqual(size_from_aspect("16:9"), (1344, 768))

    def test_parse_midjourney_style_args(self):
        plan = parse_prompt("a castle at night --ar 16:9 --seed 42 --steps 12 --cfg 6 --style landscape")
        self.assertEqual(plan.prompt, "a castle at night")
        self.assertEqual(plan.width, 1344)
        self.assertEqual(plan.height, 768)
        self.assertEqual(plan.seed, 42)
        self.assertEqual(plan.steps, 12)
        self.assertEqual(plan.cfg, 6)
        self.assertEqual(plan.style, "landscape")


if __name__ == "__main__":
    unittest.main()
