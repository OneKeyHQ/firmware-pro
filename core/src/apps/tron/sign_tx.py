from trezor import utils, wire
from trezor.crypto.curve import secp256k1
from trezor.crypto.hashlib import sha256
from trezor.lvglui.scrs import lv
from trezor.messages import TronSignedTx, TronSignTx
from trezor.ui.layouts import confirm_signing, show_transaction_signed

from apps.common import paths
from apps.common.keychain import Keychain, auto_keychain
from apps.tron.address import address_base58, get_address_from_public_key
from apps.tron.serialize import serialize

from . import ICON, PRIMARY_COLOR, layout, tokens


@auto_keychain(__name__)
async def sign_tx(
    ctx: wire.Context, msg: TronSignTx, keychain: Keychain
) -> TronSignedTx:
    """Parse and sign TRX transaction"""

    validate(msg)
    address_n = msg.address_n
    await paths.validate_path(ctx, keychain, address_n)
    node = keychain.derive(address_n)

    seckey = node.private_key()
    if utils.USE_THD89:
        from trezor.crypto import se_thd89

        public_key = se_thd89.uncompress_pubkey("secp256k1", node.public_key())
    else:
        public_key = secp256k1.publickey(seckey, False)
    address = get_address_from_public_key(public_key[:65])
    ctx.primary_color, ctx.icon_path = lv.color_hex(PRIMARY_COLOR), ICON
    try:
        await _require_confirm_by_type(ctx, msg, address)
    except AttributeError:
        raise wire.DataError("The transaction has invalid asset data field")

    raw_data = serialize(msg, address)
    data_hash = sha256(raw_data).digest()

    signature = secp256k1.sign(seckey, data_hash, False)

    signature = signature[1:65] + bytes([(~signature[0] & 0x01) + 27])
    await show_transaction_signed()
    return TronSignedTx(signature=signature, serialized_tx=raw_data)


