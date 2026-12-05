from pydantic import BaseModel, ConfigDict

class Files(BaseModel):
    id: int
    file_type: str
    size: int
    name: str
    remote_storage_url: str
    user_id: int
    model_config = ConfigDict(from_attributes=True)