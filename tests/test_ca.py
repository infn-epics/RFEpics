"""Opt-in real Channel Access smoke test. Run on the supported Linux runtime."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(os.environ.get('RFS_TEST_CA') != '1',
                                reason='set RFS_TEST_CA=1 on Linux with IOC dependencies')


def test_simulated_ioc_over_channel_access():
    # Opt-in requires dependencies: a missing dependency must fail this test.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    os.environ.update(EPICS_CA_ADDR_LIST=f'127.0.0.1:{port}', EPICS_CA_AUTO_ADDR_LIST='NO',
                      EPICS_CA_SERVER_PORT=str(port))
    from caproto.sync.client import read, write
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, EPICS_CAS_INTF_ADDR_LIST='127.0.0.1', EPICS_PVAS_INTF_ADDR_LIST='127.0.0.1')
    proc = subprocess.Popen([sys.executable, '-m', 'epik8s_pyioc.runner', str(root / 'example.yaml')], env=env)
    prefix = 'TEST:RFS:RFSA1001:'

    def get(name):
        return read(prefix + name, timeout=1).data[0]

    def wait_for(name, value):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            assert proc.poll() is None, 'IOC process exited'
            try:
                if get(name) == value:
                    return
            except TimeoutError:
                pass
            time.sleep(0.1)
        pytest.fail(f'{name} did not reach {value}')

    try:
        wait_for('Connected', 1)
        wait_for('Simulation', 1)
        write(prefix + 'C_RFOnOff', 1, timeout=3, notify=True)
        wait_for('RFOnOff', 1)
        write(prefix + 'RFLevRef_SP', 2.5, timeout=3, notify=True)
        wait_for('RFLevRef', 2.5)
        from rfs_ioc.catalog import channels
        for channel in channels():
            assert read(prefix + channel['name'], timeout=2).data is not None
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
