"""Check navigation data that must agree with the simulation interfaces."""
import ast
from pathlib import Path
import unittest
from xml.etree import ElementTree

import yaml


ROOT = Path(__file__).resolve().parents[2]
NAV = ROOT / 'src/smartdrive_navigation'


def read_yaml(path):
    return yaml.safe_load(path.read_text())


class NavigationConfigTests(unittest.TestCase):
    def setUp(self):
        self.config = read_yaml(NAV / 'config/nav2.yaml')

    def params(self, node):
        return self.config[node]['ros__parameters']

    def test_slam_stays_inside_revf_lidar_range(self):
        sensor = ROOT / 'src/smartdrive_description/urdf/components/revf_sensors.xacro'
        limits = ElementTree.parse(sensor).find('.//lidar/range')
        slam = read_yaml(NAV / 'config/slam.yaml')['slam_toolbox']['ros__parameters']
        self.assertLessEqual(slam['max_laser_range'], float(limits.findtext('max')))
        self.assertGreaterEqual(slam['min_laser_range'], float(limits.findtext('min')))
        self.assertLess(slam['min_laser_range'], slam['max_laser_range'])

    def test_nav2_uses_filtered_velocity_and_stamped_drive(self):
        for name in ('bt_navigator', 'controller_server'):
            self.assertEqual(self.params(name)['odom_topic'], '/odometry/filtered')
        for name in ('controller_server', 'behavior_server', 'collision_monitor'):
            self.assertTrue(self.params(name)['enable_stamped_cmd_vel'])
        monitor = self.params('collision_monitor')
        self.assertEqual(monitor['cmd_vel_out_topic'], '/cmd_vel')
        self.assertEqual(monitor['cmd_vel_in_topic'], '/navigation/cmd_vel')
        self.assertGreater(monitor['source_timeout'], 0)
        drive = read_yaml(ROOT / 'src/smartdrive_control/config/drive.yaml')['drive']['ros__parameters']
        self.assertLessEqual(self.params('controller_server')['FollowPath']['desired_linear_vel'],
                             drive['linear.x']['max_velocity'])
        self.assertLessEqual(self.params('controller_server')['FollowPath']['rotate_to_heading_angular_vel'],
                             drive['angular.z']['max_velocity'])

    def test_ekf_and_localization_frame_contract(self):
        ekf = read_yaml(ROOT / 'src/smartdrive_simulation/config/ekf.yaml')
        ekf = ekf['ekf_filter_node']['ros__parameters']
        amcl = self.params('amcl')
        slam = read_yaml(NAV / 'config/slam.yaml')['slam_toolbox']['ros__parameters']
        self.assertTrue(ekf['publish_tf'])
        self.assertTrue(amcl['tf_broadcast'])
        self.assertEqual(ekf['odom_frame'], amcl['odom_frame_id'])
        self.assertEqual(ekf['base_link_frame'], slam['base_frame'])
        self.assertEqual(amcl['global_frame_id'], slam['map_frame'])
        for costmap, frame in [('global_costmap', 'map'), ('local_costmap', 'odom')]:
            params = self.config[costmap][costmap]['ros__parameters']
            self.assertEqual(params['global_frame'], frame)
            self.assertEqual(params['robot_base_frame'], ekf['base_link_frame'])
            source = params['obstacle_layer']['scan']
            self.assertEqual(source['topic'], '/scan')
            self.assertGreaterEqual(source['max_obstacle_height'], 0.185)

    def test_packaged_map_paths_and_resolution(self):
        path = NAV / 'maps/factory.yaml'
        spec = read_yaml(path)
        self.assertEqual(spec['resolution'], 0.05)
        image = path.parent / spec['image']
        self.assertTrue(image.is_file())
        self.assertEqual(image.read_bytes()[:2], b'P5')

    def test_tree_uses_configured_plugins_and_periodic_replanning(self):
        tree = ElementTree.parse(NAV / 'behavior_trees/navigate.xml')
        rate = tree.find('.//RateController')
        self.assertGreater(float(rate.attrib['hz']), 0)
        self.assertIn(rate.find('ComputePathToPose').attrib['planner_id'],
                      self.params('planner_server')['planner_plugins'])
        self.assertIn(tree.find('.//FollowPath').attrib['controller_id'],
                      self.params('controller_server')['controller_plugins'])

    def test_factory_world_starts_with_a_clear_robot_origin(self):
        world = ElementTree.parse(NAV / 'worlds/smartdrive_factory.sdf').find('world')
        self.assertEqual(world.attrib['name'], 'smartdrive_world')
        self.assertEqual(sum('wall' in model.attrib['name'] for model in world.findall('model')), 4)
        self.assertGreaterEqual(sum('rack' in model.attrib['name'] for model in world.findall('model')), 2)
        points = read_yaml(NAV / 'config/footprint.yaml')['footprint']
        half_x, half_y = map(lambda coords: max(map(abs, coords)), zip(*points))
        self.assertGreaterEqual(half_x, 0.312)
        self.assertGreaterEqual(half_y, 0.2275)
        for model in world.findall("model"):
            size = model.findtext('./link/collision/geometry/box/size')
            if size:
                x, y, *_ = map(float, model.findtext('pose').split())
                width, depth, _ = map(float, size.split())
                self.assertTrue(abs(x) > width / 2 + half_x or abs(y) > depth / 2 + half_y)

    def test_launch_and_validator_syntax(self):
        for path in (NAV / 'launch/factory.launch.py', ROOT / 'tools/navigation/validate.py'):
            ast.parse(path.read_text(), filename=str(path))


if __name__ == '__main__':
    unittest.main()
