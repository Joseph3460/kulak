/* Kulak ile eklenti arasındaki paylaşılan dosyanın düzeni. kulak/windows_filtre.py ile aynı olmalıdır. */
#pragma once
#include <stdint.h>

enum { ALAN_IMZA = 0x4b4c554b, ALAN_SURUM = 1, YUVA_SAYISI = 64, YUVA_BOYU = 32 };
enum { Y_EQ, Y_ON, Y_BANT, Y_DENGELE = Y_BANT + 10, Y_SINIRLA, Y_BAS, Y_CROSSFEED,
       Y_PERDE, Y_ROBOT, Y_TELSIZ, Y_KOMPRESOR, Y_RNN, Y_VAD, Y_YANKI, Y_PANEL, Y_GIRIS };

typedef struct {
    uint32_t imza, surum;
    _Atomic uint32_t kalp; /* Kulak'ın son yazdığı an (açılıştan beri ms, alt 32 bit). Kapalıysa 0.
                               * 5 saniye eskirse eklenti sesi olduğu gibi geçirir. */
    uint32_t bos;
    float yuva[YUVA_SAYISI][YUVA_BOYU];
    /* ardından ses paneli gelir (eklenti.c içindeki Panel) */
} Alan;
