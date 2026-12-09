from dataclasses import dataclass, field

from .infrastructure.adapters import SystemClock
from .infrastructure.realtime.broker import MemoryBroker


@dataclass
class Container:
    broker: MemoryBroker
    clock: SystemClock = field(default_factory=SystemClock)

    @classmethod
    def from_settings(cls) -> "Container":
        return cls(broker=MemoryBroker())
