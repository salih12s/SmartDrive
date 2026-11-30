#include "robot_safety.h"


static uint32_t motor_faults(const RobotSafety *robot)
{
    return (robot->motors[0].state == MOTOR_FAULT ? ROBOT_FAULT_LEFT : 0U) |
           (robot->motors[1].state == MOTOR_FAULT ? ROBOT_FAULT_RIGHT : 0U);
}

void robot_init(RobotSafety *robot, MotorConfig config)
{
    *robot = (RobotSafety){0};
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        motor_init(&robot->motors[i], config);
    }
    robot->faults = motor_faults(robot);
}

void robot_disable(RobotSafety *robot)
{
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        motor_disable(&robot->motors[i]);
        robot->pwm[i] = 0.0f;
    }
}

void robot_trip(RobotSafety *robot, uint32_t faults)
{
    robot->faults |= faults;
    robot_disable(robot);
}

bool robot_enable(RobotSafety *robot)
{
    if (robot->faults != 0U || robot->motors[0].state != MOTOR_DISABLED ||
        robot->motors[1].state != MOTOR_DISABLED) {
        return false;
    }
    if (!motor_enable(&robot->motors[0]) || !motor_enable(&robot->motors[1])) {
        robot_disable(robot);
        return false;
    }
    return true;
}

bool robot_reset(RobotSafety *robot)
{
    if (robot->faults == 0U) {
        return false;
    }
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        if (!robot->motors[i].configured || !robot->motors[i].feedback_ok) {
            return false;
        }
    }
    robot_disable(robot);
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        if (robot->motors[i].state == MOTOR_FAULT && !motor_reset_fault(&robot->motors[i])) {
            return false;
        }
    }
    robot->faults = 0U;
    return true;
}

bool robot_target(RobotSafety *robot, float left_rpm, float right_rpm)
{
    if (robot->faults != 0U || robot->motors[0].state != MOTOR_ENABLED ||
        robot->motors[1].state != MOTOR_ENABLED) {
        return false;
    }
    /* Evaluate both requests before exposing a new pair of outputs. */
    const bool left_ok = motor_set_target(&robot->motors[0], left_rpm);
    const bool right_ok = motor_set_target(&robot->motors[1], right_rpm);
    if (!left_ok || !right_ok) {
        robot_trip(robot, motor_faults(robot));
        return false;
    }
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        robot->pwm[i] = robot->motors[i].pwm;
    }
    return true;
}

void robot_step(RobotSafety *robot, const uint16_t counts[ROBOT_CHANNELS])
{
    float next[ROBOT_CHANNELS];
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        next[i] = motor_step(&robot->motors[i], counts[i], true, MOTOR_DT_S);
    }
    const uint32_t faults = motor_faults(robot);
    if (faults != 0U || robot->faults != 0U) {
        robot_trip(robot, faults);
        return;
    }
    for (unsigned i = 0; i < ROBOT_CHANNELS; ++i) {
        robot->pwm[i] = next[i];
    }
}
