#include "motor_control.h"
#include "motor_model.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>

typedef enum {
    STEP_LOAD, MODES, REVERSE, SATURATION, ENCODER_FAULT, TIMEOUT
} Experiment;

typedef struct {
    const char *name;
    PidMode mode;
    bool open_loop;
} ChannelConfig;

typedef struct {
    ChannelConfig config;
    Motor controller;
    MotorModel plant;
    float pwm;
} Channel;

typedef struct {
    const char *name;
    Experiment experiment;
    int ticks;
    size_t channel_count;
    ChannelConfig channels[3];
} Scenario;

static const Scenario scenarios[] = {
    {"step_load", STEP_LOAD, 700, 2, {{"open", PID_MODE_P, true}, {"pi", PID_MODE_PI, false}}},
    {"modes", MODES, 700, 3, {{"p", PID_MODE_P, false}, {"pi", PID_MODE_PI, false},
                              {"pid", PID_MODE_PID, false}}},
    {"reverse", REVERSE, 700, 2, {{"left", PID_MODE_PI, false}, {"right", PID_MODE_PI, false}}},
    {"saturation", SATURATION, 700, 1, {{"pi", PID_MODE_PI, false}}},
    {"encoder_fault", ENCODER_FAULT, 600, 1, {{"pi", PID_MODE_PI, false}}},
    {"timeout", TIMEOUT, 600, 1, {{"pi", PID_MODE_PI, false}}},
};

static MotorConfig channel_motor_config(PidMode mode)
{
    return (MotorConfig){
        .pid = {mode, 0.035f, 0.24f, 0.001f, 0.06f},
        .counts_per_rev = 2048,
        .max_delta_counts = 50,
        .max_target_rpm = 80.0f,
        .reversal_rpm = 3.0f,
    };
}

static float scenario_reference(Experiment experiment, size_t channel, int tick)
{
    if (tick < 50 || tick >= 550) {
        return 0.0f;
    }
    switch (experiment) {
    case REVERSE:
        return channel == 1 ? -40.0f : (tick < 250 ? 50.0f : -50.0f);
    case SATURATION:
        return tick < 400 ? 80.0f : 30.0f;
    default:
        return 50.0f;
    }
}

static const char *apply_operator_action(Experiment experiment, Motor *motor, int tick)
{
    if (tick == 10) {
        return motor_enable(motor) ? "enable" : "enable_rejected";
    }
    if (experiment == ENCODER_FAULT || experiment == TIMEOUT) {
        if (tick == 201 && experiment == ENCODER_FAULT) {
            return motor_reset_fault(motor) ? "reset" : "reset_rejected";
        }
        if (tick == 260) {
            return motor_enable(motor) ? "enable" : "enable_rejected";
        }
        if (tick == 300) {
            return motor_reset_fault(motor) ? "reset" : "reset_rejected";
        }
        if (tick == 310) {
            return motor_set_target(motor, 50.0f) ? "command" : "command_rejected";
        }
        if (tick == 340) {
            return motor_enable(motor) ? "enable" : "enable_rejected";
        }
    }
    return "";
}

static bool should_send(Experiment experiment, int tick)
{
    if (tick < 50 || tick % 10 != 0) {
        return false;
    }
    if (experiment == TIMEOUT || experiment == ENCODER_FAULT) {
        return tick < 200 || tick >= 370;
    }
    return true;
}

static void run_tick(FILE *csv, Channel *channel, Experiment experiment, size_t index, int tick)
{
    Motor *motor = &channel->controller;
    double load_rpm = 0.0;
    /* Advance the interval ending at this sample using the previous tick's inputs. */
    const int previous_tick = tick - 1;
    if (experiment == STEP_LOAD && previous_tick >= 300) {
        load_rpm = 20.0;
    } else if (experiment == SATURATION && previous_tick >= 50 && previous_tick < 400) {
        load_rpm = 45.0;
    }
    if (tick > 0) {
        motor_model_step(&channel->plant, channel->pwm, load_rpm, motor->config.counts_per_rev, MOTOR_DT_S);
    }

    const float reference = scenario_reference(experiment, index, tick);
    const char *event = apply_operator_action(experiment, motor, tick);
    if (should_send(experiment, tick)) {
        event = motor_set_target(motor, reference) ? "command" : "command_rejected";
    }
    const bool encoder_ok = experiment != ENCODER_FAULT || tick < 200 || tick >= 225;
    channel->pwm = motor_step(motor, channel->plant.count, encoder_ok, MOTOR_DT_S);
    if (channel->config.open_loop) {
        channel->pwm = motor->state == MOTOR_ENABLED ? motor->target_rpm / 100.0f : 0.0f;
    }

    fprintf(csv, "%.2f,%s,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%s,%u,%d,%s\n",
            (double)tick / 100.0, channel->config.name, (double)reference, (double)motor->target_rpm,
            (double)motor->measured_rpm, channel->plant.rpm, (double)channel->pwm,
            (double)(motor->target_rpm - motor->measured_rpm), motor_state_name(motor->state),
            (unsigned)motor->faults.flags, (int)motor->feedback_ok, event);
}

static bool run_scenario(const char *directory, const Scenario *scenario)
{
    Channel channels[3] = {0};
    for (size_t index = 0; index < scenario->channel_count; ++index) {
        Channel *channel = &channels[index];
        channel->config = scenario->channels[index];
        channel->plant.count = 65530U;
        if (!motor_init(&channel->controller, channel_motor_config(channel->config.mode))) {
            return false;
        }
    }

    char path[1024];
    const int length = snprintf(path, sizeof path, "%s/%s.csv", directory, scenario->name);
    if (length < 0 || (size_t)length >= sizeof path) {
        fprintf(stderr, "Output path is too long\n");
        return false;
    }
    FILE *csv = fopen(path, "w");
    if (!csv) {
        fprintf(stderr, "%s: %s\n", path, strerror(errno));
        return false;
    }
    fputs("time_s,channel,reference_rpm,target_rpm,measured_rpm,model_rpm,pwm,error_rpm,state,fault_flags,feedback_valid,event\n", csv);
    for (int tick = 0; tick < scenario->ticks; ++tick) {
        for (size_t index = 0; index < scenario->channel_count; ++index) {
            run_tick(csv, &channels[index], scenario->experiment, index, tick);
        }
    }
    const bool write_ok = !ferror(csv);
    const int close_result = fclose(csv);
    if (!write_ok || close_result != 0) {
        fprintf(stderr, "Could not write %s\n", path);
        return false;
    }
    return true;
}

int main(int argc, char *argv[])
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s EXISTING_OUTPUT_DIRECTORY\n", argv[0]);
        return 2;
    }
    for (size_t index = 0; index < sizeof scenarios / sizeof scenarios[0]; ++index) {
        if (!run_scenario(argv[1], &scenarios[index])) {
            return 1;
        }
    }
    return 0;
}
