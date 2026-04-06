from fastapi import APIRouter, Depends, HTTPException
from typing import List

from app.models.game_state import GameState
from app.services.game_service import GameService
from app.dependencies import get_game_service

router = APIRouter()

@router.post("/games")
async def create_game(
    player_name: str,
    desired_players: int = 2,
    game_service: GameService = Depends(get_game_service)
):
    """Create a new Ludo game"""
    try:
        game = await game_service.create_game(player_name, desired_players)
        return {"game": game, "player_id": game.players[0].id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/games/{game_id}", response_model=GameState)
async def get_game(
    game_id: str,
    game_service: GameService = Depends(get_game_service)
):
    """Get game state by ID"""
    game = await game_service.get_game(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Game not found")
    return game

@router.post("/games/{game_id}/join")
async def join_game(
    game_id: str,
    player_name: str,
    game_service: GameService = Depends(get_game_service)
):
    """Join an existing game"""
    try:
        game = await game_service.join_game(game_id, player_name)
        return {"game": game, "player_id": game_service.get_last_player_id(game)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/games", response_model=List[GameState])
async def list_games(
    game_service: GameService = Depends(get_game_service)
):
    """List all active games"""
    return await game_service.list_games()
