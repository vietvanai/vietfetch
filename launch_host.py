import sys
from pathlib import Path
from flowdown.native_host import main

if __name__ == '__main__':
    # Native messaging browsers pass the extension origin as their first argument.
    if getattr(sys, 'frozen', False) and sys.argv[1:2] == ['--register-browser']:
        from tools.register_browser import main as register
        raise SystemExit(register(sys.argv[2:], installed_host=Path(sys.executable)))
    raise SystemExit(main())
