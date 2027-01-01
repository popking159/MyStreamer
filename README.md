# MyStreamer

Modern streaming plugin for **Enigma2** receivers (Movies, Series, Anime, TV Shows, and Live Events) by **MNASR**.

## Highlights

- **Pure Python Universal Package (`Architecture: all`)** — no `.so` binaries or cross-compiler toolchains required.
- **Python 3.12 / 3.13 / 3.14 / 3.15+ Compatible** — syntax and bytecode verified on Python 3.13, 3.14, and 3.15 via GitHub Actions.
- **Automatic GitHub Releases** — every `v*` tag (or manual workflow run) builds, verifies, checksums, and publishes the `.ipk` packages with full release notes.
- **Smart Latest-Release Installer** — `myinstaller.sh` automatically resolves and installs the latest published `.ipk` from GitHub Releases.
- **Updated Providers & URL Parser** — active working domains, AnimeZid sealed playback token support, FastVid/Byse/VidHLS/HotCima/My3Cloud/LuluStream fixes, and refreshed category icons including Anime/Cartoon.

## One-Line Installation (Enigma2)

```sh
wget -qO - https://raw.githubusercontent.com/popking159/MyStreamer/main/myinstaller.sh | /bin/sh
```

Or download the latest universal IPK directly:

- **Latest Release IPK:** https://github.com/popking159/MyStreamer/releases/latest/download/enigma2-plugin-extensions-mystreamer_all.ipk
- **All Releases:** https://github.com/popking159/MyStreamer/releases

## Manual Installation

```sh
opkg install --force-reinstall --force-overwrite enigma2-plugin-extensions-mystreamer_all.ipk
```

Restart Enigma2 (GUI) after installation.

## Building Locally

```bash
chmod +x build_ipk.sh
./build_ipk.sh
```

Outputs are generated in `dist/`:
- `enigma2-plugin-extensions-mystreamer_<VERSION>_all.ipk`
- `enigma2-plugin-extensions-mystreamer_all.ipk`
- `SHA256SUMS.txt`

## Publishing a Release

1. Update `PLUGIN_VERSION` in `usr/lib/enigma2/python/Plugins/Extensions/MyStreamer/version.py` and `update.json`.
2. Commit and push to `main`.
3. Tag and push:
   ```bash
   git tag -a v1.1.0 -m "MyStreamer v1.1.0"
   git push origin v1.1.0
   ```
   Or trigger **Actions → Build & Release MyStreamer → Run workflow** manually.
