    // Try one constructor-returning definition per major. A match is only a
    // shortcut for identical projected expressions. Keep lazy delta on a miss.
    size_t i;
    if (to_proj_idx(idx, i)) {
        auto field = [&](expr const & e) -> optional<expr> {
            expr c = whnf_core(e, false, true);
            if (auto d = is_delta(c)) {
                expr b = d->get_value();
                for (size_t n = get_app_num_args(c); n > 0; --n) {
                    if (!is_lambda(b)) return none_expr();
                    b = binding_body(b);
                }
                // Do not force a recursor to discover a constructor.
                if (!is_app(b) || !reduce_proj_core(b, sname, i)) return none_expr();
                c = whnf_core(*unfold_definition(c), false, true);
            }
            return reduce_proj_core(c, sname, i);
        };
        if (auto a = field(t_n))
        if (auto b = field(s_n))
            if (*a == *b) return true;
    }
