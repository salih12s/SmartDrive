#ifndef SSDRIVE_M_SUPERVISOR_H
#define SSDRIVE_M_SUPERVISOR_H
#include <stdint.h>
/* Simulation interface. No PWM, GPIO, CAN or physical stop function. */
enum { STOP, RAISE, CARRY, LOWER };
enum { LINK_OK=1, SCAN_OK=2, CHAIN_OK=4, RACK=8, STATION=16, REST=32, ALL_DRIVES=64 };
typedef struct {
    int32_t fault, mode, wheel_mm_s[4], lift;
} Supervisor;
int m_step(Supervisor *s, int request, int flags, int age_ms, int gross_g,
           int stroke_um, int speed_mm_s, int yaw_mrad_s);
int m_reset(Supervisor *s, int flags, int age_ms, int stroke_um);
#endif
