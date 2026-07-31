"""Temperature alarm helpers with hysteresis."""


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
