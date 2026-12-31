/* Kulak'ın Windows ses eklentisi. Equalizer APO bunu VST2 eklentisi olarak yükler (audiodg.exe içinde çalışır).
 *
 * Ayarlar, eklentinin yanındaki alan.bin dosyasından canlı okunur. Kulak kapanır ya da çökerse kalp atışı
 * durur ve ses olduğu gibi geçer. Kulaklıkta: ekolayzer, efektler. Mikrofonda: yankı, gürültü, ses, panel. */
#define _GNU_SOURCE
#define KULAK_GOMULU
#include "../../kulak/eklenti.c"
#include "alan.h"
#include "rnn.h"
#include <speex/speex_echo.h>
#include <speex/speex_preprocess.h>
#include <stdio.h>
#ifdef _WIN32
#include <windows.h>
#define DISARI __declspec(dllexport)
#else
#include <dlfcn.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#define DISARI __attribute__((visibility("default")))
#endif

/* --- VST2 arayüzünün kullanılan kısmı --- */
typedef struct Etki {
    int32_t sihir;
    intptr_t (*dagit)(struct Etki *, int32_t, int32_t, intptr_t, void *, float);
    void (*eski_isle)(struct Etki *, float **, float **, int32_t);
    void (*deger_yaz)(struct Etki *, int32_t, float);
    float (*deger_oku)(struct Etki *, int32_t);
    int32_t program, deger, giris, cikis, bayrak;
    intptr_t ayrik1, ayrik2;
    int32_t gecikme, kalite1, kalite2;
    float oran;
    void *nesne, *kullanici;
    int32_t kimlik, surum;
    void (*isle)(struct Etki *, float **, float **, int32_t);
    void (*isle_cift)(struct Etki *, double **, double **, int32_t);
    char gelecek[56];
} Etki;
typedef intptr_t (*Barindiran)(Etki *, int32_t, int32_t, intptr_t, void *, float);
enum { AC_ILK, KAPAT, DEGER_ETIKET = 6, DEGER_YAZI, DEGER_ADI, HIZ = 10, BLOK, CALIS, TUR = 35, ETKI_ADI = 45,
       YAPAN = 47, VST_SURUM = 58 };
enum { BARINDIRAN_PIN = 4 };

enum { EN_COK = 2048, CERCEVE_EN_COK = 1920, HALKA = 1 << 17 };

/* --- örnekleme hızı çevirici: pencereli sinc, 32 örnek --- */
enum { YARI = 16, TAMPON = 32768 };
typedef struct { double adim, yer; float g[TAMPON]; unsigned yaz; float kesim; } Cevir;

static void cevir_kur(Cevir *c, double giris, double cikis)
{
    memset(c, 0, sizeof *c);
    c->adim = giris / cikis;
    c->kesim = (float)(0.94 * fmin(1, cikis / giris));
    c->yaz = 2 * YARI;
    c->yer = YARI;
}

static unsigned cevir(Cevir *c, const float *g, unsigned n, float *cik, unsigned en_cok)
{
    unsigned m = 0;
    for (unsigned i = 0; i < n; i++) c->g[(c->yaz + i) % TAMPON] = g[i];
    c->yaz += n;
    while (m < en_cok && c->yer + YARI < c->yaz) {
        unsigned t = (unsigned)c->yer;
        double kes = c->yer - t, top = 0;
        for (int j = -YARI + 1; j <= YARI; j++) {
            double x = j - kes, a = M_PI * x * c->kesim;
            double pencere = 0.5 + 0.5 * cos(M_PI * x / (YARI + 1));
            top += c->g[(t + j) % TAMPON] * (fabs(a) < 1e-9 ? 1 : sin(a) / a) * pencere;
        }
        cik[m++] = (float)(top * c->kesim);
        c->yer += c->adim;
    }
    if (c->yer > 2 * TAMPON) { c->yer -= TAMPON; c->yaz -= TAMPON; }
    return m;
}

/* --- yankı için çalan ses: kulaklık/hoparlör örneği yazar, mikrofon örneği okur (aynı audiodg süreci) --- */
static struct { float v[HALKA]; _Atomic uint32_t yaz; _Atomic uint32_t hiz; _Atomic int64_t an;
                void *_Atomic yazan; } yansi;

