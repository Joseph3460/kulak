#!/bin/bash
# AppImage'ı gerçek PipeWire'da sanal cihazlarla dener: linux/dene.sh Kulak-x86_64.AppImage
set -u
export HOME=$(mktemp -d) XDG_RUNTIME_DIR=$(mktemp -d); unset XDG_CONFIG_HOME XDG_DATA_HOME
kulak=$(readlink -f "$1")
ol() { echo "OLMADI: $1"; cat "$HOME/kulak.log"; pactl list short; pw-link -l; ls -la "$HOME/.local/share/kulak"; exit 1; }
bekle() { for _ in $(seq 50); do if eval "$2" >/dev/null 2>&1; then echo "tamam: $1"; return; fi; sleep .3; done; ol "$1"; }
touch "$HOME/kulak.log"
(pipewire & sleep 1; wireplumber & sleep 1; pipewire-pulse &) >/dev/null 2>&1
bekle "PipeWire açıldı" "pactl info"
pactl load-module module-null-sink sink_name=deneme_c channel_map=front-left,front-right >/dev/null
pactl load-module module-null-sink sink_name=deneme_m media.class=Audio/Source/Virtual channel_map=mono >/dev/null
mkdir -p "$HOME/.config/kulak"
cat > "$HOME/.config/kulak/ayarlar.json" <<'J'
{"ekolayzer": {"deneme_c": {"acik": true, "hazir": "Oyun", "kazanclar": [-3,-2,-1,0,0,1,3,5,3,1], "efektler": {"bas": [true, 40]}}},
 "gurultu": {"deneme_m": {"acik": true, "seviye": "Normal", "efektler": {"kompresor": [true, 50]}}}}
J
"$kulak" --menuye-ekle || ol "menüye ekleme"
grep Exec "$HOME/.local/share/applications/kulak.desktop"
"$kulak" --gizli >"$HOME/kulak.log" 2>&1 & no=$!
bekle "ekolayzer ve bas güçlendirici" "pactl list short sinks | grep -q kulak_eq.deneme_c"
bekle "gürültü engelleme ve kompresör" "pactl list short sources | grep -q kulak_ge.deneme_m"
pacat --device=deneme_c /dev/zero & cal=$!
bekle "çalan ses ekolayzerden geçiyor" "pw-link -l | grep -A4 '^pacat' | grep -q 'kulak_eq.deneme_c'"
kill $cal
kill -0 $no || ol "Kulak kapanmış"
pkill -TERM -x "AppRun|Kulak" || ol "Kulak süreci bulunamadı"
wait $no; k=$?
[ $k = 0 ] || ol "düzgün kapanmadı ($k)"
bekle "kapanınca filtreler kalktı" "! pactl list short | grep -q kulak_"
if grep -i "fontconfig error" "$HOME/kulak.log"; then ol "yazı tipi ayarları okunamadı"; fi
grep -v "^$" "$HOME/kulak.log" | head -20
if command -v Xvfb >/dev/null; then
    Xvfb :9 -screen 0 1000x860x24 >/dev/null 2>&1 &
    sleep 2
    DISPLAY=:9 QT_QPA_PLATFORM=xcb "$kulak" >"$HOME/kulak.log" 2>&1 &
    sleep 7
    DISPLAY=:9 import -window root ekran.png || ol "ekran görüntüsü"
    pkill -TERM -x "AppRun|Kulak" || ol "pencereli Kulak kapanmış"
    sleep 1
fi
