#!/usr/bin/env python3
"""Start the local Flask app without installing packages or training models."""
import sys

sys.dont_write_bytecode = True


def start_server():
    try:
        from app import app
    except ImportError:
        print('Required dependencies are unavailable. Use an existing configured Python environment.')
        return 1
    print('Local review: http://127.0.0.1:5000 -- press Ctrl+C to stop.')
    app.run(debug=False, host='127.0.0.1', port=5000)
    return 0


if __name__ == '__main__':
    sys.exit(start_server())
