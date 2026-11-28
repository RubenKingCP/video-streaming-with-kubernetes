from pydantic import BaseModel, computed_field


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

    @computed_field  # type: ignore[prop-decorator]
    @property
    def url(self) -> str:
        return f"/hls/{self.id}/{self.playlist}"
