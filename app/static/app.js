const state = {
  games: [],
  selectedGameId: null,
  game: null,
  activePlayerId: localStorage.getItem("ludo_active_player_id") || "",
  coachStatus: null,
  coachMessage: "Coaching tips for a player's first three matches will appear here.",
  commentary: [],
  overlayTimer: null,
};

const colors = {
  red: "#e02f2f",
  green: "#1f9c5d",
  yellow: "#f3c623",
  blue: "#2098e8",
};

const playerStartIndex = {
  red: 0,
  green: 13,
  yellow: 26,
  blue: 39,
};

const trackCells = [
  [6, 1], [6, 2], [6, 3], [6, 4], [6, 5], [5, 6], [4, 6], [3, 6], [2, 6], [1, 6], [0, 6], [0, 7], [0, 8],
  [1, 8], [2, 8], [3, 8], [4, 8], [5, 8], [6, 9], [6, 10], [6, 11], [6, 12], [6, 13], [6, 14], [7, 14], [8, 14],
  [8, 13], [8, 12], [8, 11], [8, 10], [8, 9], [9, 8], [10, 8], [11, 8], [12, 8], [13, 8], [14, 8], [14, 7], [14, 6],
  [13, 6], [12, 6], [11, 6], [10, 6], [9, 6], [8, 5], [8, 4], [8, 3], [8, 2], [8, 1], [8, 0], [7, 0], [6, 0],
];

const safeTrackIndices = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
const centerCells = new Set(["6,6", "6,7", "6,8", "7,6", "7,7", "7,8", "8,6", "8,7", "8,8"]);
const homeZones = [
  { color: "red", rows: [0, 5], cols: [0, 5], pocket: { left: 8, top: 8 } },
  { color: "green", rows: [0, 5], cols: [9, 14], pocket: { left: 68, top: 8 } },
  { color: "blue", rows: [9, 14], cols: [0, 5], pocket: { left: 8, top: 68 } },
  { color: "yellow", rows: [9, 14], cols: [9, 14], pocket: { left: 68, top: 68 } },
];

const coloredPaths = {
  red: new Set(["7,1", "7,2", "7,3", "7,4", "7,5", "7,6"]),
  green: new Set(["1,7", "2,7", "3,7", "4,7", "5,7", "6,7"]),
  yellow: new Set(["7,13", "7,12", "7,11", "7,10", "7,9", "7,8"]),
  blue: new Set(["13,7", "12,7", "11,7", "10,7", "9,7", "8,7"]),
};

const els = {
  createPlayerName: document.getElementById("createPlayerName"),
  joinPlayerName: document.getElementById("joinPlayerName"),
  desiredPlayers: document.getElementById("desiredPlayers"),
  createGameBtn: document.getElementById("createGameBtn"),
  joinGameBtn: document.getElementById("joinGameBtn"),
  refreshGamesBtn: document.getElementById("refreshGamesBtn"),
  gamesList: document.getElementById("gamesList"),
  playerSelect: document.getElementById("playerSelect"),
  rollBtn: document.getElementById("rollBtn"),
  diceValue: document.getElementById("diceValue"),
  diceHint: document.getElementById("diceHint"),
  moveButtons: document.getElementById("moveButtons"),
  gameTitle: document.getElementById("gameTitle"),
  gameStatus: document.getElementById("gameStatus"),
  turnLabel: document.getElementById("turnLabel"),
  board: document.getElementById("board"),
  playersPanel: document.getElementById("playersPanel"),
  messageBox: document.getElementById("messageBox"),
  coachStatus: document.getElementById("coachStatus"),
  coachBox: document.getElementById("coachBox"),
  coachToggleBtn: document.getElementById("coachToggleBtn"),
  coachSuggestBtn: document.getElementById("coachSuggestBtn"),
  coachAnalyzeBtn: document.getElementById("coachAnalyzeBtn"),
  coachOverlay: document.getElementById("coachOverlay"),
  coachOverlayText: document.getElementById("coachOverlayText"),
  commentaryFeed: document.getElementById("commentaryFeed"),
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail || "Request failed");
  }
  return response.json();
}

