from typing import TYPE_CHECKING

from storage import device
from trezor.crypto.curve import secp256k1
from trezor.messages import (
    EthereumSignTypedHashOneKey as EthereumSignTypedHash,
    EthereumTypedDataSignatureOneKey as EthereumTypedDataSignature,
)

from apps.common import paths
from apps.common.signverify import decode_message

from .. import networks
from ..helpers import (
    address_from_bytes,
    derive_signing_node,
    get_color_and_icon,
    get_display_network_name,
)
from ..layout import (
    confirm_typed_data_signer,
    confirm_typed_hash,
    confirm_typed_hash_final,
)
from .keychain import PATTERNS_ADDRESS, with_keychain_from_path
from .sign_typed_data import keccak256

if TYPE_CHECKING:
    from apps.common.keychain import Keychain
    from trezor.wire import Context


@with_keychain_from_path(*PATTERNS_ADDRESS)
async def sign_typed_data_hash(
    ctx: Context, msg: EthereumSignTypedHash, keychain: Keychain
) -> EthereumTypedDataSignature:
    await paths.validate_path(ctx, keychain, msg.address_n, force_strict=False)

    if msg.chain_id:
        network = networks.by_chain_id(msg.chain_id)
    else:
        if len(msg.address_n) > 1:  # path has slip44 network identifier
            network = networks.by_slip44(msg.address_n[1] & 0x7FFF_FFFF)
        else:
            network = None
    ctx.primary_color, ctx.icon_path = get_color_and_icon(
        network.chain_id if network else None
    )
    ctx.name = get_display_network_name(network)
    node = keychain.derive(msg.address_n, force_strict=False)
    address = address_from_bytes(node.ethereum_pubkeyhash())
    await confirm_typed_data_signer(ctx, address)
    domain_hash = msg.domain_separator_hash
    message_hash = msg.message_hash or b""

    if device.is_turbomode_enabled():
        from trezor.lvglui.i18n import gettext as _, keys as i18n_keys
        from trezor.ui.layouts.lvgl import confirm_turbo

        await confirm_turbo(
            ctx,
            _(i18n_keys.MSG__SIGN_MESSAGE),
            network.name if network else _(i18n_keys.MSG__UNKNOWN_NETWORK),
        )
    else:
        await confirm_typed_hash(
            ctx, decode_message(domain_hash), decode_message(message_hash)
        )
        await confirm_typed_hash_final(ctx)

    data_hash = keccak256(b"\x19\x01" + domain_hash + message_hash)

    node = derive_signing_node(keychain, msg.address_n, address)
    signature = secp256k1.sign(
        node.private_key(), data_hash, False, secp256k1.CANONICAL_SIG_ETHEREUM
    )

    return EthereumTypedDataSignature(
        address=address,
        signature=signature[1:] + signature[0:1],
    )
