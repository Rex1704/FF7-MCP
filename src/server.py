import logging
from typing import Optional, Any
from utils.logging_config import setup_logging
from mcp_instance import mcp
from input import ControlScheme

# Global state to keep track of the game connection
game_state: dict[str, Any] = {
    "pm": None,
    "mem": None,
    "battle_reader": None,
    "battle_action": None
}

@mcp.tool()
def connect_to_ff7() -> str:
    """
    Connects to the Final Fantasy 7 process (ff7_en.exe) and registers game tools.
    Run this first if game tools are not showing or if the game was restarted.
    """
    logger = logging.getLogger(__name__)
    control = ControlScheme()

    try:
        from core import ProcessManager
        from tools import BattleStateReader, BattleAction
        from input import KeyboardInput
        logger.info("Attempting to attach to ff7_en.exe via tool...")
        pm = ProcessManager("ff7_en.exe")
        mem = pm.attach()
        
        # Store in global state
        game_state["pm"] = pm
        game_state["mem"] = mem
        
        # Initialize the classes that contain your tools
        # IMPORTANT: These classes MUST use @mcp.tool() internally 
        # to register themselves to the global mcp instance.
        game_state["battle_reader"] = BattleStateReader(mem, mcp)
        
        window_handle = pm.get_window_handle()
        input_handler = KeyboardInput(window_handle, pm=pm) if window_handle else None
        
        game_state["battle_action"] = BattleAction(
            mem, input_handler, control, game_state["battle_reader"], mcp
        )
        return "Successfully attached to FF7 and initialized all game tools."
    except ImportError as e:
        # We log this early; if this fails, your venv/pathing is still the issue
        logger.error(f"Failed to import core modules: {e}")
        return f"Failed to connect: {str(e)}. Is ff7_en.exe running?"
    except Exception as e:
        logger.error(f"Connection failed: {str(e)}")
        return f"Failed to connect: {str(e)}. Is ff7_en.exe running?"

@mcp.tool()
def get_connection_status() -> str:
    """Checks if the MCP is currently attached to the game process."""
    if game_state["mem"]:
        return "Connected to ff7_en.exe"
    return "Disconnected. Please run 'connect_to_ff7' tool."

def main():
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("=" * 60)
    logger.info("FF7 MCP Server Starting (Awaiting Claude Connection)")
    logger.info("=" * 60)
    
    # We start the server immediately. 
    # Claude will only see 'connect_to_ff7' and 'get_connection_status' initially.
    mcp.run()

if __name__ == "__main__":
    main()