#ifndef SMARTDRIVE_ENCODER_HAL_H
#define SMARTDRIVE_ENCODER_HAL_H

#include "robot_safety.h"

enum { ENCODER_COUNTS_PER_REV = 2048 };

void encoder_hal_init(void);
void encoder_hal_sample(uint16_t counts[ROBOT_CHANNELS], const float previous_pwm[ROBOT_CHANNELS]);

#endif
