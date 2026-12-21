#include "command_uart.h"
#include "control_timer.h"
#include "encoder_hal.h"
#include "robot_safety.h"

#include <math.h>
#include <stdio.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
        return false; \
    } \
} while (0)

static const MotorConfig config = {
    .pid = {.mode = PID_MODE_PI, .kp = 0.035f, .ki = 0.24f},
    .counts_per_rev = 2048,
    .max_delta_counts = 50,
    .max_target_rpm = 80.0f,
    .reversal_rpm = 3.0f,
};
static const uint16_t zero[ROBOT_CHANNELS] = {0, 0};

static bool outputs_off(const RobotSafety *robot)
{
    return robot->pwm[0] == 0.0f && robot->pwm[1] == 0.0f;
}

static void prime(RobotSafety *robot)
{
    robot_step(robot, zero);
    robot_step(robot, zero);
}

static bool drive(RobotSafety *robot)
{
    robot_init(robot, config);
    CHECK(outputs_off(robot) && !robot_enable(robot));
    prime(robot);
    CHECK(robot_enable(robot) && outputs_off(robot));
    CHECK(robot_target(robot, 50.0f, -40.0f));
    robot_step(robot, zero);
    CHECK(robot->pwm[0] > 0.0f && robot->pwm[1] < 0.0f);
    return true;
}

static bool test_either_encoder_fault(void)
{
    for (unsigned channel = 0; channel < ROBOT_CHANNELS; ++channel) {
        RobotSafety robot;
        CHECK(drive(&robot));
        uint16_t samples[ROBOT_CHANNELS] = {0, 0};
        samples[channel] = 51;
        robot_step(&robot, samples);
        CHECK(robot.faults == (1U << channel));
        CHECK(robot.motors[channel].faults.flags == FAULT_ENCODER);
        CHECK(robot.motors[1U - channel].state == MOTOR_DISABLED);
        CHECK(outputs_off(&robot));
        CHECK(!robot_reset(&robot) && !robot_enable(&robot));
        CHECK(!robot_target(&robot, 30.0f, 30.0f));
        prime(&robot);
        CHECK(outputs_off(&robot) && robot.faults != 0U);
        CHECK(robot_reset(&robot));
        CHECK(robot.motors[0].target_rpm == 0.0f && robot.motors[1].target_rpm == 0.0f);
        CHECK(!robot_target(&robot, 50.0f, -40.0f));
        CHECK(robot_enable(&robot));
        robot_step(&robot, zero);
        CHECK(outputs_off(&robot));
        CHECK(robot_target(&robot, 50.0f, -40.0f));
        robot_step(&robot, zero);
        CHECK(robot.pwm[0] > 0.0f && robot.pwm[1] < 0.0f);
    }
    return true;
}

static bool test_timeout_and_timing(void)
{
    RobotSafety robot;
    CHECK(drive(&robot));
    for (unsigned tick = 1; tick < MOTOR_TIMEOUT_TICKS; ++tick) {
        robot_step(&robot, zero);
        CHECK(robot.faults == 0U && !outputs_off(&robot));
    }
    robot_step(&robot, zero);
    CHECK(robot.faults == (ROBOT_FAULT_LEFT | ROBOT_FAULT_RIGHT));
    CHECK(outputs_off(&robot));
    CHECK(robot.motors[0].faults.flags == FAULT_TIMEOUT);
    CHECK(robot.motors[1].faults.flags == FAULT_TIMEOUT);
    CHECK(robot_reset(&robot) && robot_enable(&robot));
    CHECK(outputs_off(&robot));
    CHECK(robot_target(&robot, 40.0f, -40.0f));
    robot_step(&robot, zero);
    robot_trip(&robot, ROBOT_FAULT_TIMING);
    CHECK(outputs_off(&robot) && !robot_enable(&robot));
    CHECK(robot.motors[0].target_rpm == 0.0f && robot.motors[1].target_rpm == 0.0f);
    CHECK(robot_reset(&robot) && robot_enable(&robot));
    robot_step(&robot, zero);
    CHECK(outputs_off(&robot));
    return true;
}

