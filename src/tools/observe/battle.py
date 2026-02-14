import logging
from enum import IntEnum
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from utils import FF7TextDecoder
from core.address import menu, SPELL_NAME_DATA_BASE

logger = logging.getLogger(__name__)

@dataclass
class SpellSlot:
    """Represents one spell slot in a character's magic menu."""
    index: int              # Linear index (0-53)
    absolute_row: int       # Row in full list (0-17)
    column: int             # Column (0-2)
    spell_id: int           # Spell ID from game
    spell_name: str         # Spell name (decoded)
    mp_cost: int            # MP cost to cast
    is_empty: bool          # True if spell_id == 0xFF


class CharacterMagicInventory:
    """
    Reads and parses a character's magic spell inventory.
    OBSERVER ONLY - does not modify game state.
    """
    
    SPELL_SLOT_SIZE = 8
    MAX_SPELL_SLOTS = 54  # 18 rows × 3 columns
    
    def __init__(self, memory):
        self.memory = memory
        self.spell_dict: Dict[int, str] = {}  # Populated by fetch_spell_names()
    
    def fetch_spell_names(self):
        """
        Load spell names from game memory.
        Call once at initialization.
        """
        
        decoder = FF7TextDecoder()
        name_addr = SPELL_NAME_DATA_BASE
        spell_index = 0
        bytes_data = []
        
        while spell_index < self.MAX_SPELL_SLOTS:
            byte = self.memory.read_u8(name_addr)
            bytes_data.append(byte)
            name_addr += 1
            
            if byte == 0xFF:
                if len(bytes_data) == 1:
                    break
                    
                spell_name = decoder.decode_safe(bytes_data)
                self.spell_dict[spell_index] = spell_name
                spell_index += 1
                bytes_data.clear()
    
    def read_character_spells(self, spell_array_ptr: int) -> List[SpellSlot]:
        """
        Read all spell slots for a character.
        
        Args:
            spell_array_ptr: Pointer to character's spell array
                            (54 slots × 8 bytes each)
        
        Returns:
            List of SpellSlot objects (includes empty slots)
        """
        spell_slots = []
        
        for i in range(self.MAX_SPELL_SLOTS):
            slot_address = spell_array_ptr + (i * self.SPELL_SLOT_SIZE)
            raw_data = self.memory.read_bytes(slot_address, self.SPELL_SLOT_SIZE)
            
            spell_id = raw_data[0]
            mp_cost = raw_data[1]
            is_empty = (spell_id == 0xFF)
            
            # Calculate grid position
            absolute_row = i // 3
            column = i % 3
            
            # Get spell name
            spell_name = self.spell_dict.get(spell_id, f"Unknown_0x{spell_id:02X}")
            
            slot = SpellSlot(
                index=i,
                absolute_row=absolute_row,
                column=column,
                spell_id=spell_id,
                spell_name=spell_name,
                mp_cost=mp_cost,
                is_empty=is_empty
            )
            
            spell_slots.append(slot)
        
        return spell_slots
    
    def get_available_spells(self, spell_array_ptr: int) -> List[Dict[str, Any]]:
        """
        Get only available (non-empty) spells for a character.
        
        Args:
            spell_array_ptr: Pointer to character's spell array
        
        Returns:
            List of dicts with spell info (only non-empty slots)
        """
        all_slots = self.read_character_spells(spell_array_ptr)
        
        available = []
        for slot in all_slots:
            if not slot.is_empty:
                available.append({
                    "name": slot.spell_name,
                    "spell_id": slot.spell_id,
                    "mp_cost": slot.mp_cost,
                    "index": slot.index,
                    "row": slot.absolute_row,
                    "column": slot.column,
                })
        
        return available
     
        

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
        self.magic_inventory = CharacterMagicInventory(self.memory)
        
        # Load spell names once at initialization
        self.magic_inventory.fetch_spell_names()
        
        # Cached spell array pointers (updated when needed)
        # self._spell_array_ptrs: Dict[int, int] = {}

        mcp_instance.tool(self.is_battle_active)
        mcp_instance.tool(self.is_battle_menu_open)
        mcp_instance.tool(self.get_battle_summary)
        mcp_instance.tool(self.get_party_composition)
        mcp_instance.tool(self.get_active_character)
        mcp_instance.tool(self.get_alive_entities)
        mcp_instance.tool(self.get_character_stats)
        mcp_instance.tool(self.get_character_magic_spells)
        mcp_instance.tool(self.get_all_party_magic) 

    # def update_spell_array_pointer(self, character_index: int, spell_array_ptr: int):
    #     """
    #     Update the spell array pointer for a character.
        
    #     Call this when you find the pointer (e.g., from breakpoint).
        
    #     Args:
    #         character_index: Party member slot (0-2)
    #         spell_array_ptr: Pointer to their spell array
    #     """
    #     self._spell_array_ptrs[character_index] = spell_array_ptr

    # def get_spell_array_pointer(self, character_index: int) -> Optional[int]:
    #     """
    #     Get cached spell array pointer for a character.
        
    #     Returns:
    #         Pointer if cached, None otherwise
    #     """
    #     return self._spell_array_ptrs.get(character_index)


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
    

    def is_battle_active(self) -> bool:
        """Check if battle is active (not ended)"""
        mode = self.get_battle_mode()
        logger.info(f"mode {mode}")
        return mode not in [
            BattleMode.BATTLE_END_START,
            BattleMode.BATTLE_END_PROCESS,
            BattleMode.CLEANUP,
            0xFF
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
        Get party member composition with magic inventory.
        
        Returns:
            List of party members with character info and available spells
        """
        from core.address import battle, CharacterID
        
        party = []
        for slot in range(3):
            char_id = self.memory.read_u8(battle.PARTY_MEMBER_IDS + slot)
            
            member_info = {
                "slot": slot,
                "character_id": char_id,
                "character_name": CharacterID.NAMES.get(char_id, "Unknown"),
                "entity_index": slot,
            }
            
            # Add magic spells if we have the pointer
            spell_array_ptr = menu.MAGIC_MENU_ENTRIES_BASE + (slot * menu.PARTY_MAGIC_MENU_STRIDE)
            if spell_array_ptr and member_info["character_id"] != 0xFF:
                member_info["magic_spells"] = self.magic_inventory.get_available_spells(
                    spell_array_ptr
                )
            else:
                member_info["magic_spells"] = None  # Not yet discovered
            
            party.append(member_info)
        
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
    
    def get_character_magic_spells(self, character_index: int) -> Optional[List[Dict[str, Any]]]:
        """
        Get magic spells available to a specific character.
        
        Args:
            character_index: Party member slot (0-2)
        
        Returns:
            List of available spells, or None if spell array pointer not found
        """
        from core.address import battle
        char_id = self.memory.read_u8(battle.PARTY_MEMBER_IDS + character_index)
        spell_array_ptr = menu.MAGIC_MENU_ENTRIES_BASE + (menu.PARTY_MAGIC_MENU_STRIDE * character_index) 
        if not spell_array_ptr or char_id == 0xFF:
            return None
        
        return self.magic_inventory.get_available_spells(spell_array_ptr)
    
    def get_all_party_magic(self) -> Dict[int, Optional[List[Dict[str, Any]]]]:
        """
        Get magic spells for all party members.
        
        Returns:
            Dict mapping character_index -> spell list (or None if not found)
            Example: {0: [...spells...], 1: [...spells...], 2: None}
        """
        from core.address import battle
        party_magic = {}
        
        for slot in range(3):
            char_id = self.memory.read_u8(battle.PARTY_MEMBER_IDS + slot)
            if char_id == 0xFF:
                continue
            party_magic[slot] = self.get_character_magic_spells(slot)
        
        return party_magic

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
