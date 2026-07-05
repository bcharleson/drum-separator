#!/usr/bin/env python3
"""Download audio from YouTube for local drum separation."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

DEFAULT_OUTPUT_DIR = Path("samples")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download audio from YouTube (URL or search query)."
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="YouTube URL or search query (prefix with ytsearch1: for search)",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Download directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--playlist",
        type=Path,
        help="JSON playlist file with entries containing 'query' or 'url'",
    )
    parser.add_argument(
        "--cookies",
        type=Path,
        help="Netscape cookies.txt exported from a logged-in YouTube session",
    )
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER[:PROFILE]",
        help="Read cookies from a local browser (e.g. chrome, firefox, safari)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON on stdout",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress yt-dlp progress",
    )
    return parser.parse_args()


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]', "", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:180] or "track"


def load_playlist(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Playlist must be a JSON array")
    return data


def resolve_source(entry: dict | str) -> str:
    if isinstance(entry, str):
        return entry if entry.startswith(("http", "ytsearch")) else f"ytsearch1:{entry}"
    if "url" in entry:
        return entry["url"]
    if "query" in entry:
        return f"ytsearch1:{entry['query']}"
    raise ValueError("Playlist entry must include 'url' or 'query'")


def default_cookie_path() -> Path | None:
    env_path = os.environ.get("YT_COOKIES")
    if env_path:
        path = Path(env_path).expanduser()
        if path.is_file():
            return path
    local = Path("cookies.txt")
    return local if local.is_file() else None


def detect_js_runtime() -> str | None:
    if shutil.which("deno"):
        return "deno"
    if shutil.which("node"):
        return "node"
    return None


def build_ydl_opts(
    output_dir: Path,
    quiet: bool,
    cookies: Path | None,
    cookies_from_browser: str | None,
) -> dict:
    outtmpl = str(output_dir / "%(title)s.%(ext)s")
    opts: dict = {
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "quiet": quiet,
        "no_warnings": quiet,
        "extract_flat": False,
        "ignoreerrors": False,
        "sleep_interval_requests": 1,
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "web"],
            }
        },
    }

    js_runtime = detect_js_runtime()
    if js_runtime:
        opts["js_runtimes"] = {js_runtime: None}
        opts["remote_components"] = ["ejs:github"]

    if cookies_from_browser:
        browser, _, profile = cookies_from_browser.partition(":")
        opts["cookiesfrombrowser"] = (browser, profile or None, None, None)
    elif cookies and cookies.is_file():
        opts["cookiefile"] = str(cookies)
    else:
        fallback = default_cookie_path()
        if fallback:
            opts["cookiefile"] = str(fallback)

    return opts


def download_one(
    source: str,
    output_dir: Path,
    quiet: bool,
    cookies: Path | None,
    cookies_from_browser: str | None,
) -> dict:
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError(
            "yt-dlp not installed. Run: pip install -r requirements.txt"
        ) from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    ydl_opts = build_ydl_opts(output_dir, quiet, cookies, cookies_from_browser)

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(source, download=True)

    if info is None:
        raise RuntimeError(f"Could not download: {source}")

    title = info.get("title") or "track"
    expected = output_dir / f"{sanitize_filename(title)}.mp3"
    if not expected.is_file():
        mp3_files = sorted(output_dir.glob("*.mp3"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not mp3_files:
            raise RuntimeError(f"Download finished but MP3 not found for: {title}")
        expected = mp3_files[0]

    return {
        "success": True,
        "source": source,
        "title": title,
        "video_id": info.get("id"),
        "webpage_url": info.get("webpage_url"),
        "path": str(expected.resolve()),
    }


def main() -> int:
    args = parse_args()
    cookies = args.cookies.expanduser().resolve() if args.cookies else None
    sources: list[str] = []

    if args.playlist:
        playlist_path = args.playlist.expanduser().resolve()
        if not playlist_path.is_file():
            _fail(f"Playlist not found: {playlist_path}", args.json)
            return 1
        try:
            for entry in load_playlist(playlist_path):
                sources.append(resolve_source(entry))
        except (json.JSONDecodeError, ValueError) as exc:
            _fail(str(exc), args.json)
            return 1
    elif args.source:
        sources.append(resolve_source(args.source))
    else:
        _fail("Provide a source URL/query or --playlist", args.json)
        return 1

    results: list[dict] = []
    for source in sources:
        try:
            results.append(
                download_one(
                    source,
                    args.output_dir.resolve(),
                    quiet=args.quiet or args.json,
                    cookies=cookies,
                    cookies_from_browser=args.cookies_from_browser,
                )
            )
        except Exception as exc:  # noqa: BLE001 - surface per-track failures in batch
            message = str(exc)
            if "not a bot" in message.lower() and not (cookies or args.cookies_from_browser or default_cookie_path()):
                message += (
                    " Tip: export cookies from a logged-in YouTube session and pass "
                    "--cookies cookies.txt (or set YT_COOKIES)."
                )
            results.append({"success": False, "source": source, "error": message})

    payload = {
        "success": all(r.get("success") for r in results),
        "downloads": results,
    }

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for item in results:
            if item.get("success"):
                print(f"Downloaded: {item['path']}")
            else:
                print(f"Failed: {item.get('source')} — {item.get('error')}", file=sys.stderr)

    return 0 if payload["success"] else 1


def _fail(message: str, as_json: bool) -> None:
    if as_json:
        print(json.dumps({"success": False, "error": message}, indent=2))
    else:
        print(message, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
