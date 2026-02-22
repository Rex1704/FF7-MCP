# FF7 MCP

A Model Context Protocol (MCP) server for Final Fantasy 7, providing tools to observe and control battles in the game.

## Features

- **Battle Observation**: Monitor battle state, character stats, magic spells, and active entities
- **Battle Actions**: Perform attacks, cast magic spells, and defend.
- **Real-time Connection**: Attach to running FF7 process (ff7_en.exe) for live interaction

Built with:
- [FastMCP](https://github.com/jlowin/fastmcp) for MCP server framework
- psutil and ctypes for process management
- windows api libraries like ctypes and pywin32 for input simulation.

## Setup

1. Ensure Final Fantasy 7 (ff7_en.exe) is running
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the server:
   ```bash
   python -m src.server
   ```

## Usage

1. Connect to the game using the `connect_to_ff7` tool
2. Use observation tools to monitor battle state
3. Execute actions through battle action tools

## Demos

### Connecting to FF7
![Connect to FF7](data/gifs/connect-ff7.gif)

### Checking Active Battle
![Check Active Battle](data/gifs/check-active-battle.gif)

### Current Turn and Stats
![Current Turn and Stats](data/gifs/active-character-and-stats.gif)

### Magic Attack
![Magic Attack](data/gifs/magic-attack.gif)

### Attack Enemy
![Attack Enemy](data/gifs/attack-enemy.gif)

### Battle End Check
![Battle End Check](data/gifs/battle-end-check.gif)

<!-- Full demo videos: [ff7-mcp_demo.mp4](data/videos/ff7-mcp_demo.mp4), [ff7-mcp_demo_1.mp4](data/videos/ff7-mcp_demo_1.mp4) -->


*Note: This is the initial battle-focused implementation. Additional features for exploration, inventory management, and other game aspects are planned for future updates.*