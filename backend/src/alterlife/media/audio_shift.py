"""Deslocamento local antes do corte: não atravessa a borda da cena."""


def audio_shift_filter(shift_us: int, duration_us: int) -> str:
    if not shift_us:
        return ""
    shift_s = abs(shift_us) / 1_000_000
    first = (
        f"atrim=start={shift_s:.6f},asetpts=PTS-STARTPTS"
        if shift_us < 0
        else f"adelay=delays={shift_us / 1000:.3f}:all=1"
    )
    return f"{first},apad,atrim=duration={duration_us / 1_000_000:.6f},"
