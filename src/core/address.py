from dataclasses import dataclass
from utils import FF7TextDecoder

CURRENT_SCREEN = 0xCBF9DC  #Screen/Map (1 - field. 2- battle 3-worldmap 4-battle, 5-menu d-menu)
CURRENT_BG_FIELD = 0xCC1EF0

SPELL_NAME_DATA_BASE: int = 0x9A560D
SPELL_DICT: dict[int,str] = {} 


@dataclass
class BattleAddresses:
    BATTLE_MODE: int = 0x9AAD64
    INPUT_STATE: int = 0xDC3654
    BATTLE_ID: int = 0x9AAD3C

    ENTITY_BITFIELD: int = 0x9A8898
    # CURRENT_ENTITY: int = 0x9C3C94

    BATTLE_CHAR_BASE: int = 0x9AB0DC
    CHAR_STRIDE: int = 104

    CHAR_OFFSET_STATUS: int = 0x00
    CHAR_OFFSET_FLAGS: int = 0x04
    CHAR_OFFSET_MP: int = 0x28
    CHAR_OFFSET_MAX_MP: int = 0x2A
    CHAR_OFFSET_HP: int = 0x2C
    CHAR_OFFSET_MAX_HP: int = 0x30

    ATB_BASE: int = 0x9A8B12
    ATB_STRIDE: int = 68
    ATB_OFFSET_VALUE: int = 0x02

    PARTY_MEMBER_IDS: int = 0xDC0230
    PARTY_DATA_BASE: int = 0x9A8DB8
    PARTY_DATA_STRIDE: int = 0x34
    PARTY_LIMIT_OFFSET: int = 0x08
    PARTY_MEMBER_TURN: int = 0x7C2AD0

    # BATTLE_DATA_BASE: int = 0x5A8748
    # BATTLE_DATA_SIZE: int = 376


@dataclass
class BattleMenuAddresses:

    BATTLE_MENU_ID: int = 0x91EF9C

    MAIN_CURSOR_BASE: int = 0xDC20A4
    ITEM_CURSOR_BASE: int = 0xDC20DC
    # Magic menu cursor structure base addresses
    # These are the bases read in assembly code
    MAGIC_MENU_CURSOR_BASE: int = 0x9C2110  #  Column position array

    MAGIC_CURSOR_COLUMN_OFFSET: int = 0x00    # Column (0-2)
    MAGIC_CURSOR_VISIBLE_ROW_OFFSET: int = 0x04  # Visible row (0-2)
    MAGIC_CURSOR_ROW_OFFSET_OFFSET: int = 0x14   # Scroll offset
    
    PARTY_CURSOR_STRIDE: int = 0x700

    SELECTION_DESCRIPTION_TEXT_BASE: int = 0x9A7FF0

    MAGIC_MENU_ENTRIES_BASE: int = 0xDBA5A0

    SPELL_SLOT_SIZE: int = 0x08
    PARTY_MAGIC_MENU_STRIDE: int = 0x440





@dataclass
class TargetAddresses:
    TARGET_CURSOR: int = 0xDC3C94

class CharacterID:
    CLOUD = 0x00
    BARRET = 0x01
    TIFA = 0x02
    AERIS = 0x03
    RED_XIII = 0x04
    YUFFIE = 0x05
    CAIT_SITH = 0x06
    VINCENT = 0x07
    CID = 0x08

    NAMES = {
        0x00: "Cloud",
        0x01: "Barret",
        0x02: "Tifa",
        0x03: "Aeris",
        0x04: "Red XIII",
        0x05: "Yuffie",
        0x06: "Cait Sith",
        0x07: "Vincent",
        0x08: "Cid",
    }

battle = BattleAddresses()
menu = BattleMenuAddresses()
target = TargetAddresses()