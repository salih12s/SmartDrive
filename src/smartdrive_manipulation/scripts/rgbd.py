"""One synchronized overhead RGB-D observation of the stationary V2 bench."""
from collections import OrderedDict
import json
import math
from threading import Event, Lock
import time

import cv2
import numpy as np
from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.image_pb2 import Image
from gz.transport13 import Node


class NoTarget(ValueError):
    """The observation does not justify a motion plan."""


class Camera:
    """Join Gazebo messages by simulation timestamp, never by arrival order."""

    def __init__(self, earliest_ns=400_000_000, topic='/v2/rgbd'):
        self.topic = topic
        self.earliest_ns = max(400_000_000, earliest_ns)
        self.pending = OrderedDict()
        self.lock = Lock()
        self.ready = Event()
        self.node = Node()
        self.topics = ('image', 'depth_image', 'camera_info')
        for key in self.topics:
            message = CameraInfo if key == 'camera_info' else Image
            self.node.subscribe(message, self.topic + '/' + key,
                                lambda msg, k=key: self.receive(k, msg))

    def receive(self, key, message):
        stamp = message.header.stamp
        ns = stamp.sec * 10**9 + stamp.nsec
        if ns < self.earliest_ns:  # Ignore startup frames and frames from before docking.
            return
        with self.lock:
            if self.ready.is_set():
                return
            frame = self.pending.setdefault(ns, {})
            frame[key] = message
            if len(frame) == len(self.topics):
                self.frame = ns, frame
                self.ready.set()
            if len(self.pending) > 8:
                self.pending.popitem(last=False)

    def capture(self, process, out, advance=None):
        deadline = time.monotonic() + 25
        try:
            while not self.ready.wait(.004 if advance else .1):
                if process.poll() is not None:
                    raise RuntimeError('Gazebo stopped before RGB-D capture')
                if time.monotonic() > deadline:
                    raise NoTarget('camera_timeout')
                if advance:
                    advance()
        finally:
            for key in self.topics:
                self.node.unsubscribe(self.topic + '/' + key)
        ns, frame = self.frame
        info = frame['camera_info']
        h, w = info.height, info.width
        for key, fmt, stride in [('image', 3, 3), ('depth_image', 13, 4)]:
            msg = frame[key]  # RGB_INT8 and R_FLOAT32, tightly packed
            if ((msg.height, msg.width) != (h, w) or msg.pixel_format_type != fmt
                    or msg.step != w*stride or len(msg.data) != h*w*stride):
                raise NoTarget('invalid_image')
        rgb = np.frombuffer(frame['image'].data, np.uint8).reshape(h, w, 3)
        depth = np.frombuffer(frame['depth_image'].data, np.float32).reshape(h, w)
        k = list(info.intrinsics.k)
        if not cv2.imwrite(str(out / 'rgb.png'), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)):
            raise OSError('Could not write RGB frame')
        np.save(out / 'depth.npy', depth)
        # False colour for the replay only. The detector uses the float32 data.
        intensity = np.clip((.79 - np.where(np.isfinite(depth), depth, .79)) / .20, 0, 1)
        preview = cv2.applyColorMap((intensity * 255).astype('uint8'), cv2.COLORMAP_VIRIDIS)
        preview[~np.isfinite(depth)] = 0
        if not cv2.imwrite(str(out / 'depth.png'), preview):
            raise OSError('Could not write depth preview')
        calibration = {'stamp_ns': ns, 'width': w, 'height': h, 'K': k}
        if not np.isfinite(k).all() or any(info.distortion.k):
            raise NoTarget('invalid_calibration')
        (out / 'camera.json').write_text(json.dumps(calibration, indent=2) + '\n')
        return rgb, depth, k


def locate(rgb, depth, k, pose, side, table_z, zone=(.41, .68, .035, .32)):
    """Locate a single orange cube from the flat top face, using metres."""
    if (len(k) != 9 or not np.isfinite(k).all() or min(k[0], k[4]) <= 0
            or not (0 < k[2] < rgb.shape[1] and 0 < k[5] < rgb.shape[0])
            or k[1] != 0 or k[3] != 0 or tuple(k[6:]) != (0, 0, 1)
            or len(pose) != 6 or not np.isfinite(pose).all()
            or not np.allclose(pose[3:], [0, math.pi/2, math.pi/2], atol=1e-6, rtol=0)):
        raise NoTarget('invalid_calibration')
    if depth.shape != rgb.shape[:2] or not depth.size:
        raise NoTarget('invalid_image')
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    orange = cv2.inRange(hsv, (7, 125, 95), (25, 255, 255))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(orange)
    candidates = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= 60]
    if len(candidates) != 1:
        raise NoTarget('ambiguous' if candidates else 'not_visible')
    mask = labels == candidates[0]
    valid = mask & np.isfinite(depth) & (depth > 0)
    if valid.sum() < .85 * mask.sum():
        raise NoTarget('invalid_depth')

    # Exclude side walls and background. A flat top must have the expected
    # projected dimensions and be one cube height above the bench.
    d = float(np.median(depth[valid]))
    if abs(pose[2] - d - table_z - side) > .004:
        raise NoTarget('unexpected_height')
    v, u = np.nonzero(valid & (np.abs(depth-d) < .0015))
    if not u.size:
        raise NoTarget('missing_top')
    width, height = int(np.ptp(u))+1, int(np.ptp(v))+1
    if (u.size < .84 * width * height or abs(width * d / k[0] - side) > .004
            or abs(height * d / k[4] - side) > .004):
        raise NoTarget('unexpected_shape')
    # The optical origin is at the pixel corner in this renderer.
    cx, cy = float(u.mean()+.5), float(v.mean()+.5)
    x = pose[0] + (cx - k[2]) * d / k[0]
    y = pose[1] - (cy - k[5]) * d / k[4]
    z = pose[2] - d - side/2
    if not (zone[0] <= x <= zone[1] and zone[2] <= y <= zone[3]):
        raise NoTarget('outside_pick_zone')
    return {'center_m': [x, y, z], 'top_depth_m': d,
            'top_box_px': [int(u.min()), int(v.min()), width, height]}
