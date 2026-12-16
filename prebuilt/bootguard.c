#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <linux/reboot.h>
#include <poll.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define BOOT_OK_FLAG "/dev/.boot_ok"
#define PAUSE_FLAG "/dev/.bootguard_pause"
#define DEFAULT_TIMEOUT_MS 120000LL
#define TAP_WINDOW_MS 2500LL
#define HOLD_TRIGGER_MS 3500LL

static int g_kmsg_fd = -1;
static int g_dry_run = 0;

static long long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000LL + ts.tv_nsec / 1000000LL;
}

static void klog(const char *fmt, ...) {
    char buf[256];
    int n = snprintf(buf, sizeof(buf), "<6>bootguard: ");
    va_list ap;
    va_start(ap, fmt);
    n += vsnprintf(buf + n, sizeof(buf) - n, fmt, ap);
    va_end(ap);
    if (n >= (int)sizeof(buf) - 1) n = sizeof(buf) - 2;
    buf[n++] = '\n';
    buf[n] = '\0';
    if (g_kmsg_fd >= 0) write(g_kmsg_fd, buf, n);
    if (g_dry_run) write(STDOUT_FILENO, buf + 3, n - 3);
}

static int open_pwrkey_dev(void) {
    char path[64], name[128];
    for (int i = 0; i < 8; i++) {
        snprintf(path, sizeof(path), "/dev/input/event%d", i);
        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) continue;
        memset(name, 0, sizeof(name));
        if (ioctl(fd, EVIOCGNAME(sizeof(name) - 1), name) >= 0) {
            if (strstr(name, "qpnp_pon") != NULL) {
                klog("opened power key %s (%s)", path, name);
                return fd;
            }
        }
        close(fd);
    }
    return -1;
}

static void write_misc_recovery(void) {
    const char *paths[] = {
        "/dev/block/platform/soc.0/by-name/misc",
        "/dev/block/mmcblk0p13",
        NULL
    };
    char msg[64];
    memset(msg, 0, sizeof(msg));
    strcpy(msg, "boot-recovery");

    for (int i = 0; paths[i] != NULL; i++) {
        int fd = open(paths[i], O_WRONLY | O_SYNC);
        if (fd >= 0) {
            ssize_t w = write(fd, msg, sizeof(msg));
            fsync(fd);
            close(fd);
            klog("wrote boot-recovery to %s (%d bytes)", paths[i], (int)w);
            return;
        }
    }
    klog("warning: could not open misc partition (errno=%d)", errno);
}


static void dump_kmsg_to_cache(void) {
    char *buf;
    int len, fd;
    mkdir("/cache", 0770);
    mount("/dev/block/bootdevice/by-name/cache", "/cache", "ext4", 0, "");
    buf = (char *)malloc(262144);
    if (!buf) return;
    len = klogctl(3, buf, 262143);
    if (len > 0) {
        fd = open("/cache/bootguard_kmsg.log", O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (fd >= 0) {
            write(fd, buf, (size_t)len);
            fsync(fd);
            close(fd);
        }
    }
    free(buf);
    sync();
}

static void trigger_recovery(const char *reason) {
    klog("TRIGGERING TWRP RECOVERY (%s)", reason);
    if (g_dry_run) {
        klog("dry-run mode: would write misc and reboot to recovery");
        exit(0);
    }
    dump_kmsg_to_cache();
    write_misc_recovery();
    sync();
    syscall(__NR_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART2, "recovery");
    /* Fallback if RESTART2 fails; misc already has boot-recovery */
    syscall(__NR_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART, NULL);
    _exit(1);
}

int main(int argc, char **argv) {
    long long timeout_ms = DEFAULT_TIMEOUT_MS;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--dry-run") == 0) {
            g_dry_run = 1;
        } else if (strcmp(argv[i], "--timeout") == 0 && i + 1 < argc) {
            timeout_ms = atoll(argv[++i]) * 1000LL;
        }
    }

    g_kmsg_fd = open("/dev/kmsg", O_WRONLY | O_CLOEXEC);

    /* Don't reboot to recovery during off-mode charging */
    int cfd = open("/proc/cmdline", O_RDONLY);
    if (cfd >= 0) {
        char cmdline[1024];
        ssize_t n = read(cfd, cmdline, sizeof(cmdline) - 1);
        close(cfd);
        if (n > 0) {
            cmdline[n] = '\0';
            if (strstr(cmdline, "androidboot.mode=charger") != NULL) {
                timeout_ms = 0;
            }
        }
    }

    long long start_ms = now_ms();
    klog("started (timeout=%llds, 3x power tap or 3.5s hold -> TWRP)", timeout_ms / 1000LL);

    int ev_fd = -1;
    long long tap_times[3] = {0, 0, 0};
    int tap_count = 0;
    int key_down = 0;
    long long key_down_ms = 0;
    int paused_logged = 0;

    for (;;) {
        if (!g_dry_run && access(BOOT_OK_FLAG, F_OK) == 0) {
            klog("boot completed after %llds, exiting cleanly", (now_ms() - start_ms) / 1000LL);
            if (ev_fd >= 0) close(ev_fd);
            if (g_kmsg_fd >= 0) close(g_kmsg_fd);
            return 0;
        }

        if (ev_fd < 0) {
            ev_fd = open_pwrkey_dev();
        }

        if (ev_fd >= 0) {
            struct pollfd pfd = { .fd = ev_fd, .events = POLLIN };
            int r = poll(&pfd, 1, 200);
            if (r > 0 && (pfd.revents & POLLIN)) {
                struct input_event ev;
                while (read(ev_fd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
                    if (ev.type == EV_KEY && ev.code == KEY_POWER) {
                        long long t = now_ms();
                        if (ev.value == 1) {
                            key_down = 1;
                            key_down_ms = t;
                            if (tap_count < 3) {
                                tap_times[tap_count++] = t;
                            } else {
                                tap_times[0] = tap_times[1];
                                tap_times[1] = tap_times[2];
                                tap_times[2] = t;
                            }
                            klog("KEY_POWER down (taps=%d)", tap_count);
                            if (tap_count == 3 && (tap_times[2] - tap_times[0]) <= TAP_WINDOW_MS) {
                                trigger_recovery("3x power tap");
                            }
                        } else if (ev.value == 0) {
                            key_down = 0;
                            klog("KEY_POWER up");
                        }
                    }
                }
            } else if (r < 0 && errno != EINTR) {
                close(ev_fd);
                ev_fd = -1;
            }
        } else {
            usleep(200000);
        }

        long long now = now_ms();
        if (key_down && (now - key_down_ms) >= HOLD_TRIGGER_MS) {
            trigger_recovery("power long-press");
        }

        if (access(PAUSE_FLAG, F_OK) == 0) {
            if (!paused_logged) {
                klog("watchdog timer paused via %s (power shortcut still active)", PAUSE_FLAG);
                paused_logged = 1;
            }
            start_ms = now;
        } else if (timeout_ms > 0 && (now - start_ms) >= timeout_ms) {
            trigger_recovery("boot timeout");
        }
    }
}
