# Phase 8C validity rules

Build `96a077d9bcae0307571071aa`. See `Results/Phase8C/96a077d9bcae0307571071aa/pdr_validity_rules.json` for machine-readable required flags, structural checks, classifications and failure behavior.

The numerator counts unique exact TX node/boot/attempt joins. The denominator counts locally start-confirmed attempts, including post-start failures, only when bounded journal identity, disposition and receiver coverage are valid. Scheduled/reserved work does not suffice. Missing records, uncertain reset transitions, unverified clocks/listening, censored boundaries, counter reuse or conflicts withhold the interval. No legacy packet-ID span is substituted.

Every physical result is `VERIFIED PDR: UNKNOWN` in this prototype. Numeric `accounting_pdr` is labelled synthetic. Complete ten-attempt windows require one compatible TX boot, RX boot, configuration and coverage segment; partial windows are not policy inputs. Gates do not prove RF energy or physical algorithm superiority.
