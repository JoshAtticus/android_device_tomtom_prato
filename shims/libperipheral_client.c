#include <stddef.h>
#include <stdint.h>

/* Clean Android 6.0 replacement for Lollipop C++ Binder libperipheral_client.so */
static int g_dummy_handle = 1;

void *pm_client_register(void (*cb)(void *, int), void *client_data,
                         const char *dev_name, const char *client_name,
                         int *event_out, int *err_out) {
    (void)cb; (void)client_data; (void)dev_name; (void)client_name;
    if (event_out) *event_out = 2; /* EVENT_PERIPH_IS_ONLINE */
    if (err_out) *err_out = 0;     /* PM_RET_SUCCESS */
    return &g_dummy_handle;
}

int pm_client_unregister(void *handle) {
    (void)handle;
    return 0;
}

int pm_client_connect(void *handle) {
    (void)handle;
    return 0;
}

int pm_client_disconnect(void *handle) {
    (void)handle;
    return 0;
}

int pm_client_event_acknowledge(void *handle, int event) {
    (void)handle; (void)event;
    return 0;
}
