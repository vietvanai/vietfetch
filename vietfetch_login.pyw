"""Source-tree launcher used only after opting in to start at login."""
from flowdown.app import main

if __name__ == '__main__':
    raise SystemExit(main())
