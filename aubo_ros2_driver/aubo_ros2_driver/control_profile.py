"""Select control frequency from an explicit profile, override, or YAML.

A3 ``auto`` with no ``update_rate`` uses the 2026-12-03 A3_L continuous
trajectory measurement: 175 Hz, which was valid together with servo mode 5
and ``servo_period:=auto``.
"""

A3_MODELS = ("aubo_A3", "aubo_A3_L", "aubo_A3_R")
A3_MEASURED_UPDATE_RATE_HZ = 175


def resolve_update_rate(robot_type, profile, override, configured_rate):
    if profile not in ('auto', 'es', 'legacy', 'custom'):
        raise ValueError('controller_profile must be auto, es, legacy or custom')
    if override:
        rate = int(override)
    elif profile == 'es':
        rate = 100
    elif profile == 'legacy':
        rate = 200
    elif profile == 'auto' and robot_type in A3_MODELS:
        rate = A3_MEASURED_UPDATE_RATE_HZ
    else:
        rate = int(configured_rate)
    if not 25 <= rate <= 500:
        raise ValueError('update_rate must be an integer between 25 and 500 Hz')
    return rate


def resolve_servo_period(value, rate):
    """Explicit auto pairs servoJoint execution time to the nominal call rate."""
    import math
    period = 1.0 / rate if value == 'auto' else float(value)
    if not math.isfinite(period) or not .002 <= period <= .02:
        raise ValueError('servo_period must be auto or a finite value in .002..02s')
    if 1.0 / rate >= 5.0 * period:
        raise ValueError('control period must leave margin within the 5*t watchdog')
    return period
