#include "motor_model.h"

#include <math.h>

void motor_model_step(MotorModel *model, float pwm, double load_rpm, uint16_t counts_per_rev, double dt_s)
{
    const double equilibrium_rpm = copysign(fmax(0.0, 100.0 * fabs((double)pwm) - load_rpm), pwm);
    const double old_rpm = model->rpm;
    /* Exact speed update and integral for a first-order plant with constant input over the step. */
    const double tau_s = 0.25;
    const double decay = -expm1(-dt_s / tau_s);
    model->rpm += (equilibrium_rpm - old_rpm) * decay;
    const double revolutions = (equilibrium_rpm * dt_s + (old_rpm - equilibrium_rpm) * tau_s * decay) / 60.0;
    model->fractional_counts += revolutions * (double)counts_per_rev;
    const int32_t full_counts = (int32_t)trunc(model->fractional_counts);
    model->fractional_counts -= full_counts;
    model->count = (uint16_t)((int32_t)model->count + full_counts);
}
