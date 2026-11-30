#ifndef SMARTDRIVE_ENCODER_H
#define SMARTDRIVE_ENCODER_H

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint16_t counts_per_rev;
    uint16_t max_delta_counts;
    uint16_t previous_count;
    bool has_previous_count;
} Encoder;

bool encoder_init(Encoder *encoder, uint16_t counts_per_rev, uint16_t max_delta_counts);
/* A bad reading drops the baseline. A new valid pair is needed to report speed again. */
bool encoder_sample(Encoder *encoder, uint16_t count, bool sample_ok, float dt_s, float *rpm);

#endif
