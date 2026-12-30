"""
Add-on entrypoint — starts the Flask web UI in a background thread
then runs the trading daemon in the main thread.
"""

import sys, threading

# Wire up paths before importing anything else
sys.path.insert(0, '/app/backtester')
sys.path.insert(0, '/app/trader')    # trader first — its config.py takes priority

# Position sizes (<pair>_units) and on/off (<pair>_enabled) are read by trader/config.py
# itself, so there is one place that does it and it is tested (GEN-22). Nothing here
# patches the config any more.

import webapp
import trader

if __name__ == '__main__':
    web_thread = threading.Thread(target=webapp.run_server, daemon=True, name='webapp')
    web_thread.start()
    print('[entrypoint] Web UI started on port 5000')
    trader.run()
