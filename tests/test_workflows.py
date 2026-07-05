import unittest

from resonance_image.workflows import build_img2img_workflow, build_txt2img_workflow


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


if __name__ == "__main__":
    unittest.main()
