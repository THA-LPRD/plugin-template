from collections.abc import Awaitable, Callable

from loguru import logger
from pydantic import BaseModel, ConfigDict

_logger = logger.bind(classname="StateMachine")

AsyncCallback = Callable[[], Awaitable[None]]
AsyncAction = Callable[[], Awaitable[str]]
TransitionHook = Callable[[str, str], Awaitable[None]]


class InvalidTransition(Exception):
    def __init__(self, from_state: str, to_state: str) -> None:
        self.from_state = from_state
        self.to_state = to_state
        super().__init__(f"Invalid transition: {from_state} → {to_state}")


class State(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    on_enter: AsyncCallback | None = None
    action: AsyncAction | None = None
    on_exit: AsyncCallback | None = None

    def __hash__(self) -> int:
        return hash(self.name)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, State):
            return self.name == other.name
        return NotImplemented


class StateMachine:
    def __init__(
        self,
        states: dict[str, State],
        transitions: dict[str, list[str]],
        initial: str,
        on_transition: TransitionHook | None = None,
    ) -> None:
        self._states = states
        self._transitions = transitions
        self._current = states[initial]
        self._on_transition = on_transition
        _logger.info(f"Initialized in state: {initial}")

    @property
    def current(self) -> State:
        return self._current

    async def transition(self, to_state: str) -> None:
        allowed = self._transitions.get(self._current.name, [])
        if to_state not in allowed:
            raise InvalidTransition(self._current.name, to_state)

        old = self._current
        new = self._states[to_state]

        if old.on_exit:
            await old.on_exit()

        if self._on_transition:
            await self._on_transition(old.name, new.name)

        self._current = new
        _logger.info(f"{old.name} → {new.name}")

        if new.on_enter:
            await new.on_enter()

    async def run(self) -> None:
        while self._current.action:
            next_state = await self._current.action()
            await self.transition(next_state)
