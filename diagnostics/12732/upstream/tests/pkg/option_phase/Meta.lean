module
meta import OptionPhase.Bridge

set_option phaseVisible true
set_option phaseRuntime true in
#eval readPhase
    --^ collectDiagnostics
