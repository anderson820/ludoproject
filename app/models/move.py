from pydantic import BaseModel

class Move(BaseModel):
    player_id: str
    piece_id: str
    dice_value: int
    
    class Config:
        from_attributes = True