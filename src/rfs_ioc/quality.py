"""Per-record measurement quality, separate from transport failures."""
import math


def nonfinite_values(values):
    return {name: value for name, value in values.items()
            if isinstance(value, float) and not math.isfinite(value)}


class QualityPublisher:
    def __init__(self):
        self.invalid_names = frozenset()

    def publish(self, task, values, publish_valid, invalid_severity, read_alarm):
        invalid = nonfinite_values(values)
        # Never pass NaN setpoints through iocmng's equality-based write echo
        # suppression. NaN != NaN could otherwise trigger an unintended write.
        publish_valid({name: value for name, value in values.items() if name not in invalid})
        for name, value in invalid.items():
            spec = task._driver_specs[name]
            task.link_values[name] = value
            if not spec.writable:
                task.pvs[name].set(value, severity=invalid_severity, alarm=read_alarm)
            # Output records have no severity argument to set(). Keep the last
            # requested setpoint; its separate readback carries the invalid alarm.
        names = frozenset(invalid)
        summary = ', '.join(sorted(names))
        if names != self.invalid_names:
            if names:
                task.logger.warning('Non-finite measurements (connection retained): %s', summary)
            else:
                task.logger.info('All measurements are finite again')
        self.invalid_names = names
        task.pvs['InvalidCount'].set(len(names))
        task.pvs['DataQuality'].set(('Invalid: ' + summary)[:39] if names else 'OK',
                                   severity=invalid_severity if names else 0,
                                   alarm=read_alarm if names else 0)
