#include "motor_control.h"
#include "motor_model.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
        return false; \
    } \
} while (0)

static const MotorConfig config = {
    .pid = {PID_MODE_PI, 0.035f, 0.24f, 0.001f, 0.06f},
    .counts_per_rev = 2048,
    .max_delta_counts = 50,
    .max_target_rpm = 80.0f,
    .reversal_rpm = 3.0f,
};

static bool ready(Motor *motor)
{
    CHECK(motor_init(motor, config));
    CHECK(!motor_enable(motor));
    CHECK(!motor_set_target(motor, 50.0f));
    CHECK(motor_step(motor, 0, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_step(motor, 0, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_enable(motor));
    return true;
}

static bool test_pid(void)
{
    Pid pid;
    float duty;
    CHECK(pid_init(&pid, config.pid));
    for (int tick = 0; tick < 500; ++tick) {
        CHECK(pid_step(&pid, 80.0f, 0.0f, MOTOR_DT_S, &duty));
        CHECK(duty == 1.0f && pid.integral == 0.0f);
    }
    CHECK(pid_step(&pid, 20.0f, 30.0f, MOTOR_DT_S, &duty));
    CHECK(duty == 0.0f && pid.integral == 0.0f);
    for (int tick = 0; tick < 10; ++tick) {
        CHECK(pid_step(&pid, 50.0f, 45.0f, MOTOR_DT_S, &duty));
    }
    CHECK(pid.integral > 0.0f);
    const float integral = pid.integral;
    CHECK(pid_step(&pid, 50.0f, 51.0f, MOTOR_DT_S, &duty));
    CHECK(pid.integral < integral && pid.integral >= 0.0f);

    PidConfig mode = config.pid;
    mode.mode = (PidMode) -1;
    CHECK(!pid_init(&pid, mode));
    mode.mode = (PidMode) 3;
    CHECK(!pid_init(&pid, mode));
    mode.mode = PID_MODE_P;
    CHECK(pid_init(&pid, mode));
    CHECK(pid_step(&pid, 50.0f, 45.0f, MOTOR_DT_S, &duty));
    CHECK(pid.integral == 0.0f && fabsf(duty - 0.175f) < 1e-6f);
    mode.mode = PID_MODE_PID;
    CHECK(pid_init(&pid, mode));
    CHECK(pid_step(&pid, 50.0f, 40.0f, MOTOR_DT_S, &duty));
    CHECK(pid_step(&pid, 50.0f, 41.0f, MOTOR_DT_S, &duty));
    CHECK(pid.derivative > 0.0f && pid.integral > 0.0f);
    pid_reset(&pid);
    CHECK(pid.integral == 0.0f && !pid.has_previous_sample);

    CHECK(!pid_step(&pid, 50.0f, NAN, MOTOR_DT_S, &duty) && duty == 0.0f);
    CHECK(!pid_step(&pid, 50.0f, INFINITY, MOTOR_DT_S, &duty) && duty == 0.0f);
    CHECK(!pid_step(&pid, 50.0f, 40.0f, 0.0f, &duty) && duty == 0.0f);
    return true;
}

static bool test_encoder(void)
{
    Encoder encoder;
    float rpm;
    CHECK(!encoder_init(&encoder, 0, 50));
    CHECK(!encoder_init(&encoder, 2048, 32768U));
    CHECK(encoder_init(&encoder, 2048, 50));
    CHECK(!encoder_sample(&encoder, 65530U, true, MOTOR_DT_S, &rpm));
    CHECK(encoder_sample(&encoder, 4, true, MOTOR_DT_S, &rpm));
    CHECK(fabsf(rpm - 29.296875f) < 1e-4f);
    CHECK(encoder_sample(&encoder, 65530U, true, MOTOR_DT_S, &rpm));
    CHECK(fabsf(rpm + 29.296875f) < 1e-4f);
    CHECK(!encoder_sample(&encoder, 200, true, MOTOR_DT_S, &rpm));
    CHECK(!encoder_sample(&encoder, 200, true, MOTOR_DT_S, &rpm));
    CHECK(encoder_sample(&encoder, 200, true, MOTOR_DT_S, &rpm));
    CHECK(rpm == 0.0f);
    CHECK(!encoder_sample(&encoder, 201, false, MOTOR_DT_S, &rpm));
    return true;
}

static bool test_state(void)
{
    Motor motor;
    CHECK(ready(&motor));
    CHECK(motor.state == MOTOR_ENABLED && motor.target_rpm == 0.0f);
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) > 0.0f);
    CHECK(motor_set_target(&motor, 0.0f) && motor.pwm == 0.0f);
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_set_target(&motor, 50.0f));
    motor_disable(&motor);
    CHECK(motor.state == MOTOR_DISABLED && motor.pwm == 0.0f);
    CHECK(motor_enable(&motor));
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) == 0.0f);
    return true;
}

