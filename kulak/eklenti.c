/* Kulak'ın iki LADSPA eklentisi.
 * kulak_ses (mikrofon, tek kanal): kompresör, ses değiştirici, ses paneli.
 *   Perde kaydırma Rubber Band kütüphanesiyle yapılır. Kontroller 0 iken ses gecikmesiz geçer.
 *   Windows'ta aynı kod windows/vst/kulak_vst.c içine gömülür (KULAK_GOMULU).
 * kulak_cikis (kulaklık, stereo): bas güçlendirici, crossfeed, otomatik dengeleme, sınırlayıcı. */
#include <stdint.h>
#ifndef KULAK_GOMULU
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <rubberband/rubberband-c.h>

/* ladspa.h kurulu olmayabilir; kararlı LADSPA 1.1 arayüzünün gereken kısmı */
typedef struct { int hint; float alt, ust; } Aralik;
typedef struct Tanim {
    unsigned long no; const char *etiket; int ozellik; const char *ad, *yapan, *telif;
    unsigned long port_sayisi; const int *portlar; const char *const *port_adlari; const Aralik *araliklar;
    void *ozel;
    void *(*kur)(const struct Tanim *, unsigned long);
    void (*bagla)(void *, unsigned long, float *);
    void (*baslat)(void *);
    void (*isle)(void *, unsigned long);
    void (*isle_ekle)(void *, unsigned long);
    void (*isle_kazanc)(void *, float);
    void (*durdur)(void *);
    void (*sil)(void *);
} Tanim;

enum { GIRIS, CIKIS, PERDE, ROBOT, TELSIZ, KOMPRESOR, PORT_SAYISI };
enum { TARAK = 4096 };

/* Ses paneli: Kulak'ın sesleri yazdığı paylaşılan dosya. sira her çalışta artar. */
typedef struct { _Atomic uint32_t sira, uzunluk; float kazanc; uint32_t kapasite; float veri[]; } Panel;

typedef struct { float b0, b1, b2, a1, a2, x1, x2, y1, y2; } Suzgec;

typedef struct {
    float *port[PORT_SAYISI];
    float hiz;
    RubberBandLiveState rb;
    unsigned blok, dolu;
    float *bg, *bc;           /* perde kaydırıcının giriş ve çıkış bloğu */
    float perde;
    float tarak[TARAK]; unsigned ti;
    double faz;
    Suzgec s[4];
    float zarf;
    const Panel *panel; size_t panel_boyu;
    uint32_t panel_sira; double panel_yer; int panel_calar;
} Kulak;

#ifdef KULAK_GOMULU
static void panel_ac(Kulak *k) { (void)k; } /* paneli barındıran bağlar */
static void panel_kapat(Kulak *k) { (void)k; }
#else
static void panel_ac(Kulak *k)
{
    const char *yol = getenv("KULAK_PANEL");
    int fd = yol ? open(yol, O_RDONLY | O_CLOEXEC) : -1;
    struct stat st;
    if (fd < 0) return;
    if (fstat(fd, &st) == 0 && (size_t)st.st_size > sizeof(Panel)) {
        void *p = mmap(NULL, st.st_size, PROT_READ, MAP_SHARED, fd, 0);
        if (p != MAP_FAILED) {
            k->panel = p;
            k->panel_boyu = st.st_size;
            k->panel_sira = k->panel->sira; /* eski ses yeniden çalmasın */
        }
    }
    close(fd);
}

static void panel_kapat(Kulak *k)
{
    if (k->panel) munmap((void *)k->panel, k->panel_boyu);
}
#endif

static float panel_ornek(Kulak *k)
{
    uint32_t n = k->panel->uzunluk, en_cok = (k->panel_boyu - sizeof(Panel)) / sizeof(float);
    if (n > en_cok) n = en_cok;
    if (k->panel_yer >= n) { k->panel_calar = 0; return 0; }
    uint32_t i = (uint32_t)k->panel_yer; /* sesler 48 kHz; mikrofonun hızı farklıysa ara değer alınır */
    float a = k->panel->veri[i], b = i + 1 < n ? k->panel->veri[i + 1] : 0;
    float x = (a + (b - a) * (float)(k->panel_yer - i)) * k->panel->kazanc;
    k->panel_yer += 48000 / k->hiz;
    return isfinite(x) ? x : 0;
}

