/* Weston 14 module for the TS7203RW's SC7A20 accelerometer. */
#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <libweston/libweston.h>
#include <weston/weston.h>

struct rotation {
    struct weston_compositor *compositor;
    struct wl_listener destroy;
    struct wl_event_source *timer;
    int control, input, candidate, samples;
};

static void close_sensor(struct rotation *r)
{
    if (r->control >= 0) {
        ioctl(r->control, _IO('a', 2), 0);
        close(r->control);
    }
    if (r->input >= 0) close(r->input);
    r->control = r->input = -1;
    r->samples = 0;
}

static bool open_sensor(struct rotation *r)
{
    for (int i = 0; i < 32; i++) {
        char path[48], name[64] = "";
        snprintf(path, sizeof(path), "/dev/input/event%d", i);
        int fd = open(path, O_RDONLY | O_CLOEXEC);
        if (fd < 0) continue;
        if (ioctl(fd, EVIOCGNAME(sizeof(name)), name) >= 0 && !strcmp(name, "gsensor")) {
            r->input = fd;
            break;
        }
        close(fd);
    }
    if (r->input < 0) return false;
    int fd = open("/dev/mma8452_daemon", O_RDWR | O_CLOEXEC);
    if (fd >= 0 && ioctl(fd, _IO('a', 3), 0) == 0) {
        r->control = fd;
        return true;
    }
    if (fd >= 0) close(fd);
    close_sensor(r);
    return false;
}

/* Roughly 16k units per g. Keep the last orientation near flat or diagonal. */
static int orientation(int x, int y, int z)
{
    int ax = abs(x), ay = abs(y), az = abs(z);
    int dominant = ax > ay ? ax : ay;
    if (dominant < 9000 || dominant > 21000 || dominant <= az ||
        abs(ax - ay) < 2400)
        return -1;
    if (ax > ay) return x < 0 ? WL_OUTPUT_TRANSFORM_90 : WL_OUTPUT_TRANSFORM_270;
    return y > 0 ? WL_OUTPUT_TRANSFORM_NORMAL : WL_OUTPUT_TRANSFORM_180;
}

static int sample(void *data)
{
    struct rotation *r = data;
    if (r->input < 0 && !open_sensor(r)) {
        wl_event_source_timer_update(r->timer, 5000);
        return 0;
    }
    struct input_absinfo axis[3];
    for (int n = 0; n < 3; n++) {
        if (ioctl(r->input, EVIOCGABS(ABS_X + n), &axis[n]) < 0) {
            close_sensor(r);
            wl_event_source_timer_update(r->timer, 1000);
            return 0;
        }
    }
    int next = orientation(axis[0].value, axis[1].value, axis[2].value);
    if (r->candidate != next || next < 0) r->samples = 0;
    r->candidate = next;
    if (next >= 0 && r->samples < 3) r->samples++;
    struct weston_output *out = weston_compositor_find_output_by_name(r->compositor, "LVDS-1");
    if (out && out->enabled && r->samples == 3 && out->transform != (uint32_t)next) {
        weston_output_set_transform(out, next);
        wl_signal_emit_mutable(&r->compositor->output_resized_signal, out);
        weston_compositor_damage_all(r->compositor);
        weston_log("DIGMA rotation %d degrees, %dx%d, acceleration %d %d %d\n",
                   next * 90, out->width, out->height,
                   axis[0].value, axis[1].value, axis[2].value);
    }
    wl_event_source_timer_update(r->timer, 180);
    return 0;
}

static void destroy(struct wl_listener *listener, void *data)
{
    (void)data;
    struct rotation *r = wl_container_of(listener, r, destroy);
    wl_event_source_remove(r->timer);
    close_sensor(r);
    wl_list_remove(&listener->link);
    free(r);
}

WL_EXPORT int wet_module_init(struct weston_compositor *compositor, int *argc, char *argv[])
{
    (void)argc;
    (void)argv;
    struct rotation *r = calloc(1, sizeof(*r));
    if (!r) return -1;
    r->compositor = compositor;
    r->control = r->input = r->candidate = -1;
    struct wl_event_loop *loop = wl_display_get_event_loop(compositor->wl_display);
    r->timer = wl_event_loop_add_timer(loop, sample, r);
    if (!r->timer) { free(r); return -1; }
    if (!weston_compositor_add_destroy_listener_once(compositor, &r->destroy, destroy)) {
        wl_event_source_remove(r->timer);
        free(r);
        return 0;
    }
    wl_event_source_timer_update(r->timer, 750);
    return 0;
}
