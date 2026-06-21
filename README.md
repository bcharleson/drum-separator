# drum-separator

Headless CLI to strip drums from songs using [Demucs v4](https://github.com/facebookresearch/demucs) (`htdemucs`). Built for Roland V-Drums play-along workflows and agent-driven batch processing.

## Setup

```bash
cd ~/Developer/drum-separator
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Requires **ffmpeg** (`brew install ffmpeg`).

## Strip drums

```bash
source .venv/bin/activate

# Human-readable output
python strip_drums.py "/path/to/song.mp3"

# Agent / automation (JSON on stdout)
python strip_drums.py --json "/path/to/song.mp3"
```

**Output:**

```
output/htdemucs/<song-name>/no_drums.wav   ← play along
output/htdemucs/<song-name>/drums.wav      ← isolated drums
```

### Options

| Flag | Description |
|------|-------------|
| `-o DIR` | Output directory (default: `output`) |
| `-n MODEL` | Demucs model (`htdemucs` default; `htdemucs_ft` for higher quality) |
| `--mp3` | Export MP3 instead of WAV |
| `--json` | Print structured JSON result |
| `--quiet` | Hide Demucs progress |

### Raw Demucs (alternative)

```bash
demucs -n htdemucs --two-stems drums -o output "/path/to/song.mp3"
```

## Example: shockz-library

```bash
python strip_drums.py --json \
  "$HOME/Music/shockz-library/Dirty Heads - Island Glow.mp3"
```

Copy `no_drums.wav` to a V-Drums module SD card or stream via Bluetooth for play-along practice.

## Related

Research notes and V-Drums evaluation live in [digital-drumset-research](https://github.com/brandoncharleson/digital-drumset-research) (separate repo).
