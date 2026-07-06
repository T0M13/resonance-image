# Using Prism

Prism is a prompt-first image studio. Type an idea, open **Options** only when you want details, then hit **Generate image**.

## Start it

- **Windows:** double-click `Start Prism.cmd` (or run `powershell -File start.ps1`).
- **Linux:** `./start.sh` (add `--server` for a shared/server deployment).

It self-checks, launches ComfyUI on your GPU (or CPU), and opens
`http://127.0.0.1:7860`. First launch takes about 20-40 seconds while models load.

## The composer

- **Prompt** - the big first field. Describe the image in plain language: subject,
  setting, lighting, framing, mood, material, and style all help.
- **Generate image** - queues the prompt immediately.
- **Options** - expands the details: style, mode, model, quality, size, seed,
  negative prompt, image uploads, merge controls, and LoRAs.
- **Random idea** - drops in a ready-made image prompt.
- **How to use** - opens the built-in help panel.
- **Admin** - visible to admins. In local mode it explains that accounts are off;
  in server mode it manages invite codes, users, and cleanup.

## Options

- **Style chips** - Auto, Photoreal, Character, Landscape, Icon, Game Asset,
  Sprite Sheet, Cartoon, Adult. Each adds tuned keywords, a negative prompt, and a
  sensible aspect ratio. `Auto` guesses from your words.
- **Mode**
  - **Text -> Image** - generate from the prompt.
  - **Image -> Image** - upload a source image; the prompt reworks it. Lower
    **Denoise** for a light touch, raise it to change more.
  - **Merge Two** - upload two images; Prism blends and harmonizes them under the
    prompt. Use **Blend A/B** to favor one image.
- **Model** - the checkpoint. SDXL (`sdXL_v10VAEFix`) is the strong default;
  `dreamshaper_8` / `realisticVision` are lighter SD1.5 models; `disneyPixarCartoon`
  is useful for toon looks.
- **Quality** - Fast (quick drafts), Balanced (default), High (finals), CPU Safe.
- **Width / Height** - set automatically per style; override any time.
- **Seed** - leave blank for random; paste a number to reproduce a result.
- **Negative** - extra things to avoid.
- **LoRAs** - click chips to stack installed LoRAs, for example `game_icon`,
  `Disney_Style`, `sketch_it`. Match the LoRA base model when possible.

## Finished images

- **Upscale 4x** - re-render at 4x with `4x-UltraSharp` or ESRGAN.
- **Reuse Prompt** - drop the prompt back into the composer to iterate.
- **x** - delete the gallery job and its generated output file(s).
- **Open folder** - local desktop mode only; opens `data/comfy-output`.
- Click an image to open/download the full-resolution PNG.

## Prompt flags

Append these to any prompt:

| Flag | Meaning | Example |
| --- | --- | --- |
| `--ar` | aspect ratio | `--ar 16:9` |
| `--w` / `--h` | exact width/height | `--w 1024 --h 1280` |
| `--seed` | fixed seed | `--seed 42` |
| `--steps` | sampler steps | `--steps 32` |
| `--cfg` | prompt strength | `--cfg 6.5` |
| `--style` | force a style preset | `--style icon` |
| `--negative` | negative prompt | `--negative blurry, text` |
| `--batch` | images per run (1-4) | `--batch 2` |
| `--lora` | LoRA(s), comma-separated | `--lora game_icon_v1.0.safetensors` |
| `--denoise` | img2img/merge strength | `--denoise 0.5` |

## Prompts to try

```text
a heroic fox knight in ornate armor, enchanted forest, full body, cinematic rim light --ar 2:3 --style character
sweeping alpine valley at golden hour, drifting mist, layered peaks, cinematic --ar 16:9 --style landscape
glowing health potion, fantasy game inventory icon --style icon --lora game_icon_v1.0.safetensors
tiny wizard, 8-direction walk cycle sprite sheet, clean grid --ar 3:2 --style sprite_sheet
studio product photo of a crystal prism refracting a rainbow onto white marble --style photoreal --steps 32 --cfg 6
a cheerful robot barista in a cozy cafe, warm light --style cartoon
```

## Adult content

Adult mode is a local style preset only - it is not a safety filter. Generate only
legal, consensual, adult content. Model licenses and local law are your responsibility.
