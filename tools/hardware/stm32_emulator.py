#!/usr/bin/env python3
"""PTY-based SmartDrive v1 firmware emulator for ROS integration tests.

This exercises the real serial transport and ROS plugin, not STM32 peripherals.
Fault commands are sent as UTF-8 datagrams to --control-socket.
"""

import argparse
import json
import os
import pty
import selectors
import socket
import struct
import time
import tty
from pathlib import Path

FRAME = 36
MAGIC = b'\xa5\x5a'
TICK_S = 0.01
COUNTS_PER_REV = 2048


def crc16(data):
    value = 0xffff
    for byte in data:
        value ^= byte << 8
        for _ in range(8):
            value = ((value << 1) ^ (0x1021 if value & 0x8000 else 0)) & 0xffff
    return value


def encode(kind, sequence, session, payload=b''):
    head = MAGIC + struct.pack('<BBHI', 1, kind, sequence, session)
    data = head + payload.ljust(24, b'\0')
    return data + struct.pack('<H', crc16(data))


def decode(data):
    if len(data) != FRAME or data[:2] != MAGIC or data[2] != 1 or \
       struct.unpack_from('<H', data, 34)[0] != crc16(data[:34]):
        raise ValueError('bad frame')
    kind, sequence, session = struct.unpack_from('<BHI', data, 3)
    return kind, sequence, session, data[10:34]


