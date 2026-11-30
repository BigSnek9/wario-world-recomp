# Building from source (Windows)

Players don't need this; the release zip is ready to play. This page is for people who want
to build the game themselves or change it. For Linux see [LINUX.md](LINUX.md).

You need your own USA disc image (GWWE01, revision 0) as a plain `.iso`. Nothing from the game
is in this repository, and nothing from it may be added: no disc files, extracted files,
generated C sources, compiled modules, saves or screenshots. `python scripts/check_public_tree.py`
checks that before you commit.

## What you need

- Windows 10 or 11 (64-bit), about 15 GB of free disk space
- Python 3.11 or newer, Git, CMake, Ninja
- Visual Studio 2022 C++ build tools ("Desktop development with C++")
- LLVM (clang-cl), for the game module
- `pip install -r requirements.txt` (only for the texture tools)

`python scripts/build.py check` lists what it finds.

## Build

From the repository root:

```
python scripts/build.py fetch
python scripts/build.py tools --jobs 8
python scripts/build.py extract --iso "C:\path\to\Wario World (USA).iso"
python scripts/build.py translate --jobs 8
python scripts/build.py module-main --jobs 8
python scripts/build_rel_bundle.py --vectors --clean --clang --lto --jobs 8
```

What each step does:

1. `fetch` downloads the pinned [DolRecomp](https://github.com/ExpansionPak/DolRecomp) and
   [ModernGekko](https://github.com/ExpansionPak/ModernGekko) sources into `third_party/` and
   applies this project's changes to them (`scripts/apply_tool_fixes.py` and the
   `scripts/tool_fix_*.py` files).
2. `tools` builds the recompiler and the runtime (`build/moderngekko/Release/moderngekko-run.exe`).
3. `extract` checks your disc against the pinned hashes and extracts it to `original/GWWE01`.
4. `translate` turns the game's code into C under `generated/`.
5. `module-main` compiles the main program's C on its own (run it from an "x64 Native Tools"
   prompt, or it will not find the compiler). The test tools use it.
6. `build_rel_bundle.py` compiles everything, main program and level modules, into the game
   module `build/module-full-vectors-clang/gGWWE01_recomp.dll`. This is the long step.

## Run

Double-click `Play-WarioWorld.cmd`, or run `pythonw launcher\wario_launcher.pyw`. Saves and
settings go to `private/playtest-user`; the log is `private/playtest-last.log`.

A hidden, muted test run that boots the game and saves a screenshot:

```
python scripts/smoke_boot.py --module build/module-full-vectors-clang/gGWWE01_recomp.dll --seconds 60 --capture-at 50
```

## Make a release zip

```
python scripts/make_release.py --version X.Y --build-launcher --module build/module-full-vectors-clang/gGWWE01_recomp.dll
python release/test_release.py --iso "C:\path\to\Wario World (USA).iso" --version X.Y --smoke
```

`make_release.py` packages the runtime and module you built, builds the starter
(`release/launcher/`), collects the licence texts and refuses to package anything that came
from the disc. It writes the zip, a source zip and a file list to `dist/`.
`test_release.py` unpacks the zip into a clean folder, sets it up from your disc and boots it
hidden.

The published releases use a profile-guided build of the module, which runs the game's code
about a quarter faster than the plain build. To make one:

```
python scripts/build_rel_bundle.py --vectors --clean --clang --pgo-generate --jobs 8
set LLVM_PROFILE_FILE=private\pgo\raw\%p.profraw
```

Then play, or run `scripts/smoke_boot.py` with `--module build/module-full-vectors-clang-pgogen/gGWWE01_recomp.dll`,
through as many areas as you can (each run writes one `.profraw` file when the game closes), and:

```
llvm-profdata merge -o private/pgo/merged.profdata private/pgo/raw/*.profraw
python scripts/build_rel_bundle.py --vectors --clean --clang --lto --pgo-use private/pgo/merged.profdata --jobs 8
```

That writes `build/module-full-vectors-clang-pgo/gGWWE01_recomp.dll`, which is what
`make_release.py` packages when `--module` is not given.

The runtime is GPL software: a public release must come with its source (this repository at
the released commit, which the zip's `SOURCE.txt` names).

## Where things are

| Path | What |
|---|---|
| `scripts/build.py`, `scripts/build_rel_bundle.py` | the build |
| `scripts/apply_tool_fixes.py`, `scripts/tool_fix_*.py` | this project's changes to the runtime and recompiler: frame generation, the in-game menu, widescreen, HD texture streaming and fixes |
| `runtime/` | support code compiled into the game module |
| `launcher/` | the starter used when running from this folder |
| `release/` | the release starter (`WarioWorldRecomp.exe`) and the release test |
| `config/project.json` | pinned disc hashes and upstream commits |
