#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="$PWD/../../../build/ssdrive_family/m05"
mkdir -p "$out"
flags=(-std=c11 -Wall -Wextra -Werror -O2)
cc "${flags[@]}" -fPIC -shared supervisor.c -o "$out/libm05.so"
cc "${flags[@]}" supervisor.c test.c -o "$out/test"
"$out/test"
if [[ ${1:-} == host ]]; then exit 0; fi
target=(-mcpu=cortex-m0plus -mthumb -ffreestanding -c)
if command -v arm-none-eabi-gcc >/dev/null; then
  arm-none-eabi-gcc "${flags[@]}" "${target[@]}" supervisor.c -o "$out/supervisor.o"
else
  gcc=(/mnt/c/ST/STM32CubeIDE*/STM32CubeIDE/plugins/*tools-for-stm*/tools/bin/arm-none-eabi-gcc.exe)
  src=$(wslpath -w "$PWD/supervisor.c")
  obj=$(wslpath -w "$out/supervisor.o")
  (cd "$(dirname "${gcc[0]}")" && ./arm-none-eabi-gcc.exe "${flags[@]}" "${target[@]}" "$src" -o "$obj")
fi
file "$out/supervisor.o"
