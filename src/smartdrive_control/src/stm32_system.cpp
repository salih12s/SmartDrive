#include "smartdrive_control/stm32_system.hpp"
#include "smartdrive_control/rpm_conversion.hpp"

#include <hardware_interface/types/hardware_interface_type_values.hpp>
#include <pluginlib/class_list_macros.hpp>

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstring>
#include <fcntl.h>
#include <poll.h>
#include <random>
#include <set>
#include <termios.h>
#include <unistd.h>

using namespace std::chrono_literals;

namespace smartdrive_control {
namespace {
constexpr double kPi = 3.14159265358979323846;
constexpr auto kReplyTimeout = 200ms;
constexpr auto kSendPeriod = 50ms;

int16_t as_signed(uint16_t value)
{
  return value < 32768U ? static_cast<int16_t>(value) :
    static_cast<int16_t>(static_cast<int32_t>(value) - 65536);
}

diagnostic_msgs::msg::KeyValue field(const std::string & key, const std::string & value)
{
  diagnostic_msgs::msg::KeyValue result;
  result.key = key;
  result.value = value;
  return result;
}
}  // namespace

Stm32System::~Stm32System()
{
  running_.store(false);
  if (io_thread_.joinable()) {
    io_thread_.join();
  }
}

hardware_interface::CallbackReturn Stm32System::on_init(
  const hardware_interface::HardwareComponentInterfaceParams & params)
{
  if (hardware_interface::SystemInterface::on_init(params) !=
      hardware_interface::CallbackReturn::SUCCESS) {
    return hardware_interface::CallbackReturn::ERROR;
  }
  const auto & info = get_hardware_info();
  const std::set<std::string> expected = {
    "left_wheel_joint", "right_wheel_joint", "front_caster_swivel_joint",
    "front_support_wheel_joint", "rear_caster_swivel_joint", "rear_support_wheel_joint"};
  std::set<std::string> actual;
  for (const auto & joint : info.joints) {
    actual.insert(joint.name);
  }
  if (actual != expected || info.joints.size() != expected.size()) {
    RCLCPP_ERROR(get_logger(), "RevF1 requires two drive and four passive joints");
    return hardware_interface::CallbackReturn::ERROR;
  }
  try {
    port_ = info.hardware_parameters.at("serial_port");
    counts_per_wheel_rev_ = std::stoi(info.hardware_parameters.at("counts_per_wheel_rev"));
    encoder_sign_[0] = std::stoi(info.hardware_parameters.at("left_encoder_sign"));
    encoder_sign_[1] = std::stoi(info.hardware_parameters.at("right_encoder_sign"));
    command_sign_[0] = std::stoi(info.hardware_parameters.at("left_command_sign"));
    command_sign_[1] = std::stoi(info.hardware_parameters.at("right_command_sign"));
  } catch (const std::exception & error) {
    RCLCPP_ERROR(get_logger(), "Invalid STM32 hardware parameter: %s", error.what());
    return hardware_interface::CallbackReturn::ERROR;
  }
  // The current STM32 image is compiled for 2048 quadrature counts per wheel rev.
  if (port_.empty() || counts_per_wheel_rev_ != 2048 ||
      std::abs(encoder_sign_[0]) != 1 || std::abs(encoder_sign_[1]) != 1 ||
      std::abs(command_sign_[0]) != 1 || std::abs(command_sign_[1]) != 1) {
    RCLCPP_ERROR(get_logger(), "Expected serial_port, 2048 counts/wheel rev, and signs +/-1");
    return hardware_interface::CallbackReturn::ERROR;
  }
  for (unsigned i = 0; i < 2; ++i) {
    received_position_[i].store(0.0);
    received_velocity_[i].store(0.0);
    measured_rpm10_[i].store(0);
    pwm1000_[i].store(0);
    motor_faults_[i].store(0);
  }
  return hardware_interface::CallbackReturn::SUCCESS;
}

std::vector<hardware_interface::StateInterface> Stm32System::export_state_interfaces()
{
  std::vector<hardware_interface::StateInterface> result;
  result.emplace_back("left_wheel_joint", hardware_interface::HW_IF_POSITION, &position_[0]);
  result.emplace_back("left_wheel_joint", hardware_interface::HW_IF_VELOCITY, &velocity_[0]);
  result.emplace_back("right_wheel_joint", hardware_interface::HW_IF_POSITION, &position_[1]);
  result.emplace_back("right_wheel_joint", hardware_interface::HW_IF_VELOCITY, &velocity_[1]);
  for (unsigned i = 0; i < 4; ++i) {
    static const char * names[] = {
      "front_caster_swivel_joint", "front_support_wheel_joint",
      "rear_caster_swivel_joint", "rear_support_wheel_joint"};
    result.emplace_back(names[i], hardware_interface::HW_IF_POSITION, &passive_position_[i]);
    result.emplace_back(names[i], hardware_interface::HW_IF_VELOCITY, &passive_velocity_[i]);
  }
  return result;
}

std::vector<hardware_interface::CommandInterface> Stm32System::export_command_interfaces()
{
  std::vector<hardware_interface::CommandInterface> result;
  result.emplace_back("left_wheel_joint", hardware_interface::HW_IF_VELOCITY, &command_[0]);
  result.emplace_back("right_wheel_joint", hardware_interface::HW_IF_VELOCITY, &command_[1]);
  return result;
}

hardware_interface::CallbackReturn Stm32System::on_configure(const rclcpp_lifecycle::State &)
{
  auto node = get_node();
  diagnostics_ = node->create_publisher<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics", rclcpp::QoS(10));
  diagnostic_timer_ = node->create_wall_timer(1s, [this] {publish_diagnostics();});
  using Trigger = std_srvs::srv::Trigger;
  enable_service_ = node->create_service<Trigger>(
    "/smartdrive/hardware/enable",
    [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> reply) {
      const auto state = state_.load();
      reply->success = running_.load() &&
        (state == RobotState::STANDBY || state == RobotState::STOPPED) &&
        !host_fault_.load() && firmware_faults_.load() == 0;
      if (reply->success) {
        target_pair_.store(0);
        zero_required_.store(true);
        reply->success = command_guard_.request_enable();
      }
      reply->message = reply->success ? "enable queued; send a fresh goal after zero command" :
        "link, fault, pending request, or state prevents enable";
    });
  disable_service_ = node->create_service<Trigger>(
    "/smartdrive/hardware/disable",
    [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> reply) {
      target_pair_.store(0);
      zero_required_.store(true);
      command_guard_.request_disable();
      reply->success = true;
      reply->message = "disable queued; firmware watchdog remains a backup";
    });
  reset_service_ = node->create_service<Trigger>(
    "/smartdrive/hardware/reset",
    [this](const std::shared_ptr<Trigger::Request>, std::shared_ptr<Trigger::Response> reply) {
      reply->success = state_.load() == RobotState::FAULT;
      reply->message = reply->success ? "reset queued; separate enable required" :
        "reset requires a connected fault state";
      if (reply->success) {
        target_pair_.store(0);
        zero_required_.store(true);
        host_fault_.store(false);
        reset_request_.store(true);
      }
    });
  state_.store(RobotState::STOPPED);
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn Stm32System::on_activate(const rclcpp_lifecycle::State &)
{
  command_guard_.clear();
  target_pair_.store(0);
  zero_required_.store(true);
  state_.store(RobotState::INITIALIZING);
  running_.store(true);
  io_thread_ = std::thread(&Stm32System::io_loop, this);
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::CallbackReturn Stm32System::on_deactivate(const rclcpp_lifecycle::State &)
{
  target_pair_.store(0);
  command_guard_.request_disable();
  std::this_thread::sleep_for(120ms);
  running_.store(false);
  if (io_thread_.joinable()) {
    io_thread_.join();
  }
  state_.store(RobotState::STOPPED);
  return hardware_interface::CallbackReturn::SUCCESS;
}

hardware_interface::return_type Stm32System::read(const rclcpp::Time &, const rclcpp::Duration &)
{
  for (unsigned i = 0; i < 2; ++i) {
    position_[i] = received_position_[i].load();
    velocity_[i] = state_.load() == RobotState::DISCONNECTED ?
      0.0 : received_velocity_[i].load();
  }
  return hardware_interface::return_type::OK;
}

void Stm32System::host_fault()
{
  host_fault_.store(true);
  target_pair_.store(0);
  command_guard_.request_disable();
  state_.store(RobotState::FAULT);
}

hardware_interface::return_type Stm32System::write(
  const rclcpp::Time &, const rclcpp::Duration & period)
{
  const auto now = std::chrono::steady_clock::now();
  if (period.seconds() > 0.05) {
    timing_errors_.fetch_add(1);
    if (++consecutive_late_cycles_ >= 3) {
      host_fault();
    }
  } else {
    consecutive_late_cycles_ = 0;
  }
  const auto rpm = to_firmware_rpm(command_[0], command_[1],
                                  command_sign_[0], command_sign_[1]);
  if (!rpm.valid) {
    host_fault();
    return hardware_interface::return_type::OK;
  }
  if (std::abs(command_[0]) < 1e-6 && std::abs(command_[1]) < 1e-6) {
    zero_required_.store(false);
  }
  const auto state = state_.load();
  if (zero_required_.load() || host_fault_.load() ||
      (state != RobotState::ENABLED && state != RobotState::MOVING)) {
    target_pair_.store(0);
  } else {
    target_pair_.store(static_cast<uint16_t>(rpm.left_rpm10) |
      (static_cast<uint32_t>(static_cast<uint16_t>(rpm.right_rpm10)) << 16));
  }
  command_guard_.record_write(now);
  return hardware_interface::return_type::OK;
}

bool Stm32System::open_port()
{
  const int fd = ::open(port_.c_str(), O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
  if (fd < 0) {
    return false;
  }
  termios options{};
  if (tcgetattr(fd, &options) != 0) {
    ::close(fd);
    return false;
  }
  cfmakeraw(&options);
  cfsetispeed(&options, B115200);
  cfsetospeed(&options, B115200);
  options.c_cflag |= CLOCAL | CREAD;
  options.c_cc[VMIN] = 0;
  options.c_cc[VTIME] = 0;
  if (tcsetattr(fd, TCSANOW, &options) != 0) {
    ::close(fd);
    return false;
  }
  tcflush(fd, TCIFLUSH);
  serial_fd_ = fd;
  const auto now = std::chrono::steady_clock::now();
  session_ = static_cast<uint32_t>(std::random_device{}()) ^
    static_cast<uint32_t>(now.time_since_epoch().count());
  if (session_ == 0) {
    session_ = 1;
  }
  sequence_ = 0;
  linked_ = false;
  awaiting_ = false;
  counts_seeded_ = false;
  stopped_ = false;
  parser_ = SdParser{};
  tx_size_ = tx_offset_ = 0;
  next_send_at_ = now;
  state_.store(RobotState::INITIALIZING);
  return true;
}

void Stm32System::drop_connection()
{
  if (serial_fd_ >= 0) {
    ::close(serial_fd_);
    serial_fd_ = -1;
  }
  disconnects_.fetch_add(1);
  linked_ = awaiting_ = false;
  tx_size_ = tx_offset_ = 0;
  target_pair_.store(0);
  command_guard_.clear();
  zero_required_.store(true);
  for (auto & velocity : received_velocity_) {
    velocity.store(0.0);
  }
  state_.store(RobotState::DISCONNECTED);
}

void Stm32System::queue_packet(uint8_t type, int16_t left, int16_t right)
{
  SdPacket request{};
  request.type = type;
  request.sequence = linked_ ? sequence_++ : 0U;
  request.session = session_;
  if (type == SD_RPM) {
    sd_put_u16(request.payload, static_cast<uint16_t>(left));
    sd_put_u16(request.payload + 2, static_cast<uint16_t>(right));
  }
  sd_encode(&request, tx_.data());
  tx_size_ = tx_.size();
  tx_offset_ = 0;
  awaiting_ = true;
  awaiting_sequence_ = request.sequence;
  awaiting_type_ = type;
  sent_at_ = std::chrono::steady_clock::now();
  next_send_at_ = sent_at_ + kSendPeriod;
  tx_frames_.fetch_add(1);
}

void Stm32System::update_state(const SdStatus & status)
{
  firmware_faults_.store(status.faults);
  motor_faults_[0].store(status.left_faults);
  motor_faults_[1].store(status.right_faults);
  measured_rpm10_[0].store(status.rpm10_left);
  measured_rpm10_[1].store(status.rpm10_right);
  pwm1000_[0].store(status.pwm1000_left);
  pwm1000_[1].store(status.pwm1000_right);
  if (status.faults != 0 || status.state == 2 || host_fault_.load()) {
    state_.store(RobotState::FAULT);
  } else if (status.state == 1) {
    state_.store(std::abs(status.rpm10_left) > 20 || std::abs(status.rpm10_right) > 20 ?
      RobotState::MOVING : RobotState::ENABLED);
  } else {
    state_.store(stopped_ ? RobotState::STOPPED : RobotState::STANDBY);
  }
}

void Stm32System::process_status(const SdPacket & packet)
{
  if (packet.type != SD_STATUS || packet.session != session_ || !awaiting_ ||
      packet.sequence != awaiting_sequence_) {
    sequence_errors_.fetch_add(1);
    return;
  }
  SdStatus status{};
  sd_status_unpack(packet.payload, &status);
  // A 10 ms encoder sample is bounded to 50 counts in the STM32 firmware
  // (about 146.5 wheel RPM at 2048 counts/revolution). Reject impossible data.
  if (std::abs(static_cast<int>(status.rpm10_left)) > 1500 ||
      std::abs(static_cast<int>(status.rpm10_right)) > 1500) {
    awaiting_ = false;
    host_fault();
    return;
  }
  last_ack_.store(status.ack);
  last_status_at_ = std::chrono::steady_clock::now();
  rx_frames_.fetch_add(1);
  awaiting_ = false;
  if (status.ack == SD_ACK_SEQUENCE || status.ack == SD_ACK_SESSION) {
    sequence_errors_.fetch_add(1);
    drop_connection();
    return;
  }
  if (!linked_) {
    if (awaiting_type_ != SD_HELLO || status.ack != SD_ACK_OK) {
      drop_connection();
      return;
    }
    linked_ = true;
    sequence_ = 1;
    target_pair_.store(0);
    zero_required_.store(true);
  }
  if (awaiting_type_ == SD_DISABLE && status.ack == SD_ACK_OK) {
    stopped_ = true;
  }
  if (awaiting_type_ == SD_ENABLE && status.ack == SD_ACK_OK) {
    stopped_ = false;
  }
  if (awaiting_type_ == SD_RESET && status.ack == SD_ACK_OK) {
    stopped_ = true;
  }
  const std::array<uint16_t, 2> counts{{status.count_left, status.count_right}};
  const std::array<int, 2> rpm10{{status.rpm10_left, status.rpm10_right}};
  if (counts_seeded_) {
    for (unsigned i = 0; i < 2; ++i) {
      const int delta = as_signed(static_cast<uint16_t>(counts[i] - previous_counts_[i]));
      if (std::abs(delta) > 1000) {
        host_fault();
        break;
      }
      integrated_position_[i] += encoder_sign_[i] * delta * 2.0 * kPi /
        counts_per_wheel_rev_;
    }
  }
  previous_counts_ = counts;
  counts_seeded_ = true;
  for (unsigned i = 0; i < 2; ++i) {
    received_position_[i].store(integrated_position_[i]);
    received_velocity_[i].store(encoder_sign_[i] * rpm10[i] * 2.0 * kPi / 600.0);
  }
  update_state(status);
}

void Stm32System::receive_byte(uint8_t byte)
{
  SdPacket packet{};
  const auto result = sd_parser_feed(&parser_, byte, &packet);
  if (result == SD_PARSE_INVALID) {
    crc_errors_.fetch_add(1);
  } else if (result == SD_PARSE_FRAME) {
    process_status(packet);
  }
}

void Stm32System::io_loop()
{
  auto retry_at = std::chrono::steady_clock::now();
  while (running_.load()) {
    const auto now = std::chrono::steady_clock::now();
    if (serial_fd_ < 0) {
      if (now >= retry_at && !open_port()) {
        state_.store(RobotState::DISCONNECTED);
        retry_at = now + 200ms;
      }
      if (serial_fd_ < 0) {
        std::this_thread::sleep_for(10ms);
        continue;
      }
    }
    if (awaiting_ && now - sent_at_ > kReplyTimeout) {
      drop_connection();
      retry_at = now + 200ms;
      continue;
    }
    if (!awaiting_ && now >= next_send_at_) {
      using Action = Stm32CommandGuard::Action;
      const auto state = state_.load();
      const bool armed = state == RobotState::ENABLED || state == RobotState::MOVING;
      const auto action = linked_ ? command_guard_.next(now, armed) : Action::HEARTBEAT;
      if (!linked_) {
        queue_packet(SD_HELLO);
      } else if (action == Action::TIMEOUT) {
        timing_errors_.fetch_add(1);
        host_fault();
        continue;  // Send the queued disable immediately, without an intervening RPM.
      } else if (action == Action::DISABLE) {
        target_pair_.store(0);
        queue_packet(SD_DISABLE);
      } else if (reset_request_.exchange(false)) {
        queue_packet(SD_RESET);
      } else if (action == Action::ENABLE && !host_fault_.load() && firmware_faults_.load() == 0) {
        queue_packet(SD_ENABLE);
      } else if (action == Action::RPM && !host_fault_.load()) {
        const uint32_t pair = target_pair_.load();
        queue_packet(SD_RPM, as_signed(static_cast<uint16_t>(pair)),
          as_signed(static_cast<uint16_t>(pair >> 16)));
      } else {
        queue_packet(SD_HEARTBEAT);
      }
    }
    pollfd descriptor{serial_fd_, static_cast<short>(POLLIN | (tx_size_ ? POLLOUT : 0)), 0};
    const int ready = ::poll(&descriptor, 1, 10);
    if (ready < 0 && errno != EINTR) {
      drop_connection();
      retry_at = now + 200ms;
      continue;
    }
    if (descriptor.revents & (POLLERR | POLLHUP | POLLNVAL)) {
      drop_connection();
      retry_at = now + 200ms;
      continue;
    }
    if (descriptor.revents & POLLIN) {
      uint8_t bytes[128];
      const ssize_t count = ::read(serial_fd_, bytes, sizeof bytes);
      if (count > 0) {
        for (ssize_t i = 0; i < count; ++i) {
          receive_byte(bytes[i]);
          if (serial_fd_ < 0) {
            break;
          }
        }
      } else if (count == 0 || (count < 0 && errno != EAGAIN && errno != EINTR)) {
        drop_connection();
        retry_at = now + 200ms;
        continue;
      }
    }
    if (serial_fd_ >= 0 && tx_size_ && (descriptor.revents & POLLOUT)) {
      const ssize_t count = ::write(serial_fd_, tx_.data() + tx_offset_, tx_size_ - tx_offset_);
      if (count > 0) {
        tx_offset_ += static_cast<size_t>(count);
        if (tx_offset_ == tx_size_) {
          tx_offset_ = tx_size_ = 0;
        }
      } else if (count < 0 && errno != EAGAIN && errno != EINTR) {
        drop_connection();
        retry_at = now + 200ms;
      }
    }
  }
  if (serial_fd_ >= 0) {
    ::close(serial_fd_);
    serial_fd_ = -1;
  }
}

const char * Stm32System::state_name(RobotState state)
{
  switch (state) {
    case RobotState::INITIALIZING: return "INITIALIZING";
    case RobotState::STANDBY: return "STANDBY";
    case RobotState::ENABLED: return "ENABLED";
    case RobotState::MOVING: return "MOVING";
    case RobotState::STOPPED: return "STOPPED";
    case RobotState::FAULT: return "FAULT";
    case RobotState::DISCONNECTED: return "DISCONNECTED";
  }
  return "INVALID";
}

void Stm32System::publish_diagnostics()
{
  diagnostic_msgs::msg::DiagnosticArray message;
  message.header.stamp = get_node()->now();
  diagnostic_msgs::msg::DiagnosticStatus status;
  const auto state = state_.load();
  status.name = "smartdrive/stm32";
  status.hardware_id = port_;
  status.message = state_name(state);
  status.level = state == RobotState::FAULT || state == RobotState::DISCONNECTED ?
    diagnostic_msgs::msg::DiagnosticStatus::ERROR :
    state == RobotState::INITIALIZING ? diagnostic_msgs::msg::DiagnosticStatus::WARN :
    diagnostic_msgs::msg::DiagnosticStatus::OK;
  const uint32_t pair = target_pair_.load();
  status.values = {
    field("connection", state == RobotState::DISCONNECTED ? "lost" : "connected"),
    field("target_left_rpm", std::to_string(as_signed(static_cast<uint16_t>(pair)) / 10.0)),
    field("target_right_rpm", std::to_string(as_signed(static_cast<uint16_t>(pair >> 16)) / 10.0)),
    field("measured_left_rpm", std::to_string(measured_rpm10_[0].load() / 10.0)),
    field("measured_right_rpm", std::to_string(measured_rpm10_[1].load() / 10.0)),
    field("pwm1000_left", std::to_string(pwm1000_[0].load())),
    field("pwm1000_right", std::to_string(pwm1000_[1].load())),
    field("firmware_faults", std::to_string(firmware_faults_.load())),
    field("left_motor_faults", std::to_string(motor_faults_[0].load())),
    field("right_motor_faults", std::to_string(motor_faults_[1].load())),
    field("last_ack", std::to_string(last_ack_.load())),
    field("tx_frames", std::to_string(tx_frames_.load())),
    field("rx_frames", std::to_string(rx_frames_.load())),
    field("crc_errors", std::to_string(crc_errors_.load())),
    field("sequence_errors", std::to_string(sequence_errors_.load())),
    field("disconnects", std::to_string(disconnects_.load())),
    field("timing_errors", std::to_string(timing_errors_.load())),
    field("passive_caster_feedback", "unmeasured; zero state placeholder")};
  message.status.push_back(std::move(status));
  diagnostics_->publish(message);
}
}  // namespace smartdrive_control

PLUGINLIB_EXPORT_CLASS(smartdrive_control::Stm32System, hardware_interface::SystemInterface)
