import logging
from enum import IntEnum
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from utils import FF7TextDecoder
from core.address import menu, SPELL_DICT, SPELL_NAME_DATA_BASE

logger = logging.getLogger(__name__)

@dataclass
class SpellSlot:
    """Represents one spell slot in the magic menu."""
    index: int              # Linear index (0-53)
    absolute_row: int       # Row in full list (0-17)
    column: int             # Column (0-2)
    spell_id: int           # Spell ID
    spell_name: str         # Spell name
    mp_cost: int            # MP cost
    is_empty: bool          # True if spell_id == 0xFF
    raw_data: bytes         # Full 8-byte slot data

class CharacterMagicInventory:
    """
    Manages one character's available spells.
    
    Reads the 54-slot spell array and provides:
    - List of available spells
    - Spell lookup by name
    - Grid position for each spell
    """
    
    def __init__(self, memory_reader):
        self.memory = memory_reader
        self.spell_slots: List[SpellSlot] = []
        self.spell_name_to_slot: Dict[str, SpellSlot] = {}
        self.spell_array_ptr: Optional[int] = None
    
    def refresh(self, spell_array_ptr: int):
        """
        Read and parse character's spell array.
        
        Args:
            spell_array_ptr: Pointer to 54-slot spell array
        """
        self.spell_array_ptr = spell_array_ptr
        self.spell_slots.clear()
        self.spell_name_to_slot.clear()
        
        # Read all 54 spell slots (18 rows × 3 columns)
        for i in range(54):
            slot_address = spell_array_ptr + (i * 8)
            raw_data = self.memory.read_bytes(slot_address, 8)
            
            spell_id = raw_data[0]
            mp_cost = raw_data[1]
            is_empty = (spell_id == 0xFF)
            
            # Calculate grid position
            absolute_row = i // 3
            column = i % 3
            
            spell_name = SPELL_DICT.get(spell_id, f"Unknown_0x{spell_id:02X}")
            
            slot = SpellSlot(
                index=i,
                absolute_row=absolute_row,
                column=column,
                spell_id=spell_id,
                spell_name=spell_name,
                mp_cost=mp_cost,
                is_empty=is_empty,
                raw_data=raw_data
            )
            
            self.spell_slots.append(slot)
            
            if not is_empty:
                self.spell_name_to_slot[spell_name] = slot
    
    def get_available_spells(self) -> List[str]:
        """Get list of spell names this character can cast."""
        return list(self.spell_name_to_slot.keys())
    
    def get_spell_slot(self, spell_name: str) -> Optional[SpellSlot]:
        """Find a spell slot by name."""
        return self.spell_name_to_slot.get(spell_name)
    
    def has_spell(self, spell_name: str) -> bool:
        """Check if character has a specific spell."""
        return spell_name in self.spell_name_to_slot
    
    def can_afford_spell(self, spell_name: str, current_mp: int) -> bool:
        """Check if character has enough MP to cast spell."""
        slot = self.get_spell_slot(spell_name)
        if not slot:
            return False
        return current_mp >= slot.mp_cost
    
    def get_spell_info(self, spell_name: str) -> Optional[Dict]:
        """Get complete information about a spell."""
        slot = self.get_spell_slot(spell_name)
        if not slot:
            return None
        
        return {
            "name": slot.spell_name,
            "id": slot.spell_id,
            "mp_cost": slot.mp_cost,
            "index": slot.index,
            "row": slot.absolute_row,
            "column": slot.column,
        }            
        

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
        

        decoder = FF7TextDecoder()

        # Read text bytes
        bytes_data = []
        for i in range(256):
            byte = self.memory.read_u8(menu.SELECTION_DESCRIPTION_TEXT_BASE + i)
            bytes_data.append(byte)
            if byte == 0xFF:
                break

        return decoder.decode_safe(bytes_data)

    def fetch_spell_data(self):
        decoder = FF7TextDecoder()
        name_addr = SPELL_NAME_DATA_BASE
        i = 0
        bytes_data = []
        while i < 54:
            bytes_data.append(self.memory.read_u8(name_addr))
            name_addr += 1
            if bytes_data[-1] == 0xFF:
                if len(bytes_data) == 1:
                    break
                SPELL_DICT[i] = decoder.decode_safe(bytes_data)
                i += 1
                bytes_data.clear()
            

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
