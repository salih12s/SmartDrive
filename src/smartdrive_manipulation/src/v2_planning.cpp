// MoveIt collision scene and constrained OMPL search for the fixed V2 bench.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <moveit/planning_scene/planning_scene.hpp>
#include <ompl/base/spaces/RealVectorStateSpace.h>
#include <ompl/base/terminationconditions/IterationTerminationCondition.h>
#include <ompl/geometric/SimpleSetup.h>
#include <ompl/geometric/planners/rrt/RRTConnect.h>
#include <ompl/util/RandomNumbers.h>
#include <rclcpp/utilities.hpp>
#include <urdf_parser/urdf_parser.h>

#include <array>
#include <cmath>
#include <stdexcept>

namespace py = pybind11;
namespace ob = ompl::base;
namespace og = ompl::geometric;
using Vec = std::array<double, 3>;
using Joints = std::array<double, 8>;
using Names = std::array<std::string, 8>;
using Box = std::array<double, 6>;  // world centre and full extents

class BenchScene {
  std::unique_ptr<planning_scene::PlanningScene> scene_;
  Names names_;
  double base_z_;
  double side_;
  Vec source_, target_;
  int stage_ = -1;

  Eigen::Isometry3d pose(const Vec &p) const {
    auto t = Eigen::Isometry3d::Identity();
    t.translation() << p[0], p[1], p[2] - base_z_;
    return t;
  }

  void box(const std::string &id, const Box &b, double padding) {
    auto shape = std::make_shared<shapes::Box>(b[3] + 2*padding, b[4] + 2*padding,
                                               b[5] + 2*padding);
    scene_->getWorldNonConst()->addToObject(id, shape, pose({b[0], b[1], b[2]}));
  }

  // The cube is attached only in the planner's geometry. Gazebo uses friction.
  void payload(int stage) {
    if (stage == stage_) return;
    auto &state = scene_->getCurrentStateNonConst();
    auto world = scene_->getWorldNonConst();
    if (stage_ == 1) state.clearAttachedBody("cube");
    else if (stage_ >= 0) world->removeObject("cube");
    auto cube = std::make_shared<shapes::Box>(side_, side_, side_);
    if (stage == 1) {
      auto identity = Eigen::Isometry3d::Identity();
      state.attachBody("cube", identity, {cube}, {identity},
                       std::set<std::string>{"left_pad", "right_pad"}, "tool0");
    } else {
      world->addToObject("cube", cube, pose(stage == 0 ? source_ : target_));
    }
    // Contact with the table is intentional at pickup and release.
    scene_->getAllowedCollisionMatrixNonConst().setEntry("cube", "tabletop", true);
    stage_ = stage;
  }

  moveit::core::RobotState &set(const Joints &q, bool measured = false) {
    auto &state = scene_->getCurrentStateNonConst();
    for (std::size_t i = 0; i < q.size(); ++i) {
      // The closed command is a force setpoint. The actual pads stop at the cube.
      state.setVariablePosition(names_[i], !measured && i >= 6 ? std::max(q[i], side_/2) : q[i]);
    }
    state.update();
    return state;
  }

  // Pan, shoulder and elbow are independent. The remaining axes keep the
  // tool pointing down and its jaws parallel to the axes of the table.
  static Joints expand(const ob::State *s, double gap) {
    const auto *v = s->as<ob::RealVectorStateSpace::StateType>()->values;
    return {v[0], v[1], v[2], 0., M_PI_2 - v[1] - v[2], v[0], gap, gap};
  }

public:
  BenchScene(const std::string &urdf_path, const std::string &srdf_path,
             const Names &names, double base_z, const Box &table, const Box &obstacle,
             double margin, double side, const Vec &source, const Vec &target)
      : names_(names), base_z_(base_z), side_(side), source_(source), target_(target) {
    auto model = urdf::parseURDFFile(urdf_path);
    auto srdf = std::make_shared<srdf::Model>();
    if (!model || !srdf->initFile(*model, srdf_path))
      throw std::runtime_error("unable to load V2 URDF / SRDF");
    scene_ = std::make_unique<planning_scene::PlanningScene>(model, srdf);
    auto &state = scene_->getCurrentStateNonConst();
    state.setToDefaultValues();
    if (!state.getJointModelGroup("arm") || !state.getRobotModel()->hasLinkModel("tool0"))
      throw std::runtime_error("missing arm or tool frame");
    box("tabletop", table, 0.);
    box("barrier", obstacle, margin);
    auto &acm = scene_->getAllowedCollisionMatrixNonConst();
    acm.setEntry("cube", "left_pad", true);
    acm.setEntry("cube", "right_pad", true);
  }

