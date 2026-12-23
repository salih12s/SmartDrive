#include "supervisor.h"

/* M-01 geometry and simulated feedback limits. No hardware outputs. */
enum { HALF_TRACK_MM = 190, MAX_SPEED_MM_S = 500, TURN_MM_S = 250, TOP_UM = 55000 };

static int complete(int mask, int bits) {
    return (mask & bits) == bits;
}

static int valid(int flags, int age) {
    return age >= 0 && age <= 250 && complete(flags, LINK_OK | SCAN_OK | CHAIN_OK | ALL_DRIVES);
}

static void zero(Supervisor *s) {
    for (int i = 0; i < 4; i++) s->wheel_mm_s[i] = 0;
    s->lift = 0;
}

int m_reset(Supervisor *s, int flags, int age, int stroke) {
    zero(s);
    if (!valid(flags, age) || !(flags & REST) || stroke < 0 || stroke > 1000) return 0;
    *s = (Supervisor){0};
    return 1;
}

int m_step(Supervisor *s, int request, int flags, int age, int gross, int stroke, int v, int w) {
    zero(s);
    if (s->fault) return 0;
    if (!valid(flags, age) || stroke < 0 || stroke > TOP_UM || gross < 0 || gross > 500000 ||
        v < -MAX_SPEED_MM_S || v > MAX_SPEED_MM_S || w < -1000 || w > 1000) goto fault;
    if (request == STOP && v == 0 && w == 0) {
        s->mode = STOP;
        return 1;
    }
    if (!(flags & RACK) || gross < 40000) goto fault;
    if (request == CARRY) {
        if (stroke < 50000 || (s->mode != RAISE && s->mode != CARRY)) goto fault;
        /* Rev B simulation cap. Scale translation and yaw together when steering. */
        const int speed = v < 0 ? -v : v;
        if (w && speed > TURN_MM_S) {
            w = w * TURN_MM_S / speed;
            v = v > 0 ? TURN_MM_S : -TURN_MM_S;
        }
        const int delta = w * HALF_TRACK_MM / 1000;
        const int peak = (v < 0 ? -v : v) + (delta < 0 ? -delta : delta);
        for (int i = 0; i < 4; i++) {
            const int u = v + ((i % 2) ? delta : -delta);
            s->wheel_mm_s[i] = peak > MAX_SPEED_MM_S ? u * MAX_SPEED_MM_S / peak : u;
        }
    } else {
        if (v || w || !complete(flags, STATION | REST)) goto fault;
        if (request == RAISE && (s->mode == STOP || s->mode == RAISE)) {
            s->lift = stroke < TOP_UM;
        } else if (request == LOWER && (s->mode == CARRY || s->mode == LOWER)) {
            s->lift = -(stroke > 0);
        } else {
            goto fault;
        }
    }
    s->mode = request;
    return 1;
fault:
    s->fault = 1;
    return 0;
}
