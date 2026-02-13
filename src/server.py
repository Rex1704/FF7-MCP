"""Entry point for FF7 MCP server"""

import asyncio
import logging
from utils.logging_config import setup_logging
from core import  ProcessManager
from tools import BattleStateReader, BattleAction
from mcp_instance import mcp
from input import ControlScheme, KeyboardInput
from core.address import SPELL_DICT


setup_logging()
logger = logging.getLogger(__name__)

logger.info("Starting FF7 MCP Server...")
pm = ProcessManager("ff7_en.exe")
mem = pm.attach()
control = ControlScheme()
battle_reader = BattleStateReader(mem, mcp)

# Get window handle for input (not process handle)
window_handle = pm.get_window_handle()
if not window_handle:
    logger.error("Could not find FF7 window handle")
    raise RuntimeError("FF7 window handle not found")

battle_reader.fetch_spell_data()
input_handler = KeyboardInput(window_handle, pm=pm)
battle_action = BattleAction(mem, input_handler, control, battle_reader, mcp)

# print(SPELL_DICT)
    
def main():
    """Main entry point"""
    # print(asyncio.run(mcp._list_tools_mcp()))
    try:
        mcp.run()
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        raise



if __name__ == "__main__":
    # main()
    pass