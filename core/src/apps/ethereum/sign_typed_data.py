from typing import TYPE_CHECKING

from trezor import wire
from trezor.crypto.curve import secp256k1
from trezor.crypto.hashlib import sha3_256
from trezor.enums import EthereumDataType
from trezor.lvglui.i18n import gettext as _, keys as i18n_keys
from trezor.messages import (
    EthereumFieldType,
    EthereumGnosisSafeTxAck,
    EthereumGnosisSafeTxRequest,
    EthereumSignTypedData,
    EthereumTypedDataSignature,
    EthereumTypedDataStructAck,
    EthereumTypedDataStructRequest,
    EthereumTypedDataValueAck,
    EthereumTypedDataValueRequest,
)
from trezor.utils import HashWriter

from apps.common import paths

from .helpers import (
    address_from_bytes,
    derive_signing_node,
    get_color_and_icon,
    get_display_network_name,
    get_type_name,
)
from .keychain import PATTERNS_ADDRESS, with_keychain_from_path
from .layout import (
    confirm_domain_container,
    confirm_empty_typed_message,
    confirm_typed_data_final,
    confirm_typed_data_signer,
    confirm_typed_value,
    should_show_array,
    should_show_struct,
)

if TYPE_CHECKING:
    from typing import Iterable

    from apps.common.keychain import Keychain
    from trezor.messages import EthereumStructMember, EthereumStructMemberOneKey
    from trezor.wire import Context
    from .definitions import Definitions
    from .onekey.sign_typed_data import TypedDataEnvelope as OneKeyTypedDataEnvelope


# Maximum data size we support
MAX_VALUE_BYTE_SIZE = 1536  # 1.5 KB

HIGH_RISK_PRIMARY_TYPES_PERMIT = (
    "Permit",
    "PermitBatch",
    "PermitBatchTransferFrom",
    "PermitSingle",
    "PermitTransferFrom",
)

HIGH_RISK_PRIMARY_TYPES_ORDER = (
    "Order",
    "OrderComponents",
)


@with_keychain_from_path(*PATTERNS_ADDRESS)
async def sign_typed_data(
    ctx: Context, msg: EthereumSignTypedData, keychain: Keychain, defs: Definitions
) -> EthereumTypedDataSignature:
    await paths.validate_path(ctx, keychain, msg.address_n, force_strict=False)

    network = defs.network
    ctx.primary_color, ctx.icon_path = get_color_and_icon(
        network.chain_id if network else None
    )
    ctx.name = get_display_network_name(network)
    if msg.primary_type == "SafeTx":
        from .onekey.sign_safe_tx import sign_safe_tx
        from . import networks

        ack = await ctx.call(EthereumGnosisSafeTxRequest(), EthereumGnosisSafeTxAck)
        if network is None or network == networks.UNKNOWN_NETWORK:
            network = networks.by_chain_id(ack.chain_id)
            ctx.primary_color, ctx.icon_path = get_color_and_icon(
                network.chain_id if network else None
            )
            ctx.name = get_display_network_name(network)
        resp = await sign_safe_tx(ctx, ack, keychain, msg.address_n)
        return EthereumTypedDataSignature(
            address=resp.address,
            signature=resp.signature,
        )
    node = keychain.derive(msg.address_n, force_strict=False)
    address = address_from_bytes(node.ethereum_pubkeyhash())
    await confirm_typed_data_signer(ctx, address)
    data_hash = await generate_typed_data_hash(
        ctx, msg.primary_type, msg.metamask_v4_compat
    )
    node = derive_signing_node(keychain, msg.address_n, address)
    signature = secp256k1.sign(
        node.private_key(), data_hash, False, secp256k1.CANONICAL_SIG_ETHEREUM
    )

    return EthereumTypedDataSignature(
        address=address,
        signature=signature[1:] + signature[0:1],
    )


