#!/bin/bash
# Kulak'ın Windows ses eklentisini derler: derle.sh <çıktı> [ara klasör]
# Windows'ta MinGW ile kulak_vst.dll, Linux'ta denemek için kulak_vst.so üretir.
set -euo pipefail
cik=$(realpath -m "$1"); ara=$(realpath -m "${2:-${TMPDIR:-/tmp}/kulak-vst}")
cd "$(dirname "$(readlink -f "$0")")"
mkdir -p "$ara" "$(dirname "$cik")"
al() { # ad, depo, sürüm, kayıt
    [ -d "$ara/$1" ] || git -c advice.detachedHead=false clone -q --depth 1 --branch "$3" "https://github.com/$2" "$ara/$1"
    test "$(git -C "$ara/$1" rev-parse HEAD)" = "$4"
}
al rb breakfastquay/rubberband v4.0.0 1d95888bec3ae0a17c0c4af791810d5a63f6bc35 &
al rn werman/noise-suppression-for-voice v1.22 0b8c03b368ca609247a0cb65b0c8eb651759dd69 &
al sp xiph/speexdsp SpeexDSP-1.2.1 1b28a0f61bc31162979e1f26f3981fc3637095c8 &
for _ in 1 2 3; do wait -n; done
b="-O2 -fPIC -fvisibility=hidden -DNDEBUG"; r="$ara/rn/external/rnnoise"; o="$ara/o"; mkdir -p "$o"
sed 's/@SIZE16@/int16_t/;s/@USIZE16@/uint16_t/;s/@SIZE32@/int32_t/;s/@USIZE32@/uint32_t/;s/@INCLUDE_STDINT@/#include <stdint.h>/' \
    "$ara/sp/include/speex/speexdsp_config_types.h.in" > "$ara/sp/include/speex/speexdsp_config_types.h"
rn="$b -w -I$r/include -I$r/src -DDISABLE_DEBUG_FLOAT -DCPU_INFO_BY_ASM -DRNN_ENABLE_X86_RTCD"
sp="$b -w -I$ara/sp/include -DFLOATING_POINT -DUSE_SMALLFT -DEXPORT="
{
    for f in celt_lpc denoise kiss_fft nnet nnet_default parse_lpcnet_weights pitch rnn rnnoise_tables rnnoise_data \
             x86/x86cpu x86/x86_dnn_map; do echo "gcc $rn -c $r/src/$f.c -o $o/rn_$(basename $f).o"; done
    echo "gcc $rn -mavx -mfma -mavx2 -c $r/src/x86/nnet_avx2.c -o $o/rn_avx2.o"
    echo "gcc $rn -msse4.1 -c $r/src/x86/nnet_sse4_1.c -o $o/rn_sse.o"
    for f in mdf preprocess filterbank fftwrap smallft; do echo "gcc $sp -c $ara/sp/libspeexdsp/$f.c -o $o/sp_$f.o"; done
    echo "g++ $b -O3 -w -c $ara/rb/single/RubberBandSingle.cpp -o $o/rb.o"
    echo "g++ $b -w -I$ara/rn/src/common/include -I$r/include -c $ara/rn/src/common/src/RnNoiseCommonPlugin.cpp -o $o/rn_ortak.o"
    echo "g++ $b -Wall -I$ara/rn/src/common/include -c rnn.cpp -o $o/rnn.o"
    echo "gcc $b -Wall -Wextra -Wno-missing-field-initializers -I$ara/rb -I$ara/sp/include -c kulak_vst.c -o $o/vst.o"
} | xargs -P "$(nproc)" -I{} sh -c '{} || exit 255'
if [ "${OS:-}" = Windows_NT ]; then ek="-static -latomic"; else ek="-static-libstdc++ -static-libgcc -Wl,--exclude-libs,ALL -ldl"; fi
g++ -shared -s -o "$cik" "$o"/*.o $ek -lm
ls -l "$cik"
