from pydantic import BaseModel


class Rendition(BaseModel):
    name: str
    height: int
    playlist: str


class Video(BaseModel):
    id: str
    source: str
    duration: float
    playlist: str
    renditions: list[Rendition]