class Emulator:
    def __init__(self, link, control, events):
        self.link = Path(link)
        self.control = Path(control)
        self.events = Path(events)
        self.selector = selectors.DefaultSelector()
        self.control.parent.mkdir(parents=True, exist_ok=True)
        self.link.parent.mkdir(parents=True, exist_ok=True)
        for path in (self.link, self.control):
            path.unlink(missing_ok=True)
        self.control_socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.control_socket.bind(str(self.control))
        self.control_socket.setblocking(False)
        self.selector.register(self.control_socket, selectors.EVENT_READ, 'control')
        self.log = self.events.open('w')
        self.master = None
        self.open_pty()
        self.buffer = bytearray()
        self.session = 0
        self.expected_sequence = 0
        self.enabled = False
        self.faults = 0
        self.motor_faults = [0, 0]
        self.target = [0.0, 0.0]
        self.actual = [0.0, 0.0]
        self.measured = [0.0, 0.0]
        self.pwm = [0.0, 0.0]
        self.counts = [65530.0, 65530.0]
        self.tick = 0
        self.freeze = [False, False]
        self.jam = [False, False]
        self.reverse_feedback = [False, False]
        self.stall_ticks = [0, 0]
        self.direction_ticks = [0, 0]
        self.movement_ticks = [0, 0]
        self.corrupt_next = False
        self.drop_next = False
        self.wrong_sequence_next = False
        self.invalid_speed_next = False
        self.last_command = time.monotonic()

    def record(self, name, **fields):
        self.log.write(json.dumps({'event': name, 'tick': self.tick, **fields}) + '\n')
        self.log.flush()

    def open_pty(self):
        master, slave = pty.openpty()
        tty.setraw(slave)
        os.set_blocking(master, False)
        self.link.unlink(missing_ok=True)
        self.link.symlink_to(os.ttyname(slave))
        self.slave = slave
        self.master = master
        self.selector.register(master, selectors.EVENT_READ, 'serial')

    def close_pty(self):
        if self.master is not None:
            self.selector.unregister(self.master)
            os.close(self.master)
            os.close(self.slave)
            self.master = None
        self.link.unlink(missing_ok=True)

    def control_command(self, command):
        self.record('injection', command=command)
        if command == 'freeze_left': self.freeze[0] = True
        elif command == 'freeze_right': self.freeze[1] = True
        elif command == 'jam_left': self.jam[0] = True
        elif command == 'jam_right': self.jam[1] = True
        elif command == 'reverse_left': self.reverse_feedback[0] = True
        elif command == 'reverse_right': self.reverse_feedback[1] = True
        elif command == 'restore':
            self.freeze = [False, False]
            self.jam = [False, False]
            self.reverse_feedback = [False, False]
        elif command == 'corrupt_next': self.corrupt_next = True
        elif command == 'drop_next': self.drop_next = True
        elif command == 'wrong_sequence_next': self.wrong_sequence_next = True
        elif command == 'invalid_speed_next': self.invalid_speed_next = True
        elif command == 'disconnect': self.close_pty()
        elif command == 'reconnect':
            if self.master is None: self.open_pty()
        elif command == 'stop': raise KeyboardInterrupt
        else: self.record('unknown_injection', command=command)

    def step(self):
        self.tick += 1
        if self.enabled and time.monotonic() - self.last_command > 0.30:
            self.faults |= 32
            self.enabled = False
            self.target = [0.0, 0.0]
            self.pwm = [0.0, 0.0]
            self.record('link_watchdog')
        for i in range(2):
            demanded = self.target[i] if self.enabled else 0.0
            self.pwm[i] = demanded / 80.0
            self.actual[i] = 0.0 if self.jam[i] else self.actual[i] + (demanded - self.actual[i]) * 0.15
            if not self.freeze[i] and not self.jam[i]:
                self.counts[i] += self.actual[i] * COUNTS_PER_REV * TICK_S / 60.0
            self.measured[i] = 0.0 if self.freeze[i] or self.jam[i] else self.actual[i] * \
                (-1.0 if self.reverse_feedback[i] else 1.0)
            if self.enabled and abs(demanded) >= 12:
                self.movement_ticks[i] += 1
                self.stall_ticks[i] = self.stall_ticks[i] + 1 if \
                    abs(self.pwm[i]) >= 0.5 and abs(self.measured[i]) < 2 else 0
                self.direction_ticks[i] = self.direction_ticks[i] + 1 if \
                    self.movement_ticks[i] >= 80 and \
                    self.measured[i] * demanded < -6 * abs(demanded) else 0
                if self.stall_ticks[i] >= 70:
                    self.motor_faults[i] |= 64
                    self.faults |= 1 << i
                if self.direction_ticks[i] >= 30:
                    self.motor_faults[i] |= 128
                    self.faults |= 1 << i
            else:
                self.movement_ticks[i] = self.stall_ticks[i] = self.direction_ticks[i] = 0
        if self.faults and self.enabled:
            self.enabled = False
            self.target = [0.0, 0.0]
            self.pwm = [0.0, 0.0]
            self.record('motor_fault', faults=self.faults)

    def status(self, sequence, ack):
        reported = [round(value * 10) for value in self.measured]
        if self.invalid_speed_next:
            reported[0] = 2000
            self.invalid_speed_next = False
        payload = struct.pack('<HHhhhhHHHBBI',
                              int(self.counts[0]) & 0xffff, int(self.counts[1]) & 0xffff,
                              *reported,
                              *[round(value * 1000) for value in self.pwm],
                              self.faults, *self.motor_faults,
                              2 if self.faults else 1 if self.enabled else 0, ack, self.tick)
        response = bytearray(encode(0x80, sequence, self.session, payload))
        if self.drop_next:
            self.drop_next = False
            self.record('drop_status', sequence=sequence)
            return
        if self.wrong_sequence_next:
            self.wrong_sequence_next = False
            response[4:6] = struct.pack('<H', (sequence + 1) & 0xffff)
            response[34:36] = struct.pack('<H', crc16(response[:34]))
        if self.corrupt_next:
            self.corrupt_next = False
            response[20] ^= 1
        try:
            os.write(self.master, response)
        except OSError:
            pass
        self.record('status', sequence=sequence, ack=ack, state=2 if self.faults else
                    1 if self.enabled else 0, target=self.target, measured=self.measured,
                    faults=self.faults)

    def request(self, packet):
        kind, sequence, session, payload = packet
        ack = 0
        if kind == 1 and session:
            self.session = session
            self.expected_sequence = (sequence + 1) & 0xffff
            self.enabled = False
            self.target = [0.0, 0.0]
            self.last_command = time.monotonic()
        elif session != self.session or not self.session:
            ack = 3
        elif sequence != self.expected_sequence:
            ack = 2
        else:
            self.expected_sequence = (self.expected_sequence + 1) & 0xffff
            self.last_command = time.monotonic()
            if kind == 2: pass
            elif kind == 3:
                if self.faults or self.enabled: ack = 1
                else:
                    self.enabled = True
                    self.target = [0.0, 0.0]
            elif kind == 4:
                self.enabled = False
                self.target = [0.0, 0.0]
            elif kind == 5:
                if not self.faults: ack = 1
                else:
                    self.faults = 0
                    self.motor_faults = [0, 0]
                    self.enabled = False
                    self.target = [0.0, 0.0]
            elif kind == 6:
                left, right = struct.unpack_from('<hh', payload)
                if not self.enabled or max(abs(left), abs(right)) > 800: ack = 1
                else: self.target = [left / 10, right / 10]
            else: ack = 1
        self.record('request', kind=kind, sequence=sequence, session=session, ack=ack)
        self.status(sequence, ack)

    def serial_input(self, data):
        self.buffer.extend(data)
        while len(self.buffer) >= FRAME:
            marker = self.buffer.find(MAGIC)
            if marker < 0:
                self.buffer.clear()
                return
            if marker:
                del self.buffer[:marker]
            if len(self.buffer) < FRAME: return
            try:
                packet = decode(self.buffer[:FRAME])
            except ValueError:
                self.record('invalid_frame')
                del self.buffer[0]
            else:
                del self.buffer[:FRAME]
                self.request(packet)
        if len(self.buffer) > FRAME * 2:
            del self.buffer[:-FRAME]

    def run(self):
        due = time.monotonic() + TICK_S
        try:
            while True:
                now = time.monotonic()
                for key, _ in self.selector.select(max(0, min(TICK_S, due - now))):
                    if key.data == 'control':
                        data = self.control_socket.recv(128)
                        self.control_command(data.decode().strip())
                    elif key.data == 'serial':
                        try: data = os.read(self.master, 256)
                        except OSError: data = b''
                        if data: self.serial_input(data)
                now = time.monotonic()
                while now >= due:
                    self.step()
                    due += TICK_S
        except KeyboardInterrupt:
            pass
        finally:
            self.close_pty()
            self.control_socket.close()
            self.control.unlink(missing_ok=True)
            self.log.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--link', type=Path, required=True)
    parser.add_argument('--control-socket', type=Path, required=True)
    parser.add_argument('--events', type=Path, required=True)
    args = parser.parse_args()
    args.events.parent.mkdir(parents=True, exist_ok=True)
    Emulator(args.link, args.control_socket, args.events).run()


if __name__ == '__main__':
    main()
