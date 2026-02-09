import time
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class BattleAction:
    
    def __init__(self, memory, input_handler, control_scheme, battle_state_reader, mcp_instance):

        self.memory = memory
        self.input = input_handler
        self.control_scheme = control_scheme
        self.battle_reader = battle_state_reader
        mcp_instance.tool(self.attack)

    


    def attack(self, target_index: int = 0) -> Dict[str, Any]:
        """Perform attack action"""
        from core.address import battle, menu, target
        # Check if we can input
        if not self.battle_reader.can_input():
            return {"success": False, "reason": "Cannot input right now"}
        
        actor_index = self.memory.read_u8(battle.PARTY_MEMBER_TURN)
        if actor_index == 0xFF or actor_index > 2:
            return {"success": False, "reason": "No active character"}
        
        try:
            if self.memory.read_u8(menu.BATTLE_MENU_ID) == 0x01:
                cursor_address = menu.MAIN_CURSOR_BASE + (actor_index * menu.PARTY_CURSOR_STRIDE)
                main_cursor_pos = self.memory.read_u8(cursor_address)
                selection_description = self.battle_reader.get_menu_selection_text()
                logger.info(f"Main menu cursor position: {main_cursor_pos}, selection description: {selection_description}")
                if "attack" in selection_description.lower():
                    assert self.input.PressKey(self.control_scheme.scheme.OK)
                    # self.input.debug_watch_foreground_poll(timeout=5.0)  # Start watching for foreground window changes
                    # self.input.debug_watch_win_events(timeout=20.0)  # Start watching for foreground window changes using WinEvents
                    

            else:
                return {"success": False, "reason": "Main menu is not open, cannot select attack"}

            time.sleep(0.01)
            logger.info("Selecting target...")
            if self.memory.read_u8(menu.BATTLE_MENU_ID) == 0x00:
                target_cursor = self.memory.read_u8(target.TARGET_CURSOR)
                logger.info(f"Attacking {target_cursor} index enemy")
                assert self.input.PressKey(self.control_scheme.scheme.OK)
                return {"success": True, "target": target_cursor}
            else:
                return {"success": False, "reason": "Target menu did not open"}

        except Exception as e:
            return {"success": False, "reason": f"failed error: {e}"}
        
        return {"success": False, "reason": "Unknown"}
    