function setMessage(text) {
  els.messageBox.textContent = text;
}

function setCoachMessage(text) {
  state.coachMessage = text;
  els.coachBox.textContent = text;
  showCoachOverlay(text);
}

function addCommentary(tag, text) {
  if (!text) return;
  state.commentary.unshift({ tag, text });
  state.commentary = state.commentary.slice(0, 8);
  renderCommentary();
}

function renderCommentary() {
  els.commentaryFeed.innerHTML = "";
  if (!state.commentary.length) {
    els.commentaryFeed.innerHTML = '<div class="muted">Live commentary will appear during the match.</div>';
    return;
  }

  state.commentary.forEach((item) => {
    const block = document.createElement("div");
    block.className = "commentary-item";
    block.innerHTML = `<div class="tag">${item.tag}</div><div>${item.text}</div>`;
    els.commentaryFeed.appendChild(block);
  });
}

function showCoachOverlay(text) {
  els.coachOverlayText.textContent = text;
  els.coachOverlay.classList.remove("hidden");
  if (state.overlayTimer) {
    clearTimeout(state.overlayTimer);
  }
  state.overlayTimer = setTimeout(() => {
    els.coachOverlay.classList.add("hidden");
  }, 4200);
}

function saveActivePlayer(playerId) {
  state.activePlayerId = playerId;
  localStorage.setItem("ludo_active_player_id", playerId);
}

function activePlayer() {
  return state.game?.players.find((player) => player.id === state.activePlayerId) || null;
}

function currentTurnPlayer() {
  return state.game?.players.find((player) => player.id === state.game.current_player) || null;
}

function isCurrentPlayersTurn() {
  return Boolean(state.game && state.activePlayerId && state.game.current_player === state.activePlayerId);
}

async function refreshGames() {
  state.games = await api("/api/v1/games");
  renderGames();
  if (state.selectedGameId) {
    await loadGame(state.selectedGameId, false);
  }
}

async function createGame() {
  const playerName = els.createPlayerName.value.trim();
  const desiredPlayers = Number(els.desiredPlayers.value || 2);
  if (!playerName) {
    setMessage("Enter a player name before creating a game.");
    return;
  }
  const result = await api(
    `/api/v1/games?player_name=${encodeURIComponent(playerName)}&desired_players=${desiredPlayers}`,
    { method: "POST" },
  );
  state.game = result.game;
  state.selectedGameId = result.game.id;
  saveActivePlayer(result.player_id);
  await refreshGames();
  await refreshCoachStatus();
  renderGame();
  setMessage("Game created. Share the game id or open another browser to join.");
}

async function joinGame() {
  const playerName = els.joinPlayerName.value.trim();
  if (!playerName) {
    setMessage("Enter a player name before joining a game.");
    return;
  }
  if (!state.selectedGameId) {
    setMessage("Select a game first.");
    return;
  }
  const result = await api(
    `/api/v1/games/${state.selectedGameId}/join?player_name=${encodeURIComponent(playerName)}`,
    { method: "POST" },
  );
  state.game = result.game;
  saveActivePlayer(result.player_id);
  await refreshGames();
  await refreshCoachStatus();
  renderGame();
  setMessage(`${playerName} joined the game.`);
}

async function loadGame(gameId, setSelected = true) {
  const game = await api(`/api/v1/games/${gameId}`);
  state.game = game;
  if (setSelected) {
    state.selectedGameId = gameId;
  }
  if (!game.players.some((player) => player.id === state.activePlayerId) && game.players.length) {
    saveActivePlayer(game.players[0].id);
  }
  await refreshCoachStatus();
  renderGame();
}

