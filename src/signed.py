"""Who released this version. The owner signs what is in every release with a key that is on no server, and a copy that is already installed checks that before it takes an update.

The checksum beside a release only shows that the download arrived whole: whoever got into the project's GitHub account could publish another file and its checksum with it. The key is not
there. It lies on the owner's own PC behind a passphrase, lab/release.py signs with it before anything goes out, and the half of it that can only check stands here in KEYS.

    python src/signed.py FOLDER        would this copy take the release in FOLDER, a ZIP and its SIGNATURE.txt? Ends with 1 if not

What is signed is the version and the SHA-256 of every file, not the ZIP: Git packs that a little differently from PC to PC. Microsoft's signature under a .ps1 does not count as part of the
file, because it is put there later, on GitHub (docs/SIGNING.md). It is a comment to PowerShell.
"""
import base64
import hashlib
import io
import re
import sys
import zipfile
from pathlib import Path

# Empty: no release is signed yet, and the checksum is all there is. With a key in here an unsigned update is refused, so no later release may do without.
# Each is the public half of a P-256 key, x and y in base64, as `python lab/release.py key` prints it. The first signs, the others are spares.
KEYS = ()

BLOCK = re.compile(rb"\r\n# SIG # Begin signature block\r\n(?:# [A-Za-z0-9+/=]{1,64}\r\n)+# SIG # End signature block\r\n\Z")          # what Windows writes at the end of a script. Only comments fit in here
SHAPE = re.compile(rb"\s*([A-Za-z0-9+/]{86}==)\s*")


def bare(name, data):
    """A file as it was committed, without Microsoft's signature."""
    return BLOCK.sub(b"", data) if name.lower().endswith(".ps1") else data


def inside(data):
    """name -> bytes of what is in a ZIP of ours."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename.removeprefix("TerpPilot/"): z.read(i) for i in z.infolist() if not i.is_dir()}


def says(version, files):
    """What the owner puts the signature under."""
    return "".join([f"TerpPilot {version}\n", *(f"{hashlib.sha256(bare(f, files[f])).hexdigest()} {f}\n" for f in sorted(files))]).encode()


def right(version, files, signature, keys=None):
    """Is this the owner's signature, under this version and exactly these files?"""
    from cryptography.exceptions import InvalidSignature          # only here: it takes a moment to load
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    if not (m := SHAPE.fullmatch(signature)):
        return False
    raw, what = base64.b64decode(m[1]), says(version, files)
    der = utils.encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    for key in KEYS if keys is None else keys:
        try:
            ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\4" + base64.b64decode(key)).verify(der, what, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            pass
    return False


def main(folder):
    if not KEYS:
        print("No key is set in src/signed.py, so there is no signature to check")
        return 0
    path, = Path(folder).glob("TerpPilot-*.zip")
    signature = Path(folder) / "SIGNATURE.txt"
    good = signature.is_file() and right(path.stem.removeprefix("TerpPilot-"), inside(path.read_bytes()), signature.read_bytes())
    print(f"{path.name}: " + ("signed by the owner" if good else "NOT signed by the owner. No installed copy would take it"))
    return int(not good)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
