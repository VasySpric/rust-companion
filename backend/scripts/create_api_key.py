import argparse

from app.database import SessionLocal
from app.models import ApiKey
from app.services.security import generate_api_key, hash_api_key


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create an API key"
    )

    parser.add_argument(
        "label",
        help="API key label",
    )

    args = parser.parse_args()
    label = args.label.strip()

    if not label or len(label) > 100:
        parser.error("Label must contain 1 to 100 characters")

    raw_key = generate_api_key()

    with SessionLocal.begin() as db:
        api_key = ApiKey(
            label=label,
            key_hash=hash_api_key(raw_key),
            is_active=True,
        )

        db.add(api_key)
        db.flush()

        key_id = api_key.id

    print("API key created successfully")
    print(f"ID: {key_id}")
    print(f"Label: {label}")
    print(f"API Key: {raw_key}")
    print("Store this key securely. It will not be shown again.")


if __name__ == "__main__":
    main()
