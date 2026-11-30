#include "encoder.h"

#include <math.h>

bool encoder_init(Encoder *encoder, uint16_t counts_per_rev, uint16_t max_delta_counts)
{
    *encoder = (Encoder){.counts_per_rev = counts_per_rev, .max_delta_counts = max_delta_counts};
    return counts_per_rev > 0 && max_delta_counts > 0 && max_delta_counts < 32768U;
}

bool encoder_sample(Encoder *encoder, uint16_t count, bool sample_ok, float dt_s, float *rpm)
{
    *rpm = 0.0f;
    if (!sample_ok || !isfinite(dt_s) || dt_s <= 0.0f || encoder->counts_per_rev == 0) {
        encoder->has_previous_count = false;
        return false;
    }
    if (!encoder->has_previous_count) {
        encoder->has_previous_count = true;
        encoder->previous_count = count;
        return false;
    }

    const uint16_t wrapped_delta = (uint16_t)(count - encoder->previous_count);
    const int32_t delta = wrapped_delta < 32768U ? wrapped_delta : (int32_t)wrapped_delta - 65536;
    const int32_t bound = encoder->max_delta_counts;
    encoder->previous_count = count;
    if (delta < -bound || delta > bound) {
        encoder->has_previous_count = false;
        return false;
    }
    const float speed = ((float)delta * 60.0f / (float)encoder->counts_per_rev) / dt_s;
    if (!isfinite(speed)) {
        encoder->has_previous_count = false;
        return false;
    }
    *rpm = speed;
    return true;
}
