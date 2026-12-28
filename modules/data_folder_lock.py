"""Shared host and Horizon folder lock. Keep the original PubCast import path."""
from companion_support.data_folder_lock import (
    DataFolderBusyError, DataFolderLock, INFO_FILE_NAME, LOCK_FILE_NAME, SWITCH,
    _try_lock, _unlock, acquire, held_here, read_holder,
)
