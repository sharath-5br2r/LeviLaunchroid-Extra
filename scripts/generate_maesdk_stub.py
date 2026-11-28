import argparse
import shutil
import subprocess
import sys


def fail(message):
    raise SystemExit(message)


def find_readelf():
    for candidate in ("readelf", "llvm-readelf"):
        path = shutil.which(candidate)
        if path:
            return path
    return None


def main():
    parser = argparse.ArgumentParser(description="Generate a no-op maesdk assembly stub.")
    parser.add_argument("source", help="Path to reference libmaesdk.so")
    parser.add_argument("out_path", help="Output .S assembly file")
    parser.add_argument(
        "--arch",
        choices=("arm", "x86", "x86_64"),
        default="arm",
        help="Target assembly architecture (default: arm)",
    )
    parser.add_argument("--readelf", default=None, help="Path to readelf / llvm-readelf")
    args = parser.parse_args()

    readelf_bin = args.readelf or find_readelf()
    if not readelf_bin:
        fail("readelf / llvm-readelf not found")

    dump = subprocess.run(
        [readelf_bin, "--dyn-syms", "-W", args.source],
        capture_output=True,
        text=True,
    )
    if dump.returncode != 0:
        fail(dump.stderr.strip() or "readelf failed")
    funcs, objects = [], []
    seen = set()
    for line in dump.stdout.splitlines():
        if ":" not in line or not line.strip().startswith(tuple("0123456789")):
            continue
        fields = line.split()
        if len(fields) < 8:
            continue
        name_index = len(fields) - 1
        name = fields[name_index].split("@")[0]
        kind = fields[name_index - 4]
        size_text = fields[name_index - 5]
        section = fields[name_index - 2]
        if section == "UND":
            continue
        if name in seen:
            continue
        seen.add(name)
        if name.startswith("Java_"):
            continue
        if not name.replace("_", "").replace("$", "").isalnum():
            continue
        try:
            size = int(size_text, 0)
        except ValueError:
            continue
        if kind == "FUNC":
            funcs.append((name, size))
        elif kind == "OBJECT":
            objects.append((name, size))
    if not funcs and not objects:
        fail("no defined symbols found")

    if args.arch == "arm":
        text = [".arm", ".section .text", "__maesdk_stub_noop:", "    bx lr"]
        type_prefix = "%"
        ptr_size = 4
        ptr_dir = ".word"
        fn_body = ["    mov r0, #0", "    bx lr"]
    else:
        text = [".section .text", "__maesdk_stub_noop:", "    ret"]
        type_prefix = "@"
        ptr_size = 8 if args.arch == "x86_64" else 4
        ptr_dir = ".quad" if args.arch == "x86_64" else ".long"
        fn_body = ["    xor %eax, %eax", "    ret"]

    vtables = ['.section .data.rel.ro,"aw"']
    rodata = [".section .rodata"]
    for name, size in funcs:
        text.append(f".global {name}")
        text.append(f".type {name}, {type_prefix}function")
        text.append(f"{name}:")
        text.extend(fn_body)
        text.append(f".size {name}, .-{name}")
    for name, size in objects:
        if name.startswith(("_ZTV", "_ZTT", "_ZTC")):
            vtables.append(f".global {name}")
            vtables.append(f".type {name}, {type_prefix}object")
            vtables.append(f".balign {ptr_size}")
            vtables.append(f"{name}:")
            words = size // ptr_size
            vtables.append(f"    .rept {words}")
            vtables.append(f"    {ptr_dir} __maesdk_stub_noop")
            vtables.append("    .endr")
            vtables.append(f"    .zero {size % ptr_size}")
            vtables.append(f".size {name}, {size}")
        else:
            rodata.append(f".global {name}")
            rodata.append(f".type {name}, {type_prefix}object")
            rodata.append(f".balign {ptr_size}")
            rodata.append(f"{name}:")
            rodata.append(f"    .zero {size}")
            rodata.append(f".size {name}, {size}")
    payload = text + vtables + rodata + [f'.section .note.GNU-stack,"",{type_prefix}progbits']
    with open(args.out_path, "w", encoding="utf-8") as out:
        out.write("\n".join(payload) + "\n")
    print(f"{len(funcs)} functions, {len(objects)} objects -> {args.out_path}")


if __name__ == "__main__":
    main()
