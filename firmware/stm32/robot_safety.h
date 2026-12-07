#ifndef SMARTDRIVE_ROBOT_SAFETY_H
#define SMARTDRIVE_ROBOT_SAFETY_H

#include "motor_control.h"

enum { ROBOT_CHANNELS = 2 };

typedef enum {
    ROBOT_FAULT_LEFT = 1U << 0,
    ROBOT_FAULT_RIGHT = 1U << 1,
    ROBOT_FAULT_TIMING = 1U << 2,
    ROBOT_FAULT_UART = 1U << 3,
    ROBOT_FAULT_WATCHDOG = 1U << 4,
    ROBOT_FAULT_LINK = 1U << 5,
} RobotFault;

typedef struct {
    Motor motors[ROBOT_CHANNELS];
    uint32_t faults;
    float pwm[ROBOT_CHANNELS];
} RobotSafety;

void robot_init(RobotSafety *robot, MotorConfig config);
void robot_disable(RobotSafety *robot);
void robot_trip(RobotSafety *robot, uint32_t faults);
bool robot_enable(RobotSafety *robot);
bool robot_reset(RobotSafety *robot);
bool robot_target(RobotSafety *robot, float left_rpm, float right_rpm);
void robot_step(RobotSafety *robot, const uint16_t counts[ROBOT_CHANNELS]);

#endif
