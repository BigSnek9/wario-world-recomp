# Wario World Recomp

Wario World (GameCube, 2003) running as a real Windows PC game, with widescreen, high frame
rates, HDR and a few other extras.

It's a recompilation: the game's own code was translated to C and compiled for PC, and it
runs on a runtime built from the Dolphin emulator. The whole game is playable start to
finish.

**This was coded by Claude.** I'm not a programmer. I told Claude (Fable & Opus 5.5) what I
wanted, I tested it regularly, but it wrote all of the code. I had it made for myself and shared it because
it turned out well.

![Wario World at 32:9](docs/images/widescreen-32x9.webp)

## Before you start

- **You need your own copy of the game.** No game files are included. It needs an `.iso` of
  the **USA version** (GWWE01, revision 0). Other regions don't work yet.
- **Windows 10 or 11 only.** There's no Linux download, but it can be built from source on
  Linux: see [docs/LINUX.md](docs/LINUX.md).

## How to play

1. Download the zip from [Releases](https://github.com/BigSnek9/wario-world-recomp/releases)
   (about 57 MB).
2. Unzip it somewhere like your Desktop or Documents (not Program Files).
3. Run **`WarioWorldRecomp.exe`** and pick your `.iso`.

The first run checks your disc and copies the game files next to the exe, which takes a few
seconds. After that it just starts. Nothing else to install.

To update, unzip the new version over the old folder. Your saves are kept.

## What's added

Press **Back** on a controller or **Tab** on the keyboard to open the menu in game.
Everything applies straight away, and everything can be turned off if you want the original
4:3 look.

![The in-game menu](docs/images/in-game-menu.webp)

| Setting | What it does |
|---|---|
| **Frame rate** | 60, 120, 180 or 240 FPS. The extra frames are built from the game's real camera and object positions, not guessed from the picture. |
| **Widescreen** | Any shape of screen: 16:9, 16:10, 21:9, 32:9. You see more of the level instead of a stretched picture, and the HUD moves to the edges. |
| **Resolution** | Up to 8x the original, or match your screen (4K and up). |
| **HDR** | On Vulkan, with brightness and colour controls. |
| **HD textures** | Texture packs are supported. |
| **Audio** | Separate volume for music and sound effects, and you can mute the pause-menu music. |
| **Controls** | Xbox and PlayStation pads and keyboard work out of the box. Rebind anything; rumble is supported. |
| **Cheats** | Jump height, walk through walls, super punches, unlock all stages, collect everything. Those last two are permanent once you save. |
| **Performance mode** | For slower PCs. Needs a restart. |

Also: OpenGL or Vulkan, fullscreen with F11, and F12 saves a bug-report snapshot.

**If the game runs slow:** lower Resolution and Frame rate in the menu first, then try
Performance mode. High frame rates are the heaviest setting.

## Controls

Buttons sit where they are on a GameCube pad.

| GameCube | Xbox | PlayStation | Keyboard | Does |
|---|---|---|---|---|
| A | A | Cross | X | Jump |
| B | X | Square | Z | Punch, grab, throw |
| R | RT | R2 | W | Dash, ground pound, piledriver |
| L / Z | LT / RB | L2 / R1 | Q / D | Suck in coins |
| Control Stick | Left stick | Left stick | Arrows | Move |
| C Stick | Right stick | Right stick | I J K L | Camera |
| Start | Menu | Options | Enter | Pause |

Yes/No prompts use the stick, not the D-pad. More in [docs/CONTROLS.md](docs/CONTROLS.md).

## Where your stuff is

Everything stays in the folder you unzipped:

- `game\` the files copied from your disc
- `user\` saves and settings. HD texture packs go in `user\Load\Textures\GWWE01`
- `data\` logs and bug-report snapshots

## Found a bug?

Press **F12** where it happens, then open an
[issue](https://github.com/BigSnek9/wario-world-recomp/issues) and attach the snapshot from
`data\reports`. I only have my own PC to test on, so details about yours help a lot.

## Building it yourself

You don't need to: the zip is ready to play. If you want to anyway, see
[docs/BUILDING.md](docs/BUILDING.md).

## Credits

This only exists because of other people's work:

- **[DolRecomp](https://github.com/ExpansionPak/DolRecomp)**, the recompiler that turns the
  game's code into C.
- **[ModernGekko](https://github.com/ExpansionPak/ModernGekko)**, the runtime the game runs
  on.
- **[Dolphin](https://dolphin-emu.org/)**, the emulator ModernGekko is built from. Its
  graphics, audio and input code does most of the heavy lifting here. Huge thanks to the
  Dolphin team.
- The libraries Dolphin uses (SDL, Dear ImGui and many more). They're all listed with their
  licences in the zip's `LICENSES\` folder.
- [decomp-toolkit](https://github.com/encounter/decomp-toolkit) and
  [Ghidra](https://ghidra-sre.org/), used to study the game during development.
- Everyone who has sent bug reports and pull requests.

## Legal

The code in this repository is GPLv3 ([LICENSE](LICENSE)). The release zip contains GPL
software; its source is this repository plus the upstream versions named in the zip's
`SOURCE.txt`.

Wario World is © Nintendo. This is an unofficial fan project, not affiliated with or
endorsed by Nintendo. No game files are in this repository or in the zip: the graphics,
sound and data all come from your own disc.
