import unittest

from prism.prompt_magic import enhance_prompt, parse_prompt, size_from_aspect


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
        self.assertTrue(plan.has_size_flag())
        self.assertTrue(plan.has_flag("style"))

    def test_parse_multiword_negative_and_style_alias(self):
        plan = parse_prompt("a robot gardener --style sprite sheet --negative flower sheet, missing robot")
        self.assertEqual(plan.prompt, "a robot gardener")
        self.assertEqual(plan.style, "sprite_sheet")
        self.assertEqual(plan.negative, "flower sheet, missing robot")

    def test_infers_sprite_sheet_from_walk_cycle(self):
        plan = parse_prompt("tiny robot gardener 8 directional walk cycle")
        self.assertEqual(plan.style, "sprite_sheet")

    def test_sprite_prompt_preserves_subject(self):
        prompt = enhance_prompt("A tiny robot gardener sprite sheet, 8 directional walk cycle", "sprite_sheet")
        self.assertIn("same tiny robot gardener repeated across every frame", prompt)


if __name__ == "__main__":
    unittest.main()
