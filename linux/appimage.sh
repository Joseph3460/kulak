#!/bin/bash
# Kulak-x86_64.AppImage üretir. Ubuntu 22.04 üzerinde çalışır (.github/workflows/linux.yml).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
is=$(mktemp -d)
indir() { curl -fsSL --retry 3 -o "$2" "$1"; echo "$3  $2" | sha256sum -c --quiet; }

# Rubber Band eklentinin içine gömülür, böylece hiçbir dağıtımda ayrıca kurulması gerekmez
git clone -q --depth 1 --branch v4.0.0 https://github.com/breakfastquay/rubberband "$is/rb"
test "$(git -C "$is/rb" rev-parse HEAD)" = 1d95888bec3ae0a17c0c4af791810d5a63f6bc35
gcc -O2 -fPIC -fvisibility=hidden -I"$is/rb" -c kulak/eklenti.c -o "$is/e.o"
g++ -O3 -fPIC -fvisibility=hidden -DNDEBUG -c "$is/rb/single/RubberBandSingle.cpp" -o "$is/r.o"
g++ -shared -static-libstdc++ -static-libgcc -Wl,--exclude-libs,ALL -o "$is/kulak_eklenti.so" "$is/e.o" "$is/r.o" -lm -lpthread

indir https://github.com/werman/noise-suppression-for-voice/releases/download/v1.22/linux-rnnoise.zip "$is/rn.zip" \
    df97df45a4ce81709ec20db75d3f771e4fcad33c5b863d1c29a87e9a49f186aa
unzip -qj "$is/rn.zip" '*librnnoise_ladspa.so' -d "$is"

pyinstaller --noconfirm --onedir --name Kulak --distpath "$is/dist" --workpath "$is/build" --specpath "$is" --paths "$PWD" \
    --hidden-import gi.repository.Gio --hidden-import gi.repository.GLib \
    --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module gi.repository.Gtk \
    --add-data "$PWD/kulak/gorsel:kulak/gorsel" --add-data "$PWD/kulak/sesler:kulak/sesler" \
    --add-data "$PWD/kulak/eklenti.c:kulak" \
    linux/baslat.py
d="$is/dist/Kulak"
# Bunlar her masaüstünde vardır ve sistemin yazı tipi ayarlarıyla, ekran sürücüsüyle aynı sürümde olmalıdır
(cd "$d/_internal" && rm -f libstdc++.so.6 libgcc_s.so.1 libfontconfig.so.1 libfreetype.so.6 libharfbuzz.so.0 \
    libexpat.so.1 libX11.so.6 libX11-xcb.so.1 libxcb.so.1 libgbm.so.1)
# rnnoise libatomic ister; Arch ve Fedora'da ayrı paket olduğu için yanına konur
patchelf --set-rpath '$ORIGIN' "$is/librnnoise_ladspa.so"
cp -L "$(gcc -print-file-name=libatomic.so.1)" "$is/libatomic.so.1"
cp "$is/kulak_eklenti.so" "$is/librnnoise_ladspa.so" "$is/libatomic.so.1" "$d/_internal/kulak/"
cp kulak/gorsel/kulak.svg "$d/kulak.svg"
ln -s kulak.svg "$d/.DirIcon"
ln -s Kulak "$d/AppRun"
printf '[Desktop Entry]\nType=Application\nName=Kulak\nComment=Kulaklık ve mikrofon yönetimi\nExec=Kulak\nIcon=kulak\nCategories=AudioVideo;Audio;Mixer;Qt;\n' > "$d/kulak.desktop"

indir https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage "$is/arac" \
    ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
indir https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64 "$is/runtime" \
    2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d
chmod +x "$is/arac"
mkdir -p dist
cp "$is/kulak_eklenti.so" dist/  # testler pakete giren dosyayı ölçsün
ARCH=x86_64 "$is/arac" --appimage-extract-and-run --no-appstream --runtime-file "$is/runtime" "$d" dist/Kulak-x86_64.AppImage
