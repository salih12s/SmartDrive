#include "board.h"
#include "command_uart.h"
#include "control_timer.h"
#include "encoder_hal.h"
#include "motor_hal.h"
#include "protocol.h"

enum { REPLY_CAPACITY = 256 };
static RobotSafety robot;
static CommandParser parser;
static char reply[REPLY_CAPACITY];
static size_t reply_size;
static size_t reply_sent;
static SdParser binary_parser;
static bool binary_mode;
static uint32_t session_id;
static uint16_t expected_sequence;
static uint32_t last_binary_tick;
static uint32_t last_binary_byte_tick;

static void clock_init(void)
{
    /* 1 wait state before raising HCLK, then HSI48 with AHB/APB dividers /1. */
    FLASH->ACR = (FLASH->ACR & ~FLASH_ACR_LATENCY) | FLASH_ACR_LATENCY_0;
    while ((FLASH->ACR & FLASH_ACR_LATENCY) != FLASH_ACR_LATENCY_0) {}
    RCC->CR |= RCC_CR_HSION;
    while (!(RCC->CR & RCC_CR_HSIRDY)) {}
    RCC->CFGR &= ~(RCC_CFGR_SW | RCC_CFGR_HPRE | RCC_CFGR_PPRE);
    while (RCC->CFGR & RCC_CFGR_SWS) {}
    RCC->CR &= ~RCC_CR_HSIDIV;
    SystemCoreClock = BOARD_CLOCK_HZ;
}

static void watchdog_start(void)
{
#if !SMARTDRIVE_SYNTHETIC_ENCODER
    IWDG->KR = 0xccccU; /* Start and enable LSI. */
    IWDG->KR = 0x5555U; /* Unlock PR and RLR. */
    IWDG->PR = IWDG_PR_PR_1 | IWDG_PR_PR_0; /* /32 */
    IWDG->RLR = 199U; /* 200 ms at nominal 32 kHz LSI */
    while (IWDG->SR & (IWDG_SR_PVU | IWDG_SR_RVU)) {}
    IWDG->KR = 0xaaaaU;
#endif
}

static void watchdog_service(void)
{
#if !SMARTDRIVE_SYNTHETIC_ENCODER
    static uint32_t last_healthy_tick;
    const uint32_t key = board_lock();
    const ControlTiming timing = control_timer_status();
    board_unlock(key);
    if (timing.healthy && timing.healthy_ticks != last_healthy_tick) {
        last_healthy_tick = timing.healthy_ticks;
        IWDG->KR = 0xaaaaU;
    }
#endif
}

static void append(const char *text)
{
    while (*text != '\0' && reply_size < sizeof reply) {
        reply[reply_size++] = *text++;
    }
}

static void append_unsigned(uint32_t value)
{
    char digits[10];
    size_t count = 0U;
    do {
        digits[count++] = (char)('0' + value % 10U);
        value /= 10U;
    } while (value != 0U);
    while (count != 0U && reply_size < sizeof reply) {
        reply[reply_size++] = digits[--count];
    }
}

static void append_signed(const char *name, int32_t value)
{
    append(name);
    if (value < 0) {
        append("-");
    }
    append_unsigned(value < 0 ? 0U - (uint32_t)value : (uint32_t)value);
}

static void append_field(const char *name, uint32_t value)
{
    append(name);
    append_unsigned(value);
}

static void status_reply(void)
{
    const uint32_t key = board_lock();
    const RobotSafety snapshot = robot;
    const ControlTiming timing = control_timer_status();
    board_unlock(key);

#if SMARTDRIVE_SYNTHETIC_ENCODER
    append("STATUS enc=synthetic iwdg=off");
#else
    append("STATUS enc=timer iwdg=on");
#endif
    append_field(" armed=", (uint32_t)(snapshot.motors[0].state == MOTOR_ENABLED));
    append_field(" fault=", snapshot.faults);
    append_field(" lf=", snapshot.motors[0].faults.flags);
    append_field(" rf=", snapshot.motors[1].faults.flags);
    append_field(" ticks=", timing.ticks);
    append_field(" timeFault=", timing.faults);
    append_field(" min_us=", timing.min_period_cycles / (BOARD_CLOCK_HZ / 1000000U));
    append_field(" max_us=", timing.max_period_cycles / (BOARD_CLOCK_HZ / 1000000U));
    append_field(" work_us=", timing.max_work_cycles / (BOARD_CLOCK_HZ / 1000000U));
    append_signed(" rpm10L=", (int32_t)(10.0f * snapshot.motors[0].measured_rpm));
    append_signed(" rpm10R=", (int32_t)(10.0f * snapshot.motors[1].measured_rpm));
    append_signed(" pwm1000L=", (int32_t)(1000.0f * snapshot.pwm[0]));
    append_signed(" pwm1000R=", (int32_t)(1000.0f * snapshot.pwm[1]));
    append("\r\n");
}

