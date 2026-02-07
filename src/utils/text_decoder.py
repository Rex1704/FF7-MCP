"""FF7 text encoding/decoding utilities

"""

import logging

logger = logging.getLogger(__name__)


class FF7TextDecoder:
    """Decoder for FF7's custom text encoding"""

    def __init__(self):
        # Normal character table (0x00-0xDF)
        self.normal = (
            " !\"#$%&'()*+,-./0123456789:;<=>?"
            "@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_"
            "`abcdefghijklmnopqrstuvwxyz{|}~ "
            "ÄÅÇÉÑÖÜáàâäãåçéèêëíìîïñóòôöõúùûü"
            "♥°¢£↔→♪ßα  ´¨≠ÆØ∞±≤≥¥µ∂ΣΠπ⌡"
            "ªºΩæø¿¡¬√ƒ≈∆«»… ÀÃÕŒœ–—""''"
            "÷◊ÿŸ⁄ ‹›ﬁﬂ■‧‚„‰ÂÊÁËÈÍÎÏÌÓÔ "
            "ÒÚÛÙıˆ˜¯˘˙˚¸˝˛ˇ       "
        )

        # Field special characters (0xE0-0xF9)
        self.field_special = {
            0xE0: "{CHOICE}",
            0xE1: "\t",
            0xE2: ", ",
            0xE3: ".",
            0xE4: "…",
            0xE6: "⑬",
            0xE7: "\n",
            0xE8: "{NEW}",
            0xEA: "{CLOUD}",
            0xEB: "{BARRET}",
            0xEC: "{TIFA}",
            0xED: "{AERITH}",
            0xEE: "{RED XIII}",
            0xEF: "{YUFFIE}",
            0xF0: "{CAIT SITH}",
            0xF1: "{VINCENT}",
            0xF2: "{CID}",
            0xF3: "{PARTY #1}",
            0xF4: "{PARTY #2}",
            0xF5: "{PARTY #3}",
            0xF6: "〇",
            0xF7: "△",
            0xF8: "☐",
            0xF9: "✕",
        }

        # Field control codes (used with 0xFE prefix)
        self.field_control = {
            0xD2: "{GRAY}",
            0xD3: "{BLUE}",
            0xD4: "{RED}",
            0xD5: "{PURPLE}",
            0xD6: "{GREEN}",
            0xD7: "{CYAN}",
            0xD8: "{YELLOW}",
            0xD9: "{WHITE}",
            0xDA: "{FLASH}",
            0xDB: "{RAINBOW}",
            0xDC: "{PAUSE}",
            0xDE: "{NUM}",
            0xDF: "{HEX}",
            0xE0: "{SCROLL}",
            0xE1: "{RNUM}",
            0xE9: "{FIXED}",
        }

        # Characters that need escaping
        self.escape = "\\{}"

    def decode(self, buf):
        """
        Decode FF7 text bytes to string

        Args:
            buf: bytes or list of integers

        Returns:
            Decoded string

        Raises:
            ValueError: If invalid control codes encountered
        """
        text = []
        i = 0

        while i < len(buf):
            c = buf[i]
            i += 1

            # End of string marker
            if c == 0xFF:
                break

            # Normal characters (0x00-0xDF)
            elif c < 0xE0:
                if c < len(self.normal):
                    char = self.normal[c]
                    # Escape special characters
                    if char in self.escape:
                        text.append('\\')
                    text.append(char)
                else:
                    text.append(f'[{c:02X}]')

            # Control code prefix (0xFE)
            elif c == 0xFE:
                if i >= len(buf):
                    raise ValueError("Spurious control code at end of string")

                k = buf[i]
                i += 1

                # WAIT command (0xDD)
                if k == 0xDD:
                    if i + 1 >= len(buf):
                        raise ValueError("Not enough bytes for WAIT command")
                    arg = buf[i] | (buf[i + 1] << 8)  # Little-endian u16
                    i += 2
                    text.append(f"{{WAIT {arg}}}")

                # STR command (0xE2)
                elif k == 0xE2:
                    if i + 3 >= len(buf):
                        raise ValueError("Not enough bytes for STR command")
                    offset = buf[i] | (buf[i + 1] << 8)
                    length = buf[i + 2] | (buf[i + 3] << 8)
                    i += 4
                    text.append(f"{{STR {offset} {length}}}")

                # Other control codes
                else:
                    if k in self.field_control:
                        text.append(self.field_control[k])
                    else:
                        raise ValueError(f"Illegal control code {k:02X}")

            # Special characters (0xE0-0xF9)
            else:
                if c in self.field_special:
                    text.append(self.field_special[c])
                    # Add newline after {NEW}
                    if c == 0xE8:
                        text.append('\n')
                else:
                    raise ValueError(f"Unknown special character {c:02X}")

        return ''.join(text)

    def decode_safe(self, buf):
        """
        Decode with error handling - returns string with [XX] for unknown chars

        Args:
            buf: bytes or list of integers

        Returns:
            Decoded string (best effort)
        """
        try:
            return self.decode(buf)
        except (ValueError, IndexError) as e:
            logger.debug(f"Text decode error: {e}")
            # Fallback: decode what we can
            text = []
            for i, c in enumerate(buf):
                if c == 0xFF:
                    break
                if c < len(self.normal):
                    text.append(self.normal[c])
                elif c in self.field_special:
                    text.append(self.field_special[c])
                else:
                    text.append(f'[{c:02X}]')
            return ''.join(text)


# Convenience function
def decode_ff7_text(data):
    """
    Decode FF7 text bytes to string

    Args:
        data: bytes or list of integers

    Returns:
        Decoded string
    """
    decoder = FF7TextDecoder()
    return decoder.decode_safe(data)