/* Bazı ses kartları son aşamayı (post-mix) hiç çalıştırmaz. Bu yüzden eklenti ilk aşamaya da konur;
 * son aşama çalışıyorsa ilk aşamadaki örnek sesi olduğu gibi geçirir. */
static _Atomic int64_t son_asama[YUVA_SAYISI];

static int64_t simdi_ms(void)
{
#ifdef _WIN32
    return (int64_t)GetTickCount64();
#else
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
#endif
}

typedef struct {
    Etki e;
    Barindiran b;
    float hiz, yuva_no, ilk_asama;
    const Alan *alan; size_t alan_boyu;
    float karisim;                      /* 0 ham, 1 işlenmiş */
    float eski[YUVA_BOYU];
    Suzgec bant[2][10];
    Cikis *kulaklik; Kulak *mikrofon;
    void *rnn; Cevir gir48, cik48; float kuyruk[TAMPON]; unsigned k_oku, k_yaz;
    SpeexEchoState *yanki; SpeexPreprocessState *kalinti;
    unsigned cerceve, y_dolu; short *y_mik, *y_ref, *y_cik; uint32_t ref_oku; int ref_var; Cevir ref_c;
    float ref_t[TAMPON]; unsigned ref_n;
    int calisir, stereo, eq_acik, efekt_acik, ses_acik, rnn_acik, yanki_acik;
    float a[2][EN_COK], c[2][EN_COK], t[EN_COK * 8];
} Eklenti;

static const Alan *alan_ac(size_t *boy)
{
    void *p = NULL;
#ifdef _WIN32
    wchar_t yol[1024];
    HMODULE m = NULL;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       (LPCWSTR)(void *)alan_ac, &m);
    DWORD n = GetModuleFileNameW(m, yol, 1000);
    while (n && yol[n - 1] != L'\\') n--;
    lstrcpyW(yol + n, L"alan.bin");
    HANDLE f = CreateFileW(yol, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
                           OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE) return NULL;
    LARGE_INTEGER b;
    HANDLE h = GetFileSizeEx(f, &b) ? CreateFileMappingW(f, NULL, PAGE_READONLY, 0, 0, NULL) : NULL;
    if (h) {
        p = MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0);
        CloseHandle(h);
    }
    CloseHandle(f);
    *boy = p ? (size_t)b.QuadPart : 0;
#else
    Dl_info d;
    char yol[1024];
    struct stat st;
    if (!dladdr((void *)alan_ac, &d)) return NULL;
    snprintf(yol, sizeof yol, "%.*salan.bin", (int)(strrchr(d.dli_fname, '/') + 1 - d.dli_fname), d.dli_fname);
    int f = open(yol, O_RDONLY | O_CLOEXEC);
    if (f < 0) return NULL;
    if (fstat(f, &st) == 0) p = mmap(NULL, st.st_size, PROT_READ, MAP_SHARED, f, 0);
    close(f);
    if (p == MAP_FAILED) p = NULL;
    *boy = p ? (size_t)st.st_size : 0;
#endif
    const Alan *a = p;
    if (a && *boy > sizeof(Alan) + sizeof(Panel) && a->imza == ALAN_IMZA && a->surum == ALAN_SURUM) return a;
#ifdef _WIN32
    if (p) UnmapViewOfFile(p);
#else
    if (p) munmap(p, *boy);
#endif
    *boy = 0;
    return NULL;
}

static void bant_kur(Suzgec *s, float hiz, float f, float kazanc)
{
    float x1 = s->x1, x2 = s->x2, y1 = s->y1, y2 = s->y2; /* canlı ayarda tık sesi olmasın diye geçmiş korunur */
    float a = powf(10, kazanc / 40), w = 2 * (float)M_PI * fminf(f, hiz * 0.45f) / hiz;
    float alfa = sinf(w) / (2 * 1.41f), a0 = 1 + alfa / a;
    s->b0 = (1 + alfa * a) / a0; s->b1 = s->a1 = -2 * cosf(w) / a0; s->b2 = (1 - alfa * a) / a0;
    s->a2 = (1 - alfa / a) / a0;
    s->x1 = x1; s->x2 = x2; s->y1 = y1; s->y2 = y2;
}

