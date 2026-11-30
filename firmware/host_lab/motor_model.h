#ifndef SMARTDRIVE_MOTOR_MODEL_H
#define SMARTDRIVE_MOTOR_MODEL_H

#include <stdint.h>

typedef struct {
    double rpm;
    double fractional_counts;
    uint16_t count;
} MotorModel;

/* Only used by the host. load_rpm is the opposing load expressed as lost equilibrium RPM. */
void motor_model_step(MotorModel *model, float pwm, double load_rpm, uint16_t counts_per_rev, double dt_s);

#endif
