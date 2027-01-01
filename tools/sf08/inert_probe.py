"""Create only the public SF-08 inert fixture. No candidate or service inputs."""
import hashlib
import io
import os
from pathlib import Path
import stat
import sys
import zipfile

NAME = "bindrune-rehearsal-v1.zip"
TEXT = b"Bindrune M1a inert transport probe v1\n"


def generate():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        entry = zipfile.ZipInfo("probe.txt", (1980, 1, 1, 0, 0, 0))
        entry.create_system = 3
        entry.external_attr = 0o100600 << 16
        archive.writestr(entry, TEXT)
    data = buf.getvalue()
    if (len(TEXT) != 38 or len(data) != 154
            or hashlib.sha256(TEXT).hexdigest() != "72dda32f1099daa53bdd5f0c37be05352641e947bb8fd2030052f1ff2107f4ea"
            or hashlib.sha256(data).hexdigest() != "c3347649c64cf4552d628e5b28e8ca24ec6d209f7f36ee5266c457bd83495abe"):
        raise ValueError("fixture drift")
    return data


def identity(info):
    return f"{info.st_dev}-{info.st_ino}"


def cleanup(folder, owner):
    if not owner:
        return  # No successful staging. Never touch a collision.
    path = folder / NAME
    directory = folder.lstat()
    if not stat.S_ISDIR(directory.st_mode):
        raise ValueError("unsafe scratch")
    file = path.lstat()
    if (not stat.S_ISREG(file.st_mode) or file.st_nlink != 1
            or owner != identity(directory) + ":" + identity(file)):
        raise ValueError("changed scratch")
    path.unlink()
    folder.rmdir()


def stage(folder, output=None):
    first, second = generate(), generate()
    if first != second:
        raise ValueError("unstable fixture")
    folder.mkdir(mode=0o700)
    path = folder / NAME
    owner = ""
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            owner = identity(folder.lstat()) + ":" + identity(os.fstat(out.fileno()))
            out.write(first)
        info = path.lstat()
        if (list(folder.iterdir()) != [path] or info.st_mode != stat.S_IFREG | 0o600
                or info.st_nlink != 1 or info.st_size != 154 or path.read_bytes() != first):
            raise ValueError("unsafe staging")
        if output is not None:
            with open(output, "a", encoding="ascii") as record:
                record.write(f"owner={owner}\n")
        return owner
    except BaseException:
        if owner:
            cleanup(folder, owner)
        else:
            folder.rmdir()
        raise


if __name__ == "__main__":
    if sys.argv[1] == "stage":
        stage(Path(sys.argv[2]), os.environ["GITHUB_OUTPUT"])
    elif sys.argv[1] == "cleanup":
        cleanup(Path(sys.argv[2]), os.environ["STAGE_OWNER"])
    else:
        raise ValueError("unknown operation")
