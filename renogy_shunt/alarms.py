"""Temperature alarm helpers with hysteresis."""


class AlarmDebouncer:
    """Apply an alarm-state change only after repeated identical requests."""

    def __init__(self, confirmation_samples=3):
        if confirmation_samples < 1:
            raise ValueError("confirmation_samples must be at least 1")
        self.confirmation_samples = confirmation_samples
        self.state = 0
        self._candidate = None
        self._count = 0

    def reset(self):
        self.state = 0
        self._candidate = None
        self._count = 0

    def update(self, requested_state):
        if requested_state == self.state:
            self._candidate = None
            self._count = 0
            return self.state
        if requested_state != self._candidate:
            self._candidate = requested_state
            self._count = 1
        else:
            self._count += 1
        if self._count >= self.confirmation_samples:
            self.state = requested_state
            self._candidate = None
            self._count = 0
        return self.state


def low_temperature_alarm(
    temperature,
    previous=0,
    *,
    warning=8.0,
    alarm=3.0,
    hysteresis=2.0,
):
    if temperature <= alarm:
        return 2
    if previous == 2 and temperature < alarm + hysteresis:
        return 2
    if temperature <= warning:
        return 1
    if previous == 1 and temperature < warning + hysteresis:
        return 1
    return 0


def high_temperature_alarm(
    temperature,
    previous=0,
    *,
    warning=45.0,
    alarm=50.0,
    hysteresis=2.0,
):
    if temperature >= alarm:
        return 2
    if previous == 2 and temperature > alarm - hysteresis:
        return 2
    if temperature >= warning:
        return 1
    if previous == 1 and temperature > warning - hysteresis:
        return 1
    return 0
