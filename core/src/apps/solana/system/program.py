from collections import namedtuple
from ubinascii import hexlify

from trezor import wire
from trezor.strings import format_amount

from ..publickey import PublicKey
from ._layouts.system_instructions import (
    ALLOCATE_LAYOUT,
    ALLOCATE_WITH_SEED_LAYOUT,
    ASSIGN_LAYOUT,
    ASSIGN_WITH_SEED_LAYOUT,
    AUTHORIZE_NONCE_ACCOUNT_LAYOUT,
    CREATE_ACCOUNT_LAYOUT,
    CREATE_ACCOUNT_WITH_SEED_LAYOUT,
    INITIALIZE_NONCE_ACCOUNT_LAYOUT,
    SYSTEM_INSTRUCTIONS_LAYOUT,
    TRANSFER_LAYOUT,
    TRANSFER_WITH_SEED_LAYOUT,
    WITHDRAW_NONCE_ACCOUNT_LAYOUT,
    InstructionType,
)

# Instruction Params
# class CreateAccountParams(NamedTuple):
#     """Create account system transaction params."""

#     from_pubkey: PublicKey
#     """"""
#     new_account_pubkey: PublicKey
#     """"""
#     lamports: int
#     """"""
#     space: int
#     """"""
#     program_id: PublicKey
#     """"""
CreateAccountParams = namedtuple(
    "CreateAccountParams",
    ["from_pubkey", "new_account_pubkey", "lamports", "space", "program_id"],
)

# class TransferParams(NamedTuple):
#     """Transfer system transaction params."""

#     from_pubkey: PublicKey
#     """"""
#     to_pubkey: PublicKey
#     """"""
#     lamports: int
#     """"""
TransferParams = namedtuple("TransferParams", ["from_pubkey", "to_pubkey", "lamports"])

# class AssignParams(NamedTuple):
#     """Assign system transaction params."""

#     account_pubkey: PublicKey
#     """"""
#     program_id: PublicKey
#     """"""

AssignParams = namedtuple("AssignParams", ["account_pubkey", "program_id"])

# class CreateAccountWithSeedParams(NamedTuple):
#     """Create account with seed system transaction params."""

#     from_pubkey: PublicKey
#     """"""
#     new_account_pubkey: PublicKey
#     """"""
#     base_pubkey: PublicKey
#     """"""
#     seed: str
#     """"""
#     lamports: int
#     """"""
#     space: int
#     """"""
#     program_id: PublicKey
#     """"""
CreateAccountWithSeedParams = namedtuple(
    "CreateAccountWithSeedParams",
    [
        "from_pubkey",
        "new_account_pubkey",
        "base_pubkey",
        "seed",
        "lamports",
        "space",
        "program_id",
    ],
)

# class CreateNonceAccountParams(NamedTuple):
#     """Create nonce account system transaction params."""
#     from_pubkey: PublicKey
#     """"""
#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
#     lamports: int
#     """"""
CreateNonceAccountParams = namedtuple(
    "CreateNonceAccountParams",
    ["from_pubkey", "nonce_pubkey", "authorized_pubkey", "lamports"],
)

# class CreateNonceAccountWithSeedParams(NamedTuple):
#     """Create nonce account with seed system transaction params."""
#     from_pubkey: PublicKey
#     """"""
#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
#     lamports: int
#     """"""
#     base_pubkey: PublicKey
#     """"""
#     seed: str
#     """"""
CreateNonceAccountWithSeedParams = namedtuple(
    "CreateNonceAccountWithSeedParams",
    [
        "from_pubkey",
        "nonce_pubkey",
        "authorized_pubkey",
        "lamports",
        "base_pubkey",
        "seed",
    ],
)

# class InitializeNonceParams(NamedTuple):
#     """Initialize nonce account system instruction params."""
#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
InitializeNonceParams = namedtuple(
    "InitializeNonceParams", ["nonce_pubkey", "authorized_pubkey"]
)

# class AdvanceNonceParams(NamedTuple):
#     """Advance nonce account system instruction params."""
#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
AdvanceNonceParams = namedtuple(
    "AdvanceNonceParams", ["nonce_pubkey", "authorized_pubkey"]
)

# class WithdrawNonceParams(NamedTuple):
#     """Withdraw nonce account system transaction params."""

#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
#     to_pubkey: PublicKey
#     """"""
#     lamports: int
#     """"""
WithdrawNonceParams = namedtuple(
    "WithdrawNonceParams",
    ["nonce_pubkey", "authorized_pubkey", "to_pubkey", "lamports"],
)