static void suzgec_kur(Suzgec *s, float hiz, float f, int yuksek_gecir)
{
    float w = 2 * (float)M_PI * f / hiz, c = cosf(w), alfa = sinf(w) / (2 * 0.707f), a0 = 1 + alfa;
    float k = yuksek_gecir ? (1 + c) / 2 : (1 - c) / 2;
    memset(s, 0, sizeof *s);
    s->b0 = s->b2 = k / a0;
    s->b1 = (yuksek_gecir ? -2 : 2) * k / a0;
    s->a1 = -2 * c / a0;
    s->a2 = (1 - alfa) / a0;
}

static float suzgec(Suzgec *s, float x)
{
    float y = s->b0 * x + s->b1 * s->x1 + s->b2 * s->x2 - s->a1 * s->y1 - s->a2 * s->y2;
    if (fabsf(y) < 1e-20f) y = 0;
    s->x2 = s->x1; s->x1 = x; s->y2 = s->y1; s->y1 = y;
    return y;
}

static void baslat(void *h)
{
    Kulak *k = h;
    rubberband_live_reset(k->rb);
    k->dolu = 0; k->perde = 0; k->ti = 0; k->faz = 0; k->zarf = 0; k->panel_calar = 0;
    memset(k->bg, 0, k->blok * sizeof(float));
    memset(k->bc, 0, k->blok * sizeof(float));
    memset(k->tarak, 0, sizeof k->tarak);
    for (int i = 0; i < 4; i++) suzgec_kur(&k->s[i], k->hiz, i < 2 ? 450 : 2800, i < 2);
}

static void sil(void *h)
{
    Kulak *k = h;
    if (k->rb) rubberband_live_delete(k->rb);
    panel_kapat(k);
    free(k->bg); free(k->bc); free(k);
}

static void *kur(const Tanim *t, unsigned long hiz)
{
    (void)t;
    Kulak *k = calloc(1, sizeof *k);
    if (!k) return NULL;
    k->hiz = hiz;
    k->rb = rubberband_live_new(hiz, 1, 0);
    if (!k->rb) { free(k); return NULL; }
    k->blok = rubberband_live_get_block_size(k->rb);
    k->bg = calloc(k->blok, sizeof(float));
    k->bc = calloc(k->blok, sizeof(float));
    if (!k->bg || !k->bc) { sil(k); return NULL; }
    panel_ac(k);
    baslat(k);
    return k;
}

static void bagla(void *h, unsigned long p, float *veri)
{
    if (p < PORT_SAYISI) ((Kulak *)h)->port[p] = veri;
}

static void isle(void *h, unsigned long n)
{
    Kulak *k = h;
    float perde = fmaxf(-12, fminf(12, *k->port[PERDE]));
    int robot = *k->port[ROBOT] > 0.5f, telsiz = *k->port[TELSIZ] > 0.5f;
    unsigned gecikme = (unsigned)(k->hiz * 0.009f);
    if (gecikme >= TARAK) gecikme = TARAK - 1;

    /* Eşik -30 dB; oran 1..6; kısık konuşma telafi kazancıyla yükselir */
    float komp = fmaxf(0, fminf(1, *k->port[KOMPRESOR])), egim = 1 - 1 / (1 + 5 * komp);
    float telafi = 30 * egim * 0.55f, atak = 1 - expf(-1 / (k->hiz * 0.005f)), birak = 1 - expf(-1 / (k->hiz * 0.15f));
    if (k->panel && k->panel->sira != k->panel_sira) {
        k->panel_sira = k->panel->sira;
        k->panel_yer = 0;
        k->panel_calar = 1;
    }

    if (perde != k->perde) {
        if (k->perde == 0) { /* yeni açıldı: eski ses kalıntısı çalmasın */
            rubberband_live_reset(k->rb);
            memset(k->bc, 0, k->blok * sizeof(float));
            k->dolu = 0;
        }
        rubberband_live_set_pitch_scale(k->rb, pow(2.0, perde / 12.0));
        k->perde = perde;
    }
    for (unsigned long i = 0; i < n; i++) {
        float x = k->port[GIRIS][i];
        if (!isfinite(x)) x = 0;
        float a = fabsf(x);
        k->zarf += (a > k->zarf ? atak : birak) * (a - k->zarf);
        if (komp > 0) {
            float ust = 20 * log10f(k->zarf + 1e-9f) + 30;
            x = tanhf(x * powf(10, (telafi - (ust > 0 ? ust * egim : 0)) / 20));
        }
        if (perde != 0) {
            float y = k->bc[k->dolu];
            k->bg[k->dolu++] = x;
            if (k->dolu == k->blok) {
                const float *g = k->bg; float *c = k->bc;
                rubberband_live_shift(k->rb, &g, &c);
                k->dolu = 0;
            }
            x = y;
        }
        if (robot) { /* halka modülasyonu ve kısa, metalik yankı */
            float m = x * (0.35f + 0.9f * (float)sin(k->faz));
            k->faz += 2 * M_PI * 50 / k->hiz;
            if (k->faz > 2 * M_PI) k->faz -= 2 * M_PI;
            float y = m + 0.55f * k->tarak[(k->ti + TARAK - gecikme) % TARAK];
            if (fabsf(y) < 1e-20f) y = 0;
            k->tarak[k->ti] = y;
            k->ti = (k->ti + 1) % TARAK;
            x = tanhf(y);
        }
        if (telsiz) {
            for (int j = 0; j < 4; j++) x = suzgec(&k->s[j], x);
            x = 0.5f * tanhf(4 * x);
        }
        if (k->panel_calar) x += panel_ornek(k);
        k->port[CIKIS][i] = fmaxf(-1, fminf(1, x));
    }
}

