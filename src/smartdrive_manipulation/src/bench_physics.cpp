// Gazebo-only test fixture. The part is moved exclusively by contact and gravity.
#include <gz/sim/Joint.hh>
#include <gz/sim/Link.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/ServerConfig.hh>
#include <gz/sim/TestFixture.hh>
#include <gz/sim/World.hh>
#include <gz/sim/components/ContactSensorData.hh>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <poll.h>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace sim = gz::sim;
using Positions = std::array<double, 8>;

int main(int argc, char **argv) try {
  const bool mobile = argc == 5 && std::string(argv[4]) == "--mobile";
  bool observing = mobile || (argc == 5 && std::string(argv[4]) == "--observe");
  if (argc != 4 && !observing) {
    throw std::runtime_error("usage: bench_physics world.sdf commands.txt trace.csv [--observe|--mobile]");
  }
  std::ifstream input(argv[2]);
  std::array<std::string, 8> names;
  std::ofstream trace(argv[3]);
  trace.exceptions(std::ios::badbit | std::ios::failbit);
  trace << std::setprecision(10) << "time,phase";
  for (auto &name : names) {
    if (!(input >> name)) throw std::runtime_error("missing joint names");
    trace << ',' << name;
  }
  trace << ",palm_z,part_x,part_y,part_z,qx,qy,qz,qw";
  struct Sample {
    std::string phase;
    Positions q;
  };
  std::vector<Sample> plan;
  const auto readPlan = [&](std::istream &stream) {
    Sample sample;
    while (stream >> sample.phase) {
      for (double &q : sample.q) {
        if (!(stream >> q)) throw std::runtime_error("incomplete sample");
      }
      plan.push_back(sample);
    }
  };
  readPlan(input);
  if (plan.empty()) throw std::runtime_error("empty plan");

  std::vector<sim::Joint> joints;
  sim::Link part, palm, base;
  sim::Joint lane, walkway;
  bool walking = false;
  bool crossing = false, moving = false;
  std::vector<sim::Joint> wheels;
  std::array<double, 2> drive{};
  const Positions initial = plan.front().q;
  std::vector<sim::Entity> pedestals, barriers;
  bool carrying = false;
  uint64_t pedestalTicks = 0;
  bool stowed = false;
  gz::math::Pose3d lastBase, dockedBase;
  std::string feedback;
  sim::Entity barrier = sim::kNullEntity;
  uint64_t contactTicks = 0;
  sim::ServerConfig config;
  config.SetSdfFile(argv[1]);
  config.SetHeadlessRendering(observing);
  sim::TestFixture fixture(config);
  uint64_t scanSteps = 0;
  fixture.OnConfigure([&](auto entity, auto, auto &ecm, auto &) {
    sim::World world(entity);
    sim::Model robot(world.ModelByName(ecm, "smartdrive_v2"));
    sim::Model block(world.ModelByName(ecm, "workpiece"));
    sim::Model station(world.ModelByName(ecm, "station"));
    sim::Link table(station.LinkByName(ecm, "table"));
    barrier = table.CollisionByName(ecm, "barrier");
    if (barrier != sim::kNullEntity) {
      barriers.push_back(barrier);
      ecm.CreateComponent(barrier, sim::components::ContactSensorData());
      trace << ",barrier_contact_ticks";
    }
    if (mobile) {
      base = sim::Link(robot.LinkByName(ecm, "base_link"));
      auto pedestal = table.CollisionByName(ecm, "pedestal");
      if (!base.Valid(ecm) || pedestal == sim::kNullEntity || barrier == sim::kNullEntity)
        throw std::runtime_error("incomplete mobile station");
      pedestals.push_back(pedestal);
      ecm.CreateComponent(pedestal, sim::components::ContactSensorData());
      // The factory fixture keeps the same free robot and workpiece for each job.
      for (const auto &name : {"east_wall", "west_wall", "north_wall", "south_wall",
                               "rack_a", "rack_b", "pallet", "crate", "crossing", "pedestrian"}) {
        sim::Model obstacle(world.ModelByName(ecm, name));
        if (!obstacle.Valid(ecm)) continue;
        if (std::string(name) == "crossing") {
          crossing = true;
          lane = sim::Joint(obstacle.JointByName(ecm, "lane"));
          if (!lane.Valid(ecm)) throw std::runtime_error("missing cart lane");
          lane.EnablePositionCheck(ecm);
        }
        if (std::string(name) == "pedestrian") {
          walkway = sim::Joint(obstacle.JointByName(ecm, "lane"));
          if (!walkway.Valid(ecm)) throw std::runtime_error("missing pedestrian path");
          walkway.EnablePositionCheck(ecm);
        }
        sim::Link body(obstacle.LinkByName(ecm, "body"));
        const auto shape = body.CollisionByName(ecm, "collision");
        if (shape == sim::kNullEntity) throw std::runtime_error("missing factory collision");
        pedestals.push_back(shape);
        ecm.CreateComponent(shape, sim::components::ContactSensorData());
      }
      for (const auto &name : {"pedestal_b", "barrier_b", "pedestal_c", "barrier_c"}) {
        const auto extra = table.CollisionByName(ecm, name);
        if (extra == sim::kNullEntity) continue;
        (name[0] == 'p' ? pedestals : barriers).push_back(extra);
        ecm.CreateComponent(extra, sim::components::ContactSensorData());
      }
      for (const auto &name : {"left_wheel_joint", "right_wheel_joint"}) {
        auto &wheel = wheels.emplace_back(robot.JointByName(ecm, name));
        if (!wheel.Valid(ecm)) throw std::runtime_error("missing drive wheel");
        wheel.EnableVelocityCheck(ecm);
        wheel.EnablePositionCheck(ecm);
      }
      trace << ",base_x,base_y,base_z,roll,pitch,yaw,speed,yaw_rate,left_rad,right_rad,"
               "left_cmd,right_cmd,pedestal_contact_ticks,stowed";
      if (crossing) trace << ",cart_travel";
      if (walkway.Valid(ecm)) trace << ",pedestrian_travel";
    }
    trace << '\n';
    if (block.Valid(ecm)) part = sim::Link(block.LinkByName(ecm, "block"));
    palm = sim::Link(robot.LinkByName(ecm, "gripper_link"));
    if (!observing && !part.Valid(ecm)) throw std::runtime_error("workpiece link missing");
    if (!palm.Valid(ecm)) throw std::runtime_error("gripper link missing");
    for (const auto &name : names) {
      auto &joint = joints.emplace_back(robot.JointByName(ecm, name));
      if (!joint.Valid(ecm)) throw std::runtime_error("missing joint: " + name);
      joint.EnablePositionCheck(ecm);
      joint.EnableVelocityCheck(ecm);
    }
  });
  fixture.OnPreUpdate([&](const auto &info, auto &ecm) {
    if (walkway.Valid(ecm)) {
      walking |= carrying && drive[0] + drive[1] > 0;
      walkway.SetVelocity(ecm, {walking && walkway.Position(ecm)->at(0) < 2.35 ? .52 : 0.});
    }
    if (crossing) {
      // The cart starts with the first departure and moves independently.
      moving |= drive[0] + drive[1] > 0;
      lane.SetVelocity(ecm, {moving && lane.Position(ecm)->at(0) < 3. ? .62 : 0.});
    }
    for (size_t i = 0; i < wheels.size(); ++i)
      wheels[i].SetVelocity(ecm, {drive[i]});
    const auto step = observing ? 0 : info.iterations - scanSteps - 1;
    const auto &target = plan.at(step).q;
    for (size_t i = 0; i < joints.size(); ++i) {
      auto &joint = joints[i];
      if (info.iterations == 1) {
        joint.ResetPosition(ecm, {target[i]});
        continue;
      }
      const double error = target[i] - joint.Position(ecm).value().at(0);
      if (i < 6) {
        // Ideal arm velocity servos, sampled at 1 kHz.
        joint.SetVelocity(ecm, {std::clamp(100.0 * error, -1.5, 1.5)});
      } else {
        // Force-limited finger servos. No attachment or pose reset on grasp.
        const double speed = joint.Velocity(ecm).value().at(0);
        joint.SetForce(ecm, {std::clamp(800.0 * error - 16.0 * speed, -6.0, 6.0)});
      }
    }
  });
  fixture.OnPostUpdate([&](const auto &info, const auto &ecm) {
    const auto touching = [&](sim::Entity entity) {
      const auto *contacts = ecm.template Component<sim::components::ContactSensorData>(entity);
      if (!contacts) throw std::runtime_error("missing contact data");
      return contacts->Data().contact_size() > 0;
    };
    if (std::any_of(barriers.begin(), barriers.end(), touching)) ++contactTicks;
    if (mobile) {
      if (std::any_of(pedestals.begin(), pedestals.end(), touching)) ++pedestalTicks;
      stowed = true;
      for (size_t i = 0; i < joints.size(); ++i) {
        const double position = joints[i].Position(ecm).value().at(0);
        if (carrying && i >= 6) stowed &= std::abs(position - .024) < .002;
        else stowed &= std::abs(position - initial[i]) < (i < 6 ? .01 : .001);
      }
      if (observing && carrying) {
        // Independent simulation guard. Never attach or reset the free part.
        const auto tool = palm.WorldPose(ecm).value() * gz::math::Pose3d(.1, 0, 0, 0, 0, 0);
        const auto tilt = base.WorldPose(ecm)->Rot().Euler();
        if ((part.WorldPose(ecm)->Pos() - tool.Pos()).Length() > .006 ||
            std::max(std::abs(tilt.X()), std::abs(tilt.Y())) > .01)
          throw std::runtime_error("payload slipped or chassis tilted");
      }
      if (observing && (!stowed || pedestalTicks || contactTicks))
        throw std::runtime_error("drive interlock lost");
    }
    if (observing) {
      scanSteps = info.iterations;
      if (!mobile) return;
    }
    const auto tick = mobile ? info.iterations : info.iterations - scanSteps;
    if (tick % 20 != 0) return;
    const auto pose = part.WorldPose(ecm).value();
    const auto &p = pose.Pos();
    const auto &r = pose.Rot();
    trace << std::chrono::duration<double>(info.dt * tick).count() << ','
          << plan.at(observing ? 0 : info.iterations - scanSteps - 1).phase;
    for (const auto &joint : joints) trace << ',' << joint.Position(ecm).value().at(0);
    trace << ',' << palm.WorldPose(ecm).value().Pos().Z();
    trace << ',' << p.X() << ',' << p.Y() << ',' << p.Z()
          << ',' << r.X() << ',' << r.Y() << ',' << r.Z() << ',' << r.W();
    if (barrier != sim::kNullEntity) trace << ',' << contactTicks;
    if (mobile) {
      const auto pose = base.WorldPose(ecm).value();
      const auto &xyz = pose.Pos();
      const auto rpy = pose.Rot().Euler();
      // An idle Gazebo link may retain the last nonzero velocity component.
      // Measure displacement between consecutive 50 Hz samples instead.
      if (tick == 20) lastBase = pose;
      const auto delta = xyz - lastBase.Pos();
      const auto speed = std::hypot(delta.X(), delta.Y()) / .020;
      const auto omega = std::remainder(rpy.Z() - lastBase.Rot().Yaw(), 2*M_PI) / .020;
      lastBase = pose;
      if (!observing && ((xyz - dockedBase.Pos()).Length() > .005 ||
          std::abs(rpy.Z() - dockedBase.Rot().Yaw()) > .005 || pedestalTicks || contactTicks))
        throw std::runtime_error("mobile station interlock lost");
      std::ostringstream state;
      state << std::setprecision(12) << xyz.X() << ',' << xyz.Y() << ',' << xyz.Z()
            << ',' << rpy.X() << ',' << rpy.Y() << ',' << rpy.Z() << ',' << speed
            << ',' << omega << ',' << wheels[0].Position(ecm)->at(0) << ','
            << wheels[1].Position(ecm)->at(0) << ',' << drive[0] << ',' << drive[1]
            << ',' << pedestalTicks << ',' << stowed;
      feedback = state.str();
      trace << ',' << feedback;
      if (crossing) trace << ',' << lane.Position(ecm)->at(0);
      if (walkway.Valid(ecm)) trace << ',' << walkway.Position(ecm)->at(0);
    }
    trace << '\n';
    if (mobile) trace.flush();
  });
  fixture.Finalize();
  // A drive request advances the same free chassis by exactly 20 physics
  // ticks. Pausing between requests prevents a stale velocity from running on.
  if (mobile) {
    std::string command;
    while (std::getline(std::cin, command)) {
      if (command == "HOLD") return 0;
      if (command == "ARM" || command == "PICK" || command == "PLACE") {
        if (!stowed || drive[0] != 0 || drive[1] != 0)
          throw std::runtime_error("arm requested before drive stopped");
        dockedBase = lastBase;
        if (command == "ARM") {
          carrying = false;
          break;
        }
        // Keep one continuous world and one free workpiece across both stops.
        const bool pickup = command == "PICK";
        const auto expectedStart = plan.front().q;
        size_t count;
        if (carrying == pickup || !(std::cin >> count) || !count || count > 60000 || count % 20)
          throw std::runtime_error("invalid station trajectory length");
        plan.clear();
        for (size_t i = 0; i < count; ++i) {
          auto &sample = plan.emplace_back();
          std::cin >> sample.phase;
          for (double &q : sample.q) {
            if (!(std::cin >> q) || !std::isfinite(q)) throw std::runtime_error("invalid pickup");
          }
        }
        std::getline(std::cin, command);
        if (plan.front().q != expectedStart || (!pickup && plan.back().q != initial))
          throw std::runtime_error("invalid station trajectory endpoints");
        carrying = false;
        observing = false;
        if (!fixture.Server()->Run(true, plan.size(), false)) throw std::runtime_error("station trajectory failed");
        const auto held = plan.back();
        plan.assign(1, held);
        carrying = pickup;
        observing = true;
        // Validate grip and stow under zero drive before authorizing transit.
        plan.front().phase = pickup ? "loaded" : "parked";
        if (!fixture.Server()->Run(true, 20, false)) throw std::runtime_error("grip check failed");
        std::cout << (pickup ? "LOADED " : "PLACED ") << scanSteps << std::endl;
        continue;
      }
      std::istringstream request(command);
      auto &phase = plan.front().phase;
      if (!(request >> phase >> drive[0] >> drive[1]) ||
          (phase != "drive" && phase != "dock" && phase != "brake" && phase != "scan") ||
          !(std::abs(drive[0]) <= 8 && std::abs(drive[1]) <= 8) ||
          (phase == "dock" && (drive[0] != drive[1] || drive[0] < 0 || drive[0] > .35)) ||
          ((phase == "brake" || phase == "scan") && (drive[0] || drive[1])) ||
          (!stowed && (drive[0] || drive[1])))
        throw std::runtime_error("invalid drive request");
      if (!fixture.Server()->Run(true, 20, false)) throw std::runtime_error("drive failed");
      std::cout << "STATE " << scanSteps << ',' << feedback << std::endl;
    }
    if (!std::cin) return 0;
  }
  if (observing) {
    // Keep the arm at one fixed inspection pose while the Python client
    // receives the camera topics. Only a complete plan may start motion.
    pollfd pipe{0, POLLIN, 0};
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(40);
    while (!mobile && poll(&pipe, 1, 0) == 0) {
      if (std::chrono::steady_clock::now() > deadline ||
          !fixture.Server()->Run(true, 100, false)) {
        throw std::runtime_error("camera inspection timeout");
      }
    }
    std::string decision;
    if (!std::getline(std::cin, decision) || decision == "HOLD") return 0;
    std::istringstream request(decision);
    std::string verb;
    size_t expected = 0;
    if (!(request >> verb >> expected) || verb != "EXECUTE" || !part.Entity()) {
      throw std::runtime_error("invalid start");
    }
    const auto inspectionPose = plan.front().q;
    plan.clear();
    readPlan(std::cin);
    if (plan.empty() || plan.size() != expected || plan.front().q != inspectionPose) {
      throw std::runtime_error("incomplete trajectory or invalid inspection pose");
    }
    observing = false;
  }
  if (!fixture.Server()->Run(true, plan.size(), false)) {
    throw std::runtime_error("Gazebo failed to complete the run");
  }
  trace.close();
  return 0;
} catch (const std::exception &error) {
  std::cerr << "bench_physics: " << error.what() << '\n';
  return 1;
}
