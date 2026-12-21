#include "smartdrive_control/stm32_system_safety.hpp"

#include <chrono>
#include <iostream>

using namespace std::chrono_literals;
using Guard = smartdrive_control::Stm32CommandGuard;
using Action = Guard::Action;

#define CHECK(condition) do { \
  if (!(condition)) { \
    std::cerr << __FILE__ << ":" << __LINE__ << ": " << #condition << "\n"; \
    return 1; \
  } \
} while (false)

int main()
{
  Guard guard;
  const auto start = Guard::Clock::time_point{} + 1s;
  CHECK(guard.next(start, false) == Action::HEARTBEAT);
  CHECK(guard.request_enable());
  CHECK(guard.next(start, false) == Action::TIMEOUT);

  // A new write refreshes the deadline. Serial traffic alone cannot do so.
  guard.record_write(start);
  CHECK(guard.request_enable());
  CHECK(guard.next(start, false) == Action::ENABLE);
  CHECK(guard.next(start + 50ms, true) == Action::RPM);
  guard.record_write(start + 60ms);
  CHECK(guard.next(start + 150ms, true) == Action::RPM);
  CHECK(guard.next(start + 210ms, true) == Action::TIMEOUT);
  CHECK(guard.next(start + 260ms, true) == Action::TIMEOUT);

  // A pending disable must win in either service order.
  guard.record_write(start + 300ms);
  CHECK(guard.request_enable());
  guard.request_disable();
  CHECK(!guard.request_enable());
  CHECK(guard.next(start + 300ms, false) == Action::DISABLE);
  CHECK(guard.next(start + 350ms, false) == Action::HEARTBEAT);
  CHECK(guard.request_enable());
  guard.clear();
  CHECK(guard.next(start + 400ms, false) == Action::HEARTBEAT);
  CHECK(guard.next(start + 400ms, true) == Action::TIMEOUT);
  return 0;
}