static void kaldir(Eklenti *k)
{
    free(k->kulaklik);
    if (k->mikrofon) sil(k->mikrofon);
    if (k->rnn) rnn_sil(k->rnn);
    if (k->kalinti) speex_preprocess_state_destroy(k->kalinti);
    if (k->yanki) speex_echo_state_destroy(k->yanki);
    free(k->y_mik); free(k->y_ref); free(k->y_cik);
    k->kulaklik = NULL; k->mikrofon = NULL; k->rnn = NULL; k->yanki = NULL; k->kalinti = NULL;
    k->y_mik = k->y_ref = k->y_cik = NULL;
#ifdef _WIN32
    if (k->alan) UnmapViewOfFile((void *)k->alan);
#else
    if (k->alan) munmap((void *)k->alan, k->alan_boyu);
#endif
    k->alan = NULL;
    k->calisir = 0;
}

/* Ses akışı başlarken bütün belleği ayırır; işleme sırasında bellek ayrılmaz */
static void hazirla(Eklenti *k)
{
    kaldir(k);
    k->alan = alan_ac(&k->alan_boyu);
    int no = (int)k->yuva_no;
    if (!k->alan || no < 0 || no >= YUVA_SAYISI || k->hiz < 8000 || k->hiz > 400000) return;
    k->stereo = k->b(&k->e, BARINDIRAN_PIN, 1, 0, NULL, 0) == 0;
    k->karisim = -1; /* ilk blokta belirlenir */
    k->eq_acik = k->efekt_acik = k->ses_acik = k->rnn_acik = k->yanki_acik = 0;
    memset(k->eski, 0x7f, sizeof k->eski);
    if (k->alan->yuva[no][Y_GIRIS] < 0.5f) {
        k->kulaklik = cikis_kur(NULL, (unsigned long)k->hiz);
        k->calisir = k->kulaklik != NULL;
        return;
    }
    k->mikrofon = kur(NULL, (unsigned long)k->hiz);
    k->rnn = rnn_kur();
    k->cerceve = (unsigned)(k->hiz / 100);
    if (!k->mikrofon || !k->rnn || k->cerceve > CERCEVE_EN_COK) return;
    k->mikrofon->panel = (const Panel *)(k->alan + 1);
    k->mikrofon->panel_boyu = k->alan_boyu - sizeof(Alan);
    k->mikrofon->panel_sira = k->mikrofon->panel->sira;
    k->y_mik = calloc(k->cerceve, sizeof(short));
    k->y_ref = calloc(k->cerceve, sizeof(short));
    k->y_cik = calloc(k->cerceve, sizeof(short));
    k->yanki = speex_echo_state_init(k->cerceve, k->cerceve * 20);
    k->kalinti = speex_preprocess_state_init(k->cerceve, (int)k->hiz);
    if (!k->y_mik || !k->y_ref || !k->y_cik || !k->yanki || !k->kalinti) return;
    int hiz = (int)k->hiz, kapali = 0;
    speex_echo_ctl(k->yanki, SPEEX_ECHO_SET_SAMPLING_RATE, &hiz);
    speex_preprocess_ctl(k->kalinti, SPEEX_PREPROCESS_SET_DENOISE, &kapali);
    speex_preprocess_ctl(k->kalinti, SPEEX_PREPROCESS_SET_ECHO_STATE, k->yanki);
    k->calisir = 1;
}

