from pydantic import BaseModel, ConfigDict


class PluginContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    plugin_id: str
    token: str
