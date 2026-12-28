"""Where the OANDA token comes from (GEN-28, ADR-0006).

Both add-ons (Forex Trader and Forex Pairs) use one OANDA token. It lives in a
single file on the shared /share volume, so a rotation is one edit. The add-on's
own `oanda_token` option is the fallback when the file is absent or empty.

This module is identical in both add-ons (they ship as separate images, so it is
copied, not imported); keep the two copies the same.

The token value is never logged here, only which source supplied it.
"""
import os

# Path of the shared token file. run.sh exports it from the `oanda_token_file`
# add-on option; the default below only applies to a bare `python` run.
TOKEN_FILE_ENV     = 'OANDA_TOKEN_FILE'
DEFAULT_TOKEN_FILE = '/share/forex/oanda_token'
OPTION_ENV         = 'OANDA_API_TOKEN'      # the add-on option, exported by run.sh

SOURCE_FILE   = 'file'
SOURCE_OPTION = 'option'


def token_file_path() -> str:
    return os.environ.get(TOKEN_FILE_ENV, '').strip() or DEFAULT_TOKEN_FILE


def read_token_file(path: str | None = None) -> str:
    """The token in the shared file, whitespace stripped; '' if missing, unreadable or empty."""
    try:
        with open(path or token_file_path(), encoding='utf-8') as fh:
            return fh.read().strip()
    except OSError:
        return ''


def load_token(path: str | None = None) -> tuple[str, str]:
    """Return (token, source). The file wins; the option is the fallback.

    source is 'file', 'option' or '' (no token anywhere; the caller decides).
    """
    token = read_token_file(path)
    if token:
        return token, SOURCE_FILE
    token = os.environ.get(OPTION_ENV, '').strip()
    if token:
        return token, SOURCE_OPTION
    return '', ''
