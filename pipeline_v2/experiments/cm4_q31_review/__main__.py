"""CPU-only offline JSON CLI; quality and efficiency outputs stay separate."""
import argparse
import json
from pathlib import Path
from .contracts import read, write
from .quality import analyze_quality
from .efficiency import compare_traces


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis', choices=('quality', 'efficiency'))
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    if Path(args.input).resolve() == Path(args.output).resolve():
        raise ValueError('Input and output must be separate files')
    source = read(args.input)
    if not isinstance(source, list): raise ValueError('Input must be an array of episodes/cases')
    function = analyze_quality if args.analysis == 'quality' else compare_traces
    result = [function(value) for value in source]
    write(args.output, result)
    print(json.dumps(dict(analysis=args.analysis, episodes=len(result),
        unknown_counterfactuals=sum(row.get('outcome') == 'UNKNOWN' for row in result),
        missing_permissions=sum(warning['action'] == 'MISSING_PERMISSION' for row in result for warning in row.get('warnings', [])),
        unresolved_targets=sum(warning['action'] == 'UNRESOLVED_TARGET' for row in result for warning in row.get('warnings', [])),
        runtime_changes=0)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
