"""Entry point for FF7 MCP server"""

import asyncio
import logging
from utils.logging_config import setup_logging
from core import  ProcessManager
from tools import BattleStateReader
from mcp_instance import mcp

setup_logging()
logger = logging.getLogger(__name__)

logger.info("Starting FF7 MCP Server...")
pm = ProcessManager("ff7_en.exe")
mem = pm.attach()
battle_reader = BattleStateReader(mem, mcp)
    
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
    main()