/* --- kulaklık --- */
enum { GL, GR, CL, CR, DENGELE, SINIRLA, BAS, CROSSFEED, CIKIS_PORT };
enum { GECIKME = 1024 };

typedef struct {
    float *port[CIKIS_PORT];
    float hiz;
    Suzgec bas_alcak[2], harmonik_y[2], harmonik_a[2], capraz[2];
    float cg[2][64]; unsigned ci;             /* crossfeed gecikmesi */
    float kare, anlik, denge_db;              /* otomatik dengeleme */
    float sg[2][GECIKME]; unsigned si; /* sınırlayıcı ileri bakış */
    float kisma; unsigned tut;
} Cikis;

static void cikis_baslat(void *h)
{
    Cikis *k = h;
    memset(k->cg, 0, sizeof k->cg);
    memset(k->sg, 0, sizeof k->sg);
    k->ci = k->si = k->tut = 0;
    k->kare = k->anlik = k->denge_db = 0;
    k->kisma = 1;
    for (int c = 0; c < 2; c++) {
        suzgec_kur(&k->bas_alcak[c], k->hiz, 110, 0);
        suzgec_kur(&k->harmonik_y[c], k->hiz, 90, 1);
        suzgec_kur(&k->harmonik_a[c], k->hiz, 350, 0);
        suzgec_kur(&k->capraz[c], k->hiz, 700, 0);
    }
}

static void *cikis_kur(const Tanim *t, unsigned long hiz)
{
    (void)t;
    Cikis *k = calloc(1, sizeof *k);
    if (!k) return NULL;
    k->hiz = hiz;
    cikis_baslat(k);
    return k;
}

static void cikis_bagla(void *h, unsigned long p, float *veri)
{
    if (p < CIKIS_PORT) ((Cikis *)h)->port[p] = veri;
}

static float sinir01(float x) { return fmaxf(0, fminf(1, x)); }