# class AuthorizeNonceParams(NamedTuple):
#     """Authorize nonce account system transaction params."""

#     nonce_pubkey: PublicKey
#     """"""
#     authorized_pubkey: PublicKey
#     """"""
#     new_authorized_pubkey: PublicKey
#     """"""
AuthorizeNonceParams = namedtuple(
    "AuthorizeNonceParams",
    ["nonce_pubkey", "authorized_pubkey", "new_authorized_pubkey"],
)

# class AllocateParams(NamedTuple):
#     """Allocate account with seed system transaction params."""

#     account_pubkey: PublicKey
#     """"""
#     space: int
#     """"""
AllocateParams = namedtuple("AllocateParams", ["account_pubkey", "space"])

# class AllocateWithSeedParams(NamedTuple):
#     """Allocate account with seed system transaction params."""

#     account_pubkey: PublicKey
#     """"""
#     base_pubkey: PublicKey
#     """"""
#     seed: str
#     """"""
#     space: int
#     """"""
#     program_id: PublicKey
#     """"""
AllocateWithSeedParams = namedtuple(
    "AllocateWithSeedParams",
    ["account_pubkey", "base_pubkey", "seed", "space", "program_id"],
)

# class AssignWithSeedParams(NamedTuple):
#     """Assign account with seed system transaction params."""

#     account_pubkey: PublicKey
#     """"""
#     base_pubkey: PublicKey
#     """"""
#     seed: str
#     """"""
#     program_id: PublicKey
#     """"""
AssignWithSeedParams = namedtuple(
    "AssignWithSeedParams", ["account_pubkey", "base_pubkey", "seed", "program_id"]
)
# class TransferWithSeedParams(NamedTuple):
#     """Transfer with seed system transaction params."""

#     from_pubkey: Pubkey
#     """Account that will transfer lamports."""
#     from_base: Pubkey
#     """Base public key to use to derive the funding account address."""
#     to_pubkey: Pubkey
#     """Account that will receive transferred lamports."""
#     lamports: int
#     """Amount of lamports to transfer."""
#     from_seed: str
#     """Seed to use to derive the funding account address."""
#     from_owner: Pubkey
#     """Program id to use to derive the funding account address."""

TransferWithSeedParams = namedtuple(
    "TransferWithSeedParams",
    ["from_pubkey", "from_base", "to_pubkey", "lamports", "from_seed", "from_owner"],
)


def _parse_with_seed(layout, data: bytes, trailing_size: int):
    # Base public key, u64 seed length, seed, then the instruction-specific fields.
    if (
        len(data) < 40
        or int.from_bytes(data[32:40], "little") > len(data) - 40 - trailing_size
    ):
        raise wire.DataError("Truncated system instruction with seed")
    try:
        return layout.parse(data)
    except ValueError:
        raise wire.DataError("Invalid system instruction with seed")


