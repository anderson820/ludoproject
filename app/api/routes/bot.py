from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from pydantic import BaseModel

from app.dependencies import get_game_service
from app.services.game_service import GameService
from app.services.mcp_client import MCPClient
from app.services.llm_router import LLMRouter

router = APIRouter()


class CoachToggleRequest(BaseModel):
    enabled: bool


def get_mcp_client() -> MCPClient:
    return MCPClient()


def get_llm_router() -> LLMRouter:
    return LLMRouter()


def _build_move_prompt(game_state: Dict[str, Any], player_id: str) -> str:
    return (
        "You are a Ludo coach helping a beginner in one of their first three matches. "
        "Use the current game state and suggest the single best next move or best immediate plan for the player. "
        "If the player cannot legally move yet, explain why and what they should look for next, such as waiting for a 6 to leave home. "
        "Mention the best piece to move when a move is available, otherwise give concise next-step advice.\n\n"
        f"player_id: {player_id}\n"
        f"game_state: {game_state}"
    )


def _build_analysis_prompt(game_state: Dict[str, Any], player_id: str, move_record: Dict[str, Any]) -> str:
    return (
        "You are a Ludo coach reviewing one move made by a beginner. "
        "Explain whether the move was strong, risky, or neutral, and give one better idea if relevant. "
        "Keep it concise and useful.\n\n"
        f"player_id: {player_id}\n"
        f"move_record: {move_record}\n"
        f"game_state: {game_state}"
    )


def _player_by_id(game_state: Dict[str, Any], player_id: str) -> Dict[str, Any] | None:
    return next((player for player in game_state.get("players", []) if player.get("id") == player_id), None)


def _local_move_suggestion(game_state: Dict[str, Any], player_id: str) -> str:
    player = _player_by_id(game_state, player_id)
    if not player:
        return "Player not found in this game."

    current_roll = game_state.get("current_roll")
    pieces = player.get("pieces", [])
    home_pieces = [piece for piece in pieces if piece.get("position", {}).get("is_home")]
    board_pieces = [piece for piece in pieces if not piece.get("position", {}).get("is_home") and piece.get("position", {}).get("steps", 0) < 52]

    if current_roll is None:
        if home_pieces and not board_pieces:
            return "All your pieces are still at home. Roll the dice and look for a 6 so you can bring your first token out."
        return "Roll the dice first. If you get a 6, consider either bringing a fresh token out or taking the extra turn to build momentum."

    if home_pieces and current_roll != 6 and not board_pieces:
        return f"You rolled {current_roll}. You cannot leave home without a 6, so your best plan is to stay patient and wait for a 6 on a future turn."

    if home_pieces and current_roll == 6:
        piece = home_pieces[0]
        return f"Bring {piece['id'].split('_')[-1].replace('piece', 'piece ')} out from home. A 6 is your chance to get another token into play and keep the extra turn pressure."

    movable = []
    for piece in board_pieces:
        steps = piece.get("position", {}).get("steps", 0)
        if steps + current_roll <= 52:
            movable.append((piece, steps))

    if not movable:
        return f"You rolled {current_roll}, but none of your pieces can move safely within the finish count. Let this turn pass and look for a better setup next round."

    movable.sort(key=lambda item: item[1], reverse=True)
    piece, steps = movable[0]
    return f"Move {piece['id'].split('_')[-1].replace('piece', 'piece ')} from step {steps} to step {steps + current_roll}. It is the cleanest progress move available right now."


def _local_move_analysis(game_state: Dict[str, Any], player_id: str, move_record: Dict[str, Any]) -> str:
    player = _player_by_id(game_state, player_id)
    if not player:
        return "I could not identify the player for this move."

    if move_record.get("from_home") and move_record.get("dice_value") == 6:
        return "Strong move. Using a 6 to bring a token out from home is the correct early-game decision because it expands your options and keeps your turn alive."

    if move_record.get("captured"):
        return "Strong move. Capturing an opponent gives tempo, resets their progress, and usually justifies the risk."

    if move_record.get("extra_turn"):
        return "Solid move. Earning an extra turn keeps initiative and can help you develop another piece or push the same one safely."

    from_steps = move_record.get("from_steps", 0)
    to_steps = move_record.get("to_steps", 0)
    if to_steps > from_steps:
        return f"Reasonable move. Advancing from step {from_steps} to {to_steps} improved your position, though the best follow-up depends on your next roll and opponent pressure."

    return "Neutral move. It was legal, but it did not create a big tactical swing. Keep looking for chances to leave home, capture, or secure an extra turn."


