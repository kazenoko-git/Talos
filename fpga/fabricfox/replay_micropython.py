# SPDX-License-Identifier: Apache-2.0
# Run on the remote board's RP2350. Its existing `tt` SDK object drives SPI.
import time

from machine import Pin, SoftSPI

def init_spi():
    global _spi, _cs
    # TTDBv3: ui4=GPIO21, ui5=GPIO22, ui6=GPIO23, uo0=GPIO33.
    # These ui pins passed the SDK's contention checks on the selected board.
    _cs = Pin(23, Pin.OUT, value=1)
    _spi = SoftSPI(baudrate=250000, polarity=0, phase=0,
                   sck=Pin(21), mosi=Pin(22), miso=Pin(33))

def _byte(value):
    data = bytearray([value])
    _spi.write_readinto(data, data)
    return data[0]

def _begin():
    _cs.value(0)
    time.sleep_us(1)

def _end():
    time.sleep_us(1)
    _cs.value(1)
    time.sleep_us(1)

def wr(reg, value):
    _begin()
    _byte(reg)
    _byte(value)
    _end()

def rd(reg, count=1):
    _begin()
    _byte(reg | 128)
    values = bytes(_byte(0) for _ in range(count))
    _end()
    return values

def idle():
    for _ in range(1000):
        status = rd(0)[0]
        assert not status & 96, ('status', status)
        if not status & 3:
            return status
    raise RuntimeError('busy timeout')

def address(value):
    wr(32, value & 255)
    wr(33, (value >> 8) & 255)
    wr(34, value >> 16)

def mem_write(pos, value):
    address(pos)
    wr(35, value)
    wr(36, 2)
    assert idle() & 16

def mem_read(pos):
    address(pos)
    wr(36, 1)
    assert idle() & 16
    return rd(35)[0]

def upload(image):
    assert rd(6, 2) == bytes([64, 8]), ('dimensions', rd(6, 2))
    assert rd(37)[0] == 33
    for pos, value in enumerate(image):
        mem_write(pos, value)
        if pos % 256 == 255:
            print('TALOS_UPLOAD_PROGRESS', pos+1)
    for pos, value in enumerate(image):
        assert mem_read(pos) == value, ('readback', pos)
    wr(0, 8)
    print('TALOS_IMAGE_OK', len(image))

def replay(case_id, frames, expected, membranes=None):
    wr(0, 8)
    wr(0, 2)
    assert idle() & 4
    history = bytearray()
    for step, frame in enumerate(frames):
        wr(1, frame & 255)
        wr(2, frame >> 8)
        wr(0, 1)
        assert idle() & 8
        actual = rd(8, 8)
        assert actual == expected[step*8:step*8+8], ('spikes', case_id, step, actual)
        history.extend(actual)
        wr(0, 8)
        if membranes is not None:
            for n in range(128):
                assert mem_read(1024+n) == membranes[step*128+n], ('membrane', case_id, step, n)
            wr(0, 8)
        if step == 71:
            query = bytes(mem_read(1024+n) for n in range(128))
            wr(0, 8)
            print('TALOS_QUERY_OK', case_id, query.hex())
        if step % 16 == 15:
            print('TALOS_STEP_PROGRESS', case_id, step+1)
    print('TALOS_CASE_OK', case_id, len(frames), history.hex())