async def generate_typed_data_hash(
    ctx: Context, primary_type: str, metamask_v4_compat: bool = True
) -> bytes:
    """
    Generate typed data hash according to EIP-712 specification
    https://eips.ethereum.org/EIPS/eip-712#specification

    metamask_v4_compat - a flag that enables compatibility with MetaMask's signTypedData_v4 method
    """
    typed_data_envelope = TypedDataEnvelope(
        ctx=ctx,
        primary_type=primary_type,
        metamask_v4_compat=metamask_v4_compat,
    )
    await typed_data_envelope.collect_types()
    await show_eip712_warning(ctx, primary_type)
    domain_separator = await confirm_domain(ctx, typed_data_envelope)

    # Setting the primary_type to "EIP712Domain" is technically in spec
    # In this case, we ignore the "message" part and only use the "domain" part
    # https://ethereum-magicians.org/t/eip-712-standards-clarification-primarytype-as-domaintype/3286
    if primary_type == "EIP712Domain":
        await confirm_empty_typed_message(ctx)
        message_hash = b""
    else:
        show_message = await should_show_struct(
            ctx,
            description=primary_type,
            data_members=typed_data_envelope.types[primary_type].members,
            title=_(i18n_keys.TITLE__CONFIRM_MESSAGE),
            button_text=_(i18n_keys.BUTTON__VIEW_FULL_MESSAGE),
        )
        message_hash = await typed_data_envelope.hash_struct(
            primary_type=primary_type,
            member_path=[1],
            show_data=show_message,
            parent_objects=[primary_type],
        )

    await confirm_typed_data_final(ctx)

    return keccak256(b"\x19\x01" + domain_separator + message_hash)


def get_hash_writer() -> HashWriter:
    return HashWriter(sha3_256(keccak=True))


def keccak256(message: bytes) -> bytes:
    h = get_hash_writer()
    h.extend(message)
    return h.get_digest()


def _require_entry_type(field: EthereumFieldType) -> EthereumFieldType:
    if field.entry_type is None:
        raise wire.DataError("Missing entry_type in array")
    return field.entry_type


def _require_struct_name(field: EthereumFieldType) -> str:
    if field.struct_name is None:
        raise wire.DataError("Missing struct_name in struct")
    return field.struct_name


