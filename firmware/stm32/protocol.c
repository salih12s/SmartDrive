#include "protocol.h"

#include <string.h>

enum { SYNC0 = 0xa5, SYNC1 = 0x5a };

uint16_t sd_get_u16(const uint8_t *data)
{
    return (uint16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
}

uint32_t sd_get_u32(const uint8_t *data)
{
    return (uint32_t)data[0] | ((uint32_t)data[1] << 8) |
           ((uint32_t)data[2] << 16) | ((uint32_t)data[3] << 24);
}

void sd_put_u16(uint8_t *data, uint16_t value)
{
    data[0] = (uint8_t)value;
    data[1] = (uint8_t)(value >> 8);
}

void sd_put_u32(uint8_t *data, uint32_t value)
{
    for (unsigned i = 0; i < 4U; ++i) {
        data[i] = (uint8_t)(value >> (8U * i));
    }
}

uint16_t sd_crc16(const uint8_t *data, size_t size)
{
    uint16_t crc = 0xffffU;
    for (size_t i = 0; i < size; ++i) {
        crc = (uint16_t)(crc ^ ((uint16_t)data[i] << 8));
        for (unsigned bit = 0; bit < 8U; ++bit) {
            crc = (uint16_t)(((uint32_t)crc << 1) ^
                             ((crc & 0x8000U) ? 0x1021U : 0U));
        }
    }
    return crc;
}

void sd_encode(const SdPacket *packet, uint8_t output[SD_FRAME_SIZE])
{
    output[0] = SYNC0;
    output[1] = SYNC1;
    output[2] = SD_PROTOCOL_VERSION;
    output[3] = packet->type;
    sd_put_u16(output + 4, packet->sequence);
    sd_put_u32(output + 6, packet->session);
    memcpy(output + 10, packet->payload, SD_PAYLOAD_SIZE);
    sd_put_u16(output + SD_FRAME_SIZE - 2,
               sd_crc16(output, SD_FRAME_SIZE - 2));
}

bool sd_decode(const uint8_t input[SD_FRAME_SIZE], SdPacket *packet)
{
    if (input[0] != SYNC0 || input[1] != SYNC1 ||
        input[2] != SD_PROTOCOL_VERSION ||
        sd_get_u16(input + SD_FRAME_SIZE - 2) != sd_crc16(input, SD_FRAME_SIZE - 2)) {
        return false;
    }
    packet->type = input[3];
    packet->sequence = sd_get_u16(input + 4);
    packet->session = sd_get_u32(input + 6);
    memcpy(packet->payload, input + 10, SD_PAYLOAD_SIZE);
    return true;
}

SdParseResult sd_parser_feed(SdParser *parser, uint8_t byte, SdPacket *packet)
{
    if (parser->length == 0U) {
        if (byte == SYNC0) {
            parser->bytes[0] = byte;
            parser->length = 1U;
        }
        return SD_PARSE_NONE;
    }
    if (parser->length == 1U) {
        if (byte == SYNC1) {
            parser->bytes[1] = byte;
            parser->length = 2U;
        } else if (byte != SYNC0) {
            parser->length = 0U;
        }
        return SD_PARSE_NONE;
    }
    parser->bytes[parser->length++] = byte;
    if (parser->length < SD_FRAME_SIZE) {
        return SD_PARSE_NONE;
    }
    const bool valid = sd_decode(parser->bytes, packet);
    parser->length = 0U;
    if (valid) {
        return SD_PARSE_FRAME;
    }
    /* Resync on a marker within a corrupt frame, including a truncated packet. */
    for (unsigned i = 1U; i + 1U < SD_FRAME_SIZE; ++i) {
        if (parser->bytes[i] == SYNC0 && parser->bytes[i + 1U] == SYNC1) {
            parser->length = (uint8_t)(SD_FRAME_SIZE - i);
            memmove(parser->bytes, parser->bytes + i, parser->length);
            break;
        }
    }
    if (parser->length == 0U && parser->bytes[SD_FRAME_SIZE - 1U] == SYNC0) {
        parser->bytes[0] = SYNC0;
        parser->length = 1U;
    }
    return SD_PARSE_INVALID;
}

void sd_status_pack(const SdStatus *status, uint8_t payload[SD_PAYLOAD_SIZE])
{
    sd_put_u16(payload, status->count_left);
    sd_put_u16(payload + 2, status->count_right);
    sd_put_u16(payload + 4, (uint16_t)status->rpm10_left);
    sd_put_u16(payload + 6, (uint16_t)status->rpm10_right);
    sd_put_u16(payload + 8, (uint16_t)status->pwm1000_left);
    sd_put_u16(payload + 10, (uint16_t)status->pwm1000_right);
    sd_put_u16(payload + 12, status->faults);
    sd_put_u16(payload + 14, status->left_faults);
    sd_put_u16(payload + 16, status->right_faults);
    payload[18] = status->state;
    payload[19] = status->ack;
    sd_put_u32(payload + 20, status->tick);
}

void sd_status_unpack(const uint8_t payload[SD_PAYLOAD_SIZE], SdStatus *status)
{
    status->count_left = sd_get_u16(payload);
    status->count_right = sd_get_u16(payload + 2);
    status->rpm10_left = (int16_t)sd_get_u16(payload + 4);
    status->rpm10_right = (int16_t)sd_get_u16(payload + 6);
    status->pwm1000_left = (int16_t)sd_get_u16(payload + 8);
    status->pwm1000_right = (int16_t)sd_get_u16(payload + 10);
    status->faults = sd_get_u16(payload + 12);
    status->left_faults = sd_get_u16(payload + 14);
    status->right_faults = sd_get_u16(payload + 16);
    status->state = payload[18];
    status->ack = payload[19];
    status->tick = sd_get_u32(payload + 20);
}
