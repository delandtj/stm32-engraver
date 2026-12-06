<#
.SYNOPSIS
    Build the graver controller firmware and flash it over USB-C on Windows.

.DESCRIPTION
    This is the one command a non-embedded person needs. It builds the release
    firmware, puts graver-controller.elf (and, if needed, graver-controller.bin)
    in the crate folder, and writes it to the board through the STM32 ROM
    bootloader (USB DFU). No debug probe, no soldering, no opening the box.

    Before you run it:

      1. UNPLUG THE 24 V BRICK. The board runs from USB alone while flashing,
         and the coil must not be able to fire.
      2. Put the board in DFU mode: hold the encoder knob pushed in, then plug
         the USB-C cable in, then let the knob go. (Recovery path if that does
         not work: hold BOOT0 and tap NRST.) The screen stays dark in DFU mode
         - that is correct, the firmware is not running.
      3. Run this script.

    It prefers STM32CubeProgrammer (STM32_Programmer_CLI), which takes the ELF
    directly. If that is not installed it falls back to dfu-util with a raw
    .bin. If neither is installed it tells you what to download.

    Nothing in this script has been run on Windows yet. See
    docs/windows-firmware.md.

.PARAMETER Features
    Extra cargo features, comma separated, for example "bench" or
    "buttons,low-vin". Leave this out for a normal unit: the bench features
    bypass the safety interlocks on purpose.

.PARAMETER File
    Flash this file instead of building. Takes a .elf or a .bin, for example
    one downloaded from the Actions build on github.com. Nothing is compiled,
    so no Rust toolchain is needed for this path.

.PARAMETER Address
    Flash start address, only used for a .bin. The default is right for this
    chip; do not change it unless you know why.

.PARAMETER List
    Only list the USB DFU devices Windows can see, then stop. Use this to
    check whether the board really is in DFU mode.

.EXAMPLE
    .\tools\flash.ps1
    Build the normal firmware and flash it.

.EXAMPLE
    .\tools\flash.ps1 -File $HOME\Downloads\graver-controller.bin
    Flash a firmware somebody else built, without installing Rust.

.EXAMPLE
    .\tools\flash.ps1 -List
    Is the board in DFU mode?
#>

