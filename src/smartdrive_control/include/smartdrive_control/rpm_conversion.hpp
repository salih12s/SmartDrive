#ifndef SMARTDRIVE_CONTROL_RPM_CONVERSION_HPP
#define SMARTDRIVE_CONTROL_RPM_CONVERSION_HPP

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace smartdrive_control {

struct RpmPair {
  int16_t left_rpm10 = 0;
  int16_t right_rpm10 = 0;
  bool valid = false;
  bool limited = false;
};

// Receives the two JOINT angular velocities produced by diff_drive_controller.
// It does not recompute linear/angular robot kinematics.
inline RpmPair to_firmware_rpm(double left_rad_s, double right_rad_s,
                               int left_sign, int right_sign)
{
  if (!std::isfinite(left_rad_s) || !std::isfinite(right_rad_s) ||
      std::abs(left_sign) != 1 || std::abs(right_sign) != 1) {
    return {};
  }
  constexpr double kRadToRpm = 60.0 / (2.0 * 3.14159265358979323846);
  const double left = left_rad_s * kRadToRpm * left_sign;
  const double right = right_rad_s * kRadToRpm * right_sign;
  const double scale = std::max({1.0, std::abs(left) / 80.0, std::abs(right) / 80.0});
  return {static_cast<int16_t>(std::lround(left / scale * 10.0)),
          static_cast<int16_t>(std::lround(right / scale * 10.0)),
          true, scale > 1.0};
}

}  // namespace smartdrive_control

#endif
