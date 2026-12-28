# Vermintide 2 Career Randomizer

## Install the app

Download a ready-to-run app package from the
[latest GitHub release](https://github.com/Niszczyciel-Rakietowy-ORP-Dziwisz/versus-career-randomizer/releases/latest).
You do not need to install Python. Choose the package for your operating
system:

### Windows

1. Download `Vermintide2CareerRandomizer-<version>-windows-x64.zip`.
2. In File Explorer, open the downloaded ZIP file and select **Extract all**.
3. Open the extracted `Vermintide2CareerRandomizer` folder and double-click
   `Vermintide2CareerRandomizer.exe`.
4. Keep the extracted folder intact while using the app; the other files in it
   are needed to run the program.

Windows may show a Microsoft Defender SmartScreen warning because the app is
not digitally signed. Only run it if you downloaded it from the official
GitHub release linked above.

### Linux

1. Download `Vermintide2CareerRandomizer-<version>-linux-x64.tar.gz`.
2. Open the downloaded archive and choose **Extract** or **Extract Here**.
3. Open the extracted `Vermintide2CareerRandomizer` folder and run the
   `Vermintide2CareerRandomizer` application inside it. If your file manager
   asks, choose **Run** or **Execute**.
4. Keep the extracted folder intact while using the app; the other files in it
   are needed to run the program.

The Linux package is for 64-bit x86 computers and targets Ubuntu 22.04 and
compatible systems, but it should work on other linux distros.

## Linux, WSL, and macOS setup

Run the setup script from the project directory:

```bash
bash setup.sh
source .venv/bin/activate
python versus_randomizer_gui.py
```

The script creates `.venv` beside the project and installs the dependencies
from `requirements.txt`. It derives paths from its own location, so the project
can live in a different directory on each machine. You can also override the
Python executable with `PYTHON`, for example `PYTHON=python3.12 bash setup.sh`.

Do not copy or commit `.venv`: virtual environments contain machine- and
location-specific launchers. If you move the project folder, move the old
environment aside and run `bash setup.sh` again to create a fresh one.

On Linux, Tkinter must also be installed through the operating system's package
manager if it is not included with Python.

## Windows setup

In PowerShell, from the project directory:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\versus_randomizer_gui.py
```

## Building and publishing a GitHub release

The `Build and publish release` GitHub Actions workflow builds separate
Windows x64 and Linux x64 packages when a version tag (`v*`) is pushed. It
creates a GitHub Release using that exact tag and includes it in both archive
filenames (for example, `Vermintide2CareerRandomizer-v1.0.0-windows-x64.zip`).
You can also run the workflow manually from the Actions tab to test the builds
without publishing a release.

To build locally, install the build dependencies and run PyInstaller:

```bash
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean Career_Randomizer.spec
```

The build uses PyInstaller's `onedir` mode. Distribute the complete Windows ZIP
or Linux tarball, not only the executable inside it. Users should extract the
archive and launch `Vermintide2CareerRandomizer.exe` on Windows or
`Vermintide2CareerRandomizer` on Linux.

Before publishing publicly, check that you have permission to redistribute all
images in `icons/` and `fallens_gallery/`, and remove any screenshots or other
content you do not want to make public. The release archives include these
resources so the application can display its icons and gallery.

To put this project on GitHub for the first time:

1. Create an empty repository on GitHub (do not initialize it with a README,
   license, or `.gitignore`).
2. In this project folder, initialize Git, inspect the files to be committed,
   and push the `main` branch:

   ```bash
   git init -b main
   git add .
   git status --short
   git commit -m "Initial project release"
   git remote add origin https://github.com/USERNAME/REPOSITORY.git
   git push -u origin main
   ```

   `.venv`, `build/`, and `dist/` are ignored. Review `git status` before
   committing so local files, backups, or unlicensed assets are not published
   unintentionally.
3. After the workflow file is on GitHub, create and push a version tag:

   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```

4. Open the repository's **Actions** tab and wait for the workflow to finish.
   The Windows ZIP and Linux tarball will then appear under **Releases**.

The Windows and Linux binaries are built on their respective GitHub-hosted
runners. The Linux package targets x64 Ubuntu 22.04 and compatible systems.
