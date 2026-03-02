import httpx
from loguru import logger
from sqlalchemy import select

from app import Settings
from app.context import PluginContext
from app.db import get_session, init_db
from app.db.models import Credentials
from app.registration import register_with_registry, verify_token
from app.statemachine import State, StateMachine

TRANSITIONS: dict[str, list[str]] = {
    "LOAD_CONFIG": ["REGISTER", "VERIFY_AUTH"],
    "REGISTER": ["STORE_CREDENTIALS", "REGISTRATION_FAILED"],
    "REGISTRATION_FAILED": ["LOAD_CONFIG"],
    "STORE_CREDENTIALS": ["VERIFY_AUTH", "STORAGE_FAILED"],
    "STORAGE_FAILED": ["LOAD_CONFIG"],
    "VERIFY_AUTH": ["SERVE", "AUTH_FAILED"],
    "AUTH_FAILED": ["LOAD_CONFIG"],
}

STATE_STATUS: dict[str, str] = {
    "SERVE": "healthy",
    "LOAD_CONFIG": "starting",
    "REGISTER": "registering",
    "STORE_CREDENTIALS": "storing_credentials",
    "VERIFY_AUTH": "verifying",
    "REGISTRATION_FAILED": "registration_failed",
    "STORAGE_FAILED": "storage_failed",
    "AUTH_FAILED": "auth_failed",
}


class Lifecycle:
    def __init__(self, max_retries: int = 3) -> None:
        self._logger = logger.bind(classname="Lifecycle")
        self._max_retries = max_retries
        self._retries = 0
        self._context: PluginContext | None = None
        self._machine: StateMachine | None = None

    @property
    def context(self) -> PluginContext | None:
        return self._context

    @property
    def state(self) -> str:
        if self._machine is None:
            return "UNINITIALIZED"
        return self._machine.current.name

    @property
    def status(self) -> str:
        return STATE_STATUS.get(self.state, "unknown")

    async def _action_load_config(self) -> str:
        async for session in get_session(Settings.database_url):
            result = await session.execute(
                select(Credentials).order_by(Credentials.created_at.desc()).limit(1)
            )
            creds = result.scalar_one_or_none()
            if creds:
                self._logger.info(
                    f"Found existing credentials (plugin_id={creds.plugin_id})"
                )
                self._context = PluginContext(
                    plugin_id=creds.plugin_id, token=creds.token
                )
                return "VERIFY_AUTH"
        self._logger.info("No existing credentials found")
        return "REGISTER"

    async def _action_register(self) -> str:
        try:
            plugin_id, token = await register_with_registry()
            self._context = PluginContext(plugin_id=plugin_id, token=token)
            return "STORE_CREDENTIALS"
        except (httpx.HTTPStatusError, httpx.ConnectError) as e:
            self._logger.error(f"Registration failed: {e}")
            return "REGISTRATION_FAILED"

    async def _action_store_credentials(self) -> str:
        try:
            ctx = self._context
            async for session in get_session(Settings.database_url):
                session.add(
                    Credentials(plugin_id=ctx.plugin_id, token=ctx.token)  # type: ignore[union-attr]
                )
                await session.commit()
            self._logger.info("Credentials stored in database")
            return "VERIFY_AUTH"
        except Exception as e:
            self._logger.error(f"Failed to store credentials: {e}")
            return "STORAGE_FAILED"

    async def _action_verify_auth(self) -> str:
        try:
            await verify_token(self._context.token)  # type: ignore[union-attr]
            return "SERVE"
        except httpx.HTTPStatusError as e:
            self._logger.error(f"Auth verification failed: {e}")
            return "AUTH_FAILED"
        except Exception as e:
            self._logger.error(f"Auth verification error: {e}")
            return "AUTH_FAILED"

    async def _action_retry(self) -> str:
        self._retries += 1
        if self._retries >= self._max_retries:
            self._logger.error(f"Max retries ({self._max_retries}) reached, giving up")
            raise RuntimeError(f"Lifecycle failed after {self._max_retries} retries")
        self._logger.warning(f"Retrying (attempt {self._retries}/{self._max_retries})")
        self._context = None
        return "LOAD_CONFIG"

    def _build_machine(self) -> StateMachine:
        states: dict[str, State] = {
            "LOAD_CONFIG": State(name="LOAD_CONFIG", action=self._action_load_config),
            "REGISTER": State(name="REGISTER", action=self._action_register),
            "REGISTRATION_FAILED": State(
                name="REGISTRATION_FAILED", action=self._action_retry
            ),
            "STORE_CREDENTIALS": State(
                name="STORE_CREDENTIALS", action=self._action_store_credentials
            ),
            "STORAGE_FAILED": State(name="STORAGE_FAILED", action=self._action_retry),
            "VERIFY_AUTH": State(name="VERIFY_AUTH", action=self._action_verify_auth),
            "AUTH_FAILED": State(name="AUTH_FAILED", action=self._action_retry),
            "SERVE": State(name="SERVE"),
        }
        return StateMachine(
            states=states, transitions=TRANSITIONS, initial="LOAD_CONFIG"
        )

    async def start(self) -> None:
        await init_db(Settings.database_url)
        self._machine = self._build_machine()
        await self._machine.run()
