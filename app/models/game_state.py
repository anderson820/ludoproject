from pydantic import BaseModel, Field
from typing import List, Optional
from app.models.player import Player, Position, Piece


class MoveRecord(BaseModel):
    turn: int
    player_id: str
    player_name: str
    piece_id: str
    dice_value: int
    from_steps: int
    to_steps: int
    from_home: bool
    to_home: bool = False
    captured: bool = False
    extra_turn: bool = False
    analysis: Optional[str] = None

class GameState(BaseModel):
    id: str
    players: List[Player]
    current_player: str
    desired_players: int = 2
    status: str = "waiting"  # waiting, active, finished
    winner: Optional[str] = None
    current_roll: Optional[int] = None
    turn_phase: str = "roll"  # roll, move, finished
    last_action: Optional[str] = None
    completed_at: Optional[str] = None
    move_history: List[MoveRecord] = Field(default_factory=list)
    
    class Config:
        from_attributes = True
