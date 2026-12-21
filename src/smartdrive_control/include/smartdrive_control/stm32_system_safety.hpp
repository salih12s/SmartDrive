#ifndef SMARTDRIVE_CONTROL_STM32_SYSTEM_SAFETY_HPP
#define SMARTDRIVE_CONTROL_STM32_SYSTEM_SAFETY_HPP

#include <atomic>
#include <chrono>

namespace smartdrive_control {

// The serial thread runs independently of the 100 Hz controller. Only a
// completed controller write may renew permission to send wheel commands.
class Stm32CommandGuard {
public:
  using Clock = std::chrono::steady_clock;
  enum class Action { HEARTBEAT, ENABLE, DISABLE, RPM, TIMEOUT };
  static constexpr auto kWriteTimeout = std::chrono::milliseconds(150);

  void clear()
  {
    pending_.store(Request::NONE);
    last_write_.store(Clock::duration::min().count());
  }

  void record_write(Clock::time_point now)
  {
    last_write_.store(now.time_since_epoch().count());
  }

  bool request_enable()
  {
    auto expected = Request::NONE;
    return pending_.compare_exchange_strong(expected, Request::ENABLE);
  }

  // A stop supersedes a pending enable and cannot be overwritten by one.
  void request_disable() { pending_.store(Request::DISABLE); }

  Action next(Clock::time_point now, bool armed)
  {
    const auto request = pending_.exchange(Request::NONE);
    if (request == Request::DISABLE) {
      return Action::DISABLE;
    }
    if (!armed && request != Request::ENABLE) {
      return Action::HEARTBEAT;
    }
    const auto last = Clock::time_point(Clock::duration(last_write_.load()));
    if (last <= now - kWriteTimeout) {
      return Action::TIMEOUT;
    }
    return request == Request::ENABLE ? Action::ENABLE : Action::RPM;
  }

private:
  enum class Request { NONE, ENABLE, DISABLE };
  std::atomic<Request> pending_{Request::NONE};
  std::atomic<Clock::duration::rep> last_write_{Clock::duration::min().count()};
};

}  // namespace smartdrive_control

#endif
