#ifndef SMARTDRIVE_COMMAND_UART_H
#define SMARTDRIVE_COMMAND_UART_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { COMMAND_LINE_CAPACITY = 32 };

typedef enum {
    COMMAND_NONE, COMMAND_INVALID, COMMAND_ENABLE, COMMAND_DISABLE,
    COMMAND_RESET, COMMAND_RPM, COMMAND_STATUS, COMMAND_TIMING,
} CommandKind;

typedef struct {
    CommandKind kind;
    int16_t left_rpm;
    int16_t right_rpm;
} Command;

typedef struct {
    char line[COMMAND_LINE_CAPACITY];
    size_t length;
    uint8_t discard;
} CommandParser;

Command command_uart_parse_byte(CommandParser *parser, uint8_t byte);
void command_uart_discard_line(CommandParser *parser);

#ifdef STM32C031xx
void command_uart_init(void);
int command_uart_read(void);
bool command_uart_take_error(void);
bool command_uart_write_byte(uint8_t byte);
#endif

#endif
