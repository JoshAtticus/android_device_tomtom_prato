#include <stddef.h>

/* Shims for Lollipop Adreno 304 & hwcomposer.prato.so blobs on Android 6.0 */
void *BIO_f_base64(void) {
    return NULL;
}

int RSA_verify_PKCS1_PSS(void *rsa, const unsigned char *mHash,
                         const void *Hash, const unsigned char *EM, int sLen) {
    (void)rsa; (void)mHash; (void)Hash; (void)EM; (void)sLen;
    return 0;
}

int eglGpuPerfHintQCOM(void *dpy, void *ctx, int *attrib_list) {
    (void)dpy; (void)ctx; (void)attrib_list;
    return 1; /* EGL_TRUE */
}