[CmdletBinding()]
param(
    [string] $Features = "",
    [string] $File = "",
    [string] $Address = "0x08000000",
    [switch] $List
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# The crate folder is one level up from tools/.
$CrateDir  = Split-Path -Parent $PSScriptRoot
$RustTarget = "thumbv7em-none-eabihf"

function Write-Step([string] $Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Problem([string] $Message) {
    Write-Host ""
    Write-Host $Message -ForegroundColor Yellow
}

function Fail([string] $Message) {
    Write-Host ""
    Write-Host $Message -ForegroundColor Red
    exit 1
}

# ---------------------------------------------------------------------------
# Finding the tools
# ---------------------------------------------------------------------------

# STM32CubeProgrammer does not always put itself on PATH, so look in the
# places its installer uses as well.
function Find-CubeProgrammer {
    $onPath = Get-Command "STM32_Programmer_CLI" -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }

    $roots = @(
        $env:ProgramFiles,
        ${env:ProgramFiles(x86)},
        $env:LOCALAPPDATA,
        "C:\Program Files",
        "C:\Program Files (x86)",
        "C:\ST"
    ) | Where-Object { $_ } | Select-Object -Unique

    foreach ($root in $roots) {
        $candidates = @(
            (Join-Path $root "STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe"),
            (Join-Path $root "STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe"),
            (Join-Path $root "Programs\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe")
        )
        foreach ($c in $candidates) {
            if (Test-Path -LiteralPath $c) { return $c }
        }
    }
    return $null
}

function Find-Exe([string] $Name) {
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

# Anything that can turn an ELF into a raw flash image, in order of
# preference. rust-objcopy comes with cargo-binutils; llvm-objcopy is part of
# the Rust toolchain itself once the llvm-tools component is added.
function Find-Objcopy {
    foreach ($name in @("rust-objcopy", "llvm-objcopy", "arm-none-eabi-objcopy")) {
        $found = Find-Exe $name
        if ($found) { return $found }
    }
    # Not on PATH: llvm-objcopy also sits inside the Rust toolchain itself once
    # "rustup component add llvm-tools" has been run.
    if (Find-Exe "rustc") {
        $sysroot = (& rustc --print sysroot | Out-String).Trim()
        $hostLine = (& rustc -vV) | Where-Object { $_ -like "host: *" } | Select-Object -First 1
        if ($sysroot -and $hostLine) {
            $hostTriple = ($hostLine -replace "^host:\s*", "").Trim()
            $candidate = Join-Path $sysroot "lib\rustlib\$hostTriple\bin\llvm-objcopy.exe"
            if (Test-Path -LiteralPath $candidate) { return $candidate }
        }
    }
    return $null
}

$CubeCli = Find-CubeProgrammer
$DfuUtil = Find-Exe "dfu-util"

# ---------------------------------------------------------------------------
# -List: just report what is on the USB bus
# ---------------------------------------------------------------------------

if ($List) {
    if ($CubeCli) {
        Write-Step "USB DFU devices seen by STM32CubeProgrammer"
        & $CubeCli -l usb
    } elseif ($DfuUtil) {
        Write-Step "USB DFU devices seen by dfu-util"
        & $DfuUtil -l
    } else {
        Fail @"
Neither STM32CubeProgrammer nor dfu-util is installed, so nothing can look at
the USB bus. Install STM32CubeProgrammer first - see
docs/windows-firmware.md.
"@
    }
    Write-Problem @"
You are looking for a line mentioning "STM32 BOOTLOADER", "0483:df11" or
"Device index: USB1". If the list is empty:
  - the board is probably not in DFU mode: hold the encoder in, plug USB in,
    let go, and try again (or hold BOOT0 and tap NRST);
  - or the USB-C cable is charge-only. Try another cable.
"@
    exit 0
}

# ---------------------------------------------------------------------------
# Work out what to flash
# ---------------------------------------------------------------------------

$ElfPath = $null
$BinPath = $null

if ($File -ne "") {
    if (-not (Test-Path -LiteralPath $File)) {
        Fail "No such file: $File"
    }
    $resolved = (Resolve-Path -LiteralPath $File).Path
    switch ([System.IO.Path]::GetExtension($resolved).ToLowerInvariant()) {
        ".elf" { $ElfPath = $resolved }
        ".bin" { $BinPath = $resolved }
        default {
            Fail @"
$resolved is neither a .elf nor a .bin.

The Actions build on github.com produces graver-controller.elf and
graver-controller.bin. If you downloaded a .zip, unzip it first and point
-File at one of the two files inside.
"@
        }
    }
    Write-Step "Flashing $resolved without building"
} else {
    # --- build --------------------------------------------------------------
    if (-not (Find-Exe "cargo")) {
        Fail @"
cargo was not found, so the firmware cannot be built here.

Either install Rust (see docs/windows-firmware.md, "Install Rust"), or flash a
firmware somebody else built:

    .\tools\flash.ps1 -File path\to\graver-controller.bin
"@
    }

    Push-Location -LiteralPath $CrateDir
    try {
        $buildArgs = @("build", "--release")
        if ($Features -ne "") {
            Write-Problem "Building with extra features: $Features"
            $buildArgs += @("--features", $Features)
        }
        Write-Step "cargo $($buildArgs -join ' ')"
        & cargo @buildArgs
        if ($LASTEXITCODE -ne 0) {
            Fail @"
The build failed. Scroll up: the first line starting with "error" says what is
wrong and, usually, which line of which file. If you changed a value in
src/config.rs, check that you kept the type (a whole number stays a whole
number) and did not delete the trailing semicolon.
"@
        }

        # CARGO_TARGET_DIR may point somewhere else, so ask cargo.
        $metadata = (& cargo metadata --no-deps --format-version 1) | ConvertFrom-Json
        $built = Join-Path $metadata.target_directory "$RustTarget\release\graver-controller"
        if (-not (Test-Path -LiteralPath $built)) {
            Fail "The build reported success but $built does not exist."
        }

        # Keep a copy next to the sources under its proper name, so it is
        # obvious what to hand to a flasher, and so -File can be pointed at it
        # later.
        $ElfPath = Join-Path $CrateDir "graver-controller.elf"
        Copy-Item -LiteralPath $built -Destination $ElfPath -Force
        Write-Host "ELF: $ElfPath ($((Get-Item -LiteralPath $ElfPath).Length) bytes, debug info included)"
    } finally {
        Pop-Location
    }
}

# ---------------------------------------------------------------------------
# Flash it
# ---------------------------------------------------------------------------

Write-Problem @"
Check before continuing:
  - the 24 V brick is UNPLUGGED (the board runs from USB while flashing);
  - the board is in DFU mode (encoder held in while plugging USB in, or
    BOOT0 held while tapping NRST). A dark screen is normal in DFU mode.
"@

if ($CubeCli) {
    Write-Step "Flashing with STM32CubeProgrammer"
    Write-Host "Using $CubeCli"

    # STM32_Programmer_CLI options, UM2237:
    #   -c port=usb1   connect over USB DFU (device index 1)
    #   -w <file>      write the file (-d / --download is the same thing)
    #   -v             verify what was written
    #   -s             start the application afterwards
    # An ELF carries its own load addresses, so it needs no address; a raw
    # .bin does.
    if ($ElfPath) {
        $cliArgs = @("-c", "port=usb1", "-w", $ElfPath, "-v", "-s")
    } else {
        $cliArgs = @("-c", "port=usb1", "-w", $BinPath, $Address, "-v", "-s", $Address)
    }

    & $CubeCli @cliArgs
    if ($LASTEXITCODE -ne 0) {
        Fail @"
STM32CubeProgrammer could not flash the board.

Most likely causes, commonest first:
  - the board is not in DFU mode. Run ".\tools\flash.ps1 -List" to check.
    Hold the encoder in, plug USB in, let go. Or hold BOOT0 and tap NRST.
  - the USB-C cable carries power only and no data. Try another cable.
  - the 24 V brick is still plugged in and the board is being held in reset.
  - another program is holding the device (close STM32CubeProgrammer's own
    window, and any STM32CubeIDE session).

If it says "No STM32 device in DFU mode connected", it is the first one.
"@
    }
    Write-Step "Done. Unplug and replug USB, or press NRST, and the screen should come up."
    exit 0
}

if ($DfuUtil) {
    Write-Step "STM32CubeProgrammer not found, falling back to dfu-util"
    Write-Host "Using $DfuUtil"

    # dfu-util writes a raw image, so an ELF has to be converted first.
    if (-not $BinPath) {
        $objcopy = Find-Objcopy
        if (-not $objcopy) {
            Fail @"
dfu-util needs a raw .bin, and no objcopy was found to make one from the ELF.

Pick one:
  - install STM32CubeProgrammer, which takes the ELF directly (recommended;
    see docs/windows-firmware.md), or
  - install the converter:
        rustup component add llvm-tools
        cargo install cargo-binutils
  - or download graver-controller.bin from the Actions build and use
        .\tools\flash.ps1 -File path\to\graver-controller.bin
"@
        }
        $BinPath = Join-Path $CrateDir "graver-controller.bin"
        Write-Host "Converting ELF to raw binary with $objcopy"
        & $objcopy -O binary $ElfPath $BinPath
        if ($LASTEXITCODE -ne 0) { Fail "objcopy failed." }
        Write-Host "BIN: $BinPath ($((Get-Item -LiteralPath $BinPath).Length) bytes, this is what goes into flash)"
    }

    # Same command tools/dfu.sh uses on Linux. ":leave" makes the chip start
    # the new firmware when the download finishes.
    & $DfuUtil -a 0 -s "$($Address):leave" -D $BinPath
    if ($LASTEXITCODE -ne 0) {
        Fail @"
dfu-util could not flash the board.

  - "No DFU capable USB device available" means the board is not in DFU mode,
    or Windows has no WinUSB driver bound to it. dfu-util on Windows needs
    the driver swapped with Zadig; STM32CubeProgrammer does not. See
    docs/windows-firmware.md, "Alternative: dfu-util and Zadig".
  - "Cannot open DFU device" is usually the driver as well.
  - Otherwise: wrong cable, 24 V still plugged in, or another program is
    holding the device.
"@
    }
    Write-Step "Done. Unplug and replug USB, or press NRST, and the screen should come up."
    exit 0
}

Fail @"
No flashing tool found. Install one of these:

  STM32CubeProgrammer (recommended)
      https://www.st.com/en/development-tools/stm32cubeprog.html
      A free ST account is needed for the download. Install it with the
      default options, which include the ST USB DFU driver, then run this
      script again. If it still is not found, add its bin folder to PATH, for
      example:
      C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin

  dfu-util (alternative)
      https://dfu-util.sourceforge.net/ , or "winget install dfu-util".
      On Windows it also needs the board's USB driver replaced with WinUSB
      using Zadig ( https://zadig.akeo.ie/ ).

Full instructions, with screenshots of the choices: docs/windows-firmware.md
"@
