"""Interactive rehearsal. No network, credentials or telephony."""

from fieldnote import Note


def main():
    n = Note()
    print(
        "Call Notes | Local text rehearsal. Try: seven oak seedlings near the west gate"
    )
    while True:
        try:
            s = input("Caller > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if s.lower() in ("stop", "bye", "goodbye", "hang up"):
            break
        if s:
            print("Guide  >", n.answer(s))


if __name__ == "__main__":
    main()