static bool test_inputs(void)
{
    const float targets[] = {NAN, INFINITY, -INFINITY, 81.0f, -81.0f};
    const float periods[] = {0.0f, -0.01f, NAN, INFINITY, 0.011f};
    Motor motor;
    for (size_t i = 0; i < sizeof targets / sizeof targets[0]; ++i) {
        CHECK(ready(&motor));
        CHECK(motor_set_target(&motor, 50.0f));
        CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) > 0.0f);
        CHECK(!motor_set_target(&motor, targets[i]));
        CHECK(motor.state == MOTOR_FAULT && motor.faults.flags == FAULT_TARGET && motor.pwm == 0.0f);
    }
    for (size_t i = 0; i < sizeof periods / sizeof periods[0]; ++i) {
        CHECK(ready(&motor));
        CHECK(motor_set_target(&motor, 50.0f));
        CHECK(motor_step(&motor, 0, true, periods[i]) == 0.0f);
        CHECK(motor.state == MOTOR_FAULT && motor.faults.flags == FAULT_TIMING);
        CHECK(!motor_reset_fault(&motor));
    }
    MotorConfig invalid = config;
    invalid.pid.ki = NAN;
    CHECK(!motor_init(&motor, invalid));
    CHECK(motor.faults.flags == FAULT_CONFIG && motor.pwm == 0.0f);
    CHECK(!motor_reset_fault(&motor) && !motor_enable(&motor));
    return true;
}

static bool test_timeout(void)
{
    Motor motor;
    CHECK(ready(&motor));
    CHECK(motor_set_target(&motor, 50.0f));
    for (unsigned tick = 0; tick < MOTOR_TIMEOUT_TICKS; ++tick) {
        CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) > 0.0f);
    }
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor.faults.flags == FAULT_TIMEOUT && motor.state == MOTOR_FAULT);
    CHECK(!motor_set_target(&motor, 50.0f) && !motor_enable(&motor));
    CHECK(motor_reset_fault(&motor) && motor.state == MOTOR_DISABLED);
    CHECK(!motor_set_target(&motor, 50.0f));
    CHECK(motor_enable(&motor));
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) > 0.0f);
    return true;
}

static bool test_recovery(void)
{
    Motor motor;
    CHECK(ready(&motor));
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 0, true, MOTOR_DT_S) > 0.0f);
    CHECK(motor_step(&motor, 0, false, MOTOR_DT_S) == 0.0f);
    CHECK(motor.faults.flags == FAULT_ENCODER);
    CHECK(!motor_reset_fault(&motor));
    motor_disable(&motor);
    CHECK(motor.state == MOTOR_FAULT);
    CHECK(motor_step(&motor, 10, true, MOTOR_DT_S) == 0.0f);
    CHECK(!motor_reset_fault(&motor));
    CHECK(motor_step(&motor, 10, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor.state == MOTOR_FAULT && !motor_enable(&motor));
    CHECK(motor_reset_fault(&motor) && motor.state == MOTOR_DISABLED);
    CHECK(motor_enable(&motor));
    CHECK(motor_step(&motor, 10, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 200, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor.faults.flags == FAULT_ENCODER);
    return true;
}

static bool test_independent(void)
{
    Motor left, right;
    CHECK(ready(&left) && ready(&right));
    CHECK(motor_set_target(&left, 50.0f) && motor_set_target(&right, -30.0f));
    CHECK(motor_step(&left, 10, true, MOTOR_DT_S) > 0.0f);
    CHECK(motor_step(&right, 65530U, true, MOTOR_DT_S) < 0.0f);
    CHECK(motor_step(&left, 10, false, MOTOR_DT_S) == 0.0f);
    CHECK(motor_step(&right, 65524U, true, MOTOR_DT_S) < 0.0f);
    CHECK(left.state == MOTOR_FAULT && right.state == MOTOR_ENABLED);
    CHECK(left.target_rpm == 0.0f && right.target_rpm == -30.0f);
    return true;
}

static bool test_reversal(void)
{
    Motor motor;
    CHECK(ready(&motor));
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 10, true, MOTOR_DT_S) > 0.0f);
    CHECK(motor_set_target(&motor, -50.0f));
    CHECK(motor_step(&motor, 20, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_step(&motor, 24, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_step(&motor, 24, true, MOTOR_DT_S) < 0.0f);
    CHECK(motor_set_target(&motor, 50.0f));
    CHECK(motor_step(&motor, 24, true, MOTOR_DT_S) == 0.0f);
    CHECK(motor_step(&motor, 24, true, MOTOR_DT_S) > 0.0f);
    return true;
}

static bool test_model(void)
{
    MotorModel plant = {0};
    for (int tick = 0; tick < 100; ++tick) {
        motor_model_step(&plant, 0.5f, 0.0, 2048, 0.01);
    }
    CHECK(fabs(plant.rpm - 50.0 * (1.0 - exp(-4.0))) < 1e-10);
    for (int tick = 0; tick < 200; ++tick) {
        motor_model_step(&plant, 0.5f, 20.0, 2048, 0.01);
    }
    CHECK(fabs(plant.rpm - 30.0) < 0.01);
    motor_model_step(&plant, 0.0f, 0.0, 2048, 0.01);
    CHECK(plant.rpm < 30.0 && plant.rpm > 0.0);
    return true;
}

int main(int argc, char *argv[])
{
    static const struct { const char *name; bool (*run)(void); } tests[] = {
        {"pid", test_pid}, {"encoder", test_encoder}, {"state", test_state},
        {"inputs", test_inputs}, {"timeout", test_timeout}, {"recovery", test_recovery},
        {"independent", test_independent}, {"reversal", test_reversal}, {"model", test_model},
    };
    if (argc == 2) {
        for (size_t i = 0; i < sizeof tests / sizeof tests[0]; ++i) {
            if (strcmp(argv[1], tests[i].name) == 0) {
                return tests[i].run() ? 0 : 1;
            }
        }
    }
    fprintf(stderr, "Unknown test name\n");
    return 2;
}
