"""Downloads the model files used by the profiles, with resume and SHA-256 check (26 GB in all).

usage: download_models.py            download what is missing, then check it
       download_models.py --check    only check the files that are there"""
import hashlib
import subprocess
import sys
from pathlib import Path

MODELS = Path(__file__).resolve().parent.parent / "models"
REPO = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/"
FILES = [  # path in the repository, local folder, SHA-256 on 2026-12-23
    ("UD-IQ2_XS/Qwen4-35B-A3B-UD-IQ2_XS-00001-of-00002.gguf", "qwen4-iq2_xs", "790e2aa968be66f52fd0a0c0d34d41f7f4c1695e63bdb6e72212027076a2b155"),
    ("UD-IQ2_XS/Qwen4-35B-A3B-UD-IQ2_XS-00002-of-00002.gguf", "qwen4-iq2_xs", "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"),
    ("MTP/mtp-Qwen4-35B-A3B-Q4_K.gguf", "qwen4-draft", "7f8c0bb48b83d2cb25bc97d1106c6d751a8be588ef8dd4a109b18b15e86e33aa"),
]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit(__doc__)
    only_check, bad = "--check" in sys.argv, 0
    for url, folder, want in FILES:
        f = MODELS / folder / url.split("/")[-1]
        if not f.exists():
            if only_check:
                print("missing  ", f.name)
                bad += 1
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            part = f.with_name(f.name + ".part")
            print("download ", f.name, flush=True)
            if subprocess.run(["curl", "-L", "--fail", "-C", "-", "--retry", "5", "-o", str(part), REPO + url]).returncode:
                sys.exit("Download interrupted. Run the same command again to resume.")
            if sha256(part) != want:
                sys.exit(f"{part.name}: wrong SHA-256. The file may have been updated on Hugging Face since our measurements. It was kept as .part.")
            part.rename(f)
            print("ok       ", f.name, flush=True)
            continue
        good = sha256(f) == want
        bad += not good
        print("ok       " if good else "DIFFERENT", f.name, flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
