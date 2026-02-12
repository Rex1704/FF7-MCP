import time
import logging
from typing import Optional, Dict, Any, Literal
from enum import IntEnum

logger = logging.getLogger(__name__)

class MainMenuCursorPos(IntEnum):
    ATTACK = 0
    MAGIC = 1 #check if its magic or spell
    ITEM = 3
    # todo -- fill more entries

class BattleAction:
    
    def __init__(self, memory, input_handler, control_scheme, battle_state_reader, mcp_instance):

        self.memory = memory
        self.input = input_handler
        self.control_scheme = control_scheme
        self.battle_reader = battle_state_reader
        mcp_instance.tool(self.attack)

    def _move_to_target(self, target_index: int, timeout: int = 5) -> bool:
        """Move cursor to target index"""
        from core.address import target
        current_target = self.memory.read_u8(target.TARGET_CURSOR)
        alive_targets = self.battle_reader.get_alive_entities()
        if current_target not in alive_targets["enemies"] and current_target not in alive_targets["party"]:
            logger.warning(f"Target index {target_index} is out of bounds for alive enitites {alive_targets}")
            return False
        
        start = time.time()
        while current_target != target_index:
            if current_target < target_index:
                self.input.PressKey(self.control_scheme.scheme.DOWN)
                temp = self.memory.read_u8(target.TARGET_CURSOR)
                if temp == current_target:
                    self.input.PressKey(self.control_scheme.scheme.LEFT)
                    current_target = self.memory.read_u8(target.TARGET_CURSOR)
                else:
                    current_target = temp
            elif current_target > target_index:
                self.input.PressKey(self.control_scheme.scheme.UP)
                temp = self.memory.read_u8(target.TARGET_CURSOR)
                if temp == current_target:
                    self.input.PressKey(self.control_scheme.scheme.RIGHT)
                    current_target = self.memory.read_u8(target.TARGET_CURSOR)
                else:
                    current_target = temp
            time.sleep(0.05)
            if time.time() - start > timeout:
                logger.info("Unable to target in given timeout")
                return True
        
        return True
        
    def _navigate_to_menu(self, menu_cursor_addr: int, target: str) -> bool:
        try:
            target_pos = MainMenuCursorPos[target.upper()]
            main_cursor_pos = self.memory.read_u8(menu_cursor_addr)
            if main_cursor_pos - target_pos > 0:
                for _ in range(main_cursor_pos-target_pos):
                    self.input.PressKey(self.control_scheme.scheme.UP)
            else:
                for _ in range(target_pos - main_cursor_pos):
                    self.input.PressKey(self.control_scheme.scheme.DOWN)
        except Exception as e:
            logger.error(f"Unable to navigate menu: error {e}")
            return False
        selection_description = self.battle_reader.get_menu_selection_text()
        if target.lower() in selection_description.lower():
            logger.info(f"Main menu cursor position: {main_cursor_pos}, selection description: {selection_description}")
            return True
        else:
            return False

    def attack(self, target_index: Optional[int] = None) -> Dict[str, Any]:
        """Perform attack action"""
        from core.address import battle, menu, target
        # Check if we can input
        if not self.battle_reader.can_input():
            return {"success": False, "reason": "Cannot input right now"}
        
        actor_index = self.memory.read_u8(battle.PARTY_MEMBER_TURN)
        if actor_index == 0xFF or actor_index > 2:
            return {"success": False, "reason": "No active character"}
        
        if not self.input.focus_window():
                logger.warning("Failed to focus window before sending key input")
                return {"success": False, "reason": "Focus window error"}
        
        try:
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            if menu_name == "MAIN_MENU":
                cursor_address = menu.MAIN_CURSOR_BASE + (actor_index * menu.PARTY_CURSOR_STRIDE)
                if not self._navigate_to_menu(cursor_address, "attack"):
                    logger.info(f"navigation Error")
                    return {"success": False, "reason": "navigation to attack failed"}
                self.input.PressKey(self.control_scheme.scheme.OK)  # Move cursor to "Attack"
                    # self.input.debug_watch_foreground_poll(timeout=5.0)  # Start watching for foreground window changes
                    # self.input.debug_watch_win_events(timeout=20.0)  # Start watching for foreground window changes using WinEvents
            else:
                return {"success": False, "reason": "Main menu is not open, cannot select attack"}

            time.sleep(0.01)
            logger.info("Selecting target...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            if  menu_name == "TARGET_SELECT":
                if target_index is not None:
                    if not self._move_to_target(target_index):
                        return {"success": False, "reason": f"Failed to move to target index {target_index}"}
                target_cursor = self.memory.read_u8(target.TARGET_CURSOR)
                logger.info(f"Attacking {target_cursor} index enemy")
                assert self.input.PressKey(self.control_scheme.scheme.OK)
                return {"success": True, "target": target_cursor}
            else:
                return {"success": False, "reason": "Target menu did not open"}

        except Exception as e:
            return {"success": False, "reason": f"failed error: {e}"}
        

    def magic(self, target_index: Optional[int] = None) -> Dict[str, Any]:
        from core.address import battle, menu, target
        # Check if we can input
        if not self.battle_reader.can_input():
            return {"success": False, "reason": "Cannot input right now"}
        
        actor_index = self.memory.read_u8(battle.PARTY_MEMBER_TURN)
        if actor_index == 0xFF or actor_index > 2:
            return {"success": False, "reason": "No active character"}
        
        if not self.input.focus_window():
                logger.warning("Failed to focus window before sending key input")
                return {"success": False, "reason": "Focus window error"}
        
        try:
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            if menu_name == "MAIN_MENU":
                cursor_address = menu.MAIN_CURSOR_BASE + (actor_index * menu.PARTY_CURSOR_STRIDE)
                if not self._navigate_to_menu(cursor_address, "attack"):
                    logger.info(f"navigation Error")
                    return {"success": False, "reason": "navigation to attack failed"}
                self.input.PressKey(self.control_scheme.scheme.OK)  # Move cursor to "Attack"
                    # self.input.debug_watch_foreground_poll(timeout=5.0)  # Start watching for foreground window changes
                    # self.input.debug_watch_win_events(timeout=20.0)  # Start watching for foreground window changes using WinEvents
            else:
                return {"success": False, "reason": "Main menu is not open, cannot select attack"}

            time.sleep(0.01)
            logger.info("Selecting target...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            if  menu_name == "TARGET_SELECT":
                if target_index is not None:
                    if not self._move_to_target(target_index):
                        return {"success": False, "reason": f"Failed to move to target index {target_index}"}
                target_cursor = self.memory.read_u8(target.TARGET_CURSOR)
                logger.info(f"Attacking {target_cursor} index enemy")
                assert self.input.PressKey(self.control_scheme.scheme.OK)
                return {"success": True, "target": target_cursor}
            else:
                return {"success": False, "reason": "Target menu did not open"}

        except Exception as e:
            return {"success": False, "reason": f"failed error: {e}"}
        