async def _suggest_with_fallback(
    game_state: Dict[str, Any], player_id: str, mcp_client: MCPClient, llm_router: LLMRouter
) -> Dict[str, Any]:
    try:
        suggestion = await mcp_client.suggest_move(game_state, player_id)
        return {"source": "mcp", "suggestion": suggestion}
    except Exception as mcp_error:
        if not llm_router.is_configured():
            return {
                "source": "local_fallback",
                "suggestion": _local_move_suggestion(game_state, player_id),
                "mcp_error": str(mcp_error),
                "llm_error": "Claude is not configured",
            }

        try:
            suggestion = await llm_router.generate_response(_build_move_prompt(game_state, player_id))
            return {"source": "claude_fallback", "suggestion": suggestion, "mcp_error": str(mcp_error)}
        except Exception as llm_error:
            return {
                "source": "local_fallback",
                "suggestion": _local_move_suggestion(game_state, player_id),
                "mcp_error": str(mcp_error),
                "llm_error": str(llm_error),
            }


async def _analyze_with_fallback(
    game_state: Dict[str, Any],
    player_id: str,
    move_record: Dict[str, Any],
    mcp_client: MCPClient,
    llm_router: LLMRouter,
) -> Dict[str, Any]:
    try:
        analysis = await mcp_client.analyze_game(game_state)
        return {"source": "mcp", "analysis": analysis}
    except Exception as mcp_error:
        if not llm_router.is_configured():
            return {
                "source": "local_fallback",
                "analysis": _local_move_analysis(game_state, player_id, move_record),
                "mcp_error": str(mcp_error),
                "llm_error": "Claude is not configured",
            }

        try:
            analysis = await llm_router.generate_response(_build_analysis_prompt(game_state, player_id, move_record))
            return {"source": "claude_fallback", "analysis": analysis, "mcp_error": str(mcp_error)}
        except Exception as llm_error:
            return {
                "source": "local_fallback",
                "analysis": _local_move_analysis(game_state, player_id, move_record),
                "mcp_error": str(mcp_error),
                "llm_error": str(llm_error),
            }


@router.get("/bot/games/{game_id}/coach/{player_id}")
async def get_player_coach_status(
    game_id: str,
    player_id: str,
    game_service: GameService = Depends(get_game_service),
):
    try:
        return await game_service.get_coaching_status(game_id, player_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bot/games/{game_id}/coach/{player_id}/toggle")
async def toggle_player_coach(
    game_id: str,
    player_id: str,
    payload: CoachToggleRequest,
    game_service: GameService = Depends(get_game_service),
):
    try:
        return await game_service.set_player_coaching(game_id, player_id, payload.enabled)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bot/games/{game_id}/suggest-move")
async def suggest_move_for_game(
    game_id: str,
    player_id: str,
    game_service: GameService = Depends(get_game_service),
    mcp_client: MCPClient = Depends(get_mcp_client),
    llm_router: LLMRouter = Depends(get_llm_router),
):
    try:
        game = await game_service.get_game(game_id)
        if not game:
            raise HTTPException(status_code=404, detail="Game not found")

        coaching_status = await game_service.get_coaching_status(game_id, player_id)
        if not coaching_status["coaching_enabled"]:
            return {"coaching_enabled": False, "message": "Coaching is only available for the first three matches."}

        result = await _suggest_with_fallback(game.model_dump(), player_id, mcp_client, llm_router)
        return {"coaching_enabled": True, **result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/bot/games/{game_id}/analyze-player-move")
async def analyze_player_move(
    game_id: str,
    player_id: str,
    game_service: GameService = Depends(get_game_service),
    mcp_client: MCPClient = Depends(get_mcp_client),
    llm_router: LLMRouter = Depends(get_llm_router),
):
    try:
        game = await game_service.get_game(game_id)
        if not game:
            raise HTTPException(status_code=404, detail="Game not found")

        coaching_status = await game_service.get_coaching_status(game_id, player_id)
        if not coaching_status["coaching_enabled"]:
            return {"coaching_enabled": False, "message": "Coaching is only available for the first three matches."}

        move_record = next((move for move in reversed(game.move_history) if move.player_id == player_id), None)
        if not move_record:
            return {"coaching_enabled": True, "message": "No move from this player to analyze yet."}

        result = await _analyze_with_fallback(
            game.model_dump(),
            player_id,
            move_record.model_dump(),
            mcp_client,
            llm_router,
        )
        move_record.analysis = result["analysis"] if isinstance(result["analysis"], str) else str(result["analysis"])
        await game_service.store.save_game(game)
        return {"coaching_enabled": True, "move": move_record.model_dump(), **result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/bot/config")
async def get_bot_config(
    mcp_client: MCPClient = Depends(get_mcp_client),
    llm_router: LLMRouter = Depends(get_llm_router),
):
    try:
        mcp_config = await mcp_client.get_config()
        return {
            "config": {
                "mcp": mcp_config,
                "claude": llm_router.get_config_status(),
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