static void timing_reply(void)
{
    const uint32_t key = board_lock();
    const ControlTimingFaults faults = control_timer_faults();
    board_unlock(key);

    append("TIMING");
    append_field(" period=", faults.period_faults);
    append_field(" budget=", faults.budget_faults);
    append_field(" pending=", faults.pending_faults);
    append_field(" missing=", faults.missing_faults);
    append_field(" lastTick=", faults.last_tick);
    append_field(" lastCycles=", faults.last_cycles);
    append_field(" lastFlags=", faults.last_flags);
    append("\r\n");
}

static void handle_command(Command command)
{
    if (binary_mode && command.kind != COMMAND_STATUS && command.kind != COMMAND_TIMING) {
        append("ERR protocol\r\n");
        return;
    }
    if (command.kind == COMMAND_STATUS) {
        status_reply();
        return;
    }
    if (command.kind == COMMAND_TIMING) {
        timing_reply();
        return;
    }
    if (command.kind == COMMAND_INVALID) {
        append("ERR command\r\n");
        return;
    }

    const uint32_t key = board_lock();
    const bool healthy = control_timer_status().healthy;
    bool accepted = true;
    switch (command.kind) {
    case COMMAND_ENABLE: accepted = healthy && robot_enable(&robot); break;
    case COMMAND_DISABLE: robot_disable(&robot); break;
    case COMMAND_RESET: accepted = healthy && robot_reset(&robot); break;
    case COMMAND_RPM:
        accepted = healthy && robot_target(&robot, (float)command.left_rpm, (float)command.right_rpm);
        break;
    default: accepted = false; break;
    }
    if (robot.faults != 0U || command.kind == COMMAND_DISABLE || command.kind == COMMAND_RESET) {
        motor_hal_stop();
    } else if (accepted && command.kind == COMMAND_RPM) {
        /* A zero target gates the affected channel immediately. */
        motor_hal_apply(robot.pwm);
    }
    board_unlock(key);
    append(accepted ? "OK\r\n" : "ERR state\r\n");
}

static void binary_status(const SdPacket *request, SdAck ack)
{
    SdStatus status = {0};
    const uint32_t key = board_lock();
    const RobotSafety snapshot = robot;
    const ControlTiming timing = control_timer_status();
    uint16_t counts[ROBOT_CHANNELS];
    control_timer_latest_counts(counts);
    board_unlock(key);
    status.count_left = counts[0];
    status.count_right = counts[1];
    status.rpm10_left = (int16_t)(10.0f * snapshot.motors[0].measured_rpm);
    status.rpm10_right = (int16_t)(10.0f * snapshot.motors[1].measured_rpm);
    status.pwm1000_left = (int16_t)(1000.0f * snapshot.pwm[0]);
    status.pwm1000_right = (int16_t)(1000.0f * snapshot.pwm[1]);
    status.faults = (uint16_t)snapshot.faults;
    status.left_faults = (uint16_t)snapshot.motors[0].faults.flags;
    status.right_faults = (uint16_t)snapshot.motors[1].faults.flags;
    status.state = status.faults != 0U ? 2U :
        snapshot.motors[0].state == MOTOR_ENABLED ? 1U : 0U;
    status.ack = (uint8_t)ack;
    status.tick = timing.ticks;
    SdPacket response = {.type = SD_STATUS, .sequence = request->sequence,
                         .session = session_id};
    sd_status_pack(&status, response.payload);
    sd_encode(&response, (uint8_t *)reply);
    reply_size = SD_FRAME_SIZE;
    reply_sent = 0U;
}

