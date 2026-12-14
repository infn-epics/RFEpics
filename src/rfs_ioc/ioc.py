"""epik8s-pyioc entrypoint, using iocmng/pythonSoftIOC for CA and PVA."""
from __future__ import annotations

import logging
import os
import signal
import threading

import numpy as np
from iocmng.base.task import TaskBase
from iocmng.core.plugin_spec import PluginSpec

from .driver import element_for, make_driver, make_dcs
from .catalog import ioc_config
from .quality import QualityPublisher

log = logging.getLogger(__name__)

def error_chars(message):
    return np.frombuffer(message.encode("utf-8")[:240].ljust(240, b"\0"), dtype=np.uint8)


class DeviceIOC(TaskBase):
    def __init__(self, *args, device, **kwargs):
        self.device = device
        self.quality = QualityPublisher()
        super().__init__(*args, **kwargs)

    def initialize(self):
        pass

    def execute(self):
        pass

    def cleanup(self):
        pass

    def create_driver(self):
        self.rfs_driver = make_driver(self.device)
        self.rfs_driver.start.publish = self._on_driver_values
        return self.rfs_driver

    def build_pvs(self):
        from softioc import builder
        super().build_pvs()
        self.pvs["Connected"] = builder.boolIn(
            "Connected", initial_value=0, ZNAM="Disconnected", ONAM="Connected", ZSV="MAJOR")
        self.pvs["LastError"] = builder.stringIn("LastError", initial_value="")
        self.pvs['InvalidCount'] = builder.longIn('InvalidCount', initial_value=0)
        self.pvs['DataQuality'] = builder.stringIn('DataQuality', initial_value='Awaiting data')
        self.pvs["LastErrorLong"] = builder.WaveformIn(
            "LastErrorLong", initial_value=error_chars(""), length=240, FTVL="CHAR")

    def on_driver_connection(self, connected):
        log.info('%s: driver %s', self.device.prefix.rstrip(':'), 'connected' if connected else 'disconnected')
        self.pvs["Connected"].set(int(connected))
        if not connected:
            from softioc import alarm
            self.pvs['DataQuality'].set('Disconnected', severity=alarm.INVALID_ALARM, alarm=alarm.COMM_ALARM)

    def _on_driver_values(self, values):
        from softioc import alarm
        self.quality.publish(self, values, super()._on_driver_values,
                             alarm.INVALID_ALARM, alarm.READ_ALARM)

    def on_driver_error(self, message):
        if message:
            log.error('%s: %s', self.device.prefix, message)
        self.pvs["LastError"].set(message.encode("utf-8")[:39].decode("utf-8", errors="ignore"))
        self.pvs["LastErrorLong"].set(error_chars(message))

    def on_driver_recovered(self):
        self.on_driver_error("")


def run(instance):
    # Imports may already have installed a root handler: basicConfig without
    # force can silently leave its WARNING level in place.
    logging.basicConfig(level=instance.log_level, force=True,
                        format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    log.info('RFS startup: %d device(s)', len(instance.devices))
    from iocmng.core import pv_client
    from softioc import asyncio_dispatcher, builder, softioc

    for device in instance.devices:
        element_for(device)
        if not device.simulate and not device.server:
            raise ValueError('server is required in real mode')
        if not device.simulate:
            make_dcs(device)  # Fail on invalid DCS configuration before iocInit.
    addresses = instance.interfaces.replace(",", " ").strip()
    if addresses and addresses != "0.0.0.0":
        os.environ["EPICS_CAS_INTF_ADDR_LIST"] = addresses
        os.environ["EPICS_PVAS_INTF_ADDR_LIST"] = addresses
    for key in ('EPICS_CAS_INTF_ADDR_LIST', 'EPICS_CA_SERVER_PORT',
                'EPICS_CAS_SERVER_PORT', 'EPICS_PVAS_INTF_ADDR_LIST'):
        log.info('%s=%s', key, os.environ.get(key, '<default>'))
    log.info('Initializing EPICS client services')
    pv_client.init(pva=False)
    log.info('EPICS client services initialized')
    tasks = []
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    try:
        for device in instance.devices:
            log.info('Building PVs: prefix=%s element=%s simulate=%s',
                     device.prefix, element_for(device), device.simulate)
            config = ioc_config(element_for(device))
            config['arguments']['inputs']['StartUseTune']['value'] = int(getattr(device, 'start_use_tune', True))
            parameters = {**instance.params, **device.params}
            # Use our coherent demonstration driver, not iocmng's generic simulator.
            parameters["simulate"] = False
            spec = PluginSpec.from_config(config=config, parameters_override=parameters,
                                          default_prefix=device.name or instance.iocname)
            task = DeviceIOC(name=device.name or instance.iocname, plugin_spec=spec, device=device)
            task.pv_prefix = device.prefix.rstrip(":")
            task.build_pvs()
            tasks.append(task)
        log.info('Loading database: %d records', sum(len(t.pvs) for t in tasks))
        builder.LoadDatabase()
        log.info('Starting EPICS server (iocInit)')
        softioc.iocInit(asyncio_dispatcher.AsyncioDispatcher())
        log.info('EPICS server initialized')
        for task in tasks:
            log.info('Starting device task: %s', task.name)
            task.initialize()
            task.start()
        log.info('IOC running; waiting for Ctrl+C. This wait is normal, not a startup hang.')
        for task in tasks:
            log.info('CA probe PV: %s:Connected', task.pv_prefix)
        stop.wait()
    finally:
        for task in tasks:
            driver = getattr(task, 'rfs_driver', None)
            if driver is not None:
                driver.start.stopped.set()
        for task in reversed(tasks):
            task.stop()
        pv_client.close()
    return 0
