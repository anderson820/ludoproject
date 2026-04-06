from typing import List, Optional

from app.models.game_state import GameState, MoveRecord
from app.models.player import Player, Piece, Position
from app.models.move import Move
from app.utils.constants import BOARD_SIZE, HOME_POSITIONS, PLAYER_COLORS, SAFE_POSITIONS
from app.utils.dice import Dice


class GameEngine:
    """Core Ludo game logic for a local multiplayer match."""

    def __init__(self):
        self.dice = Dice()

    def roll_dice(self) -> int:
        return self.dice.roll()

    def get_valid_moves(self, game_state: GameState, player_id: str, dice_value: int) -> List[Move]:
        player = self._get_player(game_state, player_id)
        if not player:
            return []

        valid_moves: List[Move] = []
        for piece in player.pieces:
            move = Move(player_id=player_id, piece_id=piece.id, dice_value=dice_value)
            if self.is_valid_move(game_state, move):
                valid_moves.append(move)
        return valid_moves

    def is_valid_move(self, game_state: GameState, move: Move) -> bool:
        player = self._get_player(game_state, move.player_id)
        if not player:
            return False

        piece = self._get_piece(player, move.piece_id)
        if not piece:
            return False

        if piece.position.steps >= BOARD_SIZE:
            return False

        if piece.position.is_home and move.dice_value != 6:
            return False

        new_position = self._calculate_new_position(piece.position, move.dice_value)
        if new_position is None:
            return False

        if self._is_position_occupied_by_own(game_state, new_position, move.player_id, move.piece_id):
            return False

        return True

    def execute_move(self, game_state: GameState, move: Move) -> GameState:
        player = self._get_player(game_state, move.player_id)
        piece = self._get_piece(player, move.piece_id)
        from_position = Position.model_validate(piece.position.model_dump())
        new_position = self._calculate_new_position(piece.position, move.dice_value)
        if new_position is None:
            raise ValueError("Move cannot be executed")

        capture_happened = False
        captured_piece = self._get_capturable_piece_at_position(game_state, new_position, move.player_id)
        if captured_piece:
            captured_piece.position = Position(is_home=True, steps=0)
            capture_happened = True

        piece.position = new_position
        extra_turn = move.dice_value == 6 or capture_happened
        move_record = MoveRecord(
            turn=len(game_state.move_history) + 1,
            player_id=player.id,
            player_name=player.name,
            piece_id=piece.id,
            dice_value=move.dice_value,
            from_steps=from_position.steps,
            to_steps=new_position.steps,
            from_home=from_position.is_home,
            to_home=new_position.is_home,
            captured=capture_happened,
            extra_turn=extra_turn,
        )
        game_state.move_history.append(move_record)

        if self._has_player_won(player):
            game_state.winner = move.player_id
            game_state.status = "finished"
            game_state.turn_phase = "finished"
            game_state.current_roll = None
            game_state.last_action = f"{player.name} won the game."
            return game_state

        if extra_turn:
            game_state.turn_phase = "roll"
            game_state.current_roll = None
            game_state.last_action = f"{player.name} earned an extra turn."
        else:
            game_state.current_player = self._get_next_player(game_state)
            game_state.turn_phase = "roll"
            game_state.current_roll = None
            next_player = self._get_player(game_state, game_state.current_player)
            game_state.last_action = f"{next_player.name}'s turn."

        if game_state.status == "waiting" and len(game_state.players) >= 2:
            game_state.status = "active"

        return game_state

    def player_progress(self, player: Player) -> int:
        return sum(piece.position.steps for piece in player.pieces)

    def get_piece_global_position(self, game_state: GameState, player_id: str, piece_id: str) -> Optional[int]:
        player = self._get_player(game_state, player_id)
        if not player:
            return None
        piece = self._get_piece(player, piece_id)
        if not piece or piece.position.is_home or piece.position.steps >= BOARD_SIZE:
            return None
        return self._global_position_for_player(player, piece.position)

    def _get_player(self, game_state: GameState, player_id: str) -> Optional[Player]:
        return next((player for player in game_state.players if player.id == player_id), None)

    def _get_piece(self, player: Optional[Player], piece_id: str) -> Optional[Piece]:
        if not player:
            return None
        return next((piece for piece in player.pieces if piece.id == piece_id), None)

    def _calculate_new_position(self, current_position: Position, dice_value: int) -> Optional[Position]:
        if current_position.is_home:
            if dice_value != 6:
                return None
            return Position(is_home=False, steps=1)

        new_steps = current_position.steps + dice_value
        if new_steps > BOARD_SIZE:
            return None
        return Position(is_home=False, steps=new_steps)

    def _is_position_occupied_by_own(
        self,
        game_state: GameState,
        position: Position,
        player_id: str,
        current_piece_id: Optional[str] = None,
    ) -> bool:
        player = self._get_player(game_state, player_id)
        if not player:
            return False

        for piece in player.pieces:
            if piece.id == current_piece_id:
                continue
            if piece.position == position:
                return True
        return False

    def _get_capturable_piece_at_position(
        self, game_state: GameState, position: Position, moving_player_id: str
    ) -> Optional[Piece]:
        if position.is_home or position.steps >= BOARD_SIZE:
            return None

        moving_player = self._get_player(game_state, moving_player_id)
        if not moving_player:
            return None

        target_global_position = self._global_position_for_player(moving_player, position)
        if target_global_position in SAFE_POSITIONS:
            return None

        for player in game_state.players:
            if player.id == moving_player_id:
                continue
            for piece in player.pieces:
                if piece.position.is_home or piece.position.steps >= BOARD_SIZE:
                    continue
                if self._global_position_for_player(player, piece.position) == target_global_position:
                    return piece
        return None

    def _global_position_for_player(self, player: Player, position: Position) -> int:
        player_index = PLAYER_COLORS.index(player.color)
        start_offset = HOME_POSITIONS[player_index]
        return (start_offset + position.steps - 1) % BOARD_SIZE

    def _has_player_won(self, player: Player) -> bool:
        return all(piece.position.steps >= BOARD_SIZE for piece in player.pieces)

    def _get_next_player(self, game_state: GameState) -> str:
        current_index = next(index for index, player in enumerate(game_state.players) if player.id == game_state.current_player)
        next_index = (current_index + 1) % len(game_state.players)
        return game_state.players[next_index].id
