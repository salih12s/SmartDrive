// M-10. Opposed steerable axles. Headless force control. Both models are free to move. Only contact couples the rack to the lift.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

#include <gz/msgs/wrench.pb.h>
#include <gz/sim/Joint.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/TestFixture.hh>
#include <gz/sim/Util.hh>
#include <gz/sim/World.hh>
#include <nlohmann/json.hpp>

namespace sim = gz::sim;

int main(int argc, char **argv) try {
  if (argc != 2) throw std::runtime_error("Expected case directory");
  const std::string dir = std::string(argv[1]) + "/";
  const auto cfg = nlohmann::json::parse(std::ifstream(dir + "control.json"));
  const double radius = cfg.at("radius_m"), speed = cfg.at("speed_m_s"),
               accel = cfg.at("accel_m_s2"), stroke = cfg.at("stroke_m"),
               liftSpeed = cfg.at("lift_speed_m_s"), torqueLimit = cfg.at("max_nm"),
               forceLimit = cfg.at("max_n"), deckWeight = cfg.at("deck_weight_n"),
               rolling = cfg.at("rolling_n"), direction = cfg.at("direction"),
               driveStart = cfg.at("drive_start_s"), downStart = cfg.at("down_start_s"),
               brakeStart = cfg.at("brake_start_s"), dt = cfg.at("dt");
  const double grade = cfg.value("grade_rad", 0.), curve = cfg.value("curvature", 0.);
  const double track = cfg.value("track_m", 0.), mass = cfg.value("empty_kg", 0.);
  const double gravity = cfg.value("gravity", 0.);
  std::ofstream log(dir + "trace.csv");
  log << std::setprecision(10)
      << "time_s,target_m_s,x_m,y_m,z_m,yaw_rad,speed_m_s,rack_x_m,rack_y_m,rack_z_m,"
         "rack_roll_rad,rack_pitch_rad,rack_yaw_rad,lift_m,lift_n,peak_nm,drive_w,lift_w,odom_m,axle0_n,axle1_n,axle2_n,axle3_n\n";
  sim::TestFixture fixture(dir + "world.sdf");
  std::array<sim::Joint, 4> wheels;
  std::array<sim::Link, 4> tires;
  sim::Joint lift;
  sim::Link chassis, rack;
  const double base = cfg.at("half_base_m");
  const double limit = cfg.at("steer_limit_nm");
  std::array<sim::Joint,2> steering;
  std::ofstream pivots(dir + "steering.csv");
  pivots << std::setprecision(10) << "time_s,front_rad,rear_rad,front_nm,rear_nm,target_rad,ref_m,along_m,yaw_rad\n";
  double distance = 0, along = 0, previous = 0, bias = 0;
  double peakOmega = 0;
  unsigned int steps = 0;
  fixture.OnPreUpdate([&](const sim::UpdateInfo &info, sim::EntityComponentManager &ecm) {
    const double t = std::chrono::duration<double>(info.simTime).count();
    if (steps++ == 0) {
      sim::World world(sim::worldEntity(ecm));
      sim::Model bot(world.ModelByName(ecm, "m10"));
      sim::Model load(world.ModelByName(ecm, "rack"));
      chassis = sim::Link(bot.LinkByName(ecm, "body"));
      rack = sim::Link(load.LinkByName(ecm, "frame"));
      if (!chassis.Valid(ecm) || !rack.Valid(ecm)) throw std::runtime_error("Invalid body or rack");
      chassis.EnableVelocityChecks(ecm);
      rack.EnableVelocityChecks(ecm);
      auto joint = [&](const std::string &name) {
        sim::Joint j(bot.JointByName(ecm, name));
        if (!j.Valid(ecm)) throw std::runtime_error("Missing joint " + name);
        j.EnablePositionCheck(ecm);
        j.EnableVelocityCheck(ecm);
        return j;
      };
      lift = joint("lift");
      steering[0] = joint("front");
      steering[1] = joint("rear");
      for (size_t i = 0; i < wheels.size(); ++i) {
        wheels[i] = joint("drive" + std::to_string(i));
        wheels[i].EnableTransmittedWrenchCheck(ecm);
        tires[i] = sim::Link(bot.LinkByName(ecm, "wheel" + std::to_string(i)));
        tires[i].EnableVelocityChecks(ecm);
      }
      return;
    }
    const auto pose = chassis.WorldPose(ecm).value();
    const auto cargo = rack.WorldPose(ecm).value();
    const double vx = chassis.WorldLinearVelocity(ecm).value().X();
    // Finite stiffness and damping. Only the moving deck weight is compensated.
    const double target = std::clamp((t < downStart ? t - 0.5 : stroke / liftSpeed - (t - downStart))
                                     * liftSpeed, 0., stroke);
    const double q = lift.Position(ecm).value().at(0);
    const double dq = lift.Velocity(ecm).value().at(0);
    const double force = std::clamp(deckWeight + 2e6 * (target - q) - 35000 * dq, -forceLimit, forceLimit);
    lift.SetForce(ecm, {force});
    const double ref = direction * std::clamp(std::min(accel * (t - driveStart),
                                                        speed - accel * (t - brakeStart)), 0., speed);
    const auto forward = pose.Rot().RotateVector({1., 0., 0.});
    const auto v = chassis.WorldLinearVelocity(ecm).value();
    const double resistance = rolling * std::cos(grade) * std::tanh((curve ? v.Dot(forward) : vx) / 0.02);
    if (curve) chassis.AddWorldForce(ecm, -resistance * forward);
    else chassis.AddWorldForce(ecm, {-resistance, 0., 0.});
    // Known grade, weight on the lift estimated from the actuator force.
    const double slope = (mass * gravity + std::max(0., force - deckWeight)) * std::sin(grade);
    // Model observations are ideal. Correct distance error during travel and settle.
    const double measured = v.Dot(forward);
    along = curve ? along + measured * dt : pose.X();
    const double positionErr = distance - along;
    const double speedRef = ref + std::clamp(1.8 * positionErr,-0.08,0.08);
    const double yawErr = curve * along - pose.Rot().Yaw();
    const double accelRef = (ref - previous) / dt;
    previous = ref;
    const double inertial = accelRef * cfg.at("effective_mass_kg").get<double>();
    const double yawRate = chassis.WorldAngularVelocity(ecm).value().Z();
    double differential = 0;
    if (curve && t >= driveStart && t < downStart) {
      const double fade = std::clamp(ref / 0.045, 0.,1.);
      bias = std::clamp(bias + 220 * yawErr * dt,-18.,18.);
      differential = std::clamp(290 * yawErr + fade * bias +
                  54 * (curve*measured - yawRate),-22.,22.);
    }
    const double k = curve + std::clamp(1.4*yawErr, -0.035,0.035);
    // Ramp from straight while unloaded. Opposite steering at front and rear.
    const double u = std::clamp((t - 0.1) / 1.2, 0., 1.);
    const double steerTarget = std::atan(k * base) * (u*u*(3-2*u));
    std::array<double,2> angle{}, steerRate{}, command{};
    for (size_t i=0; i<2; ++i) {
      angle[i] = steering[i].Position(ecm).value()[0];
      steerRate[i] = steering[i].Velocity(ecm).value()[0];
      const double e = (i ? -steerTarget : steerTarget) - angle[i];
      command[i] = std::clamp(4200*e - 90*steerRate[i],-limit,limit);
      steering[i].SetForce(ecm,{command[i]});
    }
    pivots << t << ',' << angle[0] << ',' << angle[1] << ',' << command[0] << ','
           << command[1] << ',' << steerTarget << ',' << distance << ',' << along
           << ',' << pose.Rot().Yaw() << '\n';
    distance += ref * dt;
    double power = 0, peak = 0, odom = 0;
    for (size_t i = 0; i < wheels.size(); ++i) {
      auto &wheel = wheels[i];
      const double side = (i % 2 == 0) ? -1. : 1.;
      const double wheelRef = speedRef * (std::hypot(1.,k*base) + side*k*track/2)
                            + side * steerRate[i/2]*track/2;
      const double omega = wheel.Velocity(ecm).value().at(0);
      peakOmega = std::max(peakOmega, std::abs(omega));
      const double torque = std::clamp(100 * (wheelRef - radius * omega) + (resistance + slope + inertial) * radius / 4 + side * differential,
                                       -torqueLimit, torqueLimit);
      wheel.SetForce(ecm, {torque});
      peak = std::max(peak, std::abs(torque));
      power += std::max(0., torque * omega);
      odom += wheel.Position(ecm).value().at(0) * radius / 4;
    }
    log << t << ',' << ref << ',' << pose.X() << ',' << pose.Y() << ',' << pose.Z() << ','
        << pose.Rot().Yaw() << ',' << vx << ',' << cargo.X() << ',' << cargo.Y() << ','
        << cargo.Z() << ',' << cargo.Rot().Roll() << ',' << cargo.Rot().Pitch() << ','
        << cargo.Rot().Yaw() << ',' << q << ',' << force << ',' << peak << ',' << power
        << ',' << std::max(0., force * dq) << ',' << odom;
    for (size_t i = 0; i < wheels.size(); ++i) {
      // Each joint frame rotates about Y. Project its reaction into the world vertical.
      const auto f = wheels[i].TransmittedWrench(ecm).value().at(0).force();
      const auto rot = tires[i].WorldPose(ecm).value().Rot();
      log << ',' << -rot.RotateVector({f.x(), f.y(), f.z()}).Z();
    }
    log << '\n';
  }).Finalize();
  const auto count = static_cast<unsigned int>(std::ceil(cfg.at("end_s").get<double>() / dt));
  if (!fixture.Server()->Run(true, count, false) || steps != count || !log.flush() || !pivots.flush())
    throw std::runtime_error("Incomplete Gazebo run");
  std::ofstream rate(dir + "wheel_rad_s.txt");
  if (!(rate << std::setprecision(12) << peakOmega << std::endl))
    throw std::runtime_error("Could not save wheel speed");
  return 0;
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
