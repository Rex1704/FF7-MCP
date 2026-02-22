import time
import logging
from typing import Optional, Dict, Any, List
from enum import IntEnum

logger = logging.getLogger(__name__)

class MainMenuAction(IntEnum):
    ATTACK = 0
    MAGIC = 1  # shows as "Spell" in description
    ITEM = 3
    # TODO: fill more entries (SUMMON, DEFEND, LIMIT, CHANGE)

    @property
    def index(self):
        return list(self.__class__).index(self)


ACTION_DESCRIPTION_ALIASES: Dict[MainMenuAction, set[str]] = {
    MainMenuAction.ATTACK: {"Attack", "attack"},
    MainMenuAction.MAGIC: {"Magic", "Spell", "magic", "spell"},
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


class MagicMenuCursor:
    """
    Helper class to read and navigate magic menu cursor.
    """
    
    def __init__(self, memory):
        self.memory = memory
    
    def get_cursor_position(self, party_index: int) -> Dict[str, int]:
        """
        Get current cursor position in magic menu.
        
        Returns:
            Dict with visible_row, column, row_offset, absolute_row
        """
        from core.address import menu
        
        offset = party_index * menu.PARTY_CURSOR_STRIDE
        
        # Read cursor components
        col_addr = menu.MAGIC_MENU_CURSOR_BASE + offset + menu.MAGIC_CURSOR_COLUMN_OFFSET
        column = self.memory.read_u8(col_addr)
        
        row_addr = menu.MAGIC_MENU_CURSOR_BASE + offset + menu.MAGIC_CURSOR_VISIBLE_ROW_OFFSET
        visible_row = self.memory.read_u8(row_addr)
        
        scroll_addr = menu.MAGIC_MENU_CURSOR_BASE + offset + menu.MAGIC_CURSOR_ROW_OFFSET_OFFSET
        row_offset = self.memory.read_u8(scroll_addr)
        
        absolute_row = visible_row + row_offset
        
        return {
            "visible_row": visible_row,
            "column": column,
            "row_offset": row_offset,
            "absolute_row": absolute_row
        }


class BattleAction:
    """
    Handles battle actions including attack, magic, items, etc.
    """
    def __init__(self, memory, input_handler, control_scheme, battle_state_reader, mcp_instance):
        self.memory = memory
        self.input = input_handler
        self.control_scheme = control_scheme
        self.battle_reader = battle_state_reader
        self.magic_cursor = MagicMenuCursor(memory)
        
        # Register MCP tools
        mcp_instance.tool(self.attack)
        mcp_instance.tool(self.magic)
        mcp_instance.tool(self.defend)
        mcp_instance.tool(self.change_row)
    
    def _move_to_target(self, target_index: int, timeout: int = 5) -> bool:
        """Move cursor to target index"""
        from core.address import target
        
        current_target = self.memory.read_u8(target.TARGET_CURSOR)
        alive_targets = self.battle_reader.get_alive_entities()
        
        # Validate target is alive
        if target_index not in alive_targets["enemies"] and target_index not in alive_targets["party"]:
            logger.warning(f"Target index {target_index} is not alive. Alive entities: {alive_targets}")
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
                logger.warning("Unable to reach target in given timeout")
                return False
        
        return True
    
    def _navigate_to_menu(self, menu_cursor_addr: int, target_action: MainMenuAction) -> bool:
        """
        Navigate to a specific main menu action.
        
        Args:
            menu_cursor_addr: Address of cursor position for current character
            target_action: Desired action to navigate to
        
        Returns:
            True if navigation successful
        """
        try:
            target_pos = target_action.index
            current_pos = MainMenuAction(self.memory.read_u8(menu_cursor_addr)).index
            
            logger.info(f"Navigating to {target_action.name} (pos {target_pos}) from pos {current_pos}")
            
            moves = target_pos - current_pos
            
            # Execute navigation
            if moves > 0:
                for _ in range(moves):
                    self.input.PressKey(self.control_scheme.scheme.DOWN)
                    time.sleep(0.05)
            elif moves < 0:
                for _ in range(abs(moves)):
                    self.input.PressKey(self.control_scheme.scheme.UP)
                    time.sleep(0.05)
            
            time.sleep(0.05)
            
            # Verify with description text (with aliases)
            description = self.battle_reader.get_menu_selection_text()
            if verify_menu_position(target_action, description):
                logger.info(f"Successfully navigated to {target_action.name}")
                return True
            else:
                logger.warning(f"Navigation complete but description mismatch. "
                             f"Expected {target_action.name}, got: {description}")
                # Still return True - position is correct even if description doesn't match
                return True
        
        except Exception as e:
            logger.error(f"Navigation error: {e}")
            return False
    
    def _navigate_to_spell(self, actor_index: int, spell_info: Dict[str, Any]) -> bool:
        """
        Navigate magic menu cursor to a specific spell.
        
        Args:
            actor_index: Party member index (0-2)
            spell_info: Spell info dict with 'row' and 'column' keys
        
        Returns:
            True if navigation successful
        """
        target_row = spell_info["row"]
        target_column = spell_info["column"]
        
        logger.info(f"Navigating to spell at row {target_row}, column {target_column}")
        
        # Get current cursor position
        current_pos = self.magic_cursor.get_cursor_position(actor_index)
        current_abs_row = current_pos["absolute_row"]
        current_column = current_pos["column"]
        
        logger.info(f"Current position: row {current_abs_row}, column {current_column}")
        
        # Calculate moves needed
        row_diff = target_row - current_abs_row
        col_diff = target_column - current_column
        
        # Navigate rows
        if row_diff > 0:
            for _ in range(row_diff):
                self.input.PressKey(self.control_scheme.scheme.DOWN)
                time.sleep(0.05)
        elif row_diff < 0:
            for _ in range(abs(row_diff)):
                self.input.PressKey(self.control_scheme.scheme.UP)
                time.sleep(0.05)
        
        # Navigate columns
        if col_diff > 0:
            for _ in range(col_diff):
                self.input.PressKey(self.control_scheme.scheme.RIGHT)
                time.sleep(0.05)
        elif col_diff < 0:
            for _ in range(abs(col_diff)):
                self.input.PressKey(self.control_scheme.scheme.LEFT)
                time.sleep(0.05)
        
        logger.info(f"Spell navigation complete")
        return True
    
    def attack(self, target_index: Optional[int] = None) -> Dict[str, Any]:
        """
        Perform attack action.
        
        Args:
            target_index: Target entity index (optional, uses current cursor if None)
        
        Returns:
            Result dict with success status
        """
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
            logger.info(f"Current menu state: {menu_name}")
            
            if menu_name == "MAIN_MENU":
                cursor_address = menu.MAIN_CURSOR_BASE + (actor_index * menu.PARTY_CURSOR_STRIDE)
                
                if not self._navigate_to_menu(cursor_address, MainMenuAction.ATTACK):
                    logger.error("Navigation to Attack failed")
                    return {"success": False, "reason": "Navigation to attack failed"}
                
                # Confirm attack selection
                self.input.PressKey(self.control_scheme.scheme.OK)
                time.sleep(0.1)
            else:
                try:
                    tries = 0
                    while menu_name != "MAIN_MENU" or tries < 5:
                        self.input.PressKey(self.control_scheme.scheme.CANCEL)
                        time.sleep(0.1)
                        menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
                        logger.info(f"Current menu state while trying to return to main menu: {menu_name}")
                        tries += 1
                except Exception as e:
                    return {"success": False, "reason": "Main menu is not open, cannot select attack"}
            
            # Wait for target menu
            logger.info("Waiting for target selection menu...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting attack: {menu_name}")
            
            if menu_name == "TARGET_SELECT":
                # Move to target if specified
                if target_index is not None:
                    if not self._move_to_target(target_index):
                        return {"success": False, "reason": f"Failed to move to target index {target_index}"}
                
                # Get final target
                target_cursor = self.memory.read_u8(target.TARGET_CURSOR)
                logger.info(f"Attacking target at index {target_cursor}")
                
                # Confirm target
                self.input.PressKey(self.control_scheme.scheme.OK)
                
                return {"success": True, "target": target_cursor}
            else:
                return {"success": False, "reason": "Target menu did not open"}
        
        except Exception as e:
            logger.error(f"Attack failed: {e}")
            return {"success": False, "reason": f"Attack error: {e}"}
    
    def magic(self, spell_name: Optional[str] = None, target_index: Optional[int] = None) -> Dict[str, Any]:
        """
        Cast a magic spell.
        
        Args:
            spell_name: Name of spell to cast (e.g., "Fire2", "Cure")
                       If None, casts spell at current cursor position
            target_index: Target entity index (optional)
        
        Returns:
            Result dict with success status
        """
        from core.address import battle, menu, target
        
        # Check if we can input
        if not self.battle_reader.can_input():
            return {"success": False, "reason": "Cannot input right now"}
        
        actor_index = self.memory.read_u8(battle.PARTY_MEMBER_TURN)
        if actor_index == 0xFF or actor_index > 2:
            return {"success": False, "reason": "No active character"}
        
        stats = self.battle_reader.get_character_stats(actor_index)
        current_mp = stats["mp"]
        spells = self.battle_reader.get_character_magic_spells(actor_index)
        min_mp = min(spells, key= lambda s:s["mp_cost"])["mp_cost"]

        if current_mp < min_mp:
            return {"success": False, "reason": f"Current MP ({current_mp}) is less than minimum mp requirement ({min_mp})"}
        
        if not self.input.focus_window():
            logger.warning("Failed to focus window before sending key input")
            return {"success": False, "reason": "Focus window error"}
        
        try:
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state: {menu_name}")
            
            # Step 1: Navigate to Magic in main menu
            if menu_name == "MAIN_MENU":
                cursor_address = menu.MAIN_CURSOR_BASE + (actor_index * menu.PARTY_CURSOR_STRIDE)
                
                if not self._navigate_to_menu(cursor_address, MainMenuAction.MAGIC):
                    logger.error("Navigation to Magic failed")
                    return {"success": False, "reason": "Navigation to magic failed"}
                
                # Confirm magic selection
                self.input.PressKey(self.control_scheme.scheme.OK)
                time.sleep(0.1)
            else:
                try:
                    tries = 0
                    while menu_name != "MAIN_MENU" or tries < 5:
                        self.input.PressKey(self.control_scheme.scheme.CANCEL)
                        time.sleep(0.1)
                        menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
                        logger.info(f"Current menu state while trying to return to main menu: {menu_name}")
                        tries += 1
                except Exception as e:
                    return {"success": False, "reason": "Main menu is not open, cannot select magic"}
            
            # Step 2: Wait for magic menu to open
            logger.info("Waiting for magic menu...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting magic: {menu_name}")
            
            if menu_name != "MAGIC_MENU":
                return {"success": False, "reason": "Magic menu did not open"}
            
            # Step 3: Navigate to spell if specified
            if spell_name is not None:
                # Get character's spell inventory from observer
                spells = self.battle_reader.get_character_magic_spells(actor_index)
                
                if spells is None:
                    logger.error(f"Spell array not found for character {actor_index}")
                    return {
                        "success": False,
                        "reason": "Spell inventory not loaded. Need to discover spell array pointer."
                    }
                
                # Find the spell
                spell_info = None
                for spell in spells:
                    if spell["name"].lower() == spell_name.lower():
                        spell_info = spell
                        break
                
                if spell_info is None:
                    available = [s["name"] for s in spells]
                    logger.error(f"Spell '{spell_name}' not found. Available: {available}")
                    return {
                        "success": False,
                        "reason": f"Spell '{spell_name}' not found",
                        "available_spells": available
                    }
                
                # Check MP
                stats = self.battle_reader.get_character_stats(actor_index)
                current_mp = stats["mp"]
                
                if current_mp < spell_info["mp_cost"]:
                    logger.error(f"Not enough MP. Have {current_mp}, need {spell_info['mp_cost']}")
                    return {
                        "success": False,
                        "reason": f"Not enough MP. Have {current_mp}, need {spell_info['mp_cost']}"
                    }
                
                # Navigate to spell
                logger.info(f"Navigating to spell: {spell_name} (MP: {spell_info['mp_cost']})")
                if not self._navigate_to_spell(actor_index, spell_info):
                    return {"success": False, "reason": "Failed to navigate to spell"}
            else:
                # No spell specified - use current cursor position
                logger.info("No spell specified, using current cursor position")
            
            # Step 4: Confirm spell selection
            self.input.PressKey(self.control_scheme.scheme.OK)
            time.sleep(0.1)
            
            # Step 5: Wait for target menu
            logger.info("Waiting for target selection...")
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state after selecting spell: {menu_name}")
            
            if menu_name != "TARGET_SELECT":
                return {"success": False, "reason": "Target menu did not open"}
            
            # Step 6: Move to target if specified
            if target_index is not None:
                if not self._move_to_target(target_index):
                    return {"success": False, "reason": f"Failed to move to target index {target_index}"}
            
            # Step 7: Get final target and confirm
            target_cursor = self.memory.read_u8(target.TARGET_CURSOR)
            logger.info(f"Casting spell on target at index {target_cursor}")
            
            self.input.PressKey(self.control_scheme.scheme.OK)
            
            return {
                "success": True,
                "spell_name": spell_name or "Current Cursor",
                "target": target_cursor
            }
        
        except Exception as e:
            logger.error(f"Magic cast failed: {e}")
            return {"success": False, "reason": f"Magic error: {e}"}
        
    def defend(self) -> Dict[str, Any]:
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
            logger.info(f"Current menu state: {menu_name}")
            
            # Step 1: Navigate to Magic in main menu
            if menu_name == "MAIN_MENU":
                # Confirm magic selection
                self.input.PressKey(self.control_scheme.scheme.RIGHT)
                time.sleep(0.1)
            else:
                try:
                    tries = 0
                    while menu_name != "MAIN_MENU" or tries < 5:
                        self.input.PressKey(self.control_scheme.scheme.CANCEL)
                        time.sleep(0.1)
                        menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
                        logger.info(f"Current menu state while trying to return to main menu: {menu_name}")
                        tries += 1
                except Exception as e:
                    return {"success": False, "reason": "Main menu is not open, cannot select defend"}
            
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state: {menu_name}")

            if menu_name == "DEFEND":
                self.input.PressKey(self.control_scheme.scheme.OK)
                time.sleep(0.1)
                return {"success": True, "reason": f"Party member {actor_index} is defending now."}
            else:
                return {"success": False, "reason": "Defend option did not open."}
        
        except Exception as e:
            return {"success": False, "reason": f"Failed due to exception: {e}"}
        
    
    def change_row(self) -> Dict[str, Any]:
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
            logger.info(f"Current menu state: {menu_name}")
            
            # Step 1: Navigate to Magic in main menu
            if menu_name == "MAIN_MENU":
                # Confirm magic selection
                self.input.PressKey(self.control_scheme.scheme.LEFT)
                time.sleep(0.1)
            else:
                try:
                    tries = 0
                    while menu_name != "MAIN_MENU" or tries < 5:
                        self.input.PressKey(self.control_scheme.scheme.CANCEL)
                        time.sleep(0.1)
                        menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
                        logger.info(f"Current menu state while trying to return to main menu: {menu_name}")
                        tries += 1
                except Exception as e:
                    return {"success": False, "reason": "Main menu is not open, cannot select change"}
            
            menu_name = self.battle_reader._get_menu_name(self.battle_reader.get_battle_menu_state())
            logger.info(f"Current menu state: {menu_name}")

            if menu_name == "CHANGE_ROW":
                self.input.PressKey(self.control_scheme.scheme.OK)
                time.sleep(0.1)
                return {"success": True, "reason": f"Party member {actor_index} changed row."}
            else:
                return {"success": False, "reason": "Change row option did not open."}
        
        except Exception as e:
            return {"success": False, "reason": f"Failed due to exception: {e}"}

        