static void cikis_isle(void *h, unsigned long n)
{
    Cikis *k = h;
    float dengele = sinir01(*k->port[DENGELE]), sinirla = sinir01(*k->port[SINIRLA]);
    float bas = sinir01(*k->port[BAS]), cf = 0.6f * sinir01(*k->port[CROSSFEED]);
    float tavan = sinirla > 0 ? powf(10, (-1 - 17 * sinirla) / 20) : 0.98f;
    unsigned ileri = (unsigned)fminf(GECIKME - 1, k->hiz * 0.005f), cgec = (unsigned)fminf(63, k->hiz * 0.0003f);
    float kare_k = 1 - expf(-1 / (k->hiz * 1.0f)), anlik_k = 1 - expf(-1 / (k->hiz * 0.05f));
    float yuksel = 1 - expf(-1 / (k->hiz * 0.8f)), alcal = 1 - expf(-1 / (k->hiz * 0.15f));
    float in = 1 - expf(-5.0f / ileri), birak = 1 - expf(-1 / (k->hiz * 0.15f));

    for (unsigned long i = 0; i < n; i++) {
        float x[2] = { k->port[GL][i], k->port[GR][i] };
        for (int c = 0; c < 2; c++) {
            if (!isfinite(x[c])) x[c] = 0;
            float alcak = suzgec(&k->bas_alcak[c], x[c]);
            /* küçük sürücüler derin bası veremez; üst harmonikler onu duyulur kılar */
            float harm = suzgec(&k->harmonik_a[c], suzgec(&k->harmonik_y[c], tanhf(3 * alcak)));
            x[c] += bas * (1.3f * alcak + 0.25f * harm);
        }
        unsigned eski = (k->ci + 64 - cgec) % 64;
        float karsi[2] = { suzgec(&k->capraz[0], k->cg[1][eski]), suzgec(&k->capraz[1], k->cg[0][eski]) };
        k->cg[0][k->ci] = x[0]; k->cg[1][k->ci] = x[1];
        k->ci = (k->ci + 1) % 64;
        for (int c = 0; c < 2; c++) x[c] = (x[c] + cf * karsi[c]) / (1 + 0.5f * cf);

        float g = (x[0] * x[0] + x[1] * x[1]) / 2;
        k->anlik += anlik_k * (g - k->anlik);
        if (k->anlik > 1e-5f) { /* -50 dB altı sessizlik sayılır, kazanç olduğu gibi kalır */
            k->kare += (k->kare == 0 ? 1 : kare_k) * (k->anlik - k->kare);
            float hedef = fmaxf(-15, fminf(15, -20 - 10 * log10f(k->kare + 1e-12f)));
            k->denge_db += (hedef > k->denge_db ? yuksel : alcal) * (hedef - k->denge_db);
        }
        if (dengele > 0) {
            float kaz = k->anlik > 1e-5f || k->denge_db < 0 ? powf(10, dengele * k->denge_db / 20) : 1;
            x[0] *= kaz; x[1] *= kaz;
        }

        /* Sınırlayıcı: ses 5 ms geciktirilir, kazanç tepe gelmeden iner */
        float t = fmaxf(fabsf(x[0]), fabsf(x[1])), hedef = t > tavan ? tavan / t : 1;
        if (hedef < k->kisma) { k->kisma += in * (hedef - k->kisma); k->tut = 2 * ileri; }
        else if (k->tut) k->tut--;
        else k->kisma += birak * (hedef - k->kisma);
        unsigned cik = (k->si + GECIKME - ileri) % GECIKME;
        k->sg[0][k->si] = x[0]; k->sg[1][k->si] = x[1];
        k->si = (k->si + 1) % GECIKME;
        k->port[CL][i] = fmaxf(-tavan, fminf(tavan, k->sg[0][cik] * k->kisma));
        k->port[CR][i] = fmaxf(-tavan, fminf(tavan, k->sg[1][cik] * k->kisma));
    }
}

#ifndef KULAK_GOMULU
/* port: 1 giriş, 2 çıkış, 4 kontrol, 8 ses. aralık: 0x1 alt, 0x2 üst sınır, 0x200 varsayılan 0 */
#define K01 { 0x203, 0, 1 }
static const int portlar[] = { 1 | 8, 2 | 8, 1 | 4, 1 | 4, 1 | 4, 1 | 4 };
static const char *const port_adlari[] = { "In", "Out", "Perde", "Robot", "Telsiz", "Kompresor" };
static const Aralik araliklar[] = { { 0, 0, 0 }, { 0, 0, 0 }, { 0x203, -12, 12 }, K01, K01, K01 };
static const int cikis_portlar[] = { 1 | 8, 1 | 8, 2 | 8, 2 | 8, 1 | 4, 1 | 4, 1 | 4, 1 | 4 };
static const char *const cikis_adlari[] = { "InL", "InR", "OutL", "OutR", "Dengele", "Sinirla", "Bas", "Crossfeed" };
static const Aralik cikis_araliklar[] = { { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 }, K01, K01, K01, K01 };

static const Tanim tanimlar[] = {
    { 0x4b55, "kulak_ses", 0, "Kulak mikrofon", "Kulak", "GPL", PORT_SAYISI, portlar, port_adlari, araliklar, NULL,
      kur, bagla, baslat, isle, NULL, NULL, NULL, sil },
    { 0x4b56, "kulak_cikis", 0, "Kulak kulaklik", "Kulak", "GPL", CIKIS_PORT, cikis_portlar, cikis_adlari,
      cikis_araliklar, NULL, cikis_kur, cikis_bagla, cikis_baslat, cikis_isle, NULL, NULL, NULL, free },
};

__attribute__((visibility("default"))) const Tanim *ladspa_descriptor(unsigned long i)
{
    return i < 2 ? &tanimlar[i] : NULL;
}
#endif
