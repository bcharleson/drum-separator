#!/usr/bin/env python3
"""Fetch a playlist from YouTube and strip drums from each track."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download a playlist from YouTube and run drum separation."
    )
    parser.add_argument(
        "playlist",
        type=Path,
        help="JSON playlist file (see playlists/classic_rock.json)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Demucs output directory (default: output)",
    )
    parser.add_argument(
        "--samples-dir",
        type=Path,
        default=Path("samples"),
        help="Directory for downloaded MP3s (default: samples)",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip tracks whose drum stems already exist",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON on stdout",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Reduce progress output",
    )
    parser.add_argument(
        "--cookies",
        type=Path,
        help="Netscape cookies.txt for YouTube (also reads cookies.txt or YT_COOKIES)",
    )
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER[:PROFILE]",
        help="Read cookies from a local browser",
    )
    return parser.parse_args()


def run_cmd(cmd: list[str], quiet: bool) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=quiet or "--json" in cmd,
        text=True,
        check=False,
    )


def stems_exist(output_dir: Path, model: str, stem_name: str) -> bool:
    stem_dir = output_dir / model / stem_name
    return (stem_dir / "no_drums.wav").is_file() and (stem_dir / "drums.wav").is_file()


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parent
    fetch_script = root / "fetch_youtube.py"
    strip_script = root / "strip_drums.py"
    playlist_path = args.playlist.expanduser().resolve()

    if not playlist_path.is_file():
        _emit({"success": False, "error": f"Playlist not found: {playlist_path}"}, args.json)
        return 1

    fetch_cmd = [
        sys.executable,
        str(fetch_script),
        "--playlist",
        str(playlist_path),
        "-o",
        str(args.samples_dir.resolve()),
        "--json",
        "--quiet",
    ]
    if args.cookies:
        fetch_cmd.extend(["--cookies", str(args.cookies.resolve())])
    if args.cookies_from_browser:
        fetch_cmd.extend(["--cookies-from-browser", args.cookies_from_browser])
    fetch_proc = run_cmd(fetch_cmd, quiet=True)
    if fetch_proc.returncode != 0:
        _emit(
            {
                "success": False,
                "stage": "fetch",
                "error": fetch_proc.stderr or "fetch_youtube.py failed",
            },
            args.json,
        )
        return fetch_proc.returncode

    fetch_payload = json.loads(fetch_proc.stdout)
    tracks: list[dict] = []

    for item in fetch_payload.get("downloads", []):
        if not item.get("success"):
            tracks.append({"success": False, "stage": "fetch", **item})
            continue

        input_path = Path(item["path"])
        stem_name = input_path.stem
        if args.skip_existing and stems_exist(args.output_dir.resolve(), "htdemucs", stem_name):
            tracks.append(
                {
                    "success": True,
                    "skipped": True,
                    "input": str(input_path),
                    "reason": "stems already exist",
                }
            )
            continue

        strip_cmd = [
            sys.executable,
            str(strip_script),
            "--json",
            "--quiet",
            "-o",
            str(args.output_dir.resolve()),
            str(input_path),
        ]
        strip_proc = run_cmd(strip_cmd, quiet=True)
        if strip_proc.returncode != 0:
            tracks.append(
                {
                    "success": False,
                    "stage": "strip",
                    "input": str(input_path),
                    "error": strip_proc.stderr or "strip_drums.py failed",
                }
            )
            continue

        strip_payload = json.loads(strip_proc.stdout)
        tracks.append(strip_payload)

    payload = {
        "success": all(t.get("success") for t in tracks),
        "playlist": str(playlist_path),
        "tracks": tracks,
    }
    _emit(payload, args.json)
    return 0 if payload["success"] else 1


def _emit(payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        for track in payload.get("tracks", []):
            if track.get("success"):
                if track.get("skipped"):
                    print(f"Skipped (exists): {track.get('input')}")
                else:
                    outputs = track.get("outputs", {})
                    print(f"Done: {track.get('input')}")
                    print(f"  Drumless: {outputs.get('no_drums')}")
                    print(f"  Drums:    {outputs.get('drums')}")
            else:
                print(
                    f"Failed ({track.get('stage')}): {track.get('input') or track.get('source')} — {track.get('error')}",
                    file=sys.stderr,
                )


if __name__ == "__main__":
    sys.exit(main())
