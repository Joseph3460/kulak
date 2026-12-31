#pragma once
#ifdef __cplusplus
extern "C" {
#endif
void *rnn_kur(void);
void rnn_sil(void *);
void rnn_sifirla(void *);
void rnn_isle(void *, float *ses, unsigned n, float esik); /* yerinde, 48 kHz */
#ifdef __cplusplus
}
#endif