async def parse(
    ctx: wire.Context, accounts: list[PublicKey], data: bytes, fee_payer: PublicKey
) -> None:
    if len(data) < 4:
        raise wire.DataError("Truncated system instruction")
    system_instruction = SYSTEM_INSTRUCTIONS_LAYOUT.parse(data)
    instruction_type = system_instruction.instruction_type
    data = system_instruction.args
    if instruction_type == InstructionType.CREATE_ACCOUNT:
        if len(accounts) < 2 or len(data) < 48:
            raise wire.DataError("Invalid system instruction")
        parsed_data = CREATE_ACCOUNT_LAYOUT.parse(data)
        _params = CreateAccountParams(  # noqa: F841
            from_pubkey=accounts[0],
            new_account_pubkey=accounts[1],
            lamports=parsed_data.lamports,
            space=parsed_data.space,
            program_id=parsed_data.program_id,
        )
        await _confirm_properties(
            ctx,
            "Create account",
            [
                ("Funding account:", str(_params.from_pubkey)),
                ("New account:", str(_params.new_account_pubkey)),
                ("Amount:", format_amount(_params.lamports, 9) + " SOL"),
                ("Space:", str(_params.space) + " bytes"),
                ("Owner program:", str(_params.program_id)),
            ],
        )
    elif instruction_type == InstructionType.ASSIGN:
        if len(accounts) < 1 or len(data) < 32:
            raise wire.DataError("Invalid system instruction")
        parsed_data = ASSIGN_LAYOUT.parse(data)
        _params = AssignParams(
            account_pubkey=accounts[0], program_id=parsed_data.program_id
        )
        await _confirm_properties(
            ctx,
            "Assign account",
            [
                ("Account:", str(_params.account_pubkey)),
                ("Owner:", str(_params.program_id)),
            ],
        )
    elif instruction_type == InstructionType.TRANSFER:
        if len(accounts) < 2 or len(data) < 8:
            raise wire.DataError("Invalid system instruction")
        parsed_data = TRANSFER_LAYOUT.parse(data)
        transfer_params = TransferParams(
            from_pubkey=accounts[0],
            to_pubkey=accounts[1],
            lamports=parsed_data.lamports,
        )
        await sol_transaction_confirm(ctx, transfer_params, fee_payer)

    elif instruction_type == InstructionType.CREATE_ACCOUNT_WITH_SEED:
        if len(accounts) < 2:
            raise wire.DataError("Invalid system instruction accounts")
        parsed_data = _parse_with_seed(CREATE_ACCOUNT_WITH_SEED_LAYOUT, data, 48)
        _params = CreateAccountWithSeedParams(
            from_pubkey=accounts[0],
            new_account_pubkey=accounts[1],
            base_pubkey=parsed_data.base_pubkey,
            seed=parsed_data.seed,
            lamports=parsed_data.lamports,
            space=parsed_data.space,
            program_id=parsed_data.program_id,
        )
        await _confirm_properties(
            ctx,
            "Create account with seed",
            [
                ("Funding account:", str(_params.from_pubkey)),
                ("New account:", str(_params.new_account_pubkey)),
                ("Base:", str(_params.base_pubkey)),
                ("Seed (hex):", "0x" + hexlify(_params.seed.encode()).decode()),
                ("Amount:", format_amount(_params.lamports, 9) + " SOL"),
                ("Space:", str(_params.space) + " bytes"),
                ("Owner program:", str(_params.program_id)),
            ],
        )
    elif instruction_type == InstructionType.ADVANCE_NONCE_ACCOUNT:
        if len(accounts) < 3:
            raise wire.DataError("Invalid advance nonce accounts")
        _params = AdvanceNonceParams(
            nonce_pubkey=accounts[0], authorized_pubkey=accounts[2]
        )
        await _confirm_properties(
            ctx,
            "Advance nonce",
            [
                ("Nonce account:", str(_params.nonce_pubkey)),
                ("Authority:", str(_params.authorized_pubkey)),
            ],
        )
    elif instruction_type == InstructionType.WITHDRAW_NONCE_ACCOUNT:
        if len(accounts) < 5 or len(data) < 8:
            raise wire.DataError("Invalid withdraw nonce accounts")
        parsed_data = WITHDRAW_NONCE_ACCOUNT_LAYOUT.parse(data)
        _params = WithdrawNonceParams(
            nonce_pubkey=accounts[0],
            authorized_pubkey=accounts[4],
            to_pubkey=accounts[1],
            lamports=parsed_data.lamports,
        )
        await _confirm_properties(
            ctx,
            "Withdraw from nonce account",
            [
                ("Nonce account:", str(_params.nonce_pubkey)),
                ("Recipient:", str(_params.to_pubkey)),
                ("Authority:", str(_params.authorized_pubkey)),
                ("Amount:", format_amount(_params.lamports, 9) + " SOL"),
            ],
        )
    elif instruction_type == InstructionType.INITIALIZE_NONCE_ACCOUNT:
        if len(accounts) < 3 or len(data) < PublicKey.LENGTH:
            raise wire.DataError("Invalid initialize nonce instruction")
        parsed_data = INITIALIZE_NONCE_ACCOUNT_LAYOUT.parse(data)
        _params = InitializeNonceParams(
            nonce_pubkey=accounts[0], authorized_pubkey=parsed_data.authorized
        )
        await _confirm_properties(
            ctx,
            "Initialize nonce account",
            [
                ("Nonce account:", str(_params.nonce_pubkey)),
                ("Authority:", str(_params.authorized_pubkey)),
            ],
        )
    elif instruction_type == InstructionType.AUTHORIZE_NONCE_ACCOUNT:
        if len(accounts) < 2 or len(data) < PublicKey.LENGTH:
            raise wire.DataError("Invalid authorize nonce instruction")
        parsed_data = AUTHORIZE_NONCE_ACCOUNT_LAYOUT.parse(data)
        _params = AuthorizeNonceParams(
            nonce_pubkey=accounts[0],
            authorized_pubkey=accounts[1],
            new_authorized_pubkey=parsed_data.authorized,
        )
        await _confirm_properties(
            ctx,
            "Change nonce authority",
            [
                ("Nonce account:", str(_params.nonce_pubkey)),
                ("Current authority:", str(_params.authorized_pubkey)),
                ("New authority:", str(_params.new_authorized_pubkey)),
            ],
        )
    elif instruction_type == InstructionType.ALLOCATE:
        if len(accounts) < 1 or len(data) < 8:
            raise wire.DataError("Invalid system instruction")
        parsed_data = ALLOCATE_LAYOUT.parse(data)
        _params = AllocateParams(account_pubkey=accounts[0], space=parsed_data.space)
        await _confirm_properties(
            ctx,
            "Allocate account",
            [
                ("Account:", str(_params.account_pubkey)),
                ("Space:", str(_params.space) + " bytes"),
            ],
        )
    elif instruction_type == InstructionType.ALLOCATE_WITH_SEED:
        if len(accounts) < 2:
            raise wire.DataError("Invalid system instruction accounts")
        parsed_data = _parse_with_seed(ALLOCATE_WITH_SEED_LAYOUT, data, 40)
        _params = AllocateWithSeedParams(
            account_pubkey=accounts[0],
            base_pubkey=parsed_data.base,
            seed=parsed_data.seed,
            space=parsed_data.space,
            program_id=parsed_data.program_id,
        )
        await _confirm_properties(
            ctx,
            "Allocate account with seed",
            [
                ("Account:", str(_params.account_pubkey)),
                ("Base:", str(_params.base_pubkey)),
                ("Seed (hex):", "0x" + hexlify(_params.seed.encode()).decode()),
                ("Space:", str(_params.space) + " bytes"),
                ("Owner:", str(_params.program_id)),
            ],
        )
    elif instruction_type == InstructionType.ASSIGN_WITH_SEED:
        if len(accounts) < 2:
            raise wire.DataError("Invalid system instruction accounts")
        parsed_data = _parse_with_seed(ASSIGN_WITH_SEED_LAYOUT, data, 32)
        _params = AssignWithSeedParams(
            account_pubkey=accounts[0],
            base_pubkey=parsed_data.base,
            seed=parsed_data.seed,
            program_id=parsed_data.program_id,
        )
        await _confirm_properties(
            ctx,
            "Assign account with seed",
            [
                ("Account:", str(_params.account_pubkey)),
                ("Base:", str(_params.base_pubkey)),
                ("Seed (hex):", "0x" + hexlify(_params.seed.encode()).decode()),
                ("Owner:", str(_params.program_id)),
            ],
        )
    elif instruction_type == InstructionType.TRANSFER_WITH_SEED:
        if len(accounts) < 3 or len(data) < 16:
            raise wire.DataError("Invalid transfer with seed instruction")
        try:
            parsed_data = TRANSFER_WITH_SEED_LAYOUT.parse(data)
        except ValueError:
            raise wire.DataError("Invalid transfer with seed instruction")
        _params = TransferWithSeedParams(
            from_pubkey=accounts[0],
            from_base=accounts[1],
            to_pubkey=accounts[2],
            lamports=parsed_data.lamports,
            from_seed=parsed_data.from_seed,
            from_owner=parsed_data.from_owner,
        )
        await _confirm_properties(
            ctx,
            "Transfer with seed",
            [
                ("Source:", str(_params.from_pubkey)),
                ("Recipient:", str(_params.to_pubkey)),
                ("Base:", str(_params.from_base)),
                ("Seed (hex):", "0x" + hexlify(_params.from_seed.encode()).decode()),
                ("Owner program:", str(_params.from_owner)),
                ("Amount:", format_amount(_params.lamports, 9) + " SOL"),
            ],
        )
    else:

        raise wire.DataError(f"Unknown instruction type: {instruction_type}")


async def _confirm_properties(ctx, title, props):
    from trezor.ui.layouts import confirm_properties

    await confirm_properties(ctx, "solana_system", title, props)


async def sol_transaction_confirm(
    ctx: wire.Context, transfer_params: TransferParams, fee_payer: PublicKey
) -> None:
    from trezor.ui.layouts.lvgl import confirm_sol_transfer
    from ..utils.helpers import sol_format_amount

    await confirm_sol_transfer(
        ctx,
        from_addr=str(transfer_params.from_pubkey),
        to_addr=str(transfer_params.to_pubkey),
        amount=sol_format_amount(transfer_params.lamports),
        fee_payer=str(fee_payer),
    )