static void kulaklik_isle(Eklenti *k, const float *y, unsigned n)
{
    static const float frekans[10] = { 31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000 };
    int eq = y[Y_EQ] > 0.5f;
    if (eq) {
        if (!k->eq_acik) memset(k->bant, 0, sizeof k->bant);
        if (!k->eq_acik || memcmp(y + Y_BANT, k->eski + Y_BANT, 10 * sizeof(float)))
            for (int c = 0; c < 2; c++)
                for (int i = 0; i < 10; i++) bant_kur(&k->bant[c][i], k->hiz, frekans[i], y[Y_BANT + i]);
        float on = powf(10, fminf(0, y[Y_ON]) / 20);
        for (int c = 0; c < 2; c++)
            for (unsigned i = 0; i < n; i++) {
                float x = isfinite(k->a[c][i]) ? k->a[c][i] * on : 0;
                for (int j = 0; j < 10; j++) x = suzgec(&k->bant[c][j], x);
                k->a[c][i] = x;
            }
    }
    k->eq_acik = eq;
    int efekt = y[Y_DENGELE] > 0 || y[Y_SINIRLA] > 0 || y[Y_BAS] > 0 || y[Y_CROSSFEED] > 0;
    if (efekt) {
        if (!k->efekt_acik) cikis_baslat(k->kulaklik);
        float *p[CIKIS_PORT] = { k->a[0], k->a[1], k->c[0], k->c[1], (float *)y + Y_DENGELE, (float *)y + Y_SINIRLA,
                                 (float *)y + Y_BAS, (float *)y + Y_CROSSFEED };
        for (int i = 0; i < CIKIS_PORT; i++) cikis_bagla(k->kulaklik, i, p[i]);
        cikis_isle(k->kulaklik, n);
        memcpy(k->a, k->c, sizeof k->a[0] * 2);
    }
    k->efekt_acik = efekt;
}

static void yansiyi_yaz(Eklenti *k, float *const *ses, unsigned n)
{
    uint32_t w = yansi.yaz;
    float top = 0;
    for (unsigned i = 0; i < n; i++) {
        float x = k->stereo ? (ses[0][i] + ses[1][i]) / 2 : ses[0][i];
        yansi.v[(w + i) % HALKA] = x;
        top += fabsf(x);
    }
    /* aynı anda tek kaynak yazar; sessiz olan sırayı almaz */
    if ((top == 0 || yansi.yazan != k) && simdi_ms() - yansi.an < 50) return;
    yansi.yazan = k;
    yansi.hiz = (uint32_t)k->hiz;
    yansi.yaz = w + n;
    yansi.an = simdi_ms();
}

/* Mikrofonla aynı hızda, bir çerçevelik çalan ses. Yoksa 0 döner. */
static int yansiyi_al(Eklenti *k)
{
    uint32_t hiz = yansi.hiz, yaz = yansi.yaz;
    if (!hiz || simdi_ms() - yansi.an > 200) { k->ref_var = 0; return 0; }
    uint32_t bekleyen = yaz - k->ref_oku;
    if (!k->ref_var || bekleyen > hiz / 1000 * 60) { /* ilk kez ya da saatler kaymış: 20 ms geriden başla */
        k->ref_oku = yaz - hiz / 1000 * 20;
        cevir_kur(&k->ref_c, hiz, k->hiz);
        k->ref_n = 0;
        k->ref_var = 1;
    }
    while (k->ref_n < k->cerceve) {
        float p[480];
        unsigned n = 0;
        while (n < 480 && k->ref_oku != yaz && k->ref_n + n < k->cerceve + 64) p[n++] = yansi.v[k->ref_oku++ % HALKA];
        if (!n) { memset(k->y_ref, 0, k->cerceve * sizeof(short)); return 0; }
        k->ref_n += cevir(&k->ref_c, p, n, k->ref_t + k->ref_n, TAMPON - k->ref_n);
    }
    for (unsigned i = 0; i < k->cerceve; i++) k->y_ref[i] = (short)(32767 * fmaxf(-1, fminf(1, k->ref_t[i])));
    k->ref_n -= k->cerceve;
    memmove(k->ref_t, k->ref_t + k->cerceve, k->ref_n * sizeof(float));
    return 1;
}

static void yankiyi_sil(Eklenti *k, float *ses, unsigned n)
{
    for (unsigned i = 0; i < n; i++) {
        float x = ses[i];
        ses[i] = k->y_cik[k->y_dolu] / 32768.0f;
        k->y_mik[k->y_dolu++] = (short)(32767 * fmaxf(-1, fminf(1, x)));
        if (k->y_dolu == k->cerceve) {
            k->y_dolu = 0;
            if (yansiyi_al(k)) {
                speex_echo_cancellation(k->yanki, k->y_mik, k->y_ref, k->y_cik);
                speex_preprocess_run(k->kalinti, k->y_cik);
            } else {
                memcpy(k->y_cik, k->y_mik, k->cerceve * sizeof(short));
            }
        }
    }
}

