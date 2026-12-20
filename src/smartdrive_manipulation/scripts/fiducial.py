"""Floor fiducials and the calibrated, downward-facing RevF1 camera."""
import math
from threading import Event, Lock
import time
import xml.etree.ElementTree as ET

import cv2
import numpy as np
from gz.msgs10.image_pb2 import Image
from gz.transport13 import Node

from docking import step
from rgbd import NoTarget

SIDE = .048
HEIGHT = .05
FOV = 2.05
TOPIC = '/v2/floor'
DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def marker(code):
    if hasattr(cv2.aruco, 'generateImageMarker'):
        return cv2.aruco.generateImageMarker(DICTIONARY, code, 6)
    return cv2.aruco.drawMarker(DICTIONARY, code, 6)


def install(world, stations, height=HEIGHT, fov=FOV, side=SIDE):
    base = world.find("model[@name='smartdrive_v2']/link[@name='base_link']")
    sensor = ET.SubElement(base, 'sensor', name='floor_reader', type='camera')
    ET.SubElement(sensor, 'pose').text = f'0 0 {height-.08} 0 {math.pi/2} {math.pi/2}'
    ET.SubElement(sensor, 'topic').text = TOPIC
    ET.SubElement(sensor, 'update_rate').text = '10'
    ET.SubElement(sensor, 'always_on').text = 'true'
    camera = ET.SubElement(sensor, 'camera')
    ET.SubElement(camera, 'horizontal_fov').text = str(fov)
    image = ET.SubElement(camera, 'image')
    ET.SubElement(image, 'width').text = '640'
    ET.SubElement(image, 'height').text = '480'
    clip = ET.SubElement(camera, 'clip')
    ET.SubElement(clip, 'near').text = '.002'
    ET.SubElement(clip, 'far').text = '.10'
    floor = world.find("model[@name='ground']/link")
    for station in stations:
        code, x, y = (*station, 0.) if len(station) == 2 else station
        def tile(name, dx, dy, z, width, color):
            visual = ET.SubElement(floor, 'visual', name=f'tag_{code}_{name}')
            ET.SubElement(visual, 'pose').text = f'{x+dx} {y+dy} {z} 0 0 0'
            box = ET.SubElement(ET.SubElement(visual, 'geometry'), 'box')
            ET.SubElement(box, 'size').text = f'{width} {width} .00004'
            material = ET.SubElement(visual, 'material')
            for key in ('diffuse', 'ambient', 'emissive'):
                ET.SubElement(material, key).text = color
        tile('border', 0, 0, -.0001, side * 1.5, '1 1 1 1')
        for row, col in zip(*np.where(marker(code) == 0)):
            tile(f'{row}_{col}', (col-2.5)*side/6, (2.5-row)*side/6,
                 -.00002, side/6 + .00004, '0 0 0 1')


def estimate(rgb, expected, height=HEIGHT, fov=FOV, side=SIDE):
    """Return base x, y and yaw in the marker frame. Only image pixels are used."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    options = cv2.aruco.DetectorParameters_create()
    if fov > FOV:
        # Refine corners on the smaller, wide-angle image of the factory tag.
        options.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    corners, ids, _ = cv2.aruco.detectMarkers(gray, DICTIONARY, parameters=options)
    if ids is None or ids.flatten().tolist() != [expected]:
        raise NoTarget('missing_or_wrong_marker')
    points = corners[0].reshape(4, 2).astype(float) + .5
    h, w = gray.shape
    scale = 2 * height * math.tan(fov/2) / w
    edges = np.roll(points, -1, axis=0) - points
    lengths = np.linalg.norm(edges, axis=1) * scale
    if not np.isfinite(points).all() or np.max(abs(lengths - side)) > max(.0015, 2.5*scale):
        raise NoTarget('invalid_marker_geometry')
    dx, dy = edges[0] - edges[2]
    yaw = math.atan2(dy, dx)
    x, y = (points.mean(axis=0) - [w/2, h/2]) * [-scale, scale]
    c, s = math.cos(yaw), math.sin(yaw)
    return (float(c*x-s*y), float(s*x+c*y), yaw)


class Reader:
    def __init__(self):
        self.node, self.lock, self.ready = Node(), Lock(), Event()
        self.stamp = -1
        self.node.subscribe(Image, TOPIC, self.receive)

    def receive(self, image):
        stamp = image.header.stamp
        with self.lock:
            ns = stamp.sec * 10**9 + stamp.nsec
            if ns > self.stamp:
                self.stamp, self.image = ns, image
                self.ready.set()

    def measure(self, physics, code, path, *, advance=None, calibration=()):
        # Let the chassis settle. Require a new, stationary camera frame.
        state = advance() if advance else step(physics, 'brake')
        earliest = int(state.tick + 120) * 1_000_000
        deadline = time.monotonic() + 12
        for _ in range(100):
            state = advance() if advance else step(physics, 'brake')
            self.ready.wait(.01)
            with self.lock:
                if earliest <= self.stamp <= state.tick * 1_000_000:
                    image, stamp = self.image, self.stamp
                    break
                self.ready.clear()
            if time.monotonic() > deadline:
                raise NoTarget('marker_timeout')
        else:
            raise NoTarget('marker_timeout')
        if (image.width, image.height, image.pixel_format_type, image.step, len(image.data)) != (
                640, 480, 3, 1920, 640*480*3) or state.tick*1_000_000-stamp > 150_000_000:
            raise NoTarget('invalid_or_stale_marker_image')
        rgb = np.frombuffer(image.data, np.uint8).reshape(480, 640, 3)
        cv2.imwrite(str(path), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        return estimate(rgb, code, *calibration), stamp

    def close(self):
        self.node.unsubscribe(TOPIC)
