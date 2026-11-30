# Vlad Tepes Dracula (1997) – Launcher for Windows 10/11

> ## ⬇ Download
> **[Releases page](https://github.com/Karoote86/dracula-1997-launcher/releases)** → under **Assets** download
> **`DraculaLauncher-0.9-beta.zip`**. Unpack it anywhere (no installation needed) and start `DraculaLauncher.exe`.
> You also need your own copy of the game: the English CD from 1997 (as an `.mds/.mdf` image) or an installed original.
> (The green "Code" button on this page only gives you the source code, not the ready launcher.)

<p align="center"><img src="launcher_preview.png" alt="Launcher window" width="560"></p>


Builds a modernized version of the strategy game *Vlad Tepes Dracula* (Computer House, 1997, English CD
version 1.0) from **your own CD** (an `.mds/.mdf` image or an installed original):

- runs on Windows 10/11 without the CD, with correct colours ([cnc-ddraw](https://github.com/FunkyFr3sh/cnc-ddraw))
  and the CD music as OGG files ([ogg-winmm](https://github.com/ayuanx/ogg-winmm))
- 16:9 battlefield with mouse-wheel zoom (7 levels), a fixed side panel at every level,
  unit-type buttons and formation buttons (line, block, wedge, column)
- smarter units in battle (no endless path searching in big battles, making way in narrow passages, fighting on
  the march) and modern mouse controls (left click selects, right click orders; the original scheme is a setting)
- **fan translation** of the game texts (help screens, council messages, tooltips, battle commands) into German,
  French, Spanish, Italian, Portuguese, Polish, Russian and Simplified Chinese (setting "Game language"; not
  complete: menu words, unit names, voices and videos stay English)
- menus and strategy map with blurred side bars instead of black, videos without black lines
- a built-in game guide (`data/guide*.html`); an image install also copies the original manual (`MANUAL.PDF`)
- launcher and guide in English, German, French, Spanish, Italian, Polish, Russian, Portuguese and Simplified Chinese
  (picked from the Windows language, switchable in the launcher; translations in `data/lang/`)
- detects the screen size; display modes 1600x900 to 5120x2880 incl. 16:10 and 21:9; save games live in `Documents\Vlad Tepes Dracula\Saves` and survive reinstalls

**This repository contains no game data.** (The translations of the game texts are the fan work of this project,
stored per original string position without the English original.) The launcher reads every game file (EXE, graphics, videos,
music) from your CD. The patches contain only new code; wherever they need bytes of the original, they store
just a reference (offset, length) into your own EXE. Files are verified with SHA-256 checksums
(`data/original_files.tsv`).

**Current version: 0.9 (beta).** Bugs are still possible, please report them; fixes come as 0.9.x, 1.0 follows later.

A complete list of all differences from the original game: **[CHANGES.md](CHANGES.md)**.
Found a bug? Please report it under [Issues](https://github.com/Karoote86/dracula-1997-launcher/issues).

## Hidden developer cheats (discovered 2026)
While preparing the translation, this project found cheat codes in the original 1997 game code that were never
documented anywhere (no manual, no website). Type the word **during a battle**, no Enter needed; a short voice
recording of the developers confirms it. Clear the selection first, the letters are also battle shortcuts.

| Code | Effect |
|---|---|
| `IAMIMMORTAL` | your soldiers cannot die |
| `NIGHTOFTHELIVINGDEAD` | your fallen soldiers rise again (with little health) |
| `ARMAGEDDON` | every enemy soldier takes fatal damage |
| `KAMIKAZE` | kills your own army (unless IAMIMMORTAL is active) |
| `ARTILLERYCOMESINHANDY` | your knights, juggernauts and catapults become cannons |
| `LETTHEREBELIGHT` | removes the fog of war |
| `SKILLCOMESBYAGE` | probably: all your soldiers become veterans |
| `SHATTERTHEFOG` | probably: longer sight range |
| `TIMEISOFESSENCE` | probably: faster units |
| `STRONGERSTEEL` / `BETTERBRICKS` | probably: armament / architecture level +1 |
| `PERSIMONSSON` | a joke text about developer Per Simonsson |

"probably" = derived from the code, not yet confirmed in play. Also in the game guide (`data/guide.html`, section 10).

## Usage
1. Download and unpack `DraculaLauncher-0.9-beta.zip` (see Download above), start `DraculaLauncher.exe`.
2. Choose the source: `Dracula.mds` (the `.mdf` must be next to it) or the `Dracula.exe` of an installed original.
3. Choose a target folder and the settings, click **Install**, then **Play**.
4. To change settings later: choose the target folder, change them, click **Apply settings**.

Music is only available when installing from the image (the CD audio tracks are converted to OGG with the
bundled encoder `encoder/dracenc.exe`).

## Building
- Launcher: `build.cmd` (uses the C# compiler that ships with Windows, .NET Framework 4).
- Download package: `powershell -ExecutionPolicy Bypass -File tools\make_release.ps1 -Version 0.9-beta`.
- Encoder: `encoder\build.cmd <path\to\w64devkit\bin>` (gcc, libogg + libvorbis from `third_party`).
- Patches (`data/patches/*.drp`) and game-text overlays (`data/gamelang/*.dlo`):
  `py -I tools/make_patchset.py <original Dracula.exe> <Art\Council.art> tools/patches/hires_patch.py <outdir> tools/patches/lang <gamelang outdir>`
  (needs the i686 gcc of w64devkit for `tools/patches/formation.c`: set `W64DEVKIT_BIN` to its `bin` folder; and Windows for the GDI text measurements).
  `tools/patches/hires_patch.py` is the full patch generator (x86 code for zoom, side panel, buttons, menu
  compositing). It contains no game bytes: it reads the bytes it checks or reuses from your EXE and verifies them
  by checksum (made from the development version with `tools/redact_patch_script.py`).

## Licences
See `THIRD_PARTY.md`. *Vlad Tepes Dracula* © 1997 Computer House; this project is not affiliated with the
rights holders.
