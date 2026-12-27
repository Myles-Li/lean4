# What the mixed-library control caught

An earlier local candidate passed the first three groups of 25 files. The [archived run](abi-failure.json) exposed six disagreements in the fourth group. In that group `Witness` came from a native shared library, but the bridge that imported it was interpreted.

| Files | Lake accepts | Editor accepts in this discarded build | File outcome |
| --- | --- | --- | --- |
| `PrivateMeta`, `Transitive`, `DeepNative` | Neither key | Ordinary key only | Lake rejects, editor accepts the ordinary key but rejects the meta key |
| `IndirectFirst`, `IndirectLast`, `ImportAll` | Meta key only | Both keys | Lake rejects, editor accepts the file |

All six files disagree about the ordinary key. Three disagree about whether the file contains *any* error. Checking only the file status would have missed the other three. This is why the matrix compares each key and the complete error messages.

## Calling convention

The candidate added a native symbol probe in `src/Lean/Compiler/InitAttr.lean` with the Lean result type `BaseIO Bool`. In the stage 1 build, `lib/temp/Lean/Compiler/InitAttr.c` declared it on line 467 as

```c
uint8_t lean_has_mod_init_core(lean_object*);
```

The generated call on line 4237 assigned the result to a `uint8_t`. The C++ side in `src/library/ir_interpreter.cpp`, lines 1583–1585, had this incompatible definition in the discarded build.

```cpp
extern "C" LEAN_EXPORT obj_res lean_has_mod_init_core(b_obj_arg sym) {
    return lean_io_result_mk_ok(box(lookup_symbol_in_cur_exe(string_cstr(sym)) != nullptr));
}
```

The caller expected a byte. The C++ function returned a pointer to a boxed IO result. This is an ABI error and its behavior is undefined. In this run the server made the same decisions for the hybrid library as for an entirely native shared library. There is no guarantee that a repeat of the invalid build would give those exact results.

The revised patch changes only the C++ return type and return statement. It preserves the Lean declaration and matches the generated C prototype.

```cpp
extern "C" LEAN_EXPORT uint8_t lean_has_mod_init_core(b_obj_arg sym) {
    return lookup_symbol_in_cur_exe(string_cstr(sym)) != nullptr;
}
```

The failed build is not needed for a replay. Run `python3 -B verify.py base.json --failed-abi abi-failure.json` to verify the archived pattern. Passing that file as the ordinary candidate instead must fail. Neither the ABI failure nor its exact manifestation was part of the upstream issue.

The [revised run](patched.json) repeats all 100 file pairs. The six hybrid discrepancies disappear. The other 94 pairs retain their per-key decisions from the previous candidate. The checks also confirmed the same build outcomes, marker execution and raw registry observations across the original compiler and both candidates.

## Identity of the local builds

| Object | SHA-256 |
| --- | --- |
| Patch at the time of failure | `2c3e7f442a67bd1375a47aea020407b493f0cf6da2b5a9aa00590eae5ff45b5a` |
| Discarded `libleanshared.so` | `8bff64bd64d8f046c70d88a6e854d00d9231f27f6b2f270506d7c8118abe5366` |
| Archived JSON | `3f22a4599ee0ab95a4ecb429e0bc92131cdab3e2001d03d1445485687e2544d5` |
| Revised patch | `f822a6d69f35f6f921840863e0d5ee2157970dcb384c3cf2f1577da40970042c` |
| Revised `libleanshared.so` | `f0232309883bd80ae9c5738311762ecd7a15aad6e65f1fea0c457c79f9c037b5` |
| Unmodified `libleanshared.so` | `0ea858f8a85c5790e0c4c2dda45369e9c1a756aa56f937fc6e61d3ef22c51045` |

The library hashes identify the local Linux binaries. Independently built libraries can have different hashes.