class TypedDataEnvelope:
    """Encapsulates the type information for the message being hashed and signed."""

    def __init__(
        self,
        ctx: Context,
        primary_type: str,
        metamask_v4_compat: bool,
    ) -> None:
        self.ctx = ctx
        self.primary_type = primary_type
        self.metamask_v4_compat = metamask_v4_compat
        self.types: dict[str, EthereumTypedDataStructAck] = {}

    async def collect_types(self) -> None:
        """Aggregate type collection process for both domain and message data."""
        await self._collect_types("EIP712Domain", is_domain=True)
        if self.primary_type not in self.types:
            await self._collect_types(self.primary_type)

    async def _collect_types(self, type_name: str, is_domain: bool = False) -> None:
        """Recursively collect types from the client."""
        req = EthereumTypedDataStructRequest(name=type_name)
        current_type = await self.ctx.call(req, EthereumTypedDataStructAck)
        if is_domain:
            validate_domain_members(current_type.members)
        self.types[type_name] = current_type
        for member in current_type.members:
            member_type = member.type
            validate_field_type(member_type)
            while member_type.data_type == EthereumDataType.ARRAY:
                member_type = _require_entry_type(member_type)
            if (
                member_type.data_type == EthereumDataType.STRUCT
                and member_type.struct_name not in self.types
            ):
                await self._collect_types(
                    _require_struct_name(member_type), is_domain=is_domain
                )

    async def hash_struct(
        self,
        primary_type: str,
        member_path: list[int],
        show_data: bool,
        parent_objects: list[str],
        domain_values: dict[str, bytes] | None = None,
    ) -> bytes:
        """Generate a hash representation of the whole struct."""
        w = get_hash_writer()
        self.hash_type(w, primary_type)
        await self.get_and_encode_data(
            w=w,
            primary_type=primary_type,
            member_path=member_path,
            show_data=show_data,
            parent_objects=parent_objects,
            domain_values=domain_values,
        )
        return w.get_digest()

    def hash_type(self, w: HashWriter, primary_type: str) -> None:
        """Create a representation of a type."""
        result = keccak256(self.encode_type(primary_type))
        w.extend(result)

    def encode_type(self, primary_type: str) -> bytes:
        """
        SPEC:
        The type of a struct is encoded as name ‖ "(" ‖ member₁ ‖ "," ‖ member₂ ‖ "," ‖ … ‖ memberₙ ")"
        where each member is written as type ‖ " " ‖ name
        If the struct type references other struct types (and these in turn reference even more struct types),
        then the set of referenced struct types is collected, sorted by name and appended to the encoding.
        """
        result: list[str] = []

        deps: set[str] = set()
        self.find_typed_dependencies(primary_type, deps)
        deps.remove(primary_type)

        for type_name in [primary_type] + sorted(deps):
            members = self.types[type_name].members
            fields = ",".join(f"{get_type_name(m.type)} {m.name}" for m in members)
            result.append(f"{type_name}({fields})")

        return "".join(result).encode()

    def find_typed_dependencies(
        self,
        primary_type: str,
        results: set[str],
    ) -> None:
        """Find all types within a type definition object."""
        # We already have this type or it is not even a defined type
        if (primary_type in results) or (primary_type not in self.types):
            return

        results.add(primary_type)

        # Recursively adding all the children struct types,
        # also looking into (even nested) arrays for them
        for member in self.types[primary_type].members:
            member_type = member.type
            while member_type.data_type == EthereumDataType.ARRAY:
                member_type = _require_entry_type(member_type)
            if member_type.data_type == EthereumDataType.STRUCT:
                self.find_typed_dependencies(_require_struct_name(member_type), results)

    async def get_and_encode_data(
        self,
        w: HashWriter,
        primary_type: str,
        member_path: list[int],
        show_data: bool,
        parent_objects: list[str],
        domain_values: dict[str, bytes] | None = None,
    ) -> None:
        """
        Gradually fetch data from client and encode the whole struct.

        SPEC:
        The encoding of a struct instance is enc(value₁) ‖ enc(value₂) ‖ … ‖ enc(valueₙ),
        i.e. the concatenation of the encoded member values in the order that they appear in the type.
        Each encoded member value is exactly 32-byte long.
        """
        type_members = self.types[primary_type].members
        show_full_domain = show_data and parent_objects[0] == "EIP712Domain"

        member_value_path = member_path + [0]
        current_parent_objects = parent_objects + [""]
        for member_index, member in enumerate(type_members):
            member_value_path[-1] = member_index
            field_name = member.name
            field_type = member.type

            # Arrays and structs need special recursive handling
            if field_type.data_type == EthereumDataType.STRUCT:
                struct_name = _require_struct_name(field_type)
                current_parent_objects[-1] = field_name

                if show_full_domain:
                    await confirm_domain_container(
                        self.ctx, current_parent_objects, struct_name
                    )
                    show_struct = True
                elif show_data:
                    show_struct = await should_show_struct(
                        ctx=self.ctx,
                        description=struct_name,
                        data_members=self.types[struct_name].members,
                        title=".".join(current_parent_objects),
                        button_text=_(i18n_keys.BUTTON__VIEW_FULL_STRUCT),
                    )
                else:
                    show_struct = False

                res = await self.hash_struct(
                    primary_type=struct_name,
                    member_path=member_value_path,
                    show_data=show_struct,
                    parent_objects=current_parent_objects,
                )
                w.extend(res)
            elif field_type.data_type == EthereumDataType.ARRAY:
                # Getting the length of the array first, if not fixed
                if field_type.size is None:
                    array_size = await get_array_size(self.ctx, member_value_path)
                else:
                    array_size = field_type.size

                entry_type = _require_entry_type(field_type)
                current_parent_objects[-1] = field_name

                if show_full_domain:
                    await confirm_domain_container(
                        self.ctx,
                        current_parent_objects,
                        f"{get_type_name(field_type)} ({array_size})",
                    )
                    show_array = True
                elif show_data:
                    show_array = await should_show_array(
                        ctx=self.ctx,
                        parent_objects=current_parent_objects,
                        data_type=get_type_name(entry_type),
                        size=array_size,
                    )
                else:
                    show_array = False

                arr_w = get_hash_writer()
                el_member_path = member_value_path + [0]
                for i in range(array_size):
                    el_member_path[-1] = i
                    # TODO: we do not support arrays of arrays, check if we should
                    if entry_type.data_type == EthereumDataType.STRUCT:
                        struct_name = _require_struct_name(entry_type)
                        array_item_objects = current_parent_objects
                        if show_full_domain:
                            array_item_objects = parent_objects + [f"{field_name}[{i}]"]
                        # Metamask V4 implementation has a bug, that causes the
                        # behavior of structs in array be different from SPEC
                        # Explanation at https://github.com/MetaMask/eth-sig-util/pull/107
                        # encode_data() is the way to process structs in arrays, but
                        # Metamask V4 is using hash_struct() even in this case
                        if self.metamask_v4_compat:
                            res = await self.hash_struct(
                                primary_type=struct_name,
                                member_path=el_member_path,
                                show_data=show_array,
                                parent_objects=array_item_objects,
                            )
                            arr_w.extend(res)
                        else:
                            await self.get_and_encode_data(
                                w=arr_w,
                                primary_type=struct_name,
                                member_path=el_member_path,
                                show_data=show_array,
                                parent_objects=array_item_objects,
                            )
                    else:
                        value = await get_value(self.ctx, entry_type, el_member_path)
                        encode_field(arr_w, entry_type, value)
                        if show_array:
                            await confirm_typed_value(
                                ctx=self.ctx,
                                name=field_name,
                                value=value,
                                parent_objects=parent_objects,
                                field=entry_type,
                                array_index=i,
                            )
                w.extend(arr_w.get_digest())
            else:
                value = await get_value(self.ctx, field_type, member_value_path)
                encode_field(w, field_type, value)
                if domain_values is not None:
                    domain_values[field_name] = value
                if show_data:
                    await confirm_typed_value(
                        ctx=self.ctx,
                        name=field_name,
                        value=value,
                        parent_objects=parent_objects,
                        field=field_type,
                    )