static void gurultuyu_sil(Eklenti *k, float *ses, unsigned n, float esik)
{
    if (k->hiz == 48000) { rnn_isle(k->rnn, ses, n, esik); return; }
    unsigned m = cevir(&k->gir48, ses, n, k->t, EN_COK * 8);
    rnn_isle(k->rnn, k->t, m, esik);
    float *geri = k->t; /* aynı tampona yazılır: çevirici önce girişin tamamını kopyalar */
    m = cevir(&k->cik48, k->t, m, geri, EN_COK * 8);
    for (unsigned i = 0; i < m; i++) k->kuyruk[k->k_yaz++ % TAMPON] = geri[i];
    for (unsigned i = 0; i < n; i++) ses[i] = k->k_oku != k->k_yaz ? k->kuyruk[k->k_oku++ % TAMPON] : 0;
}

static void mikrofon_isle(Eklenti *k, const float *y, unsigned n)
{
    float *ses = k->a[0];
    for (unsigned i = 0; i < n; i++) {
        float x = k->stereo ? (ses[i] + k->a[1][i]) / 2 : ses[i];
        ses[i] = isfinite(x) ? x : 0;
    }
    int yanki = y[Y_YANKI] > 0, rnn = y[Y_RNN] > 0.5f;
    int sesli = y[Y_PERDE] != 0 || y[Y_ROBOT] > 0 || y[Y_TELSIZ] > 0 || y[Y_KOMPRESOR] > 0 || y[Y_PANEL] > 0;
    if (yanki) {
        if (!k->yanki_acik) {
            speex_echo_state_reset(k->yanki);
            memset(k->y_cik, 0, k->cerceve * sizeof(short));
            k->y_dolu = 0; k->ref_var = 0;
        }
        yankiyi_sil(k, ses, n);
    }
    if (rnn) {
        if (!k->rnn_acik) {
            rnn_sifirla(k->rnn);
            cevir_kur(&k->gir48, k->hiz, 48000);
            cevir_kur(&k->cik48, 48000, k->hiz);
            k->k_oku = 0; k->k_yaz = 96; /* çeviricilerin dalgalanması için pay */
            memset(k->kuyruk, 0, sizeof k->kuyruk);
        }
        gurultuyu_sil(k, ses, n, fmaxf(0, fminf(1, y[Y_VAD] / 100)));
    }
    if (sesli) {
        if (!k->ses_acik) baslat(k->mikrofon);
        float *p[PORT_SAYISI] = { ses, k->c[0], (float *)y + Y_PERDE, (float *)y + Y_ROBOT, (float *)y + Y_TELSIZ,
                                  (float *)y + Y_KOMPRESOR };
        for (int i = 0; i < PORT_SAYISI; i++) bagla(k->mikrofon, i, p[i]);
        isle(k->mikrofon, n);
        memcpy(ses, k->c[0], n * sizeof(float));
    }
    k->yanki_acik = yanki; k->rnn_acik = rnn; k->ses_acik = sesli;
    memcpy(k->a[1], ses, n * sizeof(float));
}

static int acik_mi(const float *y, int giris)
{
    for (int i = giris ? Y_PERDE : Y_EQ; i <= (giris ? Y_PANEL : Y_CROSSFEED); i++)
        if (i != Y_ON && i != Y_VAD && !(i >= Y_BANT && i < Y_BANT + 10) && y[i] != 0) return 1;
    return 0;
}