async def _require_confirm_by_type(ctx, transaction, owner_address):

    # Confirm transaction
    contract = transaction.contract
    skip_view_data = False
    if contract.transfer_contract:
        if contract.transfer_contract.amount is None:
            raise wire.DataError("Invalid Tron transfer amount")

        await layout.require_confirm_tx(
            ctx,
            owner_address,
            contract.transfer_contract.to_address,
            contract.transfer_contract.amount,
        )
    elif contract.trigger_smart_contract:
        trigger = contract.trigger_smart_contract
        # check if TRC20 transfer/approval
        data = trigger.data
        action = None

        if data is None:
            raise wire.DataError("Invalid Tron contract call data")

        if trigger.call_value:
            await layout.require_confirm_tx(
                ctx,
                owner_address,
                trigger.contract_address,
                trigger.call_value,
            )
        if trigger.call_token_value:
            await layout.require_confirm_trc10(
                ctx,
                owner_address,
                trigger.contract_address,
                trigger.asset_id,
                trigger.call_token_value,
            )

        if (
            data[:16]
            == b"\xa9\x05\x9c\xbb\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        ):
            action = "Transfer"
        elif (
            data[:16]
            == b"\x09\x5e\xa7\xb3\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        ):
            action = "Approve"

        if action == "Transfer":
            token = tokens.token_by_address(trigger.contract_address)
            recipient = address_base58(b"\x41" + data[16:36])
            value = int.from_bytes(data[36:68], "big")

            if token is tokens.UNKNOWN_TOKEN:
                # unknown token, confirm contract address
                await layout.require_confirm_unknown_token(
                    ctx, trigger.contract_address
                )

            await layout.require_confirm_tx(
                ctx,
                owner_address,
                recipient,
                value,
                token,
            )
        else:
            from trezor.ui.layouts.lvgl import confirm_blind_sign_common

            await confirm_blind_sign_common(ctx, owner_address, data)
    elif contract.freeze_balance_contract:
        await layout.require_confirm_freeze(
            ctx,
            owner_address,
            contract.freeze_balance_contract.frozen_balance,
            contract.freeze_balance_contract.frozen_duration,
            contract.freeze_balance_contract.resource,
            contract.freeze_balance_contract.receiver_address,
        )
    elif contract.unfreeze_balance_contract:
        await layout.require_confirm_unfreeze(
            ctx,
            owner_address,
            contract.unfreeze_balance_contract.resource,
            contract.unfreeze_balance_contract.receiver_address,
            None,
        )
    elif contract.withdraw_balance_contract:
        from trezor.ui.layouts.lvgl import confirm_tron_common

        await confirm_tron_common(ctx, "Withdraw Balance Contract")
    elif contract.freeze_balance_v2_contract:
        await layout.require_confirm_freeze(
            ctx,
            owner_address,
            contract.freeze_balance_v2_contract.frozen_balance,
            None,
            contract.freeze_balance_v2_contract.resource,
            None,
        )
    elif contract.unfreeze_balance_v2_contract:
        await layout.require_confirm_unfreeze_v2(
            ctx,
            owner_address,
            contract.unfreeze_balance_v2_contract.resource,
            contract.unfreeze_balance_v2_contract.unfreeze_balance,
        )
    elif contract.withdraw_expire_unfreeze_contract:
        from trezor.ui.layouts.lvgl import confirm_tron_common

        await confirm_tron_common(ctx, "Withdraw Expire Unfreeze Contract")
    elif contract.delegate_resource_contract:
        await layout.require_confirm_delegate(
            ctx,
            owner_address,
            contract.delegate_resource_contract.resource,
            contract.delegate_resource_contract.balance,
            contract.delegate_resource_contract.receiver_address,
            contract.delegate_resource_contract.lock,
            contract.delegate_resource_contract.lock_period,
        )
    elif contract.undelegate_resource_contract:
        await layout.require_confirm_undelegate(
            ctx,
            owner_address,
            contract.undelegate_resource_contract.resource,
            contract.undelegate_resource_contract.balance,
            contract.undelegate_resource_contract.receiver_address,
            None,
        )
    elif contract.cancel_all_unfreeze_v2_contract:
        await layout.require_confirm_cancel_all_unfreeze_v2(
            ctx,
            owner_address,
        )
    elif contract.vote_witness_contract:
        vote_contract = contract.vote_witness_contract
        await layout.require_confirm_vote_witness(
            ctx,
            owner_address,
            [(vote.vote_address, vote.vote_count) for vote in vote_contract.votes],
            vote_contract.support,
        )
    else:
        raise wire.DataError("Invalid transaction type")

    # Confirm extra data if exist
    if transaction.data and not skip_view_data:
        await layout.require_confirm_data(ctx, transaction.data, len(transaction.data))

    await confirm_signing(ctx, "TRON")


def validate(msg: TronSignTx):
    contract = msg.contract
    if contract is None:
        raise wire.ProcessError("Some of the required fields are missing (contract)")

    # Both confirmation and serialization must use the same contract variant.
    variants = (
        contract.transfer_contract,
        contract.vote_witness_contract,
        contract.freeze_balance_contract,
        contract.unfreeze_balance_contract,
        contract.withdraw_balance_contract,
        contract.trigger_smart_contract,
        contract.freeze_balance_v2_contract,
        contract.unfreeze_balance_v2_contract,
        contract.withdraw_expire_unfreeze_contract,
        contract.delegate_resource_contract,
        contract.undelegate_resource_contract,
        contract.cancel_all_unfreeze_v2_contract,
    )
    if sum(variant is not None for variant in variants) != 1:
        raise wire.DataError("Expected exactly one TRON contract type")

    # The host message uses uint64; the signed TRON contract uses int64.
    int64_max = 9_223_372_036_854_775_807
    trigger = contract.trigger_smart_contract
    if trigger:
        call_value = trigger.call_value or 0
        if not 0 <= call_value <= int64_max:
            raise wire.DataError("Invalid TRON contract call value")

        amount = trigger.call_token_value or 0
        asset_id = trigger.asset_id or 0
        if (
            not 0 <= amount <= int64_max
            or not 0 <= asset_id <= int64_max
            or bool(amount) != bool(asset_id)
        ):
            raise wire.DataError("Invalid TRC10 amount or asset ID")

    delegate = contract.delegate_resource_contract
    if delegate and delegate.lock_period:
        if not delegate.lock or not 0 <= delegate.lock_period <= int64_max:
            raise wire.DataError("Invalid TRON delegation lock period")
