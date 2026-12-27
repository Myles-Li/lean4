#!/usr/bin/env python3
"""Stream a verified, single-frame release archive via Linux libzstd.so.1."""
import ctypes as C
import sys


class Buffer(C.Structure):
    _fields_ = [("data", C.c_void_p), ("size", C.c_size_t), ("pos", C.c_size_t)]


def main():
    z = C.CDLL("libzstd.so.1")
    z.ZSTD_createDStream.restype = C.c_void_p
    z.ZSTD_decompressStream.restype = C.c_size_t
    z.ZSTD_initDStream.restype = C.c_size_t
    stream = C.c_void_p(z.ZSTD_createDStream())
    if not stream:
        raise MemoryError("no zstd decompressor")
    try:
        remaining = z.ZSTD_initDStream(stream)
        out = C.create_string_buffer(2**21)
        while data := sys.stdin.buffer.read(2**20):
            source = Buffer(C.cast(data, C.c_void_p), len(data), 0)
            while source.pos < source.size:
                dst = Buffer(C.addressof(out), len(out), 0)
                remaining = z.ZSTD_decompressStream(stream, C.byref(dst), C.byref(source))
                if z.ZSTD_isError(C.c_size_t(remaining)):
                    raise ValueError("invalid zstd frame")
                sys.stdout.buffer.write(out.raw[:dst.pos])
        if remaining:
            raise ValueError("truncated zstd frame")
    finally:
        z.ZSTD_freeDStream(stream)


if __name__ == "__main__":
    main()
