# Changing and flashing the firmware from a Windows PC

This is for somebody who is not an electronics or embedded person. You will
change a number in a text file, build the firmware, and write it to the
graver controller over the USB-C socket. No soldering, no debug probe, no
opening the box.

There are three routes. Pick one:

* **Route A, the full one.** Install Git, Rust and STM32CubeProgrammer once
  (about 30 minutes, mostly waiting), then every change is one command.
  Start at [Step 1](#step-1-install-git).
* **Route B, no install at all.** Edit the file in your web browser on
  github.com, let GitHub build it, download the result, flash it with the
  STM32CubeProgrammer window. You still need STM32CubeProgrammer, nothing
  else. Jump to [No install at all](#no-install-at-all).
* **Route C, somebody else built it.** They send you a
  `graver-controller.bin`. Jump to
  [Flashing a file somebody else built](#flashing-a-file-somebody-else-built).

> **Nothing in this document has been tested on Windows.** It was written on
> Linux, from the documentation of each tool. The firmware itself builds and
> passes its checks; the Windows-specific steps, the PowerShell script
> `Firmware/graver-controller/tools/flash.ps1` and the GitHub Actions build
> have never been run. If a menu or a prompt looks different from what is
> written here, trust what is on your screen, and please correct this file.

---

## Safety first: read this once

The board has two power sources. The 24 V brick drives the coil. The USB-C
socket powers the microcontroller on its own, which is why flashing works
with nothing else plugged in.

**Unplug the 24 V brick before you plug the USB cable in, and leave it
unplugged until you are done flashing.** While a firmware is being written,
nothing is in control of the coil driver. With 24 V present, a half-written
firmware could in principle hold the coil on.

Also:

* The handpiece gets hot if the coil is driven hard. The firmware has a
  temperature cut-out, but only if a thermistor is fitted in the handpiece;
  the screen shows `--` when there is none.
* Do not raise `T_ON_MAX_US` or `DUTY_CAP_LIMIT_PCT` above the values in
  `src/config.rs` without a reason. The comments next to each one say what
  the limit is for.
* Never build a unit for a class with `--features bench`, `buttons`,
  `low-vin` or `vin-div-10k`. Those are bench helpers; `bench` fires the coil
  at boot with no pedal and no interlocks. `tools\flash.ps1` with no
  arguments never enables them.

---

## How the board gets into flashing mode

The microcontroller has a small program burned into it at the factory, the
"ROM bootloader", which can receive a new firmware over USB. It is the thing
that does the flashing; your PC only sends the bytes. Windows calls the
board **STM32 BOOTLOADER** while it is in this mode. The industry name for
the protocol is **DFU**.

Two ways in, in order of convenience:

1. **Hold the encoder knob pushed in while plugging the USB cable in**, then
   let go. This firmware checks the knob at power-up and hands over to the
   ROM bootloader.
2. **Hold the BOOT0 button and tap NRST** (the two small buttons on the
   board). This works even if the firmware on the board is broken, so it is
   the recovery path. Keep BOOT0 held until after you release NRST.

**The screen stays dark in flashing mode.** That is correct: the graver
firmware is not running. A dark screen is how you know it worked.

After flashing, unplug and replug USB (or tap NRST) and the normal screen
comes back.

---

# Route A: the full install

## Step 1: install Git

Git is how you get a copy of the project and how you send changes back.

1. Go to <https://git-scm.com/download/win> and run the 64-bit installer.
2. Accept every default. The only screen worth a look is "Adjusting your
   PATH environment"; leave it on the recommended middle option.

If you would rather not see a command line at all, install **GitHub Desktop**
from <https://desktop.github.com/> instead. It installs Git for you and gives
you buttons for "clone", "commit" and "push". You will still use PowerShell
for the one build command.

## Step 2: get a copy of the project

Open **PowerShell** (press the Windows key, type `powershell`, press Enter)
and run:

```powershell
cd $HOME
git clone https://github.com/<owner>/<repo>.git stm32-engraver
cd stm32-engraver\Firmware\graver-controller
```

Replace `<owner>/<repo>` with the address of this repository; the green
"Code" button on its GitHub page shows the exact URL. If you used GitHub
Desktop, click "Clone a repository" and then "Repository" -> "Open in
PowerShell" to land in the right place, then `cd Firmware\graver-controller`.

## Step 3: install Rust, without Visual Studio

The firmware is written in Rust. Rust's installer offers to install several
gigabytes of Visual Studio Build Tools; **you do not need them** if you tell
the installer to use the "GNU" variant instead, which brings its own linker.

1. Go to <https://rustup.rs/> and download `rustup-init.exe`. Run it. A black
   console window opens.

2. It first notices that the Visual C++ build tools are missing and offers
   something like:

   ```
   1) Quick install via the Visual Studio Community installer
   2) Manually install the prerequisites
   3) Don't install the prerequisites (if you're targeting the GNU ABI)
   ```

   Type **3** and press Enter. (We are targeting the GNU ABI.)

3. Next it shows the installation summary:

   ```
   Current installation options:

      default host triple: x86_64-pc-windows-msvc
        default toolchain: stable
                  profile: default
     modify PATH variable: yes

   1) Proceed with standard installation (default - just press enter)
   2) Customize installation
   3) Cancel installation
   ```

   Type **2** and press Enter, to change the host triple.

4. It asks the four questions in turn. Answer them like this:

   ```
   Default host triple? [x86_64-pc-windows-msvc]
   ```
   Type `x86_64-pc-windows-gnu` and press Enter. **This is the one answer
   that matters.**

   ```
   Default toolchain? (stable/beta/nightly/complete/none) [stable]
   ```
   Press Enter (stable).

   ```
   Profile (which tools and data to install)? (minimal/default/complete) [default]
   ```
   Press Enter (default).

   ```
   Modify PATH variable? (Y/n)
   ```
   Press Enter (yes).

5. You are back at the summary, now reading
   `default host triple: x86_64-pc-windows-gnu`. Press Enter to proceed.
   It downloads for a few minutes and ends with
   "Rust is installed now. Great!".

6. **Close PowerShell and open a new one**, so it picks up the new PATH.
   Then go back to the project folder and add the chip's target:

   ```powershell
   cd $HOME\stm32-engraver\Firmware\graver-controller
   rustup target add thumbv7em-none-eabihf
   ```

   `thumbv7em-none-eabihf` is the kind of processor in the graver controller
   (an ARM Cortex-M4F with hardware floating point). Only this one extra
   download is needed; the linker for it comes with Rust.

7. Check it:

   ```powershell
   rustc -vV
   cargo build --release
   ```

   `rustc -vV` should print a `host: x86_64-pc-windows-gnu` line. The build
   takes a couple of minutes the first time and ends with
   "Finished `release` profile".

   If the build complains about a missing linker or `cc.exe`, the host triple
   did not take. Fix it with:

   ```powershell
   rustup set default-host x86_64-pc-windows-gnu
   rustup toolchain install stable
   ```

## Step 4: install STM32CubeProgrammer

This is ST's own flashing tool. It is the recommended one on Windows because
it installs the USB driver the board needs, and it can write the `.elf` file
the build produces directly.

1. Go to
   <https://www.st.com/en/development-tools/stm32cubeprog.html> and download
   the Windows version. **A free ST account is required**; the site will make
   you create one and confirm an e-mail address before the download starts.
   Budget five minutes for that.
2. Unzip the download and run the installer (`SetupSTM32CubeProgrammer-*.exe`).
   Accept the defaults. Say yes when it asks to install the
   **ST USB driver** / **STM32 bootloader driver** - that is the part that
   makes Windows recognise the board.
3. It installs into
   `C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer`.
   It does not put itself on PATH, which is fine: `flash.ps1` looks in that
   folder.

Check that Windows can see the board:

1. Unplug the 24 V brick.
2. Hold the encoder in, plug the USB-C cable into the PC, let the encoder go.
3. In PowerShell, in the crate folder:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\tools\flash.ps1 -List
   ```

   You want a line mentioning `STM32 BOOTLOADER`, `USB1`, or `0483:df11`.
   If the list is empty, see [Troubleshooting](#troubleshooting).

### About `-ExecutionPolicy Bypass`

Windows refuses to run PowerShell script files by default. Either prefix
every call as above, or allow local scripts once and for all:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Answer `Y`. After that `.\tools\flash.ps1` works on its own. This only
affects your user account.

## Step 5: change something and flash it

Everything you are likely to want to change is in one file:

```
Firmware\graver-controller\src\config.rs
```

Open it in Notepad, or in anything else (Notepad++, VS Code). Every value has
a comment above it saying what it does, what unit it is in, and what range is
safe. Screen *text* is not in that file: the English, Dutch and French
strings are in `src\text.rs`.

A harmless first change: make the unit start up in Dutch. Find

```rust
pub const DEFAULT_LANG: Lang = Lang::En;
```

and change `Lang::En` to `Lang::Nl`. Save the file.

Rules for editing:

* Change only what is to the right of the `=`, and keep the `;` at the end.
* Keep the kind of value. A whole number stays a whole number: write `20`,
  not `20.0`. A value with a decimal point (the NTC ones) keeps it.
* `//` starts a comment: anything after it on the line is ignored.
* If you break something, the build stops and prints the file and line
  number. Nothing reaches the board. You can always undo with
  `git checkout -- src/config.rs` (or the "Discard changes" button in GitHub
  Desktop).

Now flash:

1. Unplug the 24 V brick.
2. Hold the encoder in, plug USB-C in, let the encoder go. The screen stays
   dark.
3. In PowerShell, in `Firmware\graver-controller`:

   ```powershell
   .\tools\flash.ps1
   ```

   It builds, copies the firmware to `graver-controller.elf`, and writes it
   to the board. It finishes with "Download verified successfully" from
   STM32CubeProgrammer and then "Done." from the script.
4. Unplug and replug USB (or tap NRST). The screen comes up - in Dutch, if
   you made the change above.
5. Plug the 24 V brick back in and check the unit works: the status bar
   should go to `READY` / `KLAAR` once the pedal is plugged in and released.

Other useful calls:

```powershell
.\tools\flash.ps1 -List                  # is the board in DFU mode?
.\tools\flash.ps1 -Features bench        # bench build, NEVER for a class
.\tools\flash.ps1 -File C:\path\fw.bin   # flash a file, do not build
Get-Help .\tools\flash.ps1 -Full         # the script's own help
```

## Step 6 (optional): keep your change

If the change is worth keeping, commit it so the next person gets it too:

```powershell
git add src/config.rs
git commit -m "config: default language is Dutch"
```

Pushing it back to GitHub is a decision for whoever owns the repository, not
something this document will tell you to do.

---

# No install at all

You can change a value and get a built firmware without installing Rust or
Git. You still need STM32CubeProgrammer (Step 4 above) to write it to the
board.

1. **Edit the file in the browser.** On the repository's GitHub page, open
   `Firmware/graver-controller/src/config.rs` and click the pencil icon
   ("Edit this file"). Change the value. At the bottom, write a one-line
   description and click "Commit changes". If you do not have write access,
   GitHub offers to make a fork and a pull request instead; that works just
   as well for getting a build.

2. **Wait for the build.** Click the **Actions** tab. A run called
   `firmware` starts within a few seconds of your commit. It takes two or
   three minutes. A green tick means it built; a red cross means your edit
   does not compile - click into the run, open the `cargo build --release`
   step, and read the first line starting with `error`. It names the file and
   the line.

3. **Download the firmware.** Click the finished run. At the bottom of the
   summary page there is an **Artifacts** box with
   `graver-controller-firmware`. Click it; you get a `.zip`. Unzip it. Inside
   are `graver-controller.elf` and `graver-controller.bin`. Either one works;
   the `.elf` is bigger because it carries debug information that is not
   written to the chip.

   Artifacts are kept for 90 days. GitHub requires you to be signed in to
   download them.

4. **Flash it with the STM32CubeProgrammer window.**

   a. Unplug the 24 V brick. Hold the encoder in, plug USB-C in, let go.
   b. Start STM32CubeProgrammer from the Start menu.
   c. Top right, there is a dropdown that says `ST-LINK`. Change it to
      **USB**.
   d. Click the refresh/circular-arrow button next to "Port". It should find
      `USB1`. If it stays empty the board is not in DFU mode - see
      [Troubleshooting](#troubleshooting).
   e. Click **Connect**. The log pane at the bottom should report the device.
   f. Go to the **Erasing & Programming** tab (the second icon down the left
      edge).
   g. **Browse** to the unzipped `graver-controller.elf`.
      - If you picked the `.bin` instead, also set "Start address" to
        `0x08000000`. The `.elf` needs no address; it carries its own.
   h. Tick **Verify programming** and **Run after programming**.
   i. Click **Start Programming**. It takes a few seconds and ends with
      "File download complete" and "Verified".
   j. Click **Disconnect**, unplug USB, plug it back in. The new firmware
      runs.
   k. Plug the 24 V brick back in.

If a tag like `fw-v1.0` is pushed, the same build is also attached to a
GitHub **Release**, which is easier to hand out: the files are plain
downloads on the Releases page, with no sign-in and no expiry.

---

# Flashing a file somebody else built

You have `graver-controller.bin` (or `.elf`) in your Downloads folder and
nothing else.

* With the checkout and PowerShell:

  ```powershell
  cd $HOME\stm32-engraver\Firmware\graver-controller
  .\tools\flash.ps1 -File $HOME\Downloads\graver-controller.bin
  ```

  Nothing is compiled, so no Rust toolchain is needed for this.

* Without the checkout: use the STM32CubeProgrammer window, step 4 of
  [No install at all](#no-install-at-all).

Either way: 24 V unplugged, encoder held in while plugging USB in.

---

# Alternative: dfu-util and Zadig

STM32CubeProgrammer is the recommended flasher on Windows. `dfu-util` is a
smaller, open-source alternative that `flash.ps1` falls back to, and it is
what `tools/dfu.sh` uses on Linux and macOS. On Windows it needs one extra
step, because Windows will not let a generic program talk to the board until
a suitable driver is bound to it.

1. Install dfu-util: `winget install dfu-util` in PowerShell, or download it
   from <https://dfu-util.sourceforge.net/> and put `dfu-util.exe` somewhere
   on your PATH.

2. Install the WinUSB driver with Zadig:

   a. Download Zadig from <https://zadig.akeo.ie/>. It needs no install.
   b. Put the board in DFU mode (encoder held in while plugging USB in).
   c. Run Zadig. Menu **Options** -> tick **List All Devices**.
   d. In the dropdown, pick **STM32 BOOTLOADER**. Check that the USB ID
      underneath reads `0483 DF11`. **If it does not say that, stop** - you
      are about to replace the driver of some other device.
   e. Set the target driver (the right-hand box) to **WinUSB**.
   f. Click **Replace Driver** and wait. It can take a minute.

3. Flash:

   ```powershell
   .\tools\flash.ps1
   ```

   The script notices STM32CubeProgrammer is absent, converts the firmware to
   a raw `.bin` and calls
   `dfu-util -a 0 -s 0x08000000:leave -D graver-controller.bin`.

   Converting the `.elf` to a `.bin` needs an `objcopy`. If the script says it
   cannot find one:

   ```powershell
   rustup component add llvm-tools
   cargo install cargo-binutils
   ```

Note that after step 2 the board uses WinUSB instead of ST's driver, which
can confuse STM32CubeProgrammer. If you later want to go back to
STM32CubeProgrammer, use Zadig again and select ST's driver, or uninstall the
device in Device Manager (tick "delete the driver software") and replug it.

---

# Troubleshooting

### The board is not in the list / "No STM32 device in DFU mode connected"

In order of how often it is the cause:

1. **It is not in DFU mode.** The timing of the encoder trick matters: hold
   the knob *in*, *then* plug USB in, keep holding for a second, then let go.
   If the screen lights up, it booted the normal firmware - unplug and try
   again.
2. **Use the recovery path instead.** Hold **BOOT0**, tap **NRST**, release
   NRST, then release BOOT0. This does not depend on the firmware on the
   board being healthy, so it is the one to trust.
3. **The cable is charge-only.** Many USB-C cables, especially the ones that
   come with phone chargers, have no data wires. Try a different cable,
   ideally one you have used for a disk or a phone's file transfer.
4. **No driver.** Open Device Manager (Windows key, type "device manager").
   With the board plugged in and in DFU mode you should see
   "STM32 BOOTLOADER" under "Universal Serial Bus devices". If instead there
   is an "Unknown device" with a yellow warning triangle, reinstall
   STM32CubeProgrammer and let it install its USB driver, or bind WinUSB with
   Zadig as above.
5. **Something else has it open.** Close the STM32CubeProgrammer window if
   the script is being used, and close any STM32CubeIDE session.
6. **The USB socket.** Try a port directly on the PC rather than a hub or a
   monitor.

### The screen stays dark after flashing

Unplug USB and plug it back in, or tap NRST. If the board was left in DFU
mode by the flasher (it did not "leave"), a power cycle fixes it. If the
screen is still dark with the 24 V brick plugged in and USB out, flash a
known-good firmware (the one attached to the last `fw-v*` Release).

### The build fails

Read the first line that starts with `error`. It names a file and a line.

* `expected integer, found floating-point number` - you wrote `20.0` where a
  whole number belongs.
* `expected ;` - you deleted the semicolon at the end of the line.
* `cannot find value X in this scope` - you changed a name, not a value.
* `linker not found` / `cc.exe not found` - the Rust host triple is wrong;
  see the end of Step 3.

To get back to a working state, throw your edits away:

```powershell
git checkout -- src/config.rs
```

### The firmware builds and flashes but the unit misbehaves

* The screen is upside down: `ROTATION` in `src/config.rs`.
* The knob needs two clicks per step, or one click moves two:
  `COUNTS_PER_DETENT` in `src/config.rs`.
* The status bar says `LOW VIN`: the 24 V brick is not plugged in, or the
  measured voltage is below `VIN_MIN_FIRE_MV`. With only USB connected this
  is normal and correct.
* An unplugged pedal: with the GX12-3 pedal socket (rev 1 with the board
  100k, and rev 2) `PEDAL?` never shows; an unplugged pedal shows `READY`
  and cannot fire, because the pull-down makes it read foot-off. See
  docs/build-guide-rev1.md.
* The status bar says `RELEASE PEDAL`: lift your foot once. The firmware
  insists on seeing the pedal at rest before it will fire.
* Anything else: flash the last known-good firmware first, so you know
  whether it is your change or the hardware.

### Optional: seeing the firmware's own log

The firmware prints a log (`defmt`) that explains what it is doing: state
changes, menu actions, settings loads. Reading it needs a **debug probe** on
the board's SWD pins - a 10 euro ST-Link V2 clone is enough - and
[probe-rs](https://probe.rs/):

```powershell
cargo install probe-rs-tools --locked
cargo run --release
```

`cargo run` flashes over SWD and then prints the log. `DEFMT_LOG` in
`.cargo\config.toml` sets how much detail; `debug` adds one line per strike.

This is entirely optional and is not needed to change a value and flash it.
It is the thing to reach for when the unit does something inexplicable.

---

## Where things are

| What | Where |
|------|-------|
| The values you tune | `Firmware/graver-controller/src/config.rs` |
| Screen text, EN / NL / FR | `Firmware/graver-controller/src/text.rs` |
| Windows flasher | `Firmware/graver-controller/tools/flash.ps1` |
| Linux / macOS flasher | `Firmware/graver-controller/tools/dfu.sh` |
| Cloud build | `.github/workflows/firmware.yml` |
| What the firmware does, and why | `docs/adr/0002-firmware.md` |
| The board itself | `docs/adr/0001-graver-controller-board.md` |
| Developer notes, pin map, features | `Firmware/graver-controller/README.md` |