  Vec tcp(const Joints &q) {
    const auto &p = set(q).getGlobalLinkTransform("tool0").translation();
    return {p.x(), p.y(), p.z() + base_z_};
  }

  std::string collision(const Joints &q, int stage, bool measured) {
    payload(stage);
    auto &state = set(q, measured);
    if (!state.satisfiesBounds(1e-5)) return "joint_bounds";
    if (!scene_->isStateColliding(state)) return "";
    collision_detection::CollisionResult::ContactMap pairs;
    scene_->getCollidingPairs(pairs, state);
    if (pairs.empty()) return "collision";
    const auto &pair = pairs.begin()->first;
    return pair.first + "/" + pair.second;
  }

  std::vector<Joints> route(const Joints &start, const Joints &goal, int stage) {
    payload(stage);
    auto space = std::make_shared<ob::RealVectorStateSpace>(3);
    ob::RealVectorBounds bounds(3);
    // Limit sampling to the forward workstation, in radians.
    bounds.low = {-.85, -1.75, .05};
    bounds.high = {.85, -.20, 2.45};
    space->setBounds(bounds);
    og::SimpleSetup setup(space);
    auto si = setup.getSpaceInformation();
    si->setStateValidityCheckingResolution(.0007);
    setup.setStateValidityChecker([&](const ob::State *s) {
      auto &state = set(expand(s, start[6]));
      const auto &p = state.getGlobalLinkTransform("tool0").translation();
      const double z = p.z() + base_z_;
      return p.x() >= .39 && p.x() <= .69 && std::abs(p.y()) <= .33 &&
             z >= .813 && z <= .945 && state.satisfiesBounds() &&
             !scene_->isStateColliding(state);
    });
    ob::ScopedState<> a(space), b(space);
    for (int i = 0; i < 3; ++i) {
      a[i] = start[i];
      b[i] = goal[i];
    }
    if (!a.satisfiesBounds() || !b.satisfiesBounds() ||
        !si->isValid(a.get()) || !si->isValid(b.get())) return {};
    setup.setStartAndGoalStates(a, b);
    auto planner = std::make_shared<og::RRTConnect>(si);
    planner->setRange(.16);
    setup.setPlanner(planner);
    ob::IterationTerminationCondition limit(4000);
    if (setup.solve(ob::plannerOrTerminationCondition(limit, ob::timedPlannerTerminationCondition(3.0)))
        != ob::PlannerStatus::EXACT_SOLUTION) return {};
    // Remove needless bends while checking each proposed shortcut with MoveIt.
    const auto &states = setup.getSolutionPath().getStates();
    std::vector<Joints> path{start};
    for (std::size_t i = 0; i + 1 < states.size();) {
      auto j = states.size() - 1;
      while (j > i + 1 && !si->checkMotion(states[i], states[j])) --j;
      path.push_back(expand(states[j], start[6]));
      i = j;
    }
    path.back() = goal;
    return path;
  }
};

PYBIND11_MODULE(v2_planning, m) {
  if (!rclcpp::ok()) {
    rclcpp::init(0, nullptr, rclcpp::InitOptions(), rclcpp::SignalHandlerOptions::None);
    py::module_::import("atexit").attr("register")(py::cpp_function([] { rclcpp::shutdown(); }));
  }
  ompl::RNG::setSeed(42);
  ompl::msg::setLogLevel(ompl::msg::LOG_ERROR);
  py::class_<BenchScene>(m, "BenchScene")
      .def(py::init<const std::string &, const std::string &, const Names &, double,
                    const Box &, const Box &, double, double, const Vec &, const Vec &>())
      .def("collision", &BenchScene::collision, py::arg("q"), py::arg("stage"),
           py::arg("measured") = false)
      .def("tcp", &BenchScene::tcp)
      .def("route", &BenchScene::route);
}