async function refreshCoachStatus() {
  if (!state.game || !state.activePlayerId) {
    state.coachStatus = null;
    setCoachMessage("Coaching tips for a player's first three matches will appear here.");
    renderCoachPanel();
    return;
  }

  try {
    state.coachStatus = await api(`/api/v1/bot/games/${state.game.id}/coach/${state.activePlayerId}`);
  } catch (error) {
    state.coachStatus = null;
    setCoachMessage(error.message);
  }
  renderCoachPanel();
}

async function toggleCoach() {
  if (!state.game || !state.activePlayerId || !state.coachStatus) {
    return;
  }
  const nextState = !state.coachStatus.coaching_active;
  state.coachStatus = await api(
    `/api/v1/bot/games/${state.game.id}/coach/${state.activePlayerId}/toggle`,
    {
      method: "POST",
      body: JSON.stringify({ enabled: nextState }),
    },
  );
  setCoachMessage(nextState ? "AI coach turned on for this player." : "AI coach turned off for this player.");
  addCommentary("Coach", nextState ? "AI coach is live for this player." : "AI coach was turned off for this player.");
  renderCoachPanel();
  if (nextState) {
    await requestCoachSuggestion(true);
  }
}

async function requestCoachSuggestion(auto = false) {
  if (!state.game || !state.activePlayerId) return;
  const result = await api(
    `/api/v1/bot/games/${state.game.id}/suggest-move?player_id=${encodeURIComponent(state.activePlayerId)}`,
    { method: "POST" },
  );

  if (result.coaching_enabled === false) {
    setCoachMessage(result.message);
    addCommentary("Coach", result.message);
  } else {
    const suggestion = typeof result.suggestion === "string" ? result.suggestion : JSON.stringify(result.suggestion);
    const message = `${auto ? "Auto suggestion" : "Suggestion"} via ${result.source}: ${suggestion}`;
    setCoachMessage(message);
    addCommentary(auto ? "Coach Auto" : "Coach Tip", suggestion);
  }
  renderCoachPanel();
}

async function requestCoachAnalysis(auto = false) {
  if (!state.game || !state.activePlayerId) return;
  const result = await api(
    `/api/v1/bot/games/${state.game.id}/analyze-player-move?player_id=${encodeURIComponent(state.activePlayerId)}`,
    { method: "POST" },
  );

  if (result.coaching_enabled === false || result.message) {
    setCoachMessage(result.message || "No analysis available.");
    addCommentary("Coach", result.message || "No analysis available.");
  } else {
    const analysis = typeof result.analysis === "string" ? result.analysis : JSON.stringify(result.analysis);
    const intro = auto ? "Auto move review" : "Move review";
    const message = `${intro} via ${result.source}: ${analysis}`;
    setCoachMessage(message);
    addCommentary(auto ? "Move Review" : "Coach Review", analysis);
  }
  renderCoachPanel();
}

async function rollDice() {
  if (!state.game || !state.activePlayerId) {
    setMessage("Select a game and active player first.");
    return;
  }
  const result = await api(
    `/api/v1/games/${state.game.id}/roll?player_id=${encodeURIComponent(state.activePlayerId)}`,
    { method: "POST" },
  );
  state.game = result.game;
  renderGame(result.valid_moves);
  addCommentary("Roll", `${activePlayer()?.name || "Player"} rolled ${result.dice_value}.`);
  if (state.coachStatus?.coaching_enabled) {
    await requestCoachSuggestion(true);
  }
}

