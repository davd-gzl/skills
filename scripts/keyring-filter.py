#!/usr/bin/env python3
#
# Prints a seccomp filter refusing add_key, request_key and keyctl, on x86_64 and its 32-bit ABI,
# for bwrap --seccomp: a sandbox shares the caller's uid, so without it a command reads and plants
# keys in the session and user keyrings every process of that user sees. Classic BPF, one
# sock_filter per instruction.
#
#   ./scripts/keyring-filter.py > <file>
import struct
import sys

LD, JEQ, AND, RET = 0x20, 0x15, 0x54, 0x06
ALLOW, EPERM = 0x7fff0000, 0x00050001
X86_64, I386 = 0xc000003e, 0x40000003
p = [(LD, 0, 0, 4), (JEQ, 0, 6, X86_64),
     (LD, 0, 0, 0), (AND, 0, 0, 0xBFFFFFFF), (JEQ, 9, 0, 248), (JEQ, 8, 0, 249), (JEQ, 7, 0, 250), (RET, 0, 0, ALLOW),
     (JEQ, 0, 4, I386),
     (LD, 0, 0, 0), (JEQ, 3, 0, 286), (JEQ, 2, 0, 287), (JEQ, 1, 0, 288), (RET, 0, 0, ALLOW),
     (RET, 0, 0, EPERM)]
sys.stdout.buffer.write(b''.join(struct.pack('<HBBI', *i) for i in p))
