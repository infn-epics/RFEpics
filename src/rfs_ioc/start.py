"""START sequence from RF_Accumulator.vi, executed in the driver worker."""
import logging
import math
import threading
import time

log = logging.getLogger(__name__)


class StartSequence:
    def __init__(self, use_tune=True, wait_timeout=30.0):
        if not math.isfinite(wait_timeout) or wait_timeout <= 0:
            raise ValueError('start_wait_timeout must be positive and finite')
        self.use_tune = bool(use_tune)
        self.wait_timeout = wait_timeout
        self.stopped = threading.Event()
        self.publish = lambda values: None
        self.values = dict(StartUseTune=int(self.use_tune), StartBusy=0,
                           StartTuneUsed=0, StartState='Idle')

    def set_use_tune(self, value):
        if value not in (0, 1):
            raise ValueError('StartUseTune must be 0 or 1')
        self.use_tune = bool(value)
        self.values['StartUseTune'] = int(value)

    def check_stop(self):
        if self.stopped.is_set():
            raise InterruptedError('START interrupted by IOC shutdown')

    def pause(self, seconds):
        if self.stopped.wait(seconds):
            self.check_stop()

    def run(self, driver, diagnostics, simulated=False):
        use_tune = self.use_tune  # Snapshot for this invocation.
        phase = 'Initial read'
        self.values.update(StartBusy=1, StartTuneUsed=int(use_tune))
        diagnostics['CommandError'] = ''

        def publish():
            status = {key: diagnostics[key] for key in
                      ('CommandStatus', 'CommandError', 'LastCommand', 'LastCommandTime')}
            self.publish(dict(status, **self.values))

        def state(value):
            nonlocal phase
            phase = value
            self.values['StartState'] = value
            diagnostics['CommandStatus'] = 'START: ' + value
            log.info('%s START: %s (TUNE=%s)', driver.element, value, use_tune)
            publish()
            self.check_stop()

        def read():
            self.check_stop()
            # Keep telemetry and progress visible while the normal worker poll
            # is occupied by START. Never publish command records as readbacks.
            values = driver.read(driver.start_read_names)
            self.publish(values)
            return values

        def wait_until(predicate):
            deadline = time.monotonic() + self.wait_timeout
            while True:
                values = read()
                # Check even after a slow cache read. Cache has its own timeout.
                if time.monotonic() >= deadline:
                    raise TimeoutError(f'{phase}: timeout after {self.wait_timeout:g}s')
                if predicate(values):
                    return
                self.pause(min(0.2, max(0, deadline - time.monotonic())))

        def write(channel, value):
            self.check_stop()
            driver.write(channel, value)

        try:
            state('Initial read')
            driver.require_commands()
            values = read()
            state('Switching off')
            for channel in ('RFOnOff', 'AGCOnOff', 'TnrMnAt'):
                if values[channel]:
                    write('C_' + channel, 0)
            state('Wait channels OFF')
            wait_until(lambda v: not any(v[n] for n in ('RFOnOff', 'AGCOnOff', 'TnrMnAt')))
            state('TUNE 100000' if use_tune else 'TUNE skipped')
            if use_tune:
                driver.send_start_tune()
            state('Wait Busy after TUNE')
            # Match LabVIEW: wait for false, not for a true->false transition.
            wait_until(lambda v: not v['Busy'])
            state('ResetPLC ON')
            write('C_ResetPLC', 1)
            state('ResetPLC pulse 500 ms')
            self.pause(0.5)
            state('ResetPLC OFF')
            write('C_ResetPLC', 0)
            state('Wait Busy after reset')
            wait_until(lambda v: not v['Busy'])
            state('RF ON')
            write('C_RFOnOff', 1)
            state('RF delay 5 s')
            self.pause(5.0)
            state('AGC ON')
            write('C_AGCOnOff', 1)
            state('Tuner ON')
            write('C_TnrMnAt', 1)
            if driver.element != 'RFSA1001':
                state('RF feedback 5.0')
                write('RfFbkOn_SP', 5.0)
            self.values['StartState'] = 'Completed'
            diagnostics.update(CommandStatus='START simulated' if simulated else 'START queued; HW not verified',
                               CommandError='')
        except Exception as exc:
            self.values['StartState'] = ('Failed: ' + phase)[:39]
            diagnostics.update(CommandStatus='START failed', CommandError=str(exc)[:39])
            log.error('%s START stopped at %s: %s; no retry or later steps', driver.element, phase, exc)
            raise
        finally:
            self.values['StartBusy'] = 0
            publish()
