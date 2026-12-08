#!/usr/bin/env python3
"""Run one controlled Linux compiler cell, retaining identity and per-check logs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone


def executable(value):
    found = shutil.which(value)
    if found is None:
        raise ValueError(f'Executable not found: {value}')
    return Path(found).absolute()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', required=True, help='Actual compiler executable, including version wrappers')
    parser.add_argument('--dub', default='dub', help='DUB 1.40.0 executable')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    compiler, dub = executable(args.compiler), executable(args.dub)

    def identity(command):
        return subprocess.check_output(command, cwd=root, text=True, stderr=subprocess.STDOUT, timeout=30).strip()

    compiler_version = identity([str(compiler), '--version'])
    dub_version = identity([str(dub), '--version'])
    if not dub_version.startswith('DUB version 1.40.0,'):
        parser.error(f'Controlled cells require DUB 1.40.0; got {dub_version}')
    if compiler_version.startswith('DMD'):
        family = 'dmd'
    elif compiler_version.startswith('LDC -'):
        family = 'ldc2'
    else:
        parser.error(f'Unsupported compiler: {compiler_version.splitlines()[0]}')

    record = dict(
        started_utc=datetime.now(timezone.utc).isoformat(),
        revision=identity(['git', 'rev-parse', 'HEAD']),
        tracked_status=identity(['git', 'status', '--short', '--untracked-files=no']),
        source_sha256=hashlib.sha256((root / 'source/error_d.d').read_bytes()).hexdigest(),
        platform=platform.platform(), machine=platform.machine(), python=sys.version,
        cc_version=identity(['cc', '--version']),
        compiler=str(compiler), compiler_resolved=str(compiler.resolve()),
        compiler_version=compiler_version, dub=str(dub), dub_resolved=str(dub.resolve()),
        dub_version=dub_version, deprecations='error in existing strict public/review harnesses', checks=[])
    summary = output / 'summary.json'

    def save():
        summary.write_text(json.dumps(record, indent=2) + '\n')

    save()
    # The existing harness deliberately accepts only dmd/ldc2. Select the exact
    # installed compiler without changing its safety checks or those choices.
    with tempfile.TemporaryDirectory(prefix='error-d-toolchain-') as directory:
        alias = Path(directory) / family
        alias.symlink_to(compiler)
        env = dict(os.environ, PATH=directory + os.pathsep + os.environ['PATH'], DC=str(alias))
        checks = []
        for mode in ('debug', 'release'):
            checks.append((f'build-{mode}',
                           [str(dub), 'build', '--compiler=' + str(alias), '--build=' + mode, '--force']))
        # DUB's explicit debug/release build types omit -unittest. Use the
        # actual unittest type for test discovery; the external harnesses
        # below exercise public behavior in both debug and optimized modes.
        checks.append(('test-unittest', [str(dub), 'test', '--compiler=' + str(alias), '--force']))
        for name, harness in [('public', 'tests/run.py'), ('language', 'probes/issue-1/run.py'),
                              ('ownership', 'probes/ownership/run.py'), ('review', 'probes/review/run.py')]:
            command = [sys.executable, str(root / harness), '--compiler', family]
            checks.append((name, command))
        for name, command in checks:
            log = output / (name + '.log')
            timed_out = False
            with log.open('w') as stream:
                stream.write('$ ' + json.dumps(command) + '\n')
                stream.flush()
                try:
                    result = subprocess.run(command, cwd=root, env=env, stdout=stream,
                                            stderr=subprocess.STDOUT, timeout=300)
                    returncode = result.returncode
                except subprocess.TimeoutExpired:
                    timed_out = True
                    returncode = None
                    stream.write('\nCheck exceeded 300 seconds.\n')
            record['checks'].append(dict(name=name, command=command, returncode=returncode,
                                         timed_out=timed_out, log=log.name))
            save()
            print(f'{compiler.name}: {name}: ' + ('PASS' if returncode == 0 else 'FAIL') + f' ({log})', flush=True)
    record['finished_utc'] = datetime.now(timezone.utc).isoformat()
    record['passed'] = all(check['returncode'] == 0 for check in record['checks'])
    save()
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
