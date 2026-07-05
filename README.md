# drum-separator

Headless CLI to strip drums from songs using [Demucs v4](https://github.com/facebookresearch/demucs) (`htdemucs`). Produces a drumless backing track and an isolated drum stem — useful for practice, remixing, karaoke, or agent-driven batch processing.

No GUI. No cloud API. Runs locally.

## Requirements

- Python 3.10+
- **ffmpeg** — `brew install ffmpeg` (macOS) or your system package manager

## Setup

```bash
git clone https://github.com/bcharleson/drum-separator.git
cd drum-separator

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

```bash
source .venv/bin/activate

# Human-readable output
python strip_drums.py "/path/to/song.mp3"

# Machine-readable JSON (for scripts and agents)
python strip_drums.py --json "/path/to/song.mp3"
```

**Output:**

```
output/htdemucs/<song-name>/no_drums.wav   ← instrumental / drumless
output/htdemucs/<song-name>/drums.wav      ← isolated drums
```

### Options

| Flag | Description |
|------|-------------|
| `-o DIR` | Output directory (default: `output`) |
| `-n MODEL` | Demucs model (`htdemucs` default; `htdemucs_ft` for higher quality) |
| `--mp3` | Export MP3 instead of WAV |
| `--json` | Print structured JSON result on stdout |
| `--quiet` | Hide Demucs progress |

### Batch example

```bash
for f in ./tracks/*.mp3; do
  python strip_drums.py --json --quiet "$f"
done
```

### YouTube + classic rock playlist

Download audio from YouTube and strip drums in one step:

```bash
# Download one track by search query
python fetch_youtube.py "ytsearch1:Led Zeppelin Stairway to Heaven official audio"

# Download every entry in a playlist JSON file
python fetch_youtube.py --playlist playlists/classic_rock.json

# Fetch + separate drums for the full classic rock playlist
python process_playlist.py playlists/classic_rock.json --json --skip-existing
```

**YouTube auth:** Datacenter/cloud IPs are often blocked by YouTube. On your machine, export cookies from a logged-in YouTube session (e.g. with the “Get cookies.txt LOCALLY” browser extension) and either:

- place `cookies.txt` in the project root, or
- pass `--cookies /path/to/cookies.txt`, or
- use `--cookies-from-browser chrome` (or `firefox`, `safari`).

Playlist entries use `"query"` (YouTube search) or `"url"` (direct link). Downloads land in `samples/`; stems in `output/htdemucs/<track-name>/`.

The bundled `playlists/classic_rock.json` includes 15 tracks (Led Zeppelin, Eagles, AC/DC, Queen, Journey, and more).

### Raw Demucs (alternative)

```bash
demucs -n htdemucs --two-stems drums -o output "/path/to/song.mp3"
```

## JSON output

```json
{
  "success": true,
  "input": "/path/to/song.mp3",
  "model": "htdemucs",
  "duration_seconds": 42.5,
  "outputs": {
    "no_drums": "/path/to/output/htdemucs/song/no_drums.wav",
    "drums": "/path/to/output/htdemucs/song/drums.wav"
  }
}
```

## License

MIT — see [LICENSE](LICENSE).
