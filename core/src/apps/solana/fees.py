from micropython import const
from typing import TYPE_CHECKING

from trezor import wire

from .constents import COMPUTE_BUDGET_PROGRAM_ID

if TYPE_CHECKING:
    from .message import Message


_REQUEST_HEAP_FRAME = const(1)
_SET_COMPUTE_UNIT_LIMIT = const(2)
_SET_COMPUTE_UNIT_PRICE = const(3)
_SET_LOADED_ACCOUNTS_DATA_SIZE_LIMIT = const(4)

_MIN_HEAP_FRAME_BYTES = const(32 * 1024)
_MAX_HEAP_FRAME_BYTES = const(256 * 1024)
_HEAP_FRAME_GRANULARITY = const(1024)
_MAX_COMPUTE_UNIT_LIMIT = const(1_400_000)
_MICRO_LAMPORTS_PER_LAMPORT = const(1_000_000)
_MAX_U64 = const(0xFFFFFFFFFFFFFFFF)


def get_maximum_priority_fee(message: Message) -> int:
    """Validate Compute Budget instructions and return their maximum fee in lamports."""
    # The chain's actual default is feature-dependent; use its conservative limit.
    compute_unit_limit = _MAX_COMPUTE_UNIT_LIMIT
    compute_unit_price = 0
    saw_heap_frame = False
    saw_compute_unit_limit = False
    saw_compute_unit_price = False
    saw_loaded_accounts_data_size_limit = False

    for instruction in message.instructions:
        if (
            message.account_keys[instruction.program_id_index]
            != COMPUTE_BUDGET_PROGRAM_ID
        ):
            continue

        data = instruction.data
        if not data:
            raise wire.DataError("Invalid Compute Budget instruction")

        instruction_type = data[0]
        if instruction_type == _REQUEST_HEAP_FRAME:
            if saw_heap_frame or len(data) < 5:
                raise wire.DataError("Invalid Compute Budget instruction")
            saw_heap_frame = True
            heap_frame_bytes = int.from_bytes(data[1:5], "little")
            if (
                heap_frame_bytes < _MIN_HEAP_FRAME_BYTES
                or heap_frame_bytes > _MAX_HEAP_FRAME_BYTES
                or heap_frame_bytes % _HEAP_FRAME_GRANULARITY
            ):
                raise wire.DataError("Invalid Compute Budget heap frame")
        elif instruction_type == _SET_COMPUTE_UNIT_LIMIT:
            if saw_compute_unit_limit or len(data) < 5:
                raise wire.DataError("Invalid Compute Budget instruction")
            saw_compute_unit_limit = True
            compute_unit_limit = min(
                int.from_bytes(data[1:5], "little"), _MAX_COMPUTE_UNIT_LIMIT
            )
        elif instruction_type == _SET_COMPUTE_UNIT_PRICE:
            if saw_compute_unit_price or len(data) < 9:
                raise wire.DataError("Invalid Compute Budget instruction")
            saw_compute_unit_price = True
            compute_unit_price = int.from_bytes(data[1:9], "little")
        elif instruction_type == _SET_LOADED_ACCOUNTS_DATA_SIZE_LIMIT:
            if saw_loaded_accounts_data_size_limit or len(data) < 5:
                raise wire.DataError("Invalid Compute Budget instruction")
            saw_loaded_accounts_data_size_limit = True
            if int.from_bytes(data[1:5], "little") == 0:
                raise wire.DataError("Invalid Compute Budget data size limit")
        else:
            raise wire.DataError("Invalid Compute Budget instruction")

    if compute_unit_price == 0 or compute_unit_limit == 0:
        return 0

    return min(
        (compute_unit_price * compute_unit_limit + _MICRO_LAMPORTS_PER_LAMPORT - 1)
        // _MICRO_LAMPORTS_PER_LAMPORT,
        _MAX_U64,
    )
