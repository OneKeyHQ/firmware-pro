from typing import TYPE_CHECKING

from trezor import wire

if TYPE_CHECKING:
    from trezor.messages import FirmwareHash, GetFirmwareHash
    from trezor.wire import Context


async def get_firmware_hash(ctx: Context, msg: GetFirmwareHash) -> FirmwareHash:
    # OneKey's image hash is available through Features. It cannot answer this
    # request, which expects a BLAKE2s digest with optional challenge key.
    raise wire.ProcessError("Firmware hash requests are not supported")
