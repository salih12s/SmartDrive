#include "protocol.h"

#include <assert.h>
#include <string.h>

int main(void)
{
    static const uint8_t vector[] = "123456789";
    assert(sd_crc16(vector, 9U) == 0x29b1U);
    SdPacket request = {.type = SD_RPM, .sequence = 65535U, .session = 0x12345678U};
    sd_put_u16(request.payload, (uint16_t)-800);
    sd_put_u16(request.payload + 2, 800U);
    uint8_t wire[SD_FRAME_SIZE];
    sd_encode(&request, wire);
    SdPacket decoded = {0};
    assert(sd_decode(wire, &decoded));
    assert(decoded.type == SD_RPM && decoded.sequence == 65535U);
    assert(decoded.session == 0x12345678U);
    assert((int16_t)sd_get_u16(decoded.payload) == -800);
    assert(sd_get_u16(decoded.payload + 2) == 800U);
    SdParser parser = {0};
    for (unsigned i = 0U; i < SD_FRAME_SIZE - 1U; ++i) {
        assert(sd_parser_feed(&parser, wire[i], &decoded) == SD_PARSE_NONE);
    }
    assert(sd_parser_feed(&parser, wire[SD_FRAME_SIZE - 1U], &decoded) == SD_PARSE_FRAME);
    wire[12] ^= 1U;
    assert(!sd_decode(wire, &decoded));
    for (unsigned i = 0U; i < SD_FRAME_SIZE - 1U; ++i) {
        assert(sd_parser_feed(&parser, wire[i], &decoded) == SD_PARSE_NONE);
    }
    assert(sd_parser_feed(&parser, wire[SD_FRAME_SIZE - 1U], &decoded) == SD_PARSE_INVALID);
    sd_encode(&request, wire);
    for (unsigned i = 0U; i < SD_FRAME_SIZE - 1U; ++i) {
        assert(sd_parser_feed(&parser, wire[i], &decoded) == SD_PARSE_NONE);
    }
    assert(sd_parser_feed(&parser, wire[SD_FRAME_SIZE - 1U], &decoded) == SD_PARSE_FRAME);
    SdStatus input = {.count_left = 65530U, .count_right = 5U,
                      .rpm10_left = -800, .rpm10_right = 800,
                      .pwm1000_left = -950, .pwm1000_right = 950,
                      .faults = 3U, .left_faults = 64U, .right_faults = 128U,
                      .state = 2U, .ack = SD_ACK_REJECTED, .tick = 0x12345678U};
    uint8_t payload[SD_PAYLOAD_SIZE] = {0};
    SdStatus output = {0};
    sd_status_pack(&input, payload);
    sd_status_unpack(payload, &output);
    assert(memcmp(&input, &output, sizeof input) == 0);
    return 0;
}
