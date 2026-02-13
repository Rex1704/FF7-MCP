import time
import logging
from typing import Optional, Dict, Any, Literal
from enum import IntEnum

logger = logging.getLogger(__name__)

class MainMenuAction(IntEnum):
    ATTACK = 0
    MAGIC = 1 #check if its magic or spell
    ITEM = 3
    # todo -- fill more entries

ACTION_DESCRIPTION_ALIASES: Dict[MainMenuAction, set[str]] = {
    MainMenuAction.ATTACK: {"Attack", "attack"},
    MainMenuAction.MAGIC: {"Magic", "Spell", "magic", "spell"},  # ← Key fix!
    MainMenuAction.ITEM: {"Item", "item"}
}

def verify_menu_position(current_action: MainMenuAction, description_text: str) -> bool:
    """
    Verify cursor is at desired action by checking description text.
    
    Args:
        current_action: Expected menu action
        description_text: Text read from description area
        
    Returns:
        True if description matches any known alias for the action
    """
    expected_texts = ACTION_DESCRIPTION_ALIASES.get(current_action, set())
    
    # Check if any expected text appears in description
    for expected in expected_texts:
        if expected.lower() in description_text.lower():
            return True
    
    return False

class BattleAction:
    
    def __init__(self, memory, input_handler, control_scheme, battle_state_reader, mcp_instance):

        self.memory = memory
        self.input = input_handler
        self.control_scheme = control_scheme
        self.battle_reader = battle_state_reader
        mcp_instance.tool(self.attack)
        mcp_instance.tool(self.magic)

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
        
    def _navigate_to_menu(self, menu_cursor_addr: int, target_action: MainMenuAction) -> bool:
        try:
            target_pos = target_action.__pos__()            
            current_pos = MainMenuAction(self.memory.read_u8(menu_cursor_addr)).__pos__()
            moves = target_pos - current_pos
            if moves > 0:
                for _ in range(moves):
                    self.input.PressKey(self.control_scheme.scheme.DOWN)
            elif moves < 0:
                for _ in range(abs(moves)):
                    self.input.PressKey(self.control_scheme.scheme.UP)

            time.sleep(0.05)
            description = self.battle_reader.get_menu_selection_text()
            if verify_menu_position(target_action, description):
                return True
            else:
                logger.info(f"Warning: Expected {target_action.name}, "
                    f"but description shows: {description}")
                return False
        except Exception as e:
            logger.info(f"Unable to navigate menu: error {e}")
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
                if not self._navigate_to_menu(cursor_address, MainMenuAction.ATTACK):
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
        
    # def navigate_to_spell(self, spell_name: str) -> bool:
    #     """
    #     Navigate cursor to a specific spell.
        
    #     Args:
    #         spell_name: Name of spell to navigate to
    #         inventory: Character's spell inventory
    #     """
    #     slot = inventory.get_spell_slot(spell_name)
    #     if not slot:
    #         return False
        
    #     target_abs_row = slot.absolute_row
    #     target_column = slot.column
        
    #     # Get current position
    #     pos = self.cursor.get_cursor_position_full()
    #     current_abs_row = pos['absolute_row']
    #     current_column = pos['column']
        
    #     # Calculate moves
    #     row_diff = target_abs_row - current_abs_row
    #     col_diff = target_column - current_column
        
    #     # Execute moves
    #     if row_diff > 0:
    #         for _ in range(row_diff):
    #             self._press_key("DOWN")
    #     elif row_diff < 0:
    #         for _ in range(abs(row_diff)):
    #             self._press_key("UP")
        
    #     if col_diff > 0:
    #         for _ in range(col_diff):
    #             self._press_key("RIGHT")
    #     elif col_diff < 0:
    #         for _ in range(abs(col_diff)):
    #             self._press_key("LEFT")
        
    #     return True

    def magic(self, spell_name: Optional[str] = None, target_index: Optional[int] = None) -> Dict[str, Any]:
        from core.address import battle, menu, target, SPELL_DICT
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
                if not self._navigate_to_menu(cursor_address, MainMenuAction.MAGIC):
                    logger.info(f"navigation Error")
                    return {"success": False, "reason": "navigation to attack failed"}
                self.input.PressKey(self.control_scheme.scheme.OK)  # Move cursor to "Attack"
                    # self.input.debug_watch_foreground_poll(timeout=5.0)  # Start watching for foreground window changes
                    # self.input.debug_watch_win_events(timeout=20.0)  # Start watching for foreground window changes using WinEvents
            else:
                return {"success": False, "reason": "Main menu is not open, cannot select attack"}

            time.sleep(0.01)
            logger.info("Selecting spell...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            if  menu_name == "MAGIC_MENU":
                magic_menu_addr = menu.MAGIC_MENU_ENTRIES_BASE + (actor_index * menu.PARTY_MAGIC_MENU_STRIDE)
                if spell_name is None:
                    spell_id = self.memory.read_u8(magic_menu_addr)
                    spell_name = SPELL_DICT[spell_id]
                    logger.info(f"Casting {spell_name} from 1st slot")
                    self.input.PressKey(self.control_scheme.scheme.OK)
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
        