            // Retry once the cheap head reductions hidden by a stuck projection
            // expose a new major. Do not force an inner projection or a definition.
            {
                expr a = whnf_core(t_n, false, true);
                expr b = whnf_core(s_n, false, true);
                if (a != t_n || b != s_n) {
                    t_n = a;
                    s_n = b;
                    if (quick_is_def_eq(t_n, s_n) == l_true) return true;
                    continue;
                }
            }
