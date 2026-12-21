#ifndef SMARTDRIVE_CONTROL_STM32_SYSTEM_HPP
#define SMARTDRIVE_CONTROL_STM32_SYSTEM_HPP

#include "smartdrive_control/stm32_system_safety.hpp"

#include <hardware_interface/system_interface.hpp>
#include <diagnostic_msgs/msg/diagnostic_array.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/trigger.hpp>

#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <memory>
#include <string>
#include <thread>
#include <vector>

extern "C" {
#include "protocol.h"
}

namespace smartdrive_control {

enum class RobotState : int {
  INITIALIZING, STANDBY, ENABLED, MOVING, STOPPED, FAULT, DISCONNECTED
};

class Stm32System final : public hardware_interface::SystemInterface {
public:
  ~Stm32System() override;
  hardware_interface::CallbackReturn on_init(
    const hardware_interface::HardwareComponentInterfaceParams & params) override;
  std::vector<hardware_interface::StateInterface> export_state_interfaces() override;
  std::vector<hardware_interface::CommandInterface> export_command_interfaces() override;
  hardware_interface::CallbackReturn on_configure(
    const rclcpp_lifecycle::State & previous_state) override;
  hardware_interface::CallbackReturn on_activate(
    const rclcpp_lifecycle::State & previous_state) override;
  hardware_interface::CallbackReturn on_deactivate(
    const rclcpp_lifecycle::State & previous_state) override;
  hardware_interface::return_type read(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;
  hardware_interface::return_type write(
    const rclcpp::Time & time, const rclcpp::Duration & period) override;

private:
  void io_loop();
  void publish_diagnostics();
  bool open_port();
  void drop_connection();
  void receive_byte(uint8_t byte);
  void process_status(const SdPacket & packet);
  void queue_packet(uint8_t type, int16_t left = 0, int16_t right = 0);
  void update_state(const SdStatus & status);
  void host_fault();
  static const char * state_name(RobotState state);

  std::string port_;
  int serial_fd_ = -1;  // Owned only by io_thread_.
  std::thread io_thread_;
  std::atomic<bool> running_{false};
  std::atomic<RobotState> state_{RobotState::INITIALIZING};
  Stm32CommandGuard command_guard_;
  std::atomic<bool> reset_request_{false};
  std::atomic<bool> zero_required_{true};
  std::atomic<bool> host_fault_{false};
  std::atomic<uint32_t> target_pair_{0};
  std::array<int, 2> encoder_sign_{{1, 1}};
  std::array<int, 2> command_sign_{{1, 1}};
  int counts_per_wheel_rev_ = 2048;
  std::array<double, 2> command_{{0.0, 0.0}};
  std::array<double, 2> position_{{0.0, 0.0}};
  std::array<double, 2> velocity_{{0.0, 0.0}};
  std::array<double, 4> passive_position_{{0.0, 0.0, 0.0, 0.0}};
  std::array<double, 4> passive_velocity_{{0.0, 0.0, 0.0, 0.0}};
  std::array<std::atomic<double>, 2> received_position_{};
  std::array<std::atomic<double>, 2> received_velocity_{};
  std::array<std::atomic<int>, 2> measured_rpm10_{};
  std::array<std::atomic<int>, 2> pwm1000_{};
  std::atomic<uint32_t> firmware_faults_{0};
  std::array<std::atomic<uint32_t>, 2> motor_faults_{};
  std::atomic<uint64_t> tx_frames_{0}, rx_frames_{0}, crc_errors_{0};
  std::atomic<uint64_t> sequence_errors_{0}, disconnects_{0}, timing_errors_{0};
  std::atomic<uint32_t> last_ack_{0};
  uint32_t consecutive_late_cycles_ = 0;

  SdParser parser_{};
  std::array<uint8_t, SD_FRAME_SIZE> tx_{};
  size_t tx_size_ = 0, tx_offset_ = 0;
  uint32_t session_ = 0;
  uint16_t sequence_ = 0, awaiting_sequence_ = 0;
  uint8_t awaiting_type_ = 0;
  bool linked_ = false, awaiting_ = false, counts_seeded_ = false, stopped_ = false;
  std::array<uint16_t, 2> previous_counts_{{0, 0}};
  std::array<double, 2> integrated_position_{{0.0, 0.0}};
  std::chrono::steady_clock::time_point sent_at_{};
  std::chrono::steady_clock::time_point last_status_at_{};
  std::chrono::steady_clock::time_point next_send_at_{};

  rclcpp::Publisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr diagnostics_;
  rclcpp::TimerBase::SharedPtr diagnostic_timer_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr enable_service_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr disable_service_;
  rclcpp::Service<std_srvs::srv::Trigger>::SharedPtr reset_service_;
};

}  // namespace smartdrive_control

#endif
