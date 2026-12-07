"""Build the SmartDrive C031C6 firmware using an existing STM32CubeC0 SDK and ARM GCC."""

import argparse
import shutil
import subprocess
from pathlib import Path


def main():
    source = Path(__file__).resolve().parent
    root = source.parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path, help="STM32Cube_FW_C0 package directory")
    parser.add_argument("--gcc", default="arm-none-eabi-gcc", help="Compiler path or name on PATH")
    parser.add_argument("--profile", choices=["board", "wokwi"], default="board")
    args = parser.parse_args()

    compiler = shutil.which(args.gcc)
    if compiler is None:
        parser.error(f"ARM GCC not found: {args.gcc}")
    compiler = Path(compiler).resolve()
    windows_exe = compiler.suffix.lower() == ".exe"
    suffix = ".exe" if windows_exe else ""
    wslpath = shutil.which("wslpath") if windows_exe else None

    def native(path):
        if wslpath:
            return subprocess.check_output([wslpath, "-w", str(path)], text=True).strip()
        return str(path)

    def run_tool(name, arguments):
        tool = compiler.with_name(name)
        if wslpath:
            # MinGW GCC resolves its private specs and cc1 relative to argv[0].
            subprocess.run([f"./{tool.name}", *arguments], cwd=tool.parent, check=True)
        else:
            subprocess.run([str(tool), *arguments], check=True)

    sdk = args.sdk.resolve()
    cmsis = sdk / "Drivers" / "CMSIS"
    device = cmsis / "Device" / "ST" / "STM32C0xx"
    templates = device / "Source" / "Templates"
    startup = templates / "gcc" / "startup_stm32c031xx.s"
    if not startup.is_file():
        parser.error(f"STM32C031 GCC startup not found under {sdk}")

    output = root / "build" / "stm32" / args.profile
    output.mkdir(parents=True, exist_ok=True)
    elf, binary, linker_map = [output / f"smartdrive.{ext}" for ext in ("elf", "bin", "map")]
    core = source.parent / "core"
    files = [source / f"{name}.c" for name in (
        "main", "robot_safety", "control_timer", "encoder_hal", "motor_hal", "command_uart", "protocol")]
    files += [core / f"{name}.c" for name in (
        "motor_control", "pid", "encoder", "state_machine", "fault_manager")]
    files += [templates / "system_stm32c0xx.c", startup]

    run_tool(compiler.name, [
        "-mcpu=cortex-m0plus", "-mthumb", "-mfloat-abi=soft",
        "-std=c11", "-Os", "-g3", "-ffunction-sections", "-fdata-sections", "-fno-common",
        # The existing PID enum checks its lower bound even when ARM GCC uses an unsigned type.
        "-Wall", "-Wextra", "-Werror", "-Wno-error=type-limits", "-DSTM32C031xx",
        f"-DSMARTDRIVE_SYNTHETIC_ENCODER={int(args.profile == 'wokwi')}",
        "-I", native(core), "-isystem", native(cmsis / "Include"),
        "-isystem", native(device / "Include"), *map(native, files),
        "--specs=nano.specs", "--specs=nosys.specs", "-nostartfiles",
        "-T", native(source / "stm32c031c6.ld"),
        f"-Wl,-Map={native(linker_map)},--gc-sections,--print-memory-usage",
        "-o", native(elf), "-lm",
    ])

    # Keep SDK sources and generated binaries out of the repository.
    run_tool(f"arm-none-eabi-objcopy{suffix}", ["-O", "binary", native(elf), native(binary)])
    run_tool(f"arm-none-eabi-size{suffix}", [native(elf)])
    print(elf, flush=True)


if __name__ == "__main__":
    main()
