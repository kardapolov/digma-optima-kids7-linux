/* H5 serial transport for an H4 pseudo-terminal. One outstanding reliable frame. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pty.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static int uart, master, slave, active, configured, escaped, dropped, retries;
static unsigned rxseq, txseq, pending_type;
static uint8_t input[8200], h4[16384], pending[4095];
static size_t used, h4used, plen;
static long long deadline;
static long long now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
static void sendall(int fd, const uint8_t *p, size_t n)
{
    while (n) {
        ssize_t k = write(fd, p, n);
        if (k < 0 && errno == EINTR)
            continue;
        if (k <= 0) {
            perror("write");
            exit(1);
        }
        p += k;
        n -= k;
    }
}
static void frame(unsigned type, const uint8_t *p, size_t n, int reliable)
{
    uint8_t h[4], out[8300];
    size_t k = 0;
    h[0] = (rxseq << 3) | (reliable ? (0x80 | txseq) : 0);
    h[1] = type | ((n & 15) << 4);
    h[2] = n >> 4;
    h[3] = ~(h[0] + h[1] + h[2]);
    out[k++] = 0xc0;
    for (size_t i = 0; i < n + 4; i++) {
        uint8_t b = i < 4 ? h[i] : p[i - 4];
        if (b == 0xc0 || b == 0xdb) {
            out[k++] = 0xdb;
            out[k++] = b == 0xc0 ? 0xdc : 0xdd;
        } else
            out[k++] = b;
    }
    out[k++] = 0xc0;
    sendall(uart, out, k);
}
static void linkmsg(int op, int config)
{
    static const unsigned char second[] = {0, 0x7e, 0x7d, 0xfc, 0x7b};
    uint8_t p[] = {op, second[op], 1};
    frame(15, p, config ? 3 : 2, 0);
}
static void start_h4(void)
{
    int disc = 15;
    if (ioctl(slave, TIOCSETD, &disc) < 0 || ioctl(slave, _IOW('U', 200, int), 0) < 0) {
        perror("H4 tty");
        exit(1);
    }
    active = 1;
    fprintf(stderr, "H5 active, kernel H4 attached\n");
}
static void received(void)
{
    if (used < 4 || ((input[0] + input[1] + input[2] + input[3]) & 255) != 255)
        return;
    size_t n = (input[1] >> 4) | (input[2] << 4);
    /* The link negotiation selects a one-packet window with CRC disabled. */
    if ((input[0] & 0x40) || used != 4 + n)
        return;
    unsigned type = input[1] & 15;
    uint8_t *p = input + 4;
    if (type == 15 && n >= 2) {
        if (p[0] == 1 && p[1] == 0x7e) {
            if (active) {
                fprintf(stderr, "peer restarted\n");
                exit(2);
            }
            linkmsg(2, 0);
        }
        if (p[0] == 2 && p[1] == 0x7d) {
            configured = 1;
            linkmsg(3, 1);
        }
        if (p[0] == 3 && p[1] == 0xfc)
            linkmsg(4, 1);
        if (p[0] == 4 && p[1] == 0x7b && configured && !active) {
            if (n >= 3 && (p[2] & 0x10)) {
                fprintf(stderr, "peer requested CRC\n");
                exit(2);
            }
            start_h4();
        }
        return;
    }
    if (!active)
        return;
    if (pending_type && ((input[0] >> 3) & 7) == ((txseq + 1) & 7)) {
        txseq = (txseq + 1) & 7;
        pending_type = 0;
    }
    if (input[0] & 0x80) {
        if ((input[0] & 7) != rxseq) {
            frame(0, NULL, 0, 0);
            return;
        }
        rxseq = (rxseq + 1) & 7;
        frame(0, NULL, 0, 0);
    }
    if (type == 2 || type == 3 || type == 4) {
        uint8_t t = type;
        sendall(master, &t, 1);
        sendall(master, p, n);
    }
}
static void parse_uart(uint8_t b)
{
    if (b == 0xc0) {
        if (!dropped && !escaped)
            received();
        used = 0;
        escaped = dropped = 0;
        return;
    }
    if (dropped)
        return;
    if (escaped) {
        escaped = 0;
        switch (b) {
        case 0xdc:
            b = 0xc0;
            break;
        case 0xdd:
            b = 0xdb;
            break;
        case 0xde:
            b = 0x11;
            break;
        case 0xdf:
            b = 0x13;
            break;
        default:
            dropped = 1;
            return;
        }
    } else if (b == 0xdb) {
        escaped = 1;
        return;
    }
    if (used == sizeof(input)) {
        dropped = 1;
        return;
    }
    input[used++] = b;
}
static void send_h4(void)
{
    while (!pending_type && h4used) {
        unsigned type = h4[0];
        size_t header = type == 2 ? 4 : 3;
        if (type < 1 || type > 3) {
            fprintf(stderr, "bad H4 type %u\n", type);
            exit(2);
        }
        if (h4used < 1 + header)
            return;
        size_t n = header + (type == 2 ? (h4[3] | (h4[4] << 8)) : h4[3]);
        if (n > sizeof(pending)) {
            fprintf(stderr, "HCI frame too large\n");
            exit(2);
        }
        if (h4used < 1 + n)
            return;
        if (type != 3) {
            memcpy(pending, h4 + 1, n);
            pending_type = type;
            plen = n;
            retries = 0;
            deadline = now_ms() + 250;
        }
        frame(type, h4 + 1, n, type != 3);
        memmove(h4, h4 + 1 + n, h4used - 1 - n);
        h4used -= 1 + n;
    }
}
int main(void)
{
    uart = open("/dev/ttyS1", O_RDWR | O_NOCTTY);
    if (uart < 0 || ioctl(uart, TIOCEXCL) < 0 || openpty(&master, &slave, NULL, NULL, NULL) < 0) {
        perror("open tty");
        return 1;
    }
    struct termios t;
    if (tcgetattr(uart, &t) < 0)
        return 1;
    cfmakeraw(&t);
    t.c_cflag |= CLOCAL | CREAD | PARENB | CRTSCTS;
    t.c_cflag &= ~PARODD;
    cfsetspeed(&t, B1500000);
    if (tcsetattr(uart, TCSANOW, &t) < 0) {
        perror("uart mode");
        return 1;
    }
    tcgetattr(slave, &t);
    cfmakeraw(&t);
    tcsetattr(slave, TCSANOW, &t);
    long long link_at = 0, started = now_ms();
    uint8_t buf[2048];
    for (;;) {
        long long now = now_ms();
        if (!active && now - started > 12000) {
            fprintf(stderr, "H5 link timeout\n");
            return 1;
        }
        if (!active && now >= link_at) {
            linkmsg(configured ? 3 : 1, configured);
            link_at = now + 250;
        }
        if (pending_type && now >= deadline) {
            if (++retries > 12) {
                fprintf(stderr, "ack timeout\n");
                return 1;
            }
            frame(pending_type, pending, plen, 1);
            deadline = now + 250;
        }
        struct pollfd f[] = {{uart, POLLIN, 0},
                             {master, active && !pending_type ? POLLIN : 0, 0}};
        int r = poll(f, 2, 50);
        if (r < 0) {
            if (errno == EINTR)
                continue;
            perror("poll");
            return 1;
        }
        if ((f[0].revents | f[1].revents) & (POLLERR | POLLHUP | POLLNVAL))
            return 1;
        if (f[0].revents & POLLIN) {
            ssize_t k = read(uart, buf, sizeof(buf));
            if (k <= 0)
                return 1;
            for (ssize_t i = 0; i < k; i++)
                parse_uart(buf[i]);
        }
        if (f[1].revents & POLLIN) {
            ssize_t k = read(master, h4 + h4used, sizeof(h4) - h4used);
            if (k <= 0)
                return 1;
            h4used += k;
        }
        send_h4();
    }
}