static void vst_isle(Etki *e, float **g, float **c, int32_t toplam)
{
    Eklenti *k = e->nesne;
    unsigned kanal = k->stereo ? 2 : 1;
    if (!k->calisir) {
        for (int i = 0; i < 2; i++) memmove(c[i], g[i], toplam * sizeof(float));
        return;
    }
    int64_t an = simdi_ms();
    uint32_t kalp = k->alan->kalp;
    int devrede = 1, no = (int)k->yuva_no;
    if (k->kulaklik && k->ilk_asama < 0.5f) son_asama[no] = an;
    else if (k->kulaklik) devrede = an - son_asama[no] > 200 || !son_asama[no];
    float y[YUVA_BOYU];
    memcpy(y, k->alan->yuva[(int)k->yuva_no], sizeof y);
    for (int i = 0; i < YUVA_BOYU; i++) if (!isfinite(y[i])) y[i] = 0;
    int istek = devrede && kalp && abs((int32_t)((uint32_t)an - kalp)) < 5000 && acik_mi(y, k->mikrofon != NULL);
    /* Yeni başlayan ses baştan filtreli çalar. İlk aşama, son aşamanın çalıştığını görebilsin diye yumuşak açılır. */
    if (k->karisim < 0) k->karisim = istek && k->ilk_asama < 0.5f;
    for (int32_t bas = 0; bas < toplam; bas += EN_COK) {
        unsigned n = (unsigned)(toplam - bas < EN_COK ? toplam - bas : EN_COK);
        float *cik[2] = { c[0] + bas, c[1] + bas };
        const float *gir[2] = { g[0] + bas, g[1] + bas };
        if (istek || k->karisim > 0) {
            for (int i = 0; i < 2; i++) memcpy(k->a[i], gir[i < (int)kanal ? i : 0], n * sizeof(float));
            if (k->mikrofon) mikrofon_isle(k, y, n); else kulaklik_isle(k, y, n);
            float adim = 1 / (k->hiz * 0.02f);
            for (unsigned i = 0; i < n; i++) { /* açılıp kapanırken 20 ms'de geçiş */
                k->karisim = fmaxf(0, fminf(1, k->karisim + (istek ? adim : -adim)));
                for (unsigned j = 0; j < kanal; j++)
                    cik[j][i] = gir[j][i] + k->karisim * (k->a[j][i] - gir[j][i]);
            }
        } else {
            for (unsigned j = 0; j < kanal; j++) memmove(cik[j], gir[j], n * sizeof(float));
            k->eq_acik = k->efekt_acik = k->ses_acik = k->rnn_acik = k->yanki_acik = 0;
        }
        if (kanal == 1) memset(cik[1], 0, n * sizeof(float));
        if (k->kulaklik && devrede) yansiyi_yaz(k, cik, n);
    }
    memcpy(k->eski, y, sizeof y);
}

static intptr_t vst_dagit(Etki *e, int32_t islem, int32_t sira, intptr_t deger, void *p, float f)
{
    Eklenti *k = e->nesne;
    (void)deger;
    switch (islem) {
    case KAPAT: kaldir(k); free(k); return 1;
    case DEGER_ADI: strcpy(p, sira == 0 ? "Yuva" : "Asama"); return 1;
    case DEGER_ETIKET: case DEGER_YAZI: *(char *)p = 0; return 1;
    case HIZ: k->hiz = f; return 1;
    case CALIS: if (deger) hazirla(k); else kaldir(k); return 1;
    case TUR: return 1;
    case ETKI_ADI: case YAPAN: strcpy(p, "Kulak"); return 1;
    case VST_SURUM: return 2400;
    default: return 0;
    }
}

static float *deger(Etki *e, int32_t i)
{
    Eklenti *k = e->nesne;
    return i == 0 ? &k->yuva_no : &k->ilk_asama;
}
static void deger_yaz(Etki *e, int32_t i, float v) { *deger(e, i) = v; }
static float deger_oku(Etki *e, int32_t i) { return *deger(e, i); }

DISARI Etki *VSTPluginMain(Barindiran b)
{
    Eklenti *k = calloc(1, sizeof *k);
    if (!k) return NULL;
    k->b = b;
    k->hiz = 48000;
    k->yuva_no = -1;
    k->e = (Etki){ .sihir = 0x56737450, .dagit = vst_dagit, .eski_isle = vst_isle, .deger_yaz = deger_yaz,
                   .deger_oku = deger_oku, .program = 1, .deger = 2, .giris = 2, .cikis = 2, .bayrak = 1 << 4,
                   .oran = 1, .nesne = k, .kimlik = 0x4b4c4b31, .surum = 1, .isle = vst_isle };
    return &k->e;
}
