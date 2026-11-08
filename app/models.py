from pydantic import BaseModel

class Video(BaseModel):
    id: int
    title: str
    views: int = 0
    is_public: bool = True