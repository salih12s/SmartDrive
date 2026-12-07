#ifndef SMARTDRIVE_PROTOCOL_H
#define SMARTDRIVE_PROTOCOL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/* 115200 baud: one 36-byte frame takes 3.13 ms on an 8N1 UART. */
enum { SD_PROTOCOL_VERSION = 1, SD_FRAME_SIZE = 36, SD_PAYLOAD_SIZE = 24 };

typedef enum {
    SD_HELLO = 1, SD_HEARTBEAT = 2, SD_ENABLE = 3, SD_DISABLE = 4,
    SD_RESET = 5, SD_RPM = 6, SD_STATUS = 0x80
} SdPacketType;

typedef enum {
    SD_ACK_OK = 0, SD_ACK_REJECTED = 1, SD_ACK_SEQUENCE = 2,
    SD_ACK_SESSION = 3
} SdAck;

typedef struct {
    uint8_t type;
    uint16_t sequence;
    uint32_t session;
    uint8_t payload[SD_PAYLOAD_SIZE];
} SdPacket;

typedef struct {
    uint8_t bytes[SD_FRAME_SIZE];
    uint8_t length;
} SdParser;

typedef enum { SD_PARSE_NONE, SD_PARSE_FRAME, SD_PARSE_INVALID } SdParseResult;

typedef struct {
    uint16_t count_left;
    uint16_t count_right;
    int16_t rpm10_left;
    int16_t rpm10_right;
    int16_t pwm1000_left;
    int16_t pwm1000_right;
    uint16_t faults;
    uint16_t left_faults;
    uint16_t right_faults;
    uint8_t state;
    uint8_t ack;
    uint32_t tick;
} SdStatus;

uint16_t sd_crc16(const uint8_t *data, size_t size);
void sd_encode(const SdPacket *packet, uint8_t output[SD_FRAME_SIZE]);
bool sd_decode(const uint8_t input[SD_FRAME_SIZE], SdPacket *packet);
SdParseResult sd_parser_feed(SdParser *parser, uint8_t byte, SdPacket *packet);
void sd_status_pack(const SdStatus *status, uint8_t payload[SD_PAYLOAD_SIZE]);
void sd_status_unpack(const uint8_t payload[SD_PAYLOAD_SIZE], SdStatus *status);
uint16_t sd_get_u16(const uint8_t *data);
uint32_t sd_get_u32(const uint8_t *data);
void sd_put_u16(uint8_t *data, uint16_t value);
void sd_put_u32(uint8_t *data, uint32_t value);

#endif