async function makeMove(pieceId) {
  const payload = {
    player_id: state.activePlayerId,
    piece_id: pieceId,
    dice_value: state.game.current_roll,
  };
  const updatedGame = await api(`/api/v1/games/${state.game.id}/move`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  state.game = updatedGame;
  renderGame();
  addCommentary("Move", `${activePlayer()?.name || "Player"} moved ${moveButtonLabel(pieceId)}.`);
  if (state.coachStatus?.coaching_enabled) {
    await requestCoachAnalysis(true);
  }
}

function renderGames() {
  els.gamesList.innerHTML = "";
  if (!state.games.length) {
    els.gamesList.innerHTML = '<div class="muted">No active games yet.</div>';
    return;
  }

  state.games.forEach((game) => {
    const item = document.createElement("button");
    item.className = `game-item ${game.id === state.selectedGameId ? "selected" : ""}`;
    item.innerHTML = `
      <strong>${game.players.map((player) => player.name).join(", ") || "Untitled game"}</strong>
      <div class="muted">${game.id.slice(0, 8)} · ${game.status} · ${game.players.length}/${game.desired_players} players</div>
    `;
    item.addEventListener("click", () => handleAction(() => loadGame(game.id)));
    els.gamesList.appendChild(item);
  });
}

function renderPlayerSelect() {
  els.playerSelect.innerHTML = "";
  if (!state.game) {
    els.playerSelect.innerHTML = '<option value="">No players</option>';
    return;
  }

  state.game.players.forEach((player) => {
    const option = document.createElement("option");
    option.value = player.id;
    option.textContent = `${player.name} (${player.color})`;
    option.selected = player.id === state.activePlayerId;
    els.playerSelect.appendChild(option);
  });
}

function buildMoveButtons(validMoves = []) {
  els.moveButtons.innerHTML = "";
  const moves = validMoves.length ? validMoves : [];

  if (!moves.length) {
    els.moveButtons.innerHTML = '<div class="muted">Roll the dice to see move options.</div>';
    return;
  }

  moves.forEach((move) => {
    const button = document.createElement("button");
    button.className = "move-btn";
    button.textContent = moveButtonLabel(move.piece_id);
    button.addEventListener("click", () => handleAction(() => makeMove(move.piece_id)));
    els.moveButtons.appendChild(button);
  });
}

function moveButtonLabel(pieceId) {
  const player = activePlayer();
  const piece = player?.pieces.find((item) => item.id === pieceId);
  if (piece?.position?.is_home) {
    return `Bring ${formatPieceLabel(pieceId)} Out`;
  }
  return `Move ${formatPieceLabel(pieceId)}`;
}

function formatPieceLabel(pieceId) {
  const segments = pieceId.split("_");
  return `P${Number(segments[segments.length - 1]) + 1}`;
}

function renderPlayers() {
  els.playersPanel.innerHTML = "";
  if (!state.game) return;

  state.game.players.forEach((player) => {
    const card = document.createElement("div");
    card.className = "player-card";
    const progress = player.pieces.reduce((sum, piece) => sum + piece.position.steps, 0);
    const pieces = player.pieces
      .map((piece) => {
        let label = "Home";
        if (!piece.position.is_home && piece.position.steps < 52) label = `Step ${piece.position.steps}`;
        if (piece.position.steps >= 52) label = "Finished";
        return `<span class="piece-chip">${formatPieceLabel(piece.id)} · ${label}</span>`;
      })
      .join("");
    const coaching = player.coaching_enabled
      ? `Coach active · match ${player.matches_played + 1} of 3`
      : `Coach off · ${player.matches_played} matches completed`;

    card.innerHTML = `
      <header>
        <strong><span class="swatch" style="background:${colors[player.color]}"></span>${player.name}</strong>
        <span class="muted">${progress}/208</span>
      </header>
      <div class="muted">${coaching}</div>
      <div class="pieces-row">${pieces}</div>
    `;
    els.playersPanel.appendChild(card);
  });
}

function isInsideRange(value, start, end) {
  return value >= start && value <= end;
}

function zoneColorForCell(row, col) {
  const zone = homeZones.find((item) => isInsideRange(row, item.rows[0], item.rows[1]) && isInsideRange(col, item.cols[0], item.cols[1]));
  return zone?.color || "";
}

function pathColorForCell(row, col) {
  const key = `${row},${col}`;
  return Object.entries(coloredPaths).find(([, set]) => set.has(key))?.[0] || "";
}

function renderBoard() {
  els.board.innerHTML = "";
  const grid = document.createElement("div");
  grid.className = "board-grid";

  for (let row = 0; row < 15; row += 1) {
    for (let col = 0; col < 15; col += 1) {
      const cell = document.createElement("div");
      const key = `${row},${col}`;
      const zoneColor = zoneColorForCell(row, col);
      const pathColor = pathColorForCell(row, col);

      cell.className = "cell";
      if (zoneColor) cell.classList.add(`zone-${zoneColor}`);
      if (pathColor) cell.classList.add(`path-${pathColor}`);
      if (safeTrackIndices.has(trackIndexByCell(key))) cell.classList.add("safe");
      if (centerCells.has(key)) cell.classList.add("center");
      cell.style.gridRow = `${row + 1}`;
      cell.style.gridColumn = `${col + 1}`;
      grid.appendChild(cell);
    }
  }

  homeZones.forEach((zone) => {
    const pocket = document.createElement("div");
    pocket.className = "home-pocket";
    pocket.style.left = `${zone.pocket.left}%`;
    pocket.style.top = `${zone.pocket.top}%`;
    pocket.innerHTML = `
      <div class="home-dot ${zone.color}"></div>
      <div class="home-dot ${zone.color}"></div>
      <div class="home-dot ${zone.color}"></div>
      <div class="home-dot ${zone.color}"></div>
    `;
    grid.appendChild(pocket);
  });

  els.board.appendChild(grid);

  if (!state.game) return;

  const homeSlots = {
    red: [[1.8, 1.8], [1.8, 4.2], [4.2, 1.8], [4.2, 4.2]],
    green: [[1.8, 10.8], [1.8, 13.2], [4.2, 10.8], [4.2, 13.2]],
    blue: [[10.8, 1.8], [10.8, 4.2], [13.2, 1.8], [13.2, 4.2]],
    yellow: [[10.8, 10.8], [10.8, 13.2], [13.2, 10.8], [13.2, 13.2]],
  };
  let finishedCount = 0;

  state.game.players.forEach((player) => {
    let homeIndex = 0;
    player.pieces.forEach((piece) => {
      let row;
      let col;
      const globalIndex = pieceGlobalIndex(player, piece);
      if (globalIndex !== null) {
        [row, col] = trackCells[globalIndex];
      } else if (piece.position.steps >= 52) {
        const centers = [[6.8, 6.8], [6.8, 8.2], [8.2, 6.8], [8.2, 8.2]];
        [row, col] = centers[finishedCount % centers.length];
        finishedCount += 1;
      } else {
        [row, col] = homeSlots[player.color][homeIndex % 4];
        homeIndex += 1;
      }

      const token = document.createElement("div");
      token.className = `piece-token ${player.color}`;
      token.title = `${player.name} ${formatPieceLabel(piece.id)}`;
      const offset = stackOffsetForCell(player, piece, state.game.players);
      token.style.left = `${((col + 0.5) / 15) * 100 + offset.x}%`;
      token.style.top = `${((row + 0.5) / 15) * 100 + offset.y}%`;
      els.board.appendChild(token);
    });
  });
}

function trackIndexByCell(key) {
  return trackCells.findIndex(([row, col]) => `${row},${col}` === key);
}

function pieceGlobalIndex(player, piece) {
  if (piece.position.is_home || piece.position.steps >= 52) return null;
  return (playerStartIndex[player.color] + piece.position.steps - 1) % 52;
}

function stackOffsetForCell(player, piece, players) {
  const positions = [];
  players.forEach((candidatePlayer) => {
    candidatePlayer.pieces.forEach((candidatePiece) => {
      const a = pieceGlobalIndex(player, piece);
      const b = pieceGlobalIndex(candidatePlayer, candidatePiece);
      if (a !== null && a === b) {
        positions.push(candidatePiece.id);
      }
    });
  });
  const stackIndex = positions.indexOf(piece.id);
  const offsets = [{ x: 0, y: 0 }, { x: 0.9, y: 0 }, { x: -0.9, y: 0 }, { x: 0, y: 0.9 }];
  return offsets[stackIndex] || offsets[0];
}

function renderCoachPanel() {
  if (!state.coachStatus) {
    els.coachStatus.textContent = "Select a player to see coaching access.";
    els.coachToggleBtn.disabled = true;
    els.coachToggleBtn.textContent = "Coach On";
    els.coachSuggestBtn.disabled = true;
    els.coachAnalyzeBtn.disabled = true;
    els.coachBox.textContent = state.coachMessage;
    return;
  }

  const status = state.coachStatus;
  if (status.coaching_eligible) {
    els.coachStatus.textContent = status.coaching_enabled
      ? `${status.player_name} coach is live for match ${status.current_match_number}. ${status.remaining_coached_matches} coached match(es) remaining including this one.`
      : `${status.player_name} can use the coach for match ${status.current_match_number}, but it is currently off.`;
  } else {
    els.coachStatus.textContent = `${status.player_name} has finished the first three coached matches.`;
  }

  els.coachToggleBtn.disabled = !status.coaching_eligible;
  els.coachToggleBtn.textContent = status.coaching_enabled ? "Coach On" : "Coach Off";

  const canSuggest = Boolean(status.coaching_enabled);
  const canAnalyze = Boolean(status.coaching_enabled && state.game?.move_history?.some((move) => move.player_id === state.activePlayerId));
  els.coachSuggestBtn.disabled = !canSuggest;
  els.coachAnalyzeBtn.disabled = !canAnalyze;
  els.coachBox.textContent = state.coachMessage;
}

function renderGame(validMoves = []) {
  renderPlayerSelect();
  renderGames();
  renderPlayers();
  renderBoard();

  if (!state.game) {
    els.gameTitle.textContent = "No game selected";
    els.gameStatus.textContent = "Waiting";
    els.turnLabel.textContent = "Turn: -";
    els.diceValue.textContent = "-";
    els.diceHint.textContent = "Roll to begin your turn.";
    els.moveButtons.innerHTML = "";
    els.rollBtn.disabled = true;
    renderCommentary();
    renderCoachPanel();
    return;
  }

  const turnPlayer = currentTurnPlayer();
  const selectedPlayer = activePlayer();
  els.gameTitle.textContent = `Game ${state.game.id.slice(0, 8)}`;
  els.gameStatus.textContent = state.game.status;
  els.turnLabel.textContent = turnPlayer ? `Turn: ${turnPlayer.name}` : "Turn: -";
  els.diceValue.textContent = state.game.current_roll ?? "-";
  els.diceHint.textContent = state.game.turn_phase === "move"
    ? "Choose a piece to move."
    : "Roll when it is your turn.";
  els.rollBtn.disabled = !selectedPlayer || !isCurrentPlayersTurn() || state.game.turn_phase !== "roll" || state.game.status !== "active";

  buildMoveButtons(validMoves);
  renderCommentary();
  renderCoachPanel();
  setMessage(state.game.last_action || "Game loaded.");
}

async function handleAction(action) {
  try {
    await action();
  } catch (error) {
    setMessage(error.message);
  }
}

els.playerSelect.addEventListener("change", async (event) => {
  saveActivePlayer(event.target.value);
  await refreshCoachStatus();
  renderGame();
});

els.createGameBtn.addEventListener("click", () => handleAction(createGame));
els.joinGameBtn.addEventListener("click", () => handleAction(joinGame));
els.refreshGamesBtn.addEventListener("click", () => handleAction(refreshGames));
els.rollBtn.addEventListener("click", () => handleAction(rollDice));
els.coachToggleBtn.addEventListener("click", () => handleAction(toggleCoach));
els.coachSuggestBtn.addEventListener("click", () => handleAction(() => requestCoachSuggestion(false)));
els.coachAnalyzeBtn.addEventListener("click", () => handleAction(() => requestCoachAnalysis(false)));

refreshGames().catch((error) => setMessage(error.message));
renderCommentary();
setInterval(() => {
  if (state.selectedGameId) {
    loadGame(state.selectedGameId, false).catch(() => {});
  }
}, 4000);
