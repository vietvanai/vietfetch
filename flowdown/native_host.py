"""One-message browser stdio host. stdout is exclusively the framed response."""
import os
import struct
import sys
from .browser_bridge import MAX_FRAME, decode, encode, forward, response
from .storage import app_data


def read_exact(stream, n):
    out = bytearray()
    while len(out) < n:
        part = stream.read(n - len(out))
        if not part:
            raise EOFError('Truncated frame')
        out.extend(part)
    return bytes(out)


def read_message(stream):
    header = read_exact(stream, 4)
    n, = struct.unpack('=I', header)
    if not 0 < n <= MAX_FRAME:
        raise ValueError('Message exceeds local limit')
    return decode(read_exact(stream, n))


def write_message(stream, value):
    body = encode(value)
    stream.write(struct.pack('=I', len(body)) + body)
    stream.flush()


def serve(stdin, stdout, data_dir):
    try:
        message = read_message(stdin)
        browser_input = None
        if os.name == 'posix' and isinstance(message, dict) and message.get('action') == 'capture':
            try:
                browser_input = stdin.fileno()
            except (AttributeError, OSError):
                pass  # In-memory protocol tests have no file descriptor.
        from .wake import start_if_needed
        start_if_needed(data_dir,message)
        result = forward(data_dir, message, browser_input=browser_input)
    except (EOFError, ValueError, UnicodeError, OSError, TypeError):
        result = response('invalid_request')
    if result is not None:
        write_message(stdout, result)


def main():
    if os.name == 'nt':
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    # Browser arguments are not used as commands, URLs or filesystem paths.
    # The browser enforces the installed manifest's extension ID allowlist.
    try:
        serve(sys.stdin.buffer, sys.stdout.buffer, app_data())
    except (OSError, BrokenPipeError):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
