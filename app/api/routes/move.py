from fastapi import APIRouter, Depends, HTTPException

from app.models.move import Move
from app.services.game_service import GameService
from app.dependencies import get_game_service

router = APIRouter()

@router.post("/games/{game_id}/roll")
async def roll_dice(
    game_id: str,
    player_id: str,
    game_service: GameService = Depends(get_game_service)
):
    """Roll dice for a player"""
    try:
        result = await game_service.roll_dice(game_id, player_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/games/{game_id}/move")
async def make_move(
    game_id: str,
    move: Move,
    game_service: GameService = Depends(get_game_service)
):
    """Make a move in the game"""
    try:
        result = await game_service.make_move(game_id, move)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/games/{game_id}/valid-moves")
async def get_valid_moves(
    game_id: str,
    player_id: str,
    dice_value: int | None = None,
    game_service: GameService = Depends(get_game_service)
):
    """Get valid moves for a player with given dice value"""
    try:
        moves = await game_service.get_valid_moves(game_id, player_id, dice_value)
        return {"valid_moves": moves}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
