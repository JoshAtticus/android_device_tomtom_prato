#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/input.h>

int main(void) {
    long a, b, c, d, e, f, s, w, h;
    FILE *fp = fopen("/proc/device-tree/options/touchscreen/pointercal", "r");
    if (!fp) {
        return 0;
    }
    if (fscanf(fp, "%ld %ld %ld %ld %ld %ld %ld %ld %ld",
               &a, &b, &c, &d, &e, &f, &s, &w, &h) < 9) {
        fclose(fp);
        return 1;
    }
    fclose(fp);
    if (a == 0 || e == 0) {
        return 1;
    }
    int xmin = (int)(-c / a);
    int xmax = (int)((w * s - c) / a);
    int ymin = (int)(-f / e);
    int ymax = (int)((h * s - f) / e);

    int fd = open("/dev/input/event0", O_RDWR);
    if (fd < 0) {
        perror("open /dev/input/event0");
        return 1;
    }
    struct input_absinfo abs;
    if (ioctl(fd, EVIOCGABS(ABS_X), &abs) == 0) {
        abs.minimum = xmin;
        abs.maximum = xmax;
        if (ioctl(fd, EVIOCSABS(ABS_X), &abs) < 0) perror("EVIOCSABS X");
    }
    if (ioctl(fd, EVIOCGABS(ABS_Y), &abs) == 0) {
        abs.minimum = ymin;
        abs.maximum = ymax;
        if (ioctl(fd, EVIOCSABS(ABS_Y), &abs) < 0) perror("EVIOCSABS Y");
    }
    close(fd);
    return 0;
}
