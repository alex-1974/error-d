# Controlled compiler comparison

Linux x86-64 comparisons use DMD 2.111.0, 2.112.1 and 2.113.0, LDC 1.41.0,
1.42.0 and 1.43.0, with DUB fixed at 1.40.0. These are tested points, not a
promise that every newer frontend passes every generic payload contract.
The README's previously tested baselines remain DMD 2.111.0/LDC 1.42.0.

```sh
python3 tools/check_compiler.py --compiler=dmd-2.111.0 --dub=dub-dlang-baseline --output=/tmp/error-d-floor
python3 tools/check_compiler.py --compiler=ldc-1.43.0 --dub=dub-dlang-baseline --output=/tmp/error-d-current
```

The runner accepts an actual compiler executable, retains its version/backend,
source hash and separate logs, and returns failure for any failed check. It
does not disable safety deprecations. It builds debug/release libraries,
uses DUB's actual default unittest build type, then runs the existing public,
language, ownership and adversarial review harnesses in their existing modes.
The module currently has no embedded unittests; the substantive public tests
are external. Explicit DUB debug/release build types omit `-unittest` and
are not represented as unit execution.

The platform workflow now passes setup-dlang's actual `$DC`, rather than the
family selector `ldc`, to DUB. It keeps bundled DUB on portability platforms;
the fixed 1.40 Linux x86-64 comparison is separate (canonical TC-0013).

## Observed results, 2026-12-08

Source base `1a865ecb13c5fcba994c42c53a5648906cbdb2ad`, unchanged production
module SHA-256 recorded per compiler. DUB 1.40.0, Linux x86-64. The four older
compiler cells pass all seven checks. DMD 2.113.0 and LDC 1.43.0 pass the six
build/public/language/backend checks but fail strict pointer-owning Result
construction/copy in the existing adversarial postblit fixture. This is the
known frontend-2.113 SumType safety-inference boundary, canonical TC-0020;
see [tracked generic qualification](https://github.com/alex-1974/error-d/issues/20).
No wrong code, generic trusted workaround or upstream report is claimed.

Those two controlled jobs are explicitly diagnostic and retain a failed job
plus logs; other cells remain blocking. No `-de` removal or blanket payload
trust makes the failed cells appear to pass. The original strict baselines
are preserved. Local summaries/logs are retained under
`evidence/compiler-matrix/2026-12-08/`; earlier temporary warn-mode runs are
not counted in this strict receipt.

The CI change targets an integration `develop` branch created at the unchanged
existing main commit. It changes no released main/tag state and does not claim
that default-branch/protection/release migration is complete. A later release
or repository migration retains its own review and gates.
