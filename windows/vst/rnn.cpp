// Gürültü engelleme: Linux'ta kullanılan eklentinin (noise-suppression-for-voice) aynı çekirdeği
#include "rnn.h"
#include <common/RnNoiseCommonPlugin.h>

void *rnn_kur(void) { auto *p = new RnNoiseCommonPlugin(1); p->init(); return p; }
void rnn_sil(void *h) { delete static_cast<RnNoiseCommonPlugin *>(h); }
void rnn_sifirla(void *h) { static_cast<RnNoiseCommonPlugin *>(h)->reset(); }
void rnn_isle(void *h, float *ses, unsigned n, float esik)
{
    const float *g[1] = { ses };
    float *c[1] = { ses };
    static_cast<RnNoiseCommonPlugin *>(h)->process(g, c, n, esik, 30, 0); // 300 ms bekleme, Linux'taki gibi
}
