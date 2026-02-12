import logging
from enum import IntEnum
from typing import Dict, Any, Optional, List
# from tools import mcp

logger = logging.getLogger(__name__)

class BattleMode(IntEnum):
    """Battle mode values"""
    INIT = 0x00
    ACTION_EXECUTING = 0x08
    IDLE = 0x09
    COMMAND_PROCESSING = 0x0A
    TARGET_VALIDATION = 0x0B
    DAMAGE_CALCULATION = 0x0C
    ACTION_COMPLETE = 0x0D
    BATTLE_END_START = 0x0E
    BATTLE_END_PROCESS = 0x0F
    CLEANUP = 0x10

class MenuState(IntEnum):
    """Menu state values"""
    NONE = 0xFFFF
    TARGET_SELECT = 0x00
    MAIN_MENU = 0x01
    CHANGE_ROW = 0x02
    DEFEND = 0x03
    ITEM_MENU = 0x05
    MAGIC_MENU = 0x06

class BattleStateReader:
    """Observe the current battle state of the game
        like enemies, party members, HP, ATB, Turn order"""
    
    def __init__(self, memory, mcp_instance):
        self.memory = memory
        mcp_instance.tool(self.is_battle_active)
        mcp_instance.tool(self.is_battle_menu_open)
        mcp_instance.tool(self.get_battle_summary)
        mcp_instance.tool(self.get_party_composition)
        mcp_instance.tool(self.get_active_character)
        mcp_instance.tool(self.get_alive_entities)
        mcp_instance.tool(self.get_character_stats)

    def get_battle_mode(self) -> int:
        from core.address import battle
        return self.memory.read_u8(battle.BATTLE_MODE)
    
    def get_battle_menu_state(self) -> int:
        from core.address import menu
        return self.memory.read_u16(menu.BATTLE_MENU_ID)
    
    def can_input(self) ->bool:
        from core.address import battle
        return self.memory.read_u8(battle.INPUT_STATE) == 2
    
    def get_menu_selection_text(self) -> str:
        """
        Get current menu selection description text

        Returns:
            Decoded menu selection text
        """
        from utils import FF7TextDecoder
        from core.address import menu

        decoder = FF7TextDecoder()

        # Read text bytes
        bytes_data = []
        for i in range(256):
            byte = self.memory.read_u8(menu.SELECTION_DESCRIPTION_TEXT_BASE + i)
            bytes_data.append(byte)
            if byte == 0xFF:
                break

        return decoder.decode_safe(bytes_data)


    def is_battle_active(self) -> bool:
        """Check if battle is active (not ended)"""
        mode = self.get_battle_mode()
        return mode not in [
            BattleMode.BATTLE_END_START,
            BattleMode.BATTLE_END_PROCESS,
            BattleMode.CLEANUP
        ]
    
    def is_battle_menu_open(self) -> bool:
        """Check if any menu is open"""
        return self.get_battle_menu_state() != MenuState.NONE
    

    def get_battle_summary(self) -> Dict[str, Any]:
        """Get a summary of the current battle state"""
        return {
            "battle_mode": self.get_battle_mode(),
            "battle_mode_name": self._get_mode_name(self.get_battle_mode()),
            "menu_state": self.get_battle_menu_state(),
            "menu_state_name": self._get_menu_name(self.get_battle_menu_state()),
            "can_input": self.can_input(),
        }
    
    
    def get_party_composition(self) -> List[Dict[str, Any]]:
        """
        Get party member composition

        Returns:
            List of party members with character info
        """
        from core.address import battle, CharacterID

        party = []
        for slot in range(3):
            char_id = self.memory.read_u8(battle.PARTY_MEMBER_IDS + slot)
            party.append({
                "slot": slot,
                "character_id": char_id,
                "character_name": CharacterID.NAMES.get(char_id, "Unknown"),
                "entity_index": slot
            })

        return party


    def get_active_character(self) -> Optional[Dict[str, Any]]:
        """Get the currently active character in battle"""
        from core.address import battle, CharacterID

        active_index = self.memory.read_u8(battle.PARTY_MEMBER_TURN)
        if active_index == 0xFF or active_index > 2:
            return None

        char_id = self.memory.read_u8(battle.PARTY_MEMBER_IDS + active_index)

        return {
            "slot": active_index,
            "character_id": char_id,
            "character_name": CharacterID.NAMES.get(char_id, "Unknown"),
            "entity_index": active_index
        }
    
    def get_alive_entities(self) -> Dict[str, List[int]]:
        """
        Get alive entity indices

        Returns:
            {"party": [0, 1, 2], "enemies": [4, 5, 6]}
        """
        from core.address import battle

        bitfield = self.memory.read_u16(battle.ENTITY_BITFIELD)

        party = []
        for i in range(3):
            if bitfield & (1 << i):
                party.append(i)

        enemies = []
        for i in range(4, 10):
            if bitfield & (1 << i):
                enemies.append(i)

        return {"party": party, "enemies": enemies}
    
   
    def get_character_stats(self, entity_index: int) -> Dict[str, Any]:
        """
        Get character/enemy stats

        Args:
            entity_index: Entity index (0-9)

        Returns:
            Stats dictionary
        """
        from core.address import battle

        base = battle.BATTLE_CHAR_BASE + (entity_index * battle.CHAR_STRIDE)
        atb_addr = battle.ATB_BASE + (entity_index * battle.ATB_STRIDE) + battle.ATB_OFFSET_VALUE

        return {
            "entity_index": entity_index,
            "hp": self.memory.read_u32(base + battle.CHAR_OFFSET_HP),
            "max_hp": self.memory.read_u32(base + battle.CHAR_OFFSET_MAX_HP),
            "mp": self.memory.read_u16(base + battle.CHAR_OFFSET_MP),
            "max_mp": self.memory.read_u16(base + battle.CHAR_OFFSET_MAX_MP),
            "atb": self.memory.read_u16(atb_addr),
            "status": self.memory.read_u32(base + battle.CHAR_OFFSET_STATUS),
        }
    
    def get_entity_counts(self) -> Dict[str, int]:
        """Get count of alive party members and enemies"""
        from core.address import battle

        bitfield = self.memory.read_u16(battle.ENTITY_BITFIELD)

        party = []
        for i in range(3):
            if bitfield & (1 << i):
                party.append(i)

        enemies = []
        for i in range(4, 10):
            if bitfield & (1 << i):
                enemies.append(i)

        return {"party": len(party), "enemies": len(enemies)}

    # ====Helper methods====
    @staticmethod
    def _get_mode_name(mode: int) -> str:
        """Get battle mode name"""
        try:
            return BattleMode(mode).name
        except ValueError:
            return f"UNKNOWN_{mode:02X}"

    @staticmethod
    def _get_menu_name(state: int) -> str:
        """Get menu state name"""
        try:
            return MenuState(state).name
        except ValueError:
            return f"UNKNOWN_{state:04X}"