static bool test_atomic_target_and_disable(void)
{
    RobotSafety robot;
    CHECK(drive(&robot));
    CHECK(!robot_target(&robot, 50.0f, NAN));
    CHECK(outputs_off(&robot) && robot.faults == ROBOT_FAULT_RIGHT);
    CHECK(robot_reset(&robot) && robot_enable(&robot));
    CHECK(robot_target(&robot, 50.0f, -40.0f));
    robot_step(&robot, zero);
    CHECK(robot_target(&robot, 0.0f, -40.0f));
    CHECK(robot.pwm[0] == 0.0f && robot.pwm[1] < 0.0f);
    robot_disable(&robot);
    CHECK(outputs_off(&robot) && robot.faults == 0U);
    CHECK(robot_enable(&robot) && outputs_off(&robot));
    return true;
}

static Command line(CommandParser *parser, const char *text)
{
    Command command = {0};
    while (*text != '\0') {
        const Command next = command_uart_parse_byte(parser, (uint8_t)*text++);
        if (next.kind != COMMAND_NONE) {
            command = next;
        }
    }
    return command;
}

static bool test_uart_and_timer_math(void)
{
    CommandParser parser = {0};
    CHECK(line(&parser, "ENABLE\r\n").kind == COMMAND_ENABLE);
    CHECK(line(&parser, "DISABLE\n").kind == COMMAND_DISABLE);
    CHECK(line(&parser, "RESET\n").kind == COMMAND_RESET);
    CHECK(line(&parser, "STATUS\n").kind == COMMAND_STATUS);
    CHECK(line(&parser, "TIMING\n").kind == COMMAND_TIMING);
    const Command rpm = line(&parser, "RPM +80 -80\n");
    CHECK(rpm.kind == COMMAND_RPM && rpm.left_rpm == 80 && rpm.right_rpm == -80);
    CHECK(line(&parser, "RPM 81 0\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM 0 -81\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM 0 nan\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM inf 0\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM 99999999999999999999999999999999999999999 1\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM 1 2 extra\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "RPM 1\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "EN").kind == COMMAND_NONE);
    CHECK(command_uart_parse_byte(&parser, 0).kind == COMMAND_NONE);
    CHECK(line(&parser, "ABLE\n").kind == COMMAND_INVALID);
    command_uart_discard_line(&parser);
    CHECK(line(&parser, "ENABLE\n").kind == COMMAND_INVALID);
    CHECK(line(&parser, "ENABLE\n").kind == COMMAND_ENABLE);

    CHECK(control_elapsed(5U, CONTROL_SYSTICK_MASK - 4U) == 10U);
    CHECK(control_interval_ok(480000U, 480000U));
    CHECK(control_interval_ok(456000U, 480000U));
    CHECK(!control_interval_ok(528000U, 480000U));
    CHECK(!control_interval_ok(960000U, 480000U));
    return true;
}

static bool test_synthetic_feedback(void)
{
    RobotSafety robot;
    robot_init(&robot, config);
    encoder_hal_init();
    uint16_t counts[ROBOT_CHANNELS];
    for (unsigned tick = 0; tick < 2U; ++tick) {
        encoder_hal_sample(counts, robot.pwm);
        robot_step(&robot, counts);
    }
    CHECK(robot_enable(&robot));
    for (unsigned tick = 0; tick < 250U; ++tick) {
        if (tick % 10U == 0U) {
            CHECK(robot_target(&robot, 25.0f, -25.0f));
        }
        encoder_hal_sample(counts, robot.pwm);
        robot_step(&robot, counts);
        CHECK(robot.faults == 0U);
    }
    CHECK(fabsf(robot.motors[0].measured_rpm - 25.0f) < 4.0f);
    CHECK(fabsf(robot.motors[1].measured_rpm + 25.0f) < 4.0f);
    for (unsigned tick = 0; tick < MOTOR_TIMEOUT_TICKS; ++tick) {
        encoder_hal_sample(counts, robot.pwm);
        robot_step(&robot, counts);
    }
    CHECK(outputs_off(&robot));
    CHECK(robot.faults == (ROBOT_FAULT_LEFT | ROBOT_FAULT_RIGHT));
    return true;
}

