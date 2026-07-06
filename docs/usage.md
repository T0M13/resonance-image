# Using Prism

Prism is a prompt-first image studio. Type an idea, pick a look, hit **Create**.

## Start it

- **Windows:** double-click `Start Prism.cmd` (or run `powershell -File start.ps1`).
- **Linux:** `./start.sh` (add `--server` for a public/server deployment).

It self-checks, launches ComfyUI on your GPU (or CPU), and opens
`http://127.0.0.1:7860`. First launch takes ~20-40s while models load.

## The composer

- **Prompt** — describe what you want. Plain language works; be specific about
  subject, setting, lighting, and framing.
- **Style chips** — Auto, Photoreal, Character, Landscape, Icon, Game Asset,
  Sprite Sheet, Cartoon, Adult. Each adds tuned keywords, a negative prompt, and a
  sensible aspect ratio. `Auto` guesses from your words.
- **Mode**
  - **Text → Image** — generate from the prompt.
  - **Image → Image** — upload a source image; the prompt reworks it. Lower the
    **Denoise** for a light touch, raise it to change more.
  - **Merge Two** — upload two images; they are blended and fused under the prompt.
    Use the **Blend A↔B** slider to favour one image.
- **Model** — the checkpoint. SDXL (`sdXL_v10VAEFix`) is the strong default;
  `dreamshaper_8` / `realisticVision` are lighter SD1.5 models; `disneyPixarCartoon`
  for toon looks.
- **Quality** — Fast (quick drafts), Balanced (default), High (finals), CPU Safe.
- **Width / Height** — set automatically per style; override any time.

### Options (expand "Options")

- **Seed** — leave blank for random; paste a number to reproduce a result.
- **Denoise** — strength for Image→Image / Merge.
- **Negative** — extra things to avoid.
- **LoRAs** — click chips to stack installed LoRAs (e.g. `game_icon`, `Disney_Style`,
  `sketch_it`). Match the LoRA's base model (most here are SD1.5 → use `dreamshaper_8`).

## On each finished image

- **Upscale 4x** — re-render at 4x with `4x-UltraSharp`.
- **Reuse Prompt** — drop the prompt back into the composer to iterate.
- Click an image to open/download the full-resolution PNG.

## Prompt flags (MidJourney-style)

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

```
a heroic fox knight in ornate armor, enchanted forest, full body, cinematic rim light --ar 2:3 --style character
sweeping alpine valley at golden hour, drifting mist, layered peaks, cinematic --ar 16:9 --style landscape
glowing health potion, fantasy game inventory icon --style icon --lora game_icon_v1.0.safetensors   (Model: dreamshaper_8)
tiny wizard, 8-direction walk cycle sprite sheet, clean grid --ar 3:2 --style sprite_sheet
studio product photo of a crystal prism refracting a rainbow onto white marble --style photoreal --steps 32 --cfg 6
a cheerful robot barista in a cozy cafe, warm light --style cartoon   (Model: disneyPixarCartoon_v10)
```

## Adult content

Adult mode is a local style preset only — it is not a safety filter. Generate only
legal, consensual, adult content. Model licences and local law are your responsibility.
