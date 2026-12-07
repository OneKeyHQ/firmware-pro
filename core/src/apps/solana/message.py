from collections import namedtuple

from trezor.crypto import base58
from trezor.utils import BufferReader

from .constents import VERSION_PREFIX_MASK
from .publickey import PublicKey
from .utils.shortvec_encoding import read_length

#  """An instruction to execute by a program."""
#  accounts: bytes | list[int]
#  """Ordered indices into the transaction keys array indicating which accounts to pass to the program."""
#  program_id_index: int
#  """Index into the transaction keys array indicating the program account that executes this instruction."""
#  data: bytes
#  """The program input data encoded as base58."""
CompiledInstruction = namedtuple(
    "CompiledInstruction", ["accounts", "program_id_index", "data"]
)

#  """The message header, identifying signed and read-only account."""
#  num_required_signatures: int
#  """The number of signatures required for this message to be considered valid."""
#  num_readonly_signed_accounts: int
#  """The last `numReadonlySignedAccounts` of the signed keys are read-only accounts."""
#  num_readonly_unsigned_accounts: int
#  """The last `numReadonlySignedAccounts` of the unsigned keys are read-only accounts."""
MessageHeader = namedtuple(
    "MessageHeader",
    [
        "num_required_signatures",
        "num_readonly_signed_accounts",
        "num_readonly_unsigned_accounts",
    ],
)

#  """Message constructor arguments."""
#  header: MessageHeader
#  """The message header, identifying signed and read-only `accountKeys`."""
#  account_keys: list[str]
#  """All the account keys used by this transaction."""
#  recent_blockhash: str
#  """The hash of a recent ledger block."""
#  instructions: list[CompiledInstruction]
#  """Instructions that will be executed in sequence and committed in one atomic transaction if all succeed."""
MessageArgs = namedtuple(
    "MessageArgs", ["header", "account_keys", "recent_blockhash", "instructions"]
)


class Message:
    """Message object to be used to to build a transaction.

    A message contains a header, followed by a compact-array of account addresses, followed by a recent blockhash,
    followed by a compact-array of instructions.
    """

    def __init__(
        self,
        args: MessageArgs,
        lookup_accounts_count: int = 0,
        has_empty_lookup: bool = False,
    ) -> None:
        """Init message object."""
        self.header = args.header
        self.account_keys = [PublicKey(key) for key in args.account_keys]
        self.recent_blockhash = args.recent_blockhash
        self.instructions = args.instructions
        self.lookup_accounts_count = lookup_accounts_count
        self.has_empty_lookup = has_empty_lookup

    @staticmethod
    def deserialize(raw_message: bytes) -> tuple["Message", bool]:
        """Deserialize a message from a byte array."""
        reader = BufferReader(raw_message)
        prefix = reader.peek()
        if prefix & VERSION_PREFIX_MASK:
            version = reader.get() & ~VERSION_PREFIX_MASK
            if version != 0:
                raise ValueError(
                    f"Expected versioned message with version 0 but found version {version}"
                )
            is_versioned = True
        else:
            is_versioned = False
        header = MessageHeader(
            num_required_signatures=reader.get(),
            num_readonly_signed_accounts=reader.get(),
            num_readonly_unsigned_accounts=reader.get(),
        )

        accounts_length = read_length(reader)
        account_keys = [reader.read(PublicKey.LENGTH) for _ in range(accounts_length)]

        recent_blockhash = base58.encode(reader.read(PublicKey.LENGTH))

        instructions = []
        for _ in range(read_length(reader)):
            program_id_index = reader.get()
            accounts = reader.read(read_length(reader))
            data = reader.read(read_length(reader))
            instructions.append(
                CompiledInstruction(
                    program_id_index=program_id_index, accounts=accounts, data=data
                )
            )

        lookup_accounts_count = 0
        has_empty_lookup = False
        if is_versioned:
            # Count loaded accounts without resolving their addresses.
            for _ in range(read_length(reader)):
                reader.read_memoryview(PublicKey.LENGTH)
                writable_count = read_length(reader)
                reader.read_memoryview(writable_count)
                readonly_count = read_length(reader)
                reader.read_memoryview(readonly_count)
                lookup_count = writable_count + readonly_count
                lookup_accounts_count += lookup_count
                has_empty_lookup = has_empty_lookup or lookup_count == 0
        if reader.remaining_count():
            raise ValueError("Trailing data in Solana message")

        return (
            Message(
                MessageArgs(
                    header=header,
                    account_keys=account_keys,
                    recent_blockhash=recent_blockhash,
                    instructions=instructions,
                ),
                lookup_accounts_count=lookup_accounts_count,
                has_empty_lookup=has_empty_lookup,
            ),
            is_versioned,
        )
