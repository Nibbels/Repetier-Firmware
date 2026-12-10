"""Extract the production LCD protocol, glyphs and reset code for host replays."""
import re


def reset_source(source):
    def section(start, end):
        first = source.index(start)
        return source[first:source.index(end, first)]

    reset = section("static const uint8_t* const normalGlyphs", "// ----------- end direct LCD driver")
    wait = section("void UIDisplay::waitWithEmergencyInput", "void UIDisplay::printRow")
    create = section("void UIDisplay::createChar(", "void UIDisplay::printRowP(")
    definitions = [section("// LCD command bytes", "#define lcdPutChar(value)")]
    definitions += [
        line for line in source.splitlines()
        if line.startswith(("#define lcdCommand(", "#define lcdPutChar("))
    ]
    names = ("character_selector", "character_back", "character_degree", "character_selected",
             "character_unselected", "character_temperature", "c8", "character_ready",
             "character_move_up", "character_move_down", "character_move_left", "character_move_right")
    glyphs = []
    for name in names:
        glyph = re.search(r"const uint8_t " + name + r"\[8\] PROGMEM = \{[^}]+\};", source)[0]
        glyphs.append(re.sub(r"\bB([01]{5})", lambda match: str(int(match[1], 2)), glyph))
    return "\n".join(definitions + glyphs + [reset, create, wait])
