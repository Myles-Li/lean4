/- Exercise the symbol query with a separate frontend-generated caller. -/
@[extern "lean_has_mod_init_core"]
opaque hasEntry (sym : @& String) : BaseIO Bool

def main : IO Unit := do
  let yes ← hasEntry "lean_run_mod_init_core"
  let no ← hasEntry "lean_unavailable_module_init_probe_12732"
  IO.println s!"present={yes} absent={no}"
  unless yes && !no do throw (IO.userError "unexpected module symbol lookup")