def encode_field(
    w: HashWriter,
    field: EthereumFieldType,
    value: bytes,
) -> None:
    """
    SPEC:
    Atomic types:
    - Boolean false and true are encoded as uint256 values 0 and 1 respectively
    - Addresses are encoded as uint160
    - Integer values are sign-extended to 256-bit and encoded in big endian order
    - Bytes1 to bytes31 are arrays with a beginning (index 0)
      and an end (index length - 1), they are zero-padded at the end to bytes32 and encoded
      in beginning to end order
    Dynamic types:
    - Bytes and string are encoded as a keccak256 hash of their contents
    Reference types:
    - Array values are encoded as the keccak256 hash of the concatenated
      encodeData of their contents
    - Struct values are encoded recursively as hashStruct(value)
    """
    data_type = field.data_type

    if data_type == EthereumDataType.BYTES:
        if field.size is None:
            w.extend(keccak256(value))
        else:
            write_rightpad32(w, value)
    elif data_type == EthereumDataType.STRING:
        w.extend(keccak256(value))
    elif data_type == EthereumDataType.INT:
        write_leftpad32(w, value, signed=True)
    elif data_type in (
        EthereumDataType.UINT,
        EthereumDataType.BOOL,
        EthereumDataType.ADDRESS,
    ):
        write_leftpad32(w, value)
    else:
        raise ValueError  # Unsupported data type for field encoding


def write_leftpad32(w: HashWriter, value: bytes, signed: bool = False) -> None:
    if len(value) > 32:
        raise wire.DataError("Invalid length")

    # Values need to be sign-extended, so accounting for negative ints
    if signed and value[0] & 0x80:
        pad_value = 0xFF
    else:
        pad_value = 0x00

    for _i in range(32 - len(value)):
        w.append(pad_value)
    w.extend(value)


def write_rightpad32(w: HashWriter, value: bytes) -> None:
    if len(value) > 32:
        raise wire.DataError("Invalid length")

    w.extend(value)
    for _i in range(32 - len(value)):
        w.append(0x00)


def validate_value(field: EthereumFieldType, value: bytes) -> None:
    """
    Make sure the byte data we receive are not corrupted or incorrect.

    Raise wire.DataError if encountering a problem, so clients are notified.
    """
    # Checking if the size corresponds to what is defined in types,
    # and also setting our maximum supported size in bytes
    if field.size is not None:
        if len(value) != field.size:
            raise wire.DataError("Invalid length")
    else:
        if len(value) > MAX_VALUE_BYTE_SIZE:
            raise wire.DataError(f"Invalid length, bigger than {MAX_VALUE_BYTE_SIZE}")

    # Specific tests for some data types
    if field.data_type == EthereumDataType.BOOL:
        if value not in (b"\x00", b"\x01"):
            raise wire.DataError("Invalid boolean value")
    elif field.data_type == EthereumDataType.ADDRESS:
        if len(value) != 20:
            raise wire.DataError("Invalid address")
    elif field.data_type == EthereumDataType.STRING:
        try:
            value.decode()
        except UnicodeError:
            raise wire.DataError("Invalid UTF-8")


