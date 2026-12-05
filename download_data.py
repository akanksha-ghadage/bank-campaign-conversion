"""Download the official UCI Bank Marketing CSV used by the cleaning notebook."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

SOURCE = "https://archive.ics.uci.edu/static/public/222/bank+marketing.zip"
EXPECTED_SHA256 = "d1513ec63b385506f7cfce9f2c5caa9fe99e7ba4e8c3fa264b3aaf0f849ed32d"
TARGET = Path(__file__).resolve().parent / "data" / "bank-full.csv"


def main():
    if TARGET.exists() and sha256(TARGET.read_bytes()).hexdigest() == EXPECTED_SHA256:
        print(f"Verified {TARGET}")
        return
    with urlopen(SOURCE, timeout=90) as response, ZipFile(BytesIO(response.read())) as release:
        with ZipFile(BytesIO(release.read("bank.zip"))) as archive:
            content = archive.read("bank-full.csv")
    if sha256(content).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("The UCI CSV differs from the recorded source checksum.")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    scratch = None
    try:
        with NamedTemporaryFile(dir=TARGET.parent, delete=False) as stream:
            scratch = Path(stream.name)
            stream.write(content)
        scratch.replace(TARGET)
    finally:
        if scratch is not None:
            scratch.unlink(missing_ok=True)
    print(f"Downloaded and verified {TARGET}")


if __name__ == "__main__":
    main()
