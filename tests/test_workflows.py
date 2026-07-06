import unittest

from resonance_image.workflows import (
    build_img2img_workflow,
    build_merge_workflow,
    build_txt2img_workflow,
    build_upscale_workflow,
)


class WorkflowTests(unittest.TestCase):
    def test_txt2img_contains_expected_nodes(self):
        workflow = build_txt2img_workflow(
            checkpoint="sdxl.safetensors",
            prompt="hello",
            negative="bad",
            width=1024,
            height=1024,
            seed=1,
            steps=20,
            cfg=7,
            sampler="euler",
            scheduler="normal",
            batch_size=1,
            loras=[],
            filename_prefix="test",
        )
        self.assertEqual(workflow["4"]["class_type"], "CheckpointLoaderSimple")
        self.assertEqual(workflow["3"]["inputs"]["positive"], ["6", 0])
        self.assertEqual(workflow["9"]["class_type"], "SaveImage")

    def test_img2img_uses_source_image(self):
        workflow = build_img2img_workflow(
            checkpoint="sdxl.safetensors",
            source_image="source.png",
            prompt="hello",
            negative="bad",
            seed=1,
            steps=20,
            cfg=7,
            sampler="euler",
            scheduler="normal",
            denoise=0.7,
            loras=[],
            filename_prefix="test",
        )
        self.assertEqual(workflow["11"]["class_type"], "LoadImage")
        self.assertEqual(workflow["11"]["inputs"]["image"], "source.png")
        self.assertEqual(workflow["3"]["inputs"]["denoise"], 0.7)

    def test_merge_blends_two_images(self):
        workflow = build_merge_workflow(
            checkpoint="sdxl.safetensors",
            image_a="a.png",
            image_b="b.png",
            prompt="hello",
            negative="bad",
            width=1024,
            height=1024,
            seed=1,
            steps=20,
            cfg=7,
            sampler="euler",
            scheduler="normal",
            denoise=0.55,
            blend_factor=0.5,
            loras=[],
            filename_prefix="test",
        )
        self.assertEqual(workflow["10"]["inputs"]["image"], "a.png")
        self.assertEqual(workflow["11"]["inputs"]["image"], "b.png")
        self.assertEqual(workflow["14"]["class_type"], "ImageBlend")
        self.assertEqual(workflow["14"]["inputs"]["blend_factor"], 0.5)
        self.assertEqual(workflow["3"]["inputs"]["latent_image"], ["15", 0])
        self.assertEqual(workflow["3"]["inputs"]["denoise"], 0.55)

    def test_merge_applies_loras(self):
        workflow = build_merge_workflow(
            checkpoint="sdxl.safetensors",
            image_a="a.png",
            image_b="b.png",
            prompt="hello",
            negative="bad",
            width=768,
            height=768,
            seed=1,
            steps=20,
            cfg=7,
            sampler="euler",
            scheduler="normal",
            denoise=0.55,
            blend_factor=0.4,
            loras=["style.safetensors"],
            filename_prefix="test",
        )
        self.assertEqual(workflow["20"]["class_type"], "LoraLoader")
        self.assertEqual(workflow["3"]["inputs"]["model"], ["20", 0])

    def test_upscale_uses_model(self):
        workflow = build_upscale_workflow(
            image_name="pic.png",
            upscale_model="4x-UltraSharp.pth",
            filename_prefix="test",
        )
        self.assertEqual(workflow["1"]["class_type"], "LoadImage")
        self.assertEqual(workflow["2"]["inputs"]["model_name"], "4x-UltraSharp.pth")
        self.assertEqual(workflow["3"]["class_type"], "ImageUpscaleWithModel")
        self.assertEqual(workflow["4"]["class_type"], "SaveImage")


if __name__ == "__main__":
    unittest.main()
