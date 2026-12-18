from pathlib import Path
from secrets import token_hex

root = Path(__file__).resolve().parent.parent
target = root / ".env"

if target.exists():
    print(".env уже существует")
else:
    example = (root / ".env.example").read_text(
        encoding="utf-8"
    )

    content = example.replace(
        "POSTGRES_PASSWORD=CHANGE_ME",
        f"POSTGRES_PASSWORD={token_hex(24)}"
    )

    content = content.replace(
        "TOKEN_SECRET=CHANGE_ME_WITH_A_RANDOM_VALUE_AT_LEAST_32_CHARACTERS",
        f"TOKEN_SECRET={token_hex(32)}"
    )

    target.write_text(content, encoding="utf-8")

    print("Создан файл .env с уникальными секретами")