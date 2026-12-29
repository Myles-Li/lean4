        // For two saturated applications of the very same definition (levels
        // included), look for a constructor field independent of the arguments,
        // or a field supplied verbatim by a common argument. Never normalize
        // the constructor body or visit its other fields to try this shortcut.
        if (is_app(t_n) && is_app(s_n) && get_app_fn(t_n) == get_app_fn(s_n)) {
            auto same_field = [&]() {
                auto d = is_delta(t_n);
                if (!d) return false;
                expr body = d->get_value();
                size_t n = get_app_num_args(t_n);
                if (n != get_app_num_args(s_n)) return false;
                for (size_t j = 0; j < n; ++j) {
                    if (!is_lambda(body)) return false;
                    body = binding_body(body);
                }
                size_t i;
                if (!is_app(body) || !to_proj_idx(idx, i)) return false;
                auto field = reduce_proj_core(body, sname, i);
                if (!field) return false;
                if (!has_loose_bvars(*field)) return true;
                if (!is_bvar(*field)) return false;
                buffer<expr> a, b;
                get_app_rev_args(t_n, a);
                get_app_rev_args(s_n, b);
                return instantiate(*field, n, a.data()) == instantiate(*field, n, b.data());
            };
            if (same_field()) return true;
        }
