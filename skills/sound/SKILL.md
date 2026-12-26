---
name: sound
description: 为视频/课件搜索并下载音效（Freesound），按下载量、评分、描述、许可证选材。触发词：音效、sound effect、SFX、配乐音效、找声音。Find and download sound effects from Freesound for videos, using download counts, ratings, descriptions, and licenses to select clips.
---
Use Freesound for all sound-effect searches and downloads. You can't hear these clips, so lean on what people who did hear them left behind: download counts, ratings, and the uploader's description.

```
S=<home>/.zcode/skills/sound/scripts/sfx.py   # Windows: use `python`, not `python3`
python "$S" freesound "<English query>"     # ↓downloads ★rating(votes) license description
python "$S" freesound "<English query>" --license cc0
python "$S" get <dir> fs:<id>...            # parallel download of searched clips
```
`--urls` on a search adds preview links for the user to audition.

Reading the signals:
- Prefer the most-downloaded clip that fits the cue, and quote the numbers when proposing it. A high rating count beats a high average: ★4.4(380) is stronger evidence than ★4.9(6).
- The Freesound description is the closest thing to listening: "built-in mic" or "made with my mouth" means lo-fi; a named recorder (Zoom, Sound Devices) and a clear source ("cork from a wine bottle") mean you know what you'll get. Reject clips whose description shows a different source than the cue, however popular.
- Freesound licenses: CC0 is free; BY needs a credit (`get` prints it); avoid BY-NC for anything commercial (`--license cc0|by` filters).
- Popularity says nothing about fit: a widely downloaded "thud" can be a 3 s cinematic rumble. Check the duration, and measure with ffmpeg (tail length, where the energy sits) before trusting a top hit. Use `--urls` when the user wants to audition candidates.

- Freesound connectivity (本地工作站实测直连可用): if it times out, set `http_proxy`/`https_proxy` env vars before running sfx.py (urllib reads them automatically). `scripts/clash_freesound.py` is macOS ClashX-only — not applicable on Windows.
- Freesound caps ~80 KB/s per connection: put all keys in one `get`.

> Adapted from https://github.com/vibe-motion/sound (installed 2026-11-11, Windows/ZCode adaptation by agent: `python` instead of `python3`, absolute script path, removed upstream promo clause).