static bool test_stall_direction_and_false_triggers(void)
{
    RobotSafety robot;
    robot_init(&robot, config);
    prime(&robot);
    CHECK(robot_enable(&robot));
    /* Allow a short startup with zero counts at low speed. */
    for (unsigned tick = 0; tick < 120U; ++tick) {
        if (tick % 10U == 0U) CHECK(robot_target(&robot, 5.0f, 0.0f));
        robot_step(&robot, zero);
        CHECK(robot.faults == 0U);
    }
    /* At a meaningful target, unchanged encoder counts plus sustained PWM
       is a latched stall/feedback-loss symptom. */
    for (unsigned tick = 0; tick < 90U && robot.faults == 0U; ++tick) {
        if (tick % 10U == 0U) CHECK(robot_target(&robot, 40.0f, 0.0f));
        robot_step(&robot, zero);
    }
    CHECK(robot.faults == ROBOT_FAULT_LEFT);
    CHECK(robot.motors[0].faults.flags == FAULT_STALL && outputs_off(&robot));
    CHECK(robot_reset(&robot) && !robot_target(&robot, 40.0f, 0.0f));
    CHECK(robot_enable(&robot) && outputs_off(&robot));
    uint16_t counts[ROBOT_CHANNELS] = {0U, 0U};
    for (unsigned tick = 0; tick < 115U && robot.faults == 0U; ++tick) {
        if (tick % 10U == 0U) CHECK(robot_target(&robot, 40.0f, 0.0f));
        counts[0] = (uint16_t)(counts[0] - 3U);
        robot_step(&robot, counts);
    }
    CHECK(robot.faults == ROBOT_FAULT_LEFT);
    CHECK(robot.motors[0].faults.flags == FAULT_DIRECTION && outputs_off(&robot));
    return true;
}

static bool test_low_speed_stall(void)
{
    RobotSafety robot;
    robot_init(&robot, config);
    prime(&robot);
    CHECK(robot_enable(&robot));
    uint16_t counts[ROBOT_CHANNELS] = {0U, 0U};
    /* The left wheel moves normally while the right encoder stays frozen. */
    for (unsigned tick = 0; tick < 200U && robot.faults == 0U; ++tick) {
        if (tick % 5U == 0U) CHECK(robot_target(&robot, 10.0f, -10.0f));
        counts[0] = (uint16_t)(counts[0] + 3U);
        robot_step(&robot, counts);
    }
    CHECK(robot.faults == ROBOT_FAULT_RIGHT && outputs_off(&robot));
    CHECK(robot.motors[1].faults.flags == FAULT_STALL && !robot_enable(&robot));
    CHECK(robot_reset(&robot) && robot_enable(&robot));
    /* Intermittent encoder edges interrupt the low-speed stall interval. */
    for (unsigned tick = 0; tick < 350U; ++tick) {
        if (tick % 5U == 0U) CHECK(robot_target(&robot, 5.0f, 0.0f));
        if (tick % 100U == 0U) ++counts[0];
        robot_step(&robot, counts);
        CHECK(robot.faults == 0U);
    }
    return true;
}

int main(void)
{
    return test_either_encoder_fault() && test_timeout_and_timing() &&
           test_atomic_target_and_disable() && test_uart_and_timer_math() &&
           test_synthetic_feedback() && test_stall_direction_and_false_triggers() &&
           test_low_speed_stall() ? 0 : 1;
}
