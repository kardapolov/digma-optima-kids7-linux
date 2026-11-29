/* Single-contact input for the TS7203RW's GSLX680 at I2C2:0x40. */
#include <errno.h>
#include <fcntl.h>
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <linux/uinput.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopping;
static const char backlight[] = "/sys/class/backlight/backlight/brightness";

static time_t now(void)
{
    struct timespec clock;
    clock_gettime(CLOCK_MONOTONIC, &clock);
    return clock.tv_sec;
}

static int read_brightness(void)
{
    int value = 0;
    FILE *f = fopen(backlight, "r");
    if (f) {
        if (fscanf(f, "%d", &value) != 1) value = 0;
        fclose(f);
    }
    return value;
}

static int brightness(int value)
{
    FILE *f = fopen(backlight, "w");
    if (!f) return -1;
    int ok = fprintf(f, "%d\n", value) > 0;
    return fclose(f) == 0 && ok ? 0 : -1;
}

static void stop(int sig)
{
    (void)sig;
    stopping = 1;
}

static int report(int fd, unsigned type, unsigned code, int value)
{
    struct input_event event = { .type = type, .code = code, .value = value };
    return write(fd, &event, sizeof(event)) == sizeof(event) ? 0 : -1;
}

/* The upper nibble in each two-byte axis field is not part of the position. */
static int coordinate(const uint8_t *field)
{
    return field[0] | ((field[1] & 0x0f) << 8);
}

int main(void)
{
    const int i2c = open("/dev/i2c-2", O_RDWR | O_CLOEXEC);
    const int input = open("/dev/uinput", O_WRONLY | O_CLOEXEC);
    if (i2c < 0 || input < 0) {
        perror("open DIGMA input devices");
        return 1;
    }
    /* Legacy uinput interface supported by the stock Linux 4.4 kernel. */
    struct uinput_user_dev dev = {
        .name = "DIGMA GSLX680 touchscreen",
        .id = { .bustype = BUS_VIRTUAL, .vendor = 0x1, .product = 0x680 },
    };
    dev.absmax[ABS_X] = 1023;
    dev.absmax[ABS_Y] = 599;
    if (ioctl(input, UI_SET_PROPBIT, INPUT_PROP_DIRECT) < 0 ||
        ioctl(input, UI_SET_EVBIT, EV_KEY) < 0 ||
        ioctl(input, UI_SET_KEYBIT, BTN_TOUCH) < 0 ||
        ioctl(input, UI_SET_EVBIT, EV_ABS) < 0 ||
        ioctl(input, UI_SET_ABSBIT, ABS_X) < 0 ||
        ioctl(input, UI_SET_ABSBIT, ABS_Y) < 0 ||
        write(input, &dev, sizeof(dev)) != sizeof(dev) ||
        ioctl(input, UI_DEV_CREATE) < 0) {
        perror("create touchscreen");
        return 1;
    }
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    uint8_t address = 0x80, frame[8];
    struct i2c_msg messages[] = {
        { .addr = 0x40, .len = 1, .buf = &address },
        { .addr = 0x40, .flags = I2C_M_RD, .len = sizeof(frame), .buf = frame },
    };
    struct i2c_rdwr_ioctl_data read_frame = { .msgs = messages, .nmsgs = 2 };
    int down = 0, failed = 0, sleeping_level = 0, wake_contact = 0;
    time_t last_input = now();
    while (!stopping) {
        if (ioctl(i2c, I2C_RDWR, &read_frame) != 2) {
            if (down) {
                report(input, EV_KEY, BTN_TOUCH, 0);
                report(input, EV_SYN, SYN_REPORT, 0);
                down = 0;
            }
            usleep(100000);
            continue;
        } else {
            int touching = frame[0] > 0 && frame[0] <= 10;
            int x = coordinate(frame + 6);
            int y = coordinate(frame + 4);
            if (touching && (x > dev.absmax[ABS_X] || y > dev.absmax[ABS_Y])) {
                usleep(20000);
                continue;
            }
            if (touching) {
                last_input = now();
                if (sleeping_level && brightness(sleeping_level) == 0) {
                    sleeping_level = 0;
                    wake_contact = 1;
                }
            } else {
                wake_contact = 0;
                if (!sleeping_level && now() - last_input >= 180) {
                    int level = read_brightness();
                    if (level > 0 && brightness(0) == 0) sleeping_level = level;
                    last_input = now();
                }
            }
            if (wake_contact) touching = 0;
            if (touching || down) {
                /* On this panel both raw coordinates decrease towards bottom-right. */
                if (report(input, EV_KEY, BTN_TOUCH, touching) ||
                    (touching && (report(input, EV_ABS, ABS_X, dev.absmax[ABS_X] - x) ||
                                  report(input, EV_ABS, ABS_Y, dev.absmax[ABS_Y] - y))) ||
                    report(input, EV_SYN, SYN_REPORT, 0)) {
                    perror("report touch");
                    failed = 1;
                    break;
                }
                down = touching;
            }
        }
        usleep(20000);
    }
    if (sleeping_level) brightness(sleeping_level);
    ioctl(input, UI_DEV_DESTROY);
    close(input);
    close(i2c);
    return failed;
}
