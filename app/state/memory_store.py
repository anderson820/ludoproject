from typing import Dict, List, Optional

from app.models.game_state import GameState


class MemoryStore:
    """In-memory storage for games and lightweight player profiles."""

    def __init__(self):
        self.games: Dict[str, GameState] = {}
        self.player_profiles: Dict[str, Dict[str, int | str]] = {}
        self._completed_games_recorded: set[str] = set()

    async def save_game(self, game: GameState):
        self.games[game.id] = game

    async def get_game(self, game_id: str) -> Optional[GameState]:
        return self.games.get(game_id)

    async def delete_game(self, game_id: str):
        if game_id in self.games:
            del self.games[game_id]

    async def list_games(self) -> List[GameState]:
        return list(self.games.values())

    async def get_active_games(self) -> List[GameState]:
        return [game for game in self.games.values() if game.status != "finished"]

    async def get_player_profile(self, profile_key: str, display_name: str) -> Dict[str, int | str]:
        if profile_key not in self.player_profiles:
            self.player_profiles[profile_key] = {
                "name": display_name,
                "matches_completed": 0,
            }
        return self.player_profiles[profile_key]

    async def record_completed_match(self, game: GameState):
        if game.id in self._completed_games_recorded:
            return

        for player in game.players:
            profile = await self.get_player_profile(player.profile_key, player.name)
            profile["matches_completed"] = int(profile.get("matches_completed", 0)) + 1

        self._completed_games_recorded.add(game.id)
