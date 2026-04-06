from pydantic import BaseModel
from typing import List

class Position(BaseModel):
    is_home: bool = True
    steps: int = 0

class Piece(BaseModel):
    id: str
    position: Position

class Player(BaseModel):
    id: str
    name: str
    color: str = "red"
    profile_key: str = ""
    matches_played: int = 0
    coaching_enabled: bool = False
    coaching_active: bool = True
    pieces: List[Piece] = []
    
    def __init__(self, **data):
        super().__init__(**data)
        # Initialize 4 pieces for each player
        if not self.pieces:
            self.pieces = [
                Piece(id=f"{self.id}_piece_{i}", position=Position(is_home=True, steps=0))
                for i in range(4)
            ]
    
    class Config:
        from_attributes = True
