from datetime import datetime, UTC
from typing import List, Optional
from uuid import uuid4

from app.models.game_state import GameState
from app.models.player import Player
from app.models.move import Move
from app.services.game_engine import GameEngine
from app.state.memory_store import MemoryStore
from app.utils.constants import MAX_PLAYERS, PLAYER_COLORS


class GameService:
    """Orchestrates game operations, shared profiles, and persisted turn state."""

    def __init__(self, game_engine: GameEngine, store: MemoryStore):
        self.game_engine = game_engine
        self.store = store

    async def create_game(self, player_name: str, desired_players: int = 2) -> GameState:
        if desired_players < 2 or desired_players > MAX_PLAYERS:
            raise ValueError("Desired players must be between 2 and 4")
        game_id = str(uuid4())
        player = await self._build_player(player_name, 0)
        game_state = GameState(
            id=game_id,
            players=[player],
            current_player=player.id,
            desired_players=desired_players,
            status="waiting",
            turn_phase="roll",
            last_action=f"{player.name} created the game.",
        )
        await self.store.save_game(game_state)
        return game_state

    async def get_game(self, game_id: str) -> Optional[GameState]:
        return await self.store.get_game(game_id)

    async def join_game(self, game_id: str, player_name: str) -> GameState:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        if game.status == "finished":
            raise ValueError("Game already finished")
        if len(game.players) >= game.desired_players:
            raise ValueError("Game is full")

        player = await self._build_player(player_name, len(game.players))
        game.players.append(player)
        if len(game.players) >= 2:
            game.status = "active"
        game.last_action = f"{player.name} joined the game."
        await self.store.save_game(game)
        return game

    async def list_games(self) -> List[GameState]:
        return await self.store.list_games()

    async def roll_dice(self, game_id: str, player_id: str) -> dict:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        if game.status == "waiting":
            raise ValueError("Need at least 2 players to start")
        if game.status == "finished":
            raise ValueError("Game is already finished")
        if game.current_player != player_id:
            raise ValueError("Not your turn")
        if game.turn_phase != "roll":
            raise ValueError("You must complete the pending move first")

        dice_value = self.game_engine.roll_dice()
        valid_moves = self.game_engine.get_valid_moves(game, player_id, dice_value)
        player = self._require_player(game, player_id)

        game.current_roll = dice_value
        if valid_moves:
            game.turn_phase = "move"
            game.last_action = f"{player.name} rolled a {dice_value}."
        else:
            game.current_roll = None
            game.turn_phase = "roll"
            game.current_player = self.game_engine._get_next_player(game)
            next_player = self._require_player(game, game.current_player)
            game.last_action = f"{player.name} rolled a {dice_value} and had no valid moves. {next_player.name}'s turn."

        await self.store.save_game(game)
        return {
            "dice_value": dice_value,
            "valid_moves": [move.model_dump() for move in valid_moves],
            "game": game.model_dump(),
        }

    async def make_move(self, game_id: str, move: Move) -> GameState:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        if game.current_player != move.player_id:
            raise ValueError("Not your turn")
        if game.turn_phase != "move":
            raise ValueError("Roll the dice before moving")
        if game.current_roll is None:
            raise ValueError("No pending dice roll")
        if move.dice_value != game.current_roll:
            raise ValueError("Move dice value does not match the current roll")
        if not self.game_engine.is_valid_move(game, move):
            raise ValueError("Invalid move")

        updated_game = self.game_engine.execute_move(game, move)
        if updated_game.status == "finished" and not updated_game.completed_at:
            updated_game.completed_at = datetime.now(UTC).isoformat()
            await self.store.record_completed_match(updated_game)
        await self.store.save_game(updated_game)
        return updated_game

    async def get_valid_moves(self, game_id: str, player_id: str, dice_value: Optional[int] = None) -> List[Move]:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        resolved_dice_value = dice_value if dice_value is not None else game.current_roll
        if resolved_dice_value is None:
            return []
        return self.game_engine.get_valid_moves(game, player_id, resolved_dice_value)

    async def get_coaching_status(self, game_id: str, player_id: str) -> dict:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        player = self._require_player(game, player_id)
        current_match_number = player.matches_played + 1
        return {
            "player_id": player.id,
            "player_name": player.name,
            "coaching_enabled": player.coaching_enabled and player.coaching_active,
            "coaching_eligible": player.coaching_enabled,
            "coaching_active": player.coaching_active,
            "matches_completed": player.matches_played,
            "current_match_number": current_match_number,
            "remaining_coached_matches": max(0, 3 - player.matches_played),
        }

    async def set_player_coaching(self, game_id: str, player_id: str, enabled: bool) -> dict:
        game = await self.get_game(game_id)
        if not game:
            raise ValueError("Game not found")
        player = self._require_player(game, player_id)
        if not player.coaching_enabled and enabled:
            raise ValueError("Coaching is only available for the first three matches")
        player.coaching_active = enabled
        await self.store.save_game(game)
        return await self.get_coaching_status(game_id, player_id)

    def get_last_player_id(self, game: GameState) -> str:
        return game.players[-1].id

    async def _build_player(self, player_name: str, player_index: int) -> Player:
        profile_key = self._profile_key(player_name)
        profile = await self.store.get_player_profile(profile_key, player_name)
        matches_completed = int(profile.get("matches_completed", 0))
        return Player(
            id=str(uuid4()),
            name=player_name,
            color=PLAYER_COLORS[player_index],
            profile_key=profile_key,
            matches_played=matches_completed,
            coaching_enabled=matches_completed < 3,
            coaching_active=matches_completed < 3,
        )

    def _profile_key(self, player_name: str) -> str:
        return " ".join(player_name.strip().lower().split())

    def _require_player(self, game: GameState, player_id: str) -> Player:
        player = next((item for item in game.players if item.id == player_id), None)
        if not player:
            raise ValueError("Player not found")
        return player
