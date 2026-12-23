#include "command_uart.h"

#include <string.h>

static bool read_rpm(const char **text, int16_t *result)
{
    const char *cursor = *text;
    const bool negative = *cursor == '-';
    if (negative || *cursor == '+') {
        ++cursor;
    }
    if (*cursor < '0' || *cursor > '9') {   
        return false;
    }
    int value = 0;
    do {
        value = 10 * value + (*cursor++ - '0');
        if (value > 80) {
            return false;
        }
    } while (*cursor >= '0' && *cursor <= '9');
    *result = (int16_t)(negative ? -value : value);
    *text = cursor;
    return true;
}

static Command parse_line(const char *line)
{
    if (strcmp(line, "ENABLE") == 0) { return (Command){.kind = COMMAND_ENABLE}; }
    if (strcmp(line, "DISABLE") == 0) { return (Command){.kind = COMMAND_DISABLE}; }
    if (strcmp(line, "RESET") == 0) { return (Command){.kind = COMMAND_RESET}; }
    if (strcmp(line, "STATUS") == 0) { return (Command){.kind = COMMAND_STATUS}; }
    if (strcmp(line, "TIMING") == 0) { return (Command){.kind = COMMAND_TIMING}; }
    Command cmd = {.kind = COMMAND_INVALID};
    if (strncmp(line, "RPM ", 4) == 0) {
        const char *cursor = line + 4;
        if (read_rpm(&cursor, &cmd.left_rpm) && *cursor++ == ' ' &&
            read_rpm(&cursor, &cmd.right_rpm) && *cursor == '\0') {
            cmd.kind = COMMAND_RPM;
        }
    }
    return cmd;
}

Command command_uart_parse_byte(CommandParser *parser, uint8_t byte)
{
    if (byte == '\n' || byte == '\r') {
        parser->line[parser->length] = '\0';
        const Command cmd = parser->discard ? (Command){.kind = COMMAND_INVALID}
                            : parser->length > 0U ? parse_line(parser->line)
                            : (Command){.kind = COMMAND_NONE};
        parser->length = 0U;
        parser->discard = 0U;
        return cmd;
    }
    if (byte < 0x20U || byte > 0x7eU || parser->length >= COMMAND_LINE_CAPACITY - 1U) {
        command_uart_discard_line(parser);
    } else if (!parser->discard) {
        parser->line[parser->length++] = (char)byte;
    }
    return (Command){.kind = COMMAND_NONE};
}

void command_uart_discard_line(CommandParser *parser)
{
    parser->length = 0U;
    parser->discard = 1U;
}

#ifdef STM32C031xx
#include "board.h"

enum { RX_CAPACITY = 128, RX_MASK = RX_CAPACITY - 1 };
static uint8_t rx_bytes[RX_CAPACITY];
static volatile uint8_t rx_head;
static volatile uint8_t rx_tail;
static volatile bool rx_error;

void command_uart_init(void)
{
    RCC->APBENR1 |= RCC_APBENR1_USART2EN;
    (void)RCC->APBENR1;
    board_pin_af(GPIOA, 2U, 1U);  /* ST-LINK VCP TX */
    board_pin_af(GPIOA, 3U, 1U);  /* ST-LINK VCP RX */
    USART2->BRR = (BOARD_CLOCK_HZ + 57600U) / 115200U;
    USART2->CR3 = USART_CR3_EIE;
    USART2->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE_RXFNEIE;
    NVIC_SetPriority(USART2_IRQn, 0U);
    NVIC_EnableIRQ(USART2_IRQn);
}

void USART2_IRQHandler(void)
{
    const uint32_t status = USART2->ISR;
    if (status & (USART_ISR_ORE | USART_ISR_FE | USART_ISR_NE)) {
        rx_error = true;
        USART2->ICR = USART_ICR_ORECF | USART_ICR_FECF | USART_ICR_NECF;
    }
    if (status & USART_ISR_RXNE_RXFNE) {
        const uint8_t byte = (uint8_t)USART2->RDR;
        const uint8_t head = rx_head;
        const uint8_t next = (uint8_t)((head + 1U) & RX_MASK);
        if (next == rx_tail) {
            rx_error = true;
        } else if (!rx_error) {
            rx_bytes[head] = byte;
            __DMB();
            rx_head = next;
        }
    }
}

/* Read and error handling are called from the foreground only. */
int command_uart_read(void)
{
    const uint8_t tail = rx_tail;
    if (tail == rx_head) {
        return -1;
    }
    __DMB();
    const uint8_t byte = rx_bytes[tail];
    __DMB();
    rx_tail = (uint8_t)((tail + 1U) & RX_MASK);
    return (int)byte;
}

bool command_uart_take_error(void)
{
    const uint32_t key = board_lock();
    const bool error = rx_error;
    if (error) {
        rx_tail = rx_head;
        rx_error = false;
    }
    board_unlock(key);
    return error;
}

bool command_uart_write_byte(uint8_t byte)
{
    if (!(USART2->ISR & USART_ISR_TXE_TXFNF)) {
        return false;
    }
    USART2->TDR = byte;
    return true;
}
#endif
