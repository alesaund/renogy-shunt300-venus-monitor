"""Filtering for noisy Renogy battery-temperature samples."""

from __future__ import annotations


def _median(values: list[float]) -> float:
    """Return the median without optional Python standard-library modules."""
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


class TemperatureFilter:
    """Reject isolated temperature jumps while preserving normal movement.

    Small changes are accepted immediately. A larger jump must be repeated by
    ``confirmation_samples`` mutually consistent samples before it replaces
    the last published value.
    """

    def __init__(
        self,
        *,
        confirmation_samples: int = 3,
        jump_threshold: float = 5.0,
        candidate_tolerance: float = 2.0,
    ):
        if confirmation_samples < 1:
            raise ValueError("confirmation_samples must be at least 1")
        self.confirmation_samples = confirmation_samples
        self.jump_threshold = jump_threshold
        self.candidate_tolerance = candidate_tolerance
        self.value = None
        self._candidate: list[float] = []
        self._invalid_count = 0

    def reset(self) -> None:
        self.value = None
        self._candidate.clear()
        self._invalid_count = 0

    def _candidate_description(self) -> str:
        return ", ".join(f"{sample:.1f}" for sample in self._candidate)

    def update(self, sample: float | None) -> tuple[float | None, str | None]:
        """Return the publishable value and an optional diagnostic event."""
        if sample is None:
            self._candidate.clear()
            self._invalid_count += 1
            if self._invalid_count < self.confirmation_samples:
                return self.value, "discarded invalid temperature sample"
            self.value = None
            return None, "temperature unavailable after repeated invalid samples"

        sample = float(sample)
        self._invalid_count = 0
        if self.value is not None and abs(sample - self.value) <= self.jump_threshold:
            event = None
            if self._candidate:
                event = (
                    "discarded unconfirmed temperature jump "
                    f"[{self._candidate_description()}] °C; returned to {sample:.1f} °C"
                )
            self._candidate.clear()
            self.value = sample
            return self.value, event

        event = None
        if self._candidate and abs(sample - _median(self._candidate)) > self.candidate_tolerance:
            event = (
                "discarded inconsistent temperature candidate "
                f"[{self._candidate_description()}] °C"
            )
            self._candidate.clear()

        self._candidate.append(sample)
        if len(self._candidate) < self.confirmation_samples:
            return self.value, event

        previous = self.value
        self.value = float(_median(self._candidate))
        samples = self._candidate_description()
        self._candidate.clear()
        if previous is None:
            confirmed = f"temperature initialized at {self.value:.1f} °C from [{samples}]"
        else:
            confirmed = (
                f"confirmed temperature jump {previous:.1f} -> {self.value:.1f} °C "
                f"from [{samples}]"
            )
        return self.value, confirmed
