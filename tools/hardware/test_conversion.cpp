#include "smartdrive_control/rpm_conversion.hpp"

#include <cassert>
#include <cmath>

int main()
{
  using smartdrive_control::to_firmware_rpm;
  const double left = (0.4 - 0.26 * 0.9) / 0.08;
  const double right = (0.4 + 0.26 * 0.9) / 0.08;
  const auto revf1 = to_firmware_rpm(left, right, 1, 1);
  assert(revf1.valid && !revf1.limited);
  assert(std::abs(revf1.left_rpm10 - 198) <= 1);
  assert(std::abs(revf1.right_rpm10 - 757) <= 1);
  const auto limited = to_firmware_rpm(10.0, 5.0, 1, 1);
  assert(limited.valid && limited.limited);
  assert(limited.left_rpm10 == 800 && limited.right_rpm10 == 400);
  const auto reversed = to_firmware_rpm(-10.0, 5.0, -1, 1);
  assert(reversed.left_rpm10 == 800 && reversed.right_rpm10 == 400);
  assert(!to_firmware_rpm(NAN, 0.0, 1, 1).valid);
  assert(!to_firmware_rpm(0.0, 0.0, 0, 1).valid);
}
