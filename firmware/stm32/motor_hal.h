#ifndef SMARTDRIVE_MOTOR_HAL_H
#define SMARTDRIVE_MOTOR_HAL_H

#include "robot_safety.h"

void motor_hal_init(void);
void motor_hal_stop(void);
void motor_hal_apply(const float pwm[ROBOT_CHANNELS]);

#endif
