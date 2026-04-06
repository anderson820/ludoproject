# Ludo game constants

BOARD_SIZE = 52  # Total positions on the board
PIECES_PER_PLAYER = 4
MAX_PLAYERS = 4

# Home positions for each player (starting positions)
HOME_POSITIONS = {
    0: 0,   # Red
    1: 13,  # Green
    2: 26,  # Yellow
    3: 39   # Blue
}

# Safe positions (cannot be captured)
SAFE_POSITIONS = [0, 8, 13, 21, 26, 34, 39, 47]

# Colors for players
PLAYER_COLORS = ["red", "green", "yellow", "blue"]