static void handle_binary(const SdPacket *request)
{
    SdAck ack = SD_ACK_OK;
    const uint32_t key = board_lock();
    const uint32_t tick = control_timer_status().ticks;
    const bool healthy = control_timer_status().healthy;
    if (request->type == SD_HELLO && request->session != 0U) {
        robot_disable(&robot);
        motor_hal_stop();
        binary_mode = true;
        session_id = request->session;
        expected_sequence = (uint16_t)(request->sequence + 1U);
        last_binary_tick = tick;
        parser = (CommandParser){0};
    } else if (!binary_mode || request->session != session_id) {
        ack = SD_ACK_SESSION;
    } else if (request->sequence != expected_sequence) {
        ack = SD_ACK_SEQUENCE;
    } else {
        expected_sequence = (uint16_t)(expected_sequence + 1U);
        last_binary_tick = tick;
        switch (request->type) {
        case SD_HEARTBEAT: break;
        case SD_ENABLE: ack = healthy && robot_enable(&robot) ? SD_ACK_OK : SD_ACK_REJECTED; break;
        case SD_DISABLE: robot_disable(&robot); motor_hal_stop(); break;
        case SD_RESET: ack = healthy && robot_reset(&robot) ? SD_ACK_OK : SD_ACK_REJECTED;
                       motor_hal_stop(); break;
        case SD_RPM: {
            const int16_t left = (int16_t)sd_get_u16(request->payload);
            const int16_t right = (int16_t)sd_get_u16(request->payload + 2);
            ack = healthy && left >= -800 && left <= 800 && right >= -800 && right <= 800 &&
                robot_target(&robot, (float)left / 10.0f, (float)right / 10.0f) ?
                SD_ACK_OK : SD_ACK_REJECTED;
            if (ack == SD_ACK_OK) {
                motor_hal_apply(robot.pwm);
            }
            break;
        }
        default: ack = SD_ACK_REJECTED; break;
        }
    }
    board_unlock(key);
    binary_status(request, ack);
}

static void link_watchdog(void)
{
    if (!binary_mode) {
        return;
    }
    const uint32_t key = board_lock();
    const uint32_t tick = control_timer_status().ticks;
    if ((uint32_t)(tick - last_binary_tick) > 30U &&
        robot.motors[0].state == MOTOR_ENABLED) {
        motor_hal_stop();
        robot_trip(&robot, ROBOT_FAULT_LINK);
    }
    board_unlock(key);
    if (binary_parser.length != 0U && (uint32_t)(tick - last_binary_byte_tick) > 5U) {
        binary_parser.length = 0U;
    }
}

static void service_uart(void)
{
    if (command_uart_take_error()) {
        const uint32_t key = board_lock();
        motor_hal_stop();
        robot_trip(&robot, ROBOT_FAULT_UART);
        board_unlock(key);
        command_uart_discard_line(&parser);
        binary_parser.length = 0U;
    }

    if (reply_sent < reply_size) {
        if (command_uart_write_byte((uint8_t)reply[reply_sent])) {
            ++reply_sent;
        }
        return;
    }

    reply_size = 0U;
    reply_sent = 0U;
    const int rx = command_uart_read();
    if (rx >= 0) {
        if (binary_parser.length != 0U || (uint8_t)rx == 0xa5U) {
            SdPacket packet;
            last_binary_byte_tick = control_timer_status().ticks;
            if (sd_parser_feed(&binary_parser, (uint8_t)rx, &packet) == SD_PARSE_FRAME) {
                handle_binary(&packet);
            }
        } else {
            const Command command = command_uart_parse_byte(&parser, (uint8_t)rx);
            if (command.kind != COMMAND_NONE) {
                handle_command(command);
            }
        }
    }
}

/* The SDK's default fault handler loops with outputs unchanged. Cut the gate first. */
void HardFault_Handler(void)
{
    __disable_irq();
    motor_hal_stop();
    for (;;) {}
}

/* Used by newlib initialization with the SDK startup and no hosted crt0. */
void _init(void) {}
void _fini(void) {}

int main(void)
{
    RCC->IOPENR |= RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN;
    (void)RCC->IOPENR;
    motor_hal_init(); /* EN low before performing clock setup. */
    clock_init();

    const MotorConfig config = {
        .pid = {PID_MODE_PI, 0.035f, 0.24f, 0.001f, 0.06f},
        .counts_per_rev = ENCODER_COUNTS_PER_REV,
        .max_delta_counts = 50U,
        .max_target_rpm = 80.0f,
        .reversal_rpm = 3.0f,
    };
    robot_init(&robot, config);
#if !SMARTDRIVE_SYNTHETIC_ENCODER
    if (RCC->CSR2 & RCC_CSR2_IWDGRSTF) {
        robot_trip(&robot, ROBOT_FAULT_WATCHDOG);
    }
    RCC->CSR2 |= RCC_CSR2_RMVF;
#endif
    encoder_hal_init();
    command_uart_init();
    watchdog_start();
    control_timer_start(&robot);
#if SMARTDRIVE_SYNTHETIC_ENCODER
    append("SMARTDRIVE synthetic-encoder iwdg-off\r\n");
#else
    append("SMARTDRIVE timer-encoder iwdg-on\r\n");
#endif

    for (;;) {
        control_timer_poll();
        link_watchdog();
        watchdog_service();
        service_uart();
    }
}