def validate_field_type(field: EthereumFieldType) -> None:
    """
    Make sure the field type is consistent with our expectation.

    Raise wire.DataError if encountering a problem, so clients are notified.
    """
    data_type = field.data_type

    # entry_type is only for arrays
    if data_type == EthereumDataType.ARRAY:
        if field.entry_type is None:
            raise wire.DataError("Missing entry_type in array")
        # We also need to validate it recursively
        validate_field_type(field.entry_type)
    else:
        if field.entry_type is not None:
            raise wire.DataError("Unexpected entry_type in nonarray")

    # struct_name is only for structs
    if data_type == EthereumDataType.STRUCT:
        if field.struct_name is None:
            raise wire.DataError("Missing struct_name in struct")
    else:
        if field.struct_name is not None:
            raise wire.DataError("Unexpected struct_name in nonstruct")

    # size is special for each type
    if data_type == EthereumDataType.STRUCT:
        if field.size is None:
            raise wire.DataError("Missing size in struct")
    elif data_type == EthereumDataType.BYTES:
        if field.size is not None and not 1 <= field.size <= 32:
            raise wire.DataError("Invalid size in bytes")
    elif data_type in (
        EthereumDataType.UINT,
        EthereumDataType.INT,
    ):
        if field.size is None or not 1 <= field.size <= 32:
            raise wire.DataError("Invalid size in int/uint")
    elif data_type in (
        EthereumDataType.STRING,
        EthereumDataType.BOOL,
        EthereumDataType.ADDRESS,
    ):
        if field.size is not None:
            raise wire.DataError("Unexpected size in str/bool/addr")


async def get_array_size(ctx: Context, member_path: list[int]) -> int:
    """Get the length of an array at specific `member_path` from the client."""
    # Field type for getting the array length from client, so we can check the return value
    ARRAY_LENGTH_TYPE = EthereumFieldType(data_type=EthereumDataType.UINT, size=2)
    length_value = await get_value(ctx, ARRAY_LENGTH_TYPE, member_path)
    return int.from_bytes(length_value, "big")


async def get_value(
    ctx: Context,
    field: EthereumFieldType,
    member_value_path: list[int],
) -> bytes:
    """Get a single value from the client and perform its validation."""
    req = EthereumTypedDataValueRequest(
        member_path=member_value_path,
    )
    res = await ctx.call(req, EthereumTypedDataValueAck)
    value = res.value

    validate_value(field=field, value=value)

    return value


def validate_domain_members(
    members: Iterable[EthereumStructMember | EthereumStructMemberOneKey],
) -> None:
    seen = set()
    for member in members:
        if member.name in seen:
            raise wire.DataError("Duplicate EIP712Domain member")
        seen.add(member.name)


def domain_uses_summary(
    members: Iterable[EthereumStructMember | EthereumStructMemberOneKey],
) -> bool:
    # The summary page can represent these fields and types exactly.
    summary_types = {
        "name": (EthereumDataType.STRING, None),
        "version": (EthereumDataType.STRING, None),
        "chainId": (EthereumDataType.UINT, 32),
        "verifyingContract": (EthereumDataType.ADDRESS, None),
        "salt": (EthereumDataType.BYTES, 32),
    }
    return all(
        summary_types.get(member.name) == (member.type.data_type, member.type.size)
        for member in members
    )


async def confirm_domain(
    ctx: Context, typed_data_envelope: TypedDataEnvelope | OneKeyTypedDataEnvelope
) -> bytes:
    members = typed_data_envelope.types["EIP712Domain"].members
    use_summary = domain_uses_summary(members)
    domain_values = {} if use_summary else None
    domain_separator = await typed_data_envelope.hash_struct(
        primary_type="EIP712Domain",
        member_path=[0],
        show_data=not use_summary,
        parent_objects=["EIP712Domain"],
        domain_values=domain_values,
    )
    if domain_values is not None:
        from .layout import confirm_domain as confirm_domain_ui

        await confirm_domain_ui(ctx, domain_values)
    return domain_separator


async def show_eip712_warning(ctx: Context, primary_type: str) -> None:
    warning_level = 0
    permit_type = "signTypedData"
    if primary_type in HIGH_RISK_PRIMARY_TYPES_PERMIT:
        warning_level = 2
        permit_type = "Permit"
    elif primary_type in HIGH_RISK_PRIMARY_TYPES_ORDER:
        warning_level = 2
        permit_type = "Order"
    warning_text = _(i18n_keys.MSG___PERMIT_SIGN_ALERT).format(type=permit_type)
    from trezor.ui.layouts.lvgl import confirm_eip712_warning

    await confirm_eip712_warning(ctx, primary_type, warning_level, warning_text)
