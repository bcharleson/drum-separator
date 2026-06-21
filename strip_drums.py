#!/usr/bin/env python3
"""Headless drum separation CLI for agent and shell use (Demucs htdemucs)."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_MODEL = "htdemucs"
DEFAULT_OUTPUT_DIR = Path("output")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Strip drums from an audio file using Demucs (local, no GUI)."
    )
    parser.add_argument("input", type=Path, help="Path to input audio (mp3, wav, flac, etc.)")
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "-n",
        "--model",
        default=DEFAULT_MODEL,
        help=f"Demucs model name (default: {DEFAULT_MODEL}; use htdemucs_ft for higher quality)",
    )
    parser.add_argument(
        "--mp3",
        action="store_true",
        help="Write MP3 stems instead of WAV",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON result on stdout",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress Demucs progress unless --json is set",
    )
    return parser.parse_args()


def find_stems(output_dir: Path, model: str, stem_name: str, ext: str) -> Path | None:
    """Locate Demucs output under output/<model>/<stem_name>/."""
    candidates = [
        output_dir / model / stem_name / f"no_drums.{ext}",
        output_dir / model / stem_name / f"drums.{ext}",
    ]
    # Return parent folder's stems via glob if layout differs slightly
    model_dir = output_dir / model / stem_name
    if model_dir.is_dir():
        no_drums = list(model_dir.glob(f"no_drums.{ext}"))
        drums = list(model_dir.glob(f"drums.{ext}"))
        if no_drums and drums:
            return model_dir
    for path in candidates:
        if path.parent.is_dir():
            return path.parent
    # Fallback: search one level deeper
    for sub in (output_dir / model).glob("*"):
        if sub.is_dir() and (sub / f"no_drums.{ext}").exists():
            return sub
    return None


def run_demucs(
    input_path: Path,
    output_dir: Path,
    model: str,
    mp3: bool,
    quiet: bool,
) -> subprocess.CompletedProcess[str]:
    demucs_bin = shutil.which("demucs")
    if demucs_bin is None:
        raise RuntimeError(
            "demucs not found on PATH. Activate the venv: source .venv/bin/activate"
        )

    cmd = [
        demucs_bin,
        "-n",
        model,
        "--two-stems",
        "drums",
        "-o",
        str(output_dir),
        str(input_path),
    ]
    if mp3:
        cmd.insert(-1, "--mp3")

    return subprocess.run(
        cmd,
        capture_output=quiet,
        text=True,
        check=False,
    )


def main() -> int:
    args = parse_args()
    input_path = args.input.expanduser().resolve()

    if not input_path.is_file():
        result = {
            "success": False,
            "error": f"Input file not found: {input_path}",
        }
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(result["error"], file=sys.stderr)
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    ext = "mp3" if args.mp3 else "wav"
    stem_folder_name = input_path.stem

    started = time.perf_counter()
    try:
        proc = run_demucs(
            input_path,
            args.output_dir.resolve(),
            args.model,
            args.mp3,
            quiet=args.quiet or args.json,
        )
    except RuntimeError as exc:
        result = {"success": False, "error": str(exc)}
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(str(exc), file=sys.stderr)
        return 1

    elapsed = time.perf_counter() - started

    if proc.returncode != 0:
        result = {
            "success": False,
            "error": "demucs failed",
            "returncode": proc.returncode,
            "stderr": proc.stderr or "",
        }
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(proc.stderr or "demucs failed", file=sys.stderr)
        return proc.returncode

    stem_dir = find_stems(args.output_dir.resolve(), args.model, stem_folder_name, ext)
    if stem_dir is None:
        result = {
            "success": False,
            "error": "Demucs finished but output stems were not found",
            "output_dir": str(args.output_dir.resolve()),
            "model": args.model,
        }
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(result["error"], file=sys.stderr)
        return 1

    no_drums = stem_dir / f"no_drums.{ext}"
    drums = stem_dir / f"drums.{ext}"
    result = {
        "success": True,
        "input": str(input_path),
        "model": args.model,
        "duration_seconds": round(elapsed, 2),
        "outputs": {
            "no_drums": str(no_drums.resolve()),
            "drums": str(drums.resolve()),
        },
    }

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Drumless: {no_drums}")
        print(f"Drums:    {drums}")
        print(f"Done in {elapsed:.1f}s")

    return 0


if __name__ == "__main__":
    sys.exit